# LuCI 插件

这是湖南工学院校园网自动认证的 LuCI 插件包。安装后可在 LuCI 的“服务”菜单中配置账号、密码、登录方式和轮询间隔，并手动触发一次认证。

## 构建

将本目录复制到 OpenWrt 源码树的 `package/` 目录，然后执行：

```sh
make menuconfig
# LuCI -> Applications -> luci-app-campus-autologin
make package/luci-app-campus-autologin/compile V=s
```

生成的 `.ipk` 安装后，刷新 LuCI 页面即可看到“服务 → 湖南工学院校园网自动认证”。

插件包会安装认证核心、procd 服务、UCI 默认配置、LuCI 页面和 rpcd 权限文件；安装后不需要再手动复制 `openwrt/` 目录中的文件。

项目主页：<https://github.com/LunaSpica/Hngxy-Campus-Autologin>
