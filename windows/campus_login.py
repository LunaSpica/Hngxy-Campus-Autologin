#!/usr/bin/env python3
"""Do点/Dr.COM campus network auto-login client.

The client uses only Python's standard library so it can run on a clean
Windows Python installation.  It supports the common ePortal login variants,
including the two carrier suffixes used by China Unicom deployments.
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import os
import re
import socket
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import Request, build_opener, ProxyHandler


# Prefer UTF-8 on modern Windows terminals so Chinese status messages remain readable.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
DEBUG_FILE = BASE_DIR / "debug_last_response.html"
DESKTOP_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
)
MOBILE_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 15; Pixel 9) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 "
    "Mobile Safari/537.36"
)


@dataclass
class PortalInfo:
    ip: str = ""
    ac_ip: str = ""
    ac_name: str = ""
    mac: str = ""
    vlan_id: str = "0"
    source_url: str = ""
    raw_html: str = ""


@dataclass
class Config:
    server: str
    username: str
    password: str
    carrier_suffix: str = "@unicom"
    carrier_suffix_fallbacks: list[str] = field(default_factory=lambda: ["@lt"])
    port: int = 801
    interval_seconds: int = 30
    request_timeout: float = 8.0
    protocol_mode: str = "auto"
    device_mode: str = "pc"

    @classmethod
    def load(cls) -> "Config":
        if not CONFIG_FILE.exists():
            raise RuntimeError(
                f"找不到配置文件 {CONFIG_FILE}。请复制 config.example.json 为 config.json 后填写。"
            )

        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"读取配置失败：{exc}") from exc

        password = os.environ.get("CAMPUS_PASSWORD", data.get("password", ""))
        config = cls(
            server=str(data.get("server", "")).strip(),
            username=str(data.get("username", "")).strip(),
            password=password,
            carrier_suffix=str(data.get("carrier_suffix", "@unicom")).strip(),
            carrier_suffix_fallbacks=[
                str(item).strip()
                for item in data.get("carrier_suffix_fallbacks", ["@lt"])
                if str(item).strip()
            ],
            port=int(data.get("port", 801)),
            interval_seconds=max(10, int(data.get("interval_seconds", 30))),
            request_timeout=float(data.get("request_timeout", 8)),
            protocol_mode=str(data.get("protocol_mode", "auto")).lower(),
            device_mode=str(data.get("device_mode", "pc")).lower(),
        )
        if not config.server or not config.username or not config.password:
            raise RuntimeError(
                "配置不完整：请检查 config.json 的 server、username、password。"
            )
        if config.protocol_mode not in {"auto", "modern", "legacy"}:
            raise RuntimeError("protocol_mode 只能是 auto、modern 或 legacy。")
        if config.device_mode not in {"pc", "mobile"}:
            raise RuntimeError("device_mode 只能是 pc 或 mobile。")
        return config


def make_logger(verbose: bool) -> logging.Logger:
    logger = logging.getLogger("campus-login")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", "%H:%M:%S"))
    logger.addHandler(handler)
    return logger


class PortalClient:
    def __init__(self, config: Config, logger: logging.Logger) -> None:
        self.config = config
        self.logger = logger
        # Avoid an unrelated system proxy changing the captive-portal result.
        self.opener = build_opener(ProxyHandler({}))
        self.host = config.server.split(":", 1)[0]

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.config.port}"

    @property
    def user_agent(self) -> str:
        return MOBILE_USER_AGENT if self.config.device_mode == "mobile" else DESKTOP_USER_AGENT

    @property
    def account_prefix(self) -> str:
        return ",1," if self.config.device_mode == "mobile" else ",0,"

    @property
    def terminal_type(self) -> str:
        return "2" if self.config.device_mode == "mobile" else "1"

    def request(self, url: str, params: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
        if params:
            separator = "&" if "?" in url else "?"
            url = url + separator + urlencode(params)
        request = Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Referer": self.base_url + "/",
            },
        )
        try:
            with self.opener.open(request, timeout=self.config.request_timeout) as response:
                body = response.read()
                encoding = response.headers.get_content_charset() or "gb18030"
                return response.status, body.decode(encoding, errors="replace"), response.geturl()
        except HTTPError as exc:
            body = exc.read().decode("gb18030", errors="replace")
            return exc.code, body, url

    def discover(self) -> PortalInfo:
        """Read gateway metadata from the portal page and common redirect URLs."""
        candidates = [f"http://{self.host}/", self.base_url + "/"]
        for url in candidates:
            try:
                status, body, final_url = self.request(url)
            except (OSError, URLError) as exc:
                self.logger.debug("探测 %s 失败：%s", url, exc)
                continue
            if body or status:
                info = self._parse_portal_info(body, final_url)
                if info.ip or body:
                    info.raw_html = body
                    return info
        return PortalInfo()

    @staticmethod
    def _valid_ip(value: str) -> bool:
        try:
            parts = [int(part) for part in value.split(".")]
            return len(parts) == 4 and all(0 <= part <= 255 for part in parts)
        except ValueError:
            return False

    def _parse_portal_info(self, body: str, source_url: str) -> PortalInfo:
        text = html.unescape(body)
        info = PortalInfo(source_url=source_url)

        # First inspect every URL/query string embedded in the HTML.
        query_values: Dict[str, str] = {}
        url_pattern = r"(?:https?://[^\"'<>\s]+|[?&][A-Za-z0-9_]+=[^\"'<>\s]+)"
        for match in re.findall(url_pattern, text, flags=re.I):
            candidate = match if match.startswith("http") else "http://portal/" + match
            query = parse_qs(urlsplit(candidate).query)
            for key, values in query.items():
                if values and key.lower() not in query_values:
                    query_values[key.lower()] = values[0]

        def pick(*names: str) -> str:
            for name in names:
                value = query_values.get(name.lower(), "").strip()
                if value:
                    return value
            for name in names:
                pattern = rf"(?:{re.escape(name)})\s*[=:]\s*[\"']?([^\"'&\s<>;]+)"
                match = re.search(pattern, text, flags=re.I)
                if match:
                    return html.unescape(match.group(1)).strip()
            return ""

        for value in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
            if self._valid_ip(value) and value != self.host and not info.ip:
                info.ip = value
        info.ip = pick("wlanuserip", "v4ip", "lip", "ss5", "ip") or info.ip
        info.ac_ip = pick("wlanacip", "acip", "queryacip")
        info.ac_name = pick("wlanacname", "acname")
        info.mac = self.normalize_mac(pick("mac", "usermac"))
        info.vlan_id = pick("vlanid", "vlan") or "0"
        return info

    @staticmethod
    def normalize_mac(value: str) -> str:
        digits = re.sub(r"[^0-9a-f]", "", value.lower())
        return digits if len(digits) == 12 else "000000000000"

    def local_ip(self) -> str:
        """Ask Windows routing which local interface would reach a public DNS."""
        for target in ("223.5.5.5", "8.8.8.8"):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.settimeout(1)
                sock.connect((target, 53))
                value = sock.getsockname()[0]
                if self._valid_ip(value) and not value.startswith(("127.", "169.254.")):
                    return value
            except OSError:
                pass
            finally:
                sock.close()
        return ""

    def online(self) -> bool:
        """Return True only when an HTTP 204/no-redirect probe succeeds."""
        probes = (
            "http://connect.rom.miui.com/generate_204",
            "http://www.gstatic.com/generate_204",
            "http://www.msftconnecttest.com/connecttest.txt",
        )
        for url in probes:
            try:
                status, body, final_url = self.request(url)
                if status == 204 and final_url == url:
                    return True
                if status == 200 and final_url == url and "connecttest" in url and body.strip():
                    return True
            except (OSError, URLError):
                continue
        return False

    @staticmethod
    def ip_to_hex(ip: str) -> str:
        try:
            parts = [int(part) for part in ip.split(".")]
            if len(parts) != 4 or not all(0 <= part <= 255 for part in parts):
                return "00000000"
            return "".join(f"{part:02x}" for part in parts)
        except (TypeError, ValueError):
            return "00000000"

    def common_params(self, info: PortalInfo, account: str) -> Dict[str, str]:
        ip = info.ip or self.local_ip()
        return {
            "loginMethod": "1",
            "protocol": "http:",
            "hostname": self.host,
            "port": "",
            "iTermType": self.terminal_type,
            "wlanuserip": ip,
            "wlanacip": info.ac_ip,
            "wlanacname": info.ac_name,
            "redirect": "null",
            "session": "null",
            "vlanid": info.vlan_id,
            "mac": info.mac,
            "ip": ip,
            "enAdvert": "0",
            "jsVersion": "2.4.3",
            "DDDDD": f"{self.account_prefix}{account}",
            "upass": self.config.password,
            "R1": "0",
            "R2": "0",
            "R3": "0",
            "R6": "0",
            "para": "00",
            "0MKKey": "123456",
            "buttonClicked": "",
            "redirect_url": "",
            "err_flag": "",
            "username": "",
            "password": "",
            "user": "",
            "cmd": "",
            "Login": "",
        }

    def login_params(self, info: PortalInfo, account: str, mode: str) -> Dict[str, str]:
        params = self.common_params(info, account)
        if mode == "legacy":
            params.update(
                {
                    "DDDDD": f"{self.account_prefix}{account}",
                    "ipm": self.ip_to_hex(info.ip or self.local_ip()),
                    "ssid": "",
                    "vlanid": info.vlan_id or "0",
                    "auth_type": "0",
                    "isRJ": "0",
                    "go": "0",
                    "sv": "0",
                    "ver": "1.0",
                    "url": "drappall",
                    "cmd": "Login",
                    "Login": "",
                }
            )
        return params

    @staticmethod
    def response_result(body: str) -> Optional[bool]:
        lower = body.lower()
        failure_markers = (
            "login fail",
            "dr.comwebloginid_2",
            "密码错误",
            "账号不存在",
            "用户不存在",
            "认证失败",
        )
        if any(marker in lower or marker in body for marker in failure_markers):
            if "已在线" not in body and "already online" not in lower:
                return False
        success_markers = (
            "login succeed",
            "dr.comwebloginid_3",
            "登录成功",
            "认证成功",
            "already online",
            "已在线",
        )
        if any(marker in lower or marker in body for marker in success_markers):
            return True
        return None

    def login(self, info: PortalInfo) -> bool:
        suffixes: Iterable[str] = [self.config.carrier_suffix, *self.config.carrier_suffix_fallbacks]
        modes = [self.config.protocol_mode] if self.config.protocol_mode != "auto" else ["modern", "legacy"]
        login_url = self.base_url + "/eportal/?c=ACSetting&a=Login"
        seen = set()
        for suffix in suffixes:
            account = self.config.username + suffix
            for mode in modes:
                key = (account, mode)
                if key in seen:
                    continue
                seen.add(key)
                self.logger.info("尝试登录：运营商后缀 %s，协议 %s", suffix or "(无)", mode)
                try:
                    status, body, _ = self.request(login_url, self.login_params(info, account, mode))
                except (OSError, URLError) as exc:
                    self.logger.error("登录请求失败：%s", exc)
                    continue
                DEBUG_FILE.write_text(body, encoding="utf-8")
                result = self.response_result(body)
                if result is False:
                    self.logger.warning("服务器拒绝登录（HTTP %s）", status)
                    continue
                if result is True or self.online():
                    self.logger.info("登录成功或终端已在线。")
                    return True
                self.logger.warning("服务器返回无法识别，已保存到 %s", DEBUG_FILE.name)
        return False


def run_once(client: PortalClient, force: bool) -> bool:
    info = client.discover()
    if not info.ip:
        info.ip = client.local_ip()
    client.logger.info("终端 IP：%s", info.ip or "未获取到（将由网关自行判断）")
    if not force and client.online():
        client.logger.info("当前已经联网，无需重复认证。")
        return True
    return client.login(info)


def main() -> int:
    parser = argparse.ArgumentParser(description="哆点/Dr.COM 校园网自动认证")
    parser.add_argument("--once", action="store_true", help="登录一次后退出")
    parser.add_argument("--force", action="store_true", help="即使检测到在线也重新提交认证")
    parser.add_argument("--watch", action="store_true", help="持续检测掉线并自动重连")
    parser.add_argument("--verbose", action="store_true", help="输出详细探测日志")
    args = parser.parse_args()

    logger = make_logger(args.verbose)
    try:
        config = Config.load()
    except RuntimeError as exc:
        logger.error("%s", exc)
        return 2

    client = PortalClient(config, logger)
    watch = args.watch or not args.once
    if not watch:
        return 0 if run_once(client, args.force) else 1

    logger.info("自动认证监控已启动，每 %s 秒检查一次；按 Ctrl+C 退出。", config.interval_seconds)
    try:
        while True:
            if client.online():
                logger.debug("当前在线。")
            else:
                logger.warning("检测到未联网，开始认证。")
                if not run_once(client, force=True):
                    logger.error("本轮认证失败，将在下次检查时重试。")
            time.sleep(config.interval_seconds)
    except KeyboardInterrupt:
        logger.info("已退出。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
