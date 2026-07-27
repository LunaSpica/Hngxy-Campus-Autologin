# 湖南工学院校园网自动认证

适用于湖南工学院 Dr.COM/ePortal 校园网的自动认证工具，支持：

- Windows Python 客户端；
- OpenWrt/ImmortalWrt 路由器自动认证；
- 每 30 秒检查一次网络状态；
- 掉线自动重连；
- OpenWrt 开机自启动；
- 校园网、中国联通、中国移动、中国电信账号后缀配置。

> 本项目针对湖南工学院当前校园网门户流程编写。其他学校、其他 Dr.COM 版本或不同门户地址可能需要重新抓包适配。

## 目录结构

```text
.
├── windows/                           # Windows 客户端
│   ├── campus_login.py
│   └── config.example.json
├── openwrt-plugin/                    # LuCI 图形化插件包
│   └── luci-app-campus-autologin/
└── openwrt-manual/                    # OpenWrt 手动部署版本
    ├── campus_login.lua               # OpenWrt 纯 Lua 版本
    ├── campus-login.init               # procd 服务与开机自启动
    └── campus-login.conf.example      # OpenWrt 配置模板
```

## 登录方式配置

在配置文件中通过账号后缀选择登录方式。常见配置如下：

| 登录方式 | `carrier_suffix` / `CAMPUS_SUFFIX` |
| --- | --- |
| 校园网 | 留空：`""` 或 `''` |
| 中国联通 | `@unicom` |
| 中国移动 | `@cmcc` |
| 中国电信 | `@telecom` |

不同学校的后缀可能不同，最终以校园网网页登录框实际生成的账号格式为准。例如页面显示账号为 `123456@unicom`，就使用 `@unicom`。如果页面直接使用 `123456`，就留空。

## OpenWrt 部署

OpenWrt 版本只依赖系统自带的 Lua 5.1、`uclient-fetch` 和 procd，不需要 Python、pip 或 OpenSSL。

先检查路由器环境：

```sh
command -v lua
command -v uclient-fetch
```

将 `openwrt-manual/` 下的三个文件上传到路由器，然后执行：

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

配置文件示例：

```sh
CAMPUS_BASE_URL='http://10.255.224.4'
CAMPUS_PORTAL_URL='http://10.255.224.4:801'
CAMPUS_USERNAME='你的校园网账号'
CAMPUS_PASSWORD='你的校园网密码'
CAMPUS_SUFFIX='@unicom'
CAMPUS_INTERVAL='30'
CAMPUS_TIMEOUT='10'
CAMPUS_TERMINAL_TYPE='2'
```

`CAMPUS_SUFFIX` 按上面的登录方式表填写。校园网直连账号没有后缀时写成 `CAMPUS_SUFFIX=''`。

检查服务状态和日志：

```sh
/etc/init.d/campus-login status
logread | grep 'lua\['
```

该版本使用 procd 常驻服务，在服务内部每 30 秒执行一次检查，不使用传统 cron，因为 cron 通常只支持分钟级周期。服务异常退出时 procd 会自动拉起。

## LuCI 图形化插件

如果不想手动编辑配置文件，可以构建并安装 `luci-app-campus-autologin` 插件。安装后进入 LuCI 的“服务 → 湖南工学院校园网自动认证”，即可填写账号、密码、登录方式、轮询间隔，并点击“立即登录”。页面底部提供 GitHub 项目地址和最近认证日志。

在 OpenWrt 编译环境中：

```sh
cp -r openwrt-plugin/luci-app-campus-autologin /path/to/openwrt/package/
cd /path/to/openwrt
./scripts/feeds update -a
./scripts/feeds install -a
make menuconfig
```

在菜单中选择：

```text
LuCI -> Applications -> luci-app-campus-autologin
```

然后编译：

```sh
make package/luci-app-campus-autologin/compile V=s
```

将生成的 `.ipk` 上传到路由器并安装：

```sh
opkg install luci-app-campus-autologin_*.ipk
```

刷新 LuCI 页面后，在插件页面填写配置并保存。插件会自动启用认证服务；“立即登录”按钮用于手动触发一次认证。

## Windows 使用

需要 Python 3.9 或更高版本：

```powershell
Set-Location .\windows
Copy-Item .\config.example.json .\config.json
notepad .\config.json
python .\campus_login.py --once
```

持续监测并自动重连：

```powershell
python .\campus_login.py --watch
```

也可以通过环境变量提供密码，避免把密码写入配置文件：

```powershell
$env:CAMPUS_PASSWORD = "你的校园网密码"
python .\campus_login.py --once
```

## 安全说明

- 不要提交真实的 `config.json` 或 `/etc/campus-login.conf`。
- OpenWrt 配置文件包含密码，必须保持 `600` 权限。
- 不要上传 HAR 抓包、认证响应或调试 HTML，它们可能包含账号、会话或加密认证信息。
- 本项目仅用于本人或获得授权的校园网账号自动认证，请遵守学校网络管理规定。

## 免责声明

使用者需要自行确认账号使用规则、设备数量限制和校园网管理要求。作者不对账号封禁、网络中断或因配置错误造成的损失负责。

## License

本项目采用 [MIT License](LICENSE) 开源。
