local sys = require("luci.sys")
local http = require("luci.http")
local fs = require("nixio.fs")

m = Map("campus_autologin", translate("湖南工学院校园网自动认证"), translate("配置校园网账号，并让路由器按手机端流程自动保持在线。"))

s = m:section(NamedSection, "main", "campus_autologin", translate("认证配置"))
s.addremove = false
s.anonymous = true

o = s:option(Flag, "enabled", translate("启用自动认证"))
o.default = "1"
o.rmempty = false
o.description = translate("保存配置后会自动启动或重启认证服务。")

o = s:option(Value, "username", translate("校园网账号"))
o.rmempty = false
o.placeholder = translate("请输入校园网账号")

o = s:option(Value, "password", translate("校园网密码"))
o.password = true
o.rmempty = false
o.placeholder = translate("请输入校园网密码")

o = s:option(ListValue, "device_mode", translate("终端类型"))
o:value("mobile", translate("模拟手机端登录"))
o:value("pc", translate("模拟电脑端登录"))
o.default = "mobile"
o.rmempty = false
o.description = translate("手机端和电脑端分别占用不同的在线设备名额，请与实际使用的终端保持一致。")

o = s:option(ListValue, "carrier", translate("登录方式"))
o:value("campus", translate("校园网"))
o:value("unicom", translate("中国联通"))
o:value("cmcc", translate("中国移动"))
o:value("telecom", translate("中国电信"))
o:value("custom", translate("自定义后缀"))
o.default = "unicom"
o.rmempty = false
o.description = translate("实际账号后缀以校园网登录页面显示为准。")

o = s:option(Value, "custom_suffix", translate("自定义账号后缀"))
o:depends("carrier", "custom")
o.placeholder = "例如：@unicom"
o.description = translate("只有选择自定义后缀时需要填写；不需要后缀时留空。")

o = s:option(Value, "interval", translate("轮询检测间隔（秒）"))
o.datatype = "uinteger"
o.default = "30"
o.rmempty = false
o.description = translate("建议不少于 10 秒。")

o = s:option(Value, "timeout", translate("请求超时（秒）"))
o.datatype = "uinteger"
o.default = "10"
o.rmempty = false

o = s:option(Value, "base_url", translate("网关地址"))
o.default = "http://10.255.224.4"
o.rmempty = false

o = s:option(Value, "portal_url", translate("认证接口地址"))
o.default = "http://10.255.224.4:801"
o.rmempty = false

function m.on_after_save(self)
	local cursor = self.uci
	cursor:commit("campus_autologin")
	local enabled = cursor:get("campus_autologin", "main", "enabled")

	if enabled == "1" then
		sys.call("/etc/init.d/campus-login enable >/dev/null 2>&1")
		sys.call("/etc/init.d/campus-login restart >/dev/null 2>&1")
	else
		sys.call("/etc/init.d/campus-login disable >/dev/null 2>&1")
		sys.call("/etc/init.d/campus-login stop >/dev/null 2>&1")
	end

	if enabled == "1" and http.formvalue("cbi.login") == "1" then
		local output = sys.exec("/etc/init.d/campus-login force_login 2>&1") or ""
		fs.writefile("/tmp/campus-autologin-last-login", output)
	end
end

status = m:section(SimpleSection)
status.template = "campus_autologin/status"

return m
