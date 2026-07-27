#!/usr/bin/env python3
"""Dr.COM/ePortal modern campus-network auto-login client.

The client uses only Python's standard library and follows the encrypted
JSONP flow used by the current ePortal page.  It supports campus, China
Unicom, China Mobile, and China Telecom account suffixes, plus PC/mobile
terminal emulation.
"""

from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple, Union
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener


for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
DEBUG_FILE = BASE_DIR / "debug_last_response.html"
AES_KEY = b"5c1d5ad4dea0e8dd"
DESKTOP_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
)
MOBILE_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 15; Pixel 9) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 "
    "Mobile Safari/537.36"
)


SBOX = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)


def _bxor_byte(left: int, right: int) -> int:
    return left ^ right


def _xtime(value: int) -> int:
    doubled = value << 1
    if doubled >= 256:
        doubled = (doubled & 0xFF) ^ 0x1B
    return doubled


def _expand_key(key: bytes) -> list[int]:
    expanded = list(key)
    generated = 16
    rcon = 1
    while generated < 176:
        a, b, c, d = expanded[generated - 4:generated]
        if generated % 16 == 0:
            a, b, c, d = b, c, d, a
            a, b, c, d = SBOX[a], SBOX[b], SBOX[c], SBOX[d]
            a = _bxor_byte(a, rcon)
            rcon = _xtime(rcon)
        expanded.extend(
            (
                _bxor_byte(expanded[generated - 16], a),
                _bxor_byte(expanded[generated - 15], b),
                _bxor_byte(expanded[generated - 14], c),
                _bxor_byte(expanded[generated - 13], d),
            )
        )
        generated += 4
    return expanded


def _add_round_key(state: list[int], key: list[int], offset: int) -> None:
    for index in range(16):
        state[index] = _bxor_byte(state[index], key[offset + index])


def _sub_bytes(state: list[int]) -> None:
    for index in range(16):
        state[index] = SBOX[state[index]]


def _shift_rows(state: list[int]) -> None:
    shifted = (
        state[0], state[5], state[10], state[15],
        state[4], state[9], state[14], state[3],
        state[8], state[13], state[2], state[7],
        state[12], state[1], state[6], state[11],
    )
    state[:] = shifted


def _mix_columns(state: list[int]) -> None:
    for column in range(4):
        offset = column * 4
        a0, a1, a2, a3 = state[offset:offset + 4]
        total = a0 ^ a1 ^ a2 ^ a3
        state[offset] = a0 ^ total ^ _xtime(a0 ^ a1)
        state[offset + 1] = a1 ^ total ^ _xtime(a1 ^ a2)
        state[offset + 2] = a2 ^ total ^ _xtime(a2 ^ a3)
        state[offset + 3] = a3 ^ total ^ _xtime(a3 ^ a0)


def _encrypt_block(block: bytes, key: list[int]) -> bytes:
    state = list(block)
    _add_round_key(state, key, 0)
    for round_index in range(1, 10):
        _sub_bytes(state)
        _shift_rows(state)
        _mix_columns(state)
        _add_round_key(state, key, round_index * 16)
    _sub_bytes(state)
    _shift_rows(state)
    _add_round_key(state, key, 160)
    return bytes(state)


def aes_ecb_encrypt(data: Union[str, bytes]) -> bytes:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    padding = 16 - (len(raw) % 16)
    padded = raw + bytes([padding]) * padding
    key = _expand_key(AES_KEY)
    return b"".join(_encrypt_block(padded[index:index + 16], key) for index in range(0, len(padded), 16))


def encrypt_text(value: str) -> str:
    return base64.b64encode(aes_ecb_encrypt(value)).decode("ascii")


@dataclass
class Config:
    server: str
    username: str
    password: str
    carrier_suffix: str = "@unicom"
    carrier_suffix_fallbacks: list[str] = field(default_factory=list)
    port: int = 801
    interval_seconds: int = 30
    request_timeout: float = 8.0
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

        config = cls(
            server=str(data.get("server", "")).strip(),
            username=str(data.get("username", "")).strip(),
            password=os.environ.get("CAMPUS_PASSWORD", data.get("password", "")),
            carrier_suffix=str(data.get("carrier_suffix", "@unicom")).strip(),
            carrier_suffix_fallbacks=[
                str(item).strip()
                for item in data.get("carrier_suffix_fallbacks", [])
                if str(item).strip()
            ],
            port=int(data.get("port", 801)),
            interval_seconds=max(10, int(data.get("interval_seconds", 30))),
            request_timeout=float(data.get("request_timeout", 8)),
            device_mode=str(data.get("device_mode", "pc")).lower(),
        )
        if not config.server or not config.username or not config.password:
            raise RuntimeError("配置不完整：请检查 config.json 的 server、username、password。")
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
        self.opener = build_opener(ProxyHandler({}))
        self.host = config.server.split(":", 1)[0]

    @property
    def gateway_url(self) -> str:
        return f"http://{self.host}"

    @property
    def portal_url(self) -> str:
        return f"http://{self.host}:{self.config.port}"

    @property
    def user_agent(self) -> str:
        return MOBILE_USER_AGENT if self.config.device_mode == "mobile" else DESKTOP_USER_AGENT

    @property
    def account_prefix(self) -> str:
        return ",1," if self.config.device_mode == "mobile" else ",0,"

    @property
    def login_t(self) -> str:
        return "4" if self.config.device_mode == "mobile" else "0"

    @property
    def terminal_type(self) -> int:
        return 2 if self.config.device_mode == "mobile" else 1

    def request(self, url: str, params: Optional[Dict[str, object]] = None) -> Tuple[int, str, str]:
        if params:
            separator = "&" if "?" in url else "?"
            url = url + separator + urlencode(params)
        request = Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Referer": self.gateway_url + "/",
            },
        )
        try:
            with self.opener.open(request, timeout=self.config.request_timeout) as response:
                body = response.read()
                encoding = response.headers.get_content_charset() or "utf-8"
                return response.status, body.decode(encoding, errors="replace"), response.geturl()
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            return exc.code, body, url

    @staticmethod
    def parse_jsonp(body: str) -> Dict[str, object]:
        text = body.strip()
        if text.startswith("{"):
            value = text
        else:
            left = text.find("(")
            right = text.rfind(")")
            if left < 0 or right <= left:
                raise ValueError("invalid JSONP response")
            value = text[left + 1:right]
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ValueError("JSONP response is not an object")
        return parsed

    def request_jsonp(
        self,
        base_url: str,
        path: str,
        params: Optional[Dict[str, object]],
        js_version: str,
    ) -> Tuple[Optional[Dict[str, object]], int]:
        query: Dict[str, object] = {
            "callback": f"dr{random.randint(1000, 9999)}",
        }
        if params:
            query.update(params)
        query.update(
            {
                "jsVersion": js_version,
                "v": random.randint(500, 10499),
                "lang": "zh",
            }
        )
        url = base_url.rstrip("/") + path
        try:
            status, body, _ = self.request(url, query)
            DEBUG_FILE.write_text(body, encoding="utf-8")
            return self.parse_jsonp(body), status
        except (OSError, URLError, ValueError, json.JSONDecodeError) as exc:
            self.logger.debug("JSONP 请求失败 %s：%s", path, exc)
            return None, 0

    def online(self) -> bool:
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
    def _result_is_success(payload: Dict[str, object]) -> bool:
        return str(payload.get("result", "")) in {"1", "ok"}

    def login(self) -> bool:
        status_payload, _ = self.request_jsonp(self.gateway_url, "/drcom/chkstatus", {}, "4.X")
        if not status_payload:
            self.logger.error("chkstatus 请求失败。")
            return False

        ip = str(status_payload.get("v46ip", ""))
        mac = str(status_payload.get("ss4", ""))
        vlan_id = str(status_payload.get("vid", "1"))
        if not ip or not mac:
            self.logger.error("chkstatus 未返回有效的 IP 或 MAC。")
            return False

        config_payload, _ = self.request_jsonp(
            self.portal_url,
            "/eportal/portal/page/loadConfig",
            {
                "program_index": "",
                "wlan_vlan_id": vlan_id,
                "wlan_user_ip": base64.b64encode(ip.encode("utf-8")).decode("ascii"),
                "wlan_user_ipv6": "",
                "wlan_user_ssid": "",
                "wlan_user_areaid": "",
                "wlan_ac_ip": "",
                "wlan_ap_mac": "000000000000",
                "gw_id": "000000000000",
            },
            "4.X",
        )
        if not config_payload or str(config_payload.get("code", "")) != "1":
            self.logger.error("loadConfig 请求失败。")
            return False

        rcn = str(config_payload.get("rcn", ""))
        login_method = int(config_payload.get("login_method", 1) or 1)
        if not rcn:
            self.logger.error("loadConfig 未返回 rcn。")
            return False

        suffixes: Iterable[str] = [self.config.carrier_suffix, *self.config.carrier_suffix_fallbacks]
        seen = set()
        for suffix in suffixes:
            if suffix in seen:
                continue
            seen.add(suffix)
            account = self.config.username + suffix
            self.logger.info("尝试现代登录：运营商后缀 %s，终端 %s", suffix or "(无)", self.config.device_mode)

            query_payload = json.dumps(
                {
                    "account": encrypt_text(account),
                    "wlan_user_ip": encrypt_text(ip),
                    "wlan_user_mac": encrypt_text(mac.replace(":", "").lower()),
                    "user_agent": encrypt_text(self.user_agent.lower()),
                    "login_t": encrypt_text("0"),
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
            query_result, _ = self.request_jsonp(
                self.portal_url,
                "/eportal/portal/duodian/queryPageSet",
                {"params": encrypt_text(query_payload)},
                "4.2.1",
            )
            if not query_result or not self._result_is_success(query_result):
                self.logger.warning("queryPageSet 未通过，已跳过该后缀。")
                continue

            login_payload = json.dumps(
                {
                    "login_method": login_method,
                    "user_account": self.account_prefix + account,
                    "user_password": self.config.password,
                    "wlan_user_ip": ip,
                    "wlan_user_ipv6": "",
                    "wlan_user_mac": mac.replace(":", "").lower(),
                    "wlan_ac_ip": "",
                    "wlan_ac_name": "",
                    "jsVersion": "4.2.1",
                    "login_t": self.login_t,
                    "js_status": "0",
                    "is_page": "1",
                    "is_page_new": random.randint(500, 10499),
                    "terminal_type": self.terminal_type,
                    "lang": "zh-cn",
                    "rcn": rcn,
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
            response, http_status = self.request_jsonp(
                self.portal_url,
                "/eportal/portal/login",
                {"params": base64.b64encode(aes_ecb_encrypt(login_payload)).decode("ascii")},
                "4.2.1",
            )
            if response and self._result_is_success(response):
                self.logger.info("登录成功或终端已在线。")
                return True
            message = str(response.get("msg", "未知响应")) if response else "无有效响应"
            self.logger.warning("服务器拒绝登录（HTTP %s）：%s", http_status, message)
        return False


def run_once(client: PortalClient, force: bool) -> bool:
    if not force and client.online():
        client.logger.info("当前已经联网，无需重复认证。")
        return True
    return client.login()


def main() -> int:
    parser = argparse.ArgumentParser(description="哆点/Dr.COM 校园网现代接口自动认证")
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
