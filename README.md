# 湖南工学院校园网自动认证

适用于湖南工学院润泽 Dr.COM/ePortal 校园网的自动认证项目，包含 Windows 客户端、OpenWrt 手动部署版本和 LuCI 图形化插件。程序默认每 30 秒检查一次网络状态，掉线后自动重新认证；OpenWrt 服务支持开机自启动。LuCI 插件提供预编译的 `.ipk` 和 `.apk` 包，也可以从源码编译。

## 目录结构

```text
.
├── README.md
├── LICENSE
├── windows/
│   ├── campus_login.py
│   └── config.example.json
├── openwrt-manual/
│   ├── campus_login.lua
│   ├── campus-login.init
│   └── campus-login.conf.example
├── dist/
│   └── luci-app-campus-autologin-*.apk / luci-app-campus-autologin_*.ipk
└── openwrt-plugin/
    └── luci-app-campus-autologin/
```

## 账号和终端模式

运营商通过账号后缀选择：

| 登录方式 | 后缀 |
| --- | --- |
| 校园网 | 留空 |
| 中国联通 | `@unicom` |
| 中国移动 | `@cmcc` |
| 中国电信 | `@telecom` |

认证终端通过账号前缀和请求特征选择：

| 模式 | 账号前缀 | 请求特征 |
| --- | --- | --- |
| 手机端 | `,1,` | `terminal_type=2`、`login_t=4`、手机 User-Agent |
| 电脑端 | `,0,` | `terminal_type=1`、`login_t=0`、电脑 User-Agent |

手机端和电脑端分别占用不同的在线设备名额。

## Windows 使用

需要 Python 3.9 或更高版本。进入 `windows` 目录，复制配置模板：

```powershell
Set-Location .\windows
Copy-Item .\config.example.json .\config.json
notepad .\config.json
```

编辑 `config.json`：

```json
{
  "server": "10.255.224.4",
  "port": 801,
  "username": "你的校园网账号",
  "password": "你的校园网密码",
  "carrier_suffix": "@unicom",
  "device_mode": "pc",
  "interval_seconds": 30,
  "request_timeout": 8
}
```

配置字段说明：

- `username`：校园网账号，不包含运营商后缀。
- `password`：校园网密码。
- `carrier_suffix`：校园网填空字符串 `""`；联通填 `"@unicom"`；移动填 `"@cmcc"`；电信填 `"@telecom"`。
- `carrier_suffix_fallbacks`：可选的备用运营商后缀列表，通常保持为 `[]`。
- `device_mode`：手机端填 `"mobile"`，电脑端填 `"pc"`。需要让路由器占用手机名额时使用 `"mobile"`。
- `interval_seconds`：轮询间隔，默认 30 秒，程序最低按 10 秒处理。
- `request_timeout`：单次 HTTP 请求超时时间，单位为秒，默认 8 秒。

测试登录一次：

```powershell
python .\campus_login.py --once
```

持续检测并掉线重连：

```powershell
python .\campus_login.py --watch
```

也可以不把密码写入 JSON：

```powershell
$env:CAMPUS_PASSWORD = "你的校园网密码"
python .\campus_login.py --once
```

## OpenWrt 手动部署

只依赖 OpenWrt 自带的 Lua 5.1、`uclient-fetch` 和 `procd`。检查依赖：

```sh
command -v lua
command -v uclient-fetch
```

将 `openwrt-manual` 下的三个文件上传到路由器。以下以文件上传到 `/tmp/openwrt-manual` 为例：

```sh
cd /tmp/openwrt-manual
cp ./campus_login.lua /usr/bin/campus_login.lua
cp ./campus-login.init /etc/init.d/campus-login
cp ./campus-login.conf.example /etc/campus-login.conf
chmod 755 /usr/bin/campus_login.lua /etc/init.d/campus-login
chmod 600 /etc/campus-login.conf
vi /etc/campus-login.conf
```

配置文件至少填写以下字段：

```sh
CAMPUS_BASE_URL='http://10.255.224.4'
CAMPUS_PORTAL_URL='http://10.255.224.4:801'
CAMPUS_USERNAME='你的校园网账号'
CAMPUS_PASSWORD='你的校园网密码'
CAMPUS_SUFFIX='@unicom'
CAMPUS_DEVICE_MODE='mobile'
CAMPUS_INTERVAL='30'
CAMPUS_TIMEOUT='10'
```

`CAMPUS_SUFFIX` 按账号运营商填写；校园网直连账号使用 `CAMPUS_SUFFIX=''`，联通使用 `CAMPUS_SUFFIX='@unicom'`，移动使用 `CAMPUS_SUFFIX='@cmcc'`，电信使用 `CAMPUS_SUFFIX='@telecom'`。`CAMPUS_DEVICE_MODE` 使用 `mobile` 模拟手机端，使用 `pc` 模拟电脑端。

启用并启动服务：

```sh
/etc/init.d/campus-login enable
/etc/init.d/campus-login start
/etc/init.d/campus-login status
logread | grep 'lua\['
```

服务在进程内部按 `CAMPUS_INTERVAL` 秒轮询，不使用 cron，因此支持 30 秒周期；`enable` 会设置开机自启动。修改配置后执行：

```sh
/etc/init.d/campus-login restart
```

## LuCI 图形化插件

当前插件版本为 `1.0.0-r22`。安装后只需在 LuCI 页面填写账号、密码和终端类型并点击“保存并应用”，插件会自动启用、启动或重启认证服务，无需手动执行初始化命令。

### 直接安装 Release

从 [Releases](https://github.com/LunaSpica/HNIT-CampusNetwork-Autologin/releases/latest) 下载最新的 LuCI 插件安装包。根据路由器固件使用的包管理器选择 `.ipk` 或 `.apk` 文件；两种格式不能混用。这个插件是无架构包，但仍需确认固件使用的包管理器：

```sh
# opkg 固件
opkg print-architecture

# apk 固件
apk --print-arch
```

将下载的安装包上传到路由器后安装。`opkg` 固件执行：

```sh
scp luci-app-campus-autologin_*.ipk root@路由器地址:/tmp/
ssh root@路由器地址
opkg install /tmp/luci-app-campus-autologin_*.ipk
```

`apk` 固件执行：

```sh
scp luci-app-campus-autologin-*.apk root@路由器地址:/tmp/
ssh root@路由器地址
apk add --allow-untrusted /tmp/luci-app-campus-autologin-*.apk
```

Release 中的本地 `.apk` 通常没有发行版签名，因此安装时需要 `--allow-untrusted`。`.ipk` 只能交给 `opkg`，`.apk` 只能交给新版 OpenWrt 的 `apk`，不能只修改文件扩展名后混用。

### 编译插件

#### 编译环境

建议在 Linux 或 WSL2 中编译，并使用与目标路由器固件相同版本或同一分支的 OpenWrt SDK/完整源码。SDK 不需要重新编译整个固件，只编译插件即可；完整源码和 SDK 都需要能访问 LuCI feed。

在 Debian/Ubuntu 构建主机上，至少准备 OpenWrt 所需的基础工具：

```sh
sudo apt update
sudo apt install build-essential clang flex bison gawk gcc-multilib \
  g++-multilib gettext git libncurses-dev libssl-dev \
  python3-setuptools rsync swig unzip zlib1g-dev file wget
```

#### 准备源码和 LuCI feed

把插件目录复制到 OpenWrt 的 `package` 目录，然后准备 LuCI feed。若 SDK 已经准备好 feeds，可跳过对应的 update 步骤：

```sh
cp -a /path/to/HNIT-CampusNetwork-Autologin/openwrt-plugin/luci-app-campus-autologin \
  /path/to/openwrt/package/
cd /path/to/openwrt
./scripts/feeds update luci
./scripts/feeds install -a -p luci
make menuconfig
```

在菜单中选择：

```text
LuCI -> Applications -> luci-app-campus-autologin
```

保存配置后先执行：

```sh
make defconfig
```

然后清理旧产物并编译插件：

```sh
make package/luci-app-campus-autologin/clean
make package/luci-app-campus-autologin/compile V=s -j$(nproc)
```

执行 `clean` 可以避免 `bin/` 中的旧版本被误认为本次产物。插件的 Lua、模板和脚本不包含目标 CPU 的本机二进制，因此构建结果标记为无架构包；仍应使用与目标固件版本匹配的 SDK，以保证 LuCI 和包管理器格式兼容。

#### 使用 `opkg` 的固件

对于仍使用 `opkg` 的固件，保持 `make menuconfig` 中的
`Global build settings -> Use APK instead of OPKG to build distribution` 为关闭状态。编译完成后查找 `.ipk`：

```sh
IPK_PATH="$(find bin -type f -name 'luci-app-campus-autologin_*.ipk' | head -n 1)"
test -n "$IPK_PATH"
scp "$IPK_PATH" root@路由器地址:/tmp/
ssh root@路由器地址
opkg install /tmp/luci-app-campus-autologin_*.ipk
```

如果 `IPK_PATH` 为空，说明插件尚未成功编译；请检查编译输出、LuCI feed 和目标配置。

#### 使用 `apk` 的固件

新版 OpenWrt 使用 `apk` 时，在 `make menuconfig` 的
`Global build settings` 中启用 `Use APK instead of OPKG to build distribution`。OpenWrt 的 APK 包名使用连字符分隔版本号，不使用 IPK 的 `_all` 后缀。编译完成后查找 `.apk`：

```sh
APK_PATH="$(find bin -type f -name 'luci-app-campus-autologin-*.apk' | head -n 1)"
test -n "$APK_PATH"
scp "$APK_PATH" root@路由器地址:/tmp/
ssh root@路由器地址
apk add --allow-untrusted /tmp/luci-app-campus-autologin-*.apk
```

自编译的本地 `.apk` 如果没有使用目标固件信任的签名密钥，安装时需要 `--allow-untrusted`。若在 OpenWrt 构建配置中启用了 `Cryptographically sign each package .apk file`，并且路由器信任对应公钥，则可以省略该参数。安装前可检查固件的包管理器和架构：

```sh
command -v apk
apk --print-arch
```

当前版本的标准输出文件名为 `luci-app-campus-autologin-1.0.0-r22.apk` 和 `luci-app-campus-autologin_1.0.0-r22_all.ipk`。两者都标记为无架构包，实际可安装性取决于固件的包管理器以及 `lua`、`luci-base`、`luci-lua-runtime`、`uclient-fetch` 等依赖是否存在。OpenWrt 构建系统会自动生成 APK 所需的 `/lib/apk/packages/luci-app-campus-autologin.list` 文件，不应在打包后手动删除。

### 页面配置

安装后进入 LuCI 的“服务 -> 湖南工学院校园网自动认证”：

1. 填写“校园网账号”和“校园网密码”。账号不要重复填写运营商后缀。
2. 在“登录方式”中选择校园网、中国联通、中国移动或中国电信。若学校页面使用其他后缀，可选择自定义后缀。
3. 在“终端类型”中选择“模拟手机端登录”或“模拟电脑端登录”。手机端和电脑端分别占用不同的在线设备名额。
4. 将“轮询检测间隔”设为 `30` 秒，按需调整；不建议低于 10 秒。
5. 点击“保存并应用”。启用自动认证后，插件会配置并启动 `campus-login` 服务。
6. 页面下方可以查看服务状态和最近认证日志；“立即登录”可以手动触发一次认证。

页面已适配手机浏览器：账号和密码输入框不会超出屏幕，“启用自动认证”复选框与标题保持同一行，服务状态、立即登录按钮和日志选项卡会按可用宽度排列。

日志页面的“全部日志”选项卡读取 OpenWrt 的 `logread`，受系统环形日志缓冲区大小限制；“排除 already online”选项卡读取独立文件 `/tmp/campus-autologin-other.log`，最多保留约 128 KB 的最新非 `already online` 日志。服务重启不会清空该文件，但路由器重启后 `/tmp` 会清空，因此更新插件或重启服务后才会开始记录新的独立日志，之前已经被 `logread` 覆盖的日志无法恢复。

插件使用 procd 常驻服务，支持开机自启动。

## License

本项目采用 [MIT License](LICENSE) 开源。
