module("luci.controller.campus_autologin", package.seeall)

function index()
	local fs = require "nixio.fs"
	if not fs.access("/etc/config/campus_autologin") then
		return
	end

	entry({"admin", "services", "campus-autologin"}, cbi("campus_autologin"), _("湖南工学院校园网自动认证"), 60).dependent = false
	entry({"admin", "services", "campus-autologin", "login"}, call("action_login")).leaf = true
end

function action_login()
	local http = require "luci.http"
	local sys = require "luci.sys"
	local fs = require "nixio.fs"
	local dispatcher = require "luci.dispatcher"

	if http.getenv("REQUEST_METHOD") ~= "POST" then
		http.status(405, "Method Not Allowed")
		return
	end

	local output = sys.exec("/etc/init.d/campus-login force_login 2>&1")
	fs.writefile("/tmp/campus-autologin-last-login", output or "")
	http.redirect(dispatcher.build_url("admin", "services", "campus-autologin") .. "?login=1")
end
