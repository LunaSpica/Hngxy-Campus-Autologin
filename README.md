# 湖南工学院校园网自动认证

适配湖南工学院 Dr.COM/ePortal 校园网的自动认证工具，包含 Windows Python 版本和 OpenWrt 路由器版本。

## OpenWrt 版本

OpenWrt 版本使用纯 Lua 5.1、`uclient-fetch` 和 procd，不需要安装 Python 或第三方加密包。它会每 30 秒检查一次网络状态，掉线后自动认证，并在路由器启动时自动运行。

文件位于 [`openwrt/`](openwrt/)：

- `campus_login.lua`：认证程序。
- `campus-login.init`：procd 服务和开机自启动配置。
- `campus-login.conf.example`：配置模板。
- `SHARE-README.md`：详细安装说明。

快速安装：

```sh
cp campus_login.lua /usr/bin/campus_login.lua
cp campus-login.init /etc/init.d/campus-login
cp campus-login.conf.example /etc/campus-login.conf
chmod 755 /usr/bin/campus_login.lua /etc/init.d/campus-login
chmod 600 /etc/campus-login.conf
vi /etc/campus-login.conf
/etc/init.d/campus-login enable
/etc/init.d/campus-login start
```

配置文件包含校园网账号和密码，不要提交到 GitHub 或公开分享。仓库只提供配置模板，不包含任何真实账号信息。

## Windows 版本

Windows 版本需要 Python 3.9 或更高版本：

```powershell
Copy-Item .\config.example.json .\config.json
python .\campus_login.py --once
```

持续监测并自动重连：

```powershell
python .\campus_login.py --watch
```

也可以通过当前 PowerShell 会话中的 `CAMPUS_PASSWORD` 环境变量提供密码。

## 兼容性说明

OpenWrt 版本针对湖南工学院当前 Dr.COM 手机端认证流程适配，包括手机 User-Agent、手机端 `queryPageSet` 请求和相应的 AES 参数加密。其他学校或其他门户版本可能需要重新抓包适配。
