# OpenWrt 校园网自动认证

这是一个适配 Dr.COM ePortal/哆点校园网门户的 OpenWrt 版本。它使用路由器自带的 Lua 5.1 和 `uclient-fetch`，不需要安装 Python、pip 或 OpenSSL。

## 文件

- `campus_login.lua`：认证程序，默认每 30 秒检查一次。
- `campus-login.init`：OpenWrt procd 服务脚本，负责开机启动和异常重启。
- `campus-login.conf.example`：配置模板。

## 运行条件

路由器需要具备：

- OpenWrt/ImmortalWrt；
- `/usr/bin/lua`；
- `/bin/uclient-fetch`；
- procd（标准 OpenWrt 默认具备）。

先检查：

```sh
command -v lua
command -v uclient-fetch
```

## 安装

把三个文件上传到路由器后执行：

```sh
cp campus_login.lua /usr/bin/campus_login.lua
cp campus-login.init /etc/init.d/campus-login
cp campus-login.conf.example /etc/campus-login.conf
chmod 755 /usr/bin/campus_login.lua /etc/init.d/campus-login
chmod 600 /etc/campus-login.conf
vi /etc/campus-login.conf
```

编辑配置文件，填写自己的校园网账号、密码和运营商后缀。不要使用分享者的账号信息。

启动并设置开机自启：

```sh
/etc/init.d/campus-login enable
/etc/init.d/campus-login start
```

检查状态和日志：

```sh
/etc/init.d/campus-login status
logread | grep 'lua\['
```

正常情况下会每 30 秒出现一次 `already online`，掉线时会自动重新认证。

## 手机端名额

该版本模拟 Android Chrome，并使用门户手机端流程：

- `CAMPUS_TERMINAL_TYPE='2'`；
- 手机 User-Agent；
- `queryPageSet` 手机端请求；
- 手机端账号前缀和 `login_t` 参数。

不同学校的门户实现可能不同。如果该学校不是同一套 Dr.COM 门户，不能保证直接兼容，需要重新抓取登录请求进行适配。

## 安全注意

- 本资料包不包含任何真实账号、密码或路由器配置。
- `/etc/campus-login.conf` 包含密码，必须保持 `600` 权限。
- 不要把填写完成的配置文件上传到群聊、网盘公开链接或代码仓库。
