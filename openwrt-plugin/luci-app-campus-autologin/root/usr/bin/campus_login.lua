#!/usr/bin/lua
-- Dr.COM ePortal client for small OpenWrt installations.
-- It intentionally uses only Lua 5.1 and the OpenWrt uclient-fetch command.

local BASE_URL = os.getenv("CAMPUS_BASE_URL") or "http://10.255.224.4"
local PORTAL_URL = os.getenv("CAMPUS_PORTAL_URL") or "http://10.255.224.4:801"
local USERNAME = os.getenv("CAMPUS_USERNAME") or ""
local PASSWORD = os.getenv("CAMPUS_PASSWORD") or ""
local SUFFIX = os.getenv("CAMPUS_SUFFIX") or "@unicom"
local INTERVAL = tonumber(os.getenv("CAMPUS_INTERVAL") or "30") or 30
local TIMEOUT = tonumber(os.getenv("CAMPUS_TIMEOUT") or "10") or 10
local DEVICE_MODE = string.lower(os.getenv("CAMPUS_DEVICE_MODE") or "mobile")
if DEVICE_MODE ~= "mobile" and DEVICE_MODE ~= "pc" then
    DEVICE_MODE = "mobile"
end
local TERMINAL_TYPE = DEVICE_MODE == "mobile" and 2 or 1
local LOGIN_T = DEVICE_MODE == "mobile" and "4" or "0"
local ACCOUNT_PREFIX = DEVICE_MODE == "mobile" and ",1," or ",0,"
local USER_AGENT = DEVICE_MODE == "mobile"
    and "Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Mobile Safari/537.36"
    or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
local FORCE_LOGIN = os.getenv("CAMPUS_FORCE_LOGIN") == "1"
local ONCE = os.getenv("CAMPUS_ONCE") == "1"
local AES_KEY = "5c1d5ad4dea0e8dd"
local OTHER_LOG_PATH = "/tmp/campus-autologin-other.log"
local OTHER_LOG_MAX_BYTES = 128 * 1024

math.randomseed(os.time())

local function shell_quote(value)
    return "'" .. string.gsub(tostring(value), "'", "'\\''") .. "'"
end

local function url_encode(value)
    return (string.gsub(tostring(value), "[^A-Za-z0-9_.~-]", function(char)
        return string.format("%%%02X", string.byte(char))
    end))
end

local function base64_encode(value)
    local alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    local output = {}
    local index = 1
    while index <= #value do
        local a = string.byte(value, index) or 0
        local b = string.byte(value, index + 1)
        local c = string.byte(value, index + 2)
        local triple = a * 65536 + (b or 0) * 256 + (c or 0)
        local n1 = math.floor(triple / 262144) % 64 + 1
        local n2 = math.floor(triple / 4096) % 64 + 1
        local n3 = math.floor(triple / 64) % 64 + 1
        local n4 = triple % 64 + 1
        output[#output + 1] = string.sub(alphabet, n1, n1)
        output[#output + 1] = string.sub(alphabet, n2, n2)
        output[#output + 1] = b and string.sub(alphabet, n3, n3) or "="
        output[#output + 1] = c and string.sub(alphabet, n4, n4) or "="
        index = index + 3
    end
    return table.concat(output)
end

local function bxor_byte(a, b)
    local result = 0
    local bit = 1
    while bit <= 128 do
        local abit = math.floor(a / bit) % 2
        local bbit = math.floor(b / bit) % 2
        if abit ~= bbit then
            result = result + bit
        end
        bit = bit * 2
    end
    return result
end

local function bxor3(a, b, c)
    return bxor_byte(bxor_byte(a, b), c)
end

local function bxor4(a, b, c, d)
    return bxor_byte(bxor_byte(a, b), bxor_byte(c, d))
end

local function xtime(value)
    local doubled = value * 2
    if doubled >= 256 then
        doubled = doubled - 256
        return bxor_byte(doubled, 0x1B)
    end
    return doubled
end

local SBOX = {
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
}

local function expand_key(key)
    local expanded = {}
    for index = 1, 16 do
        expanded[index] = string.byte(key, index)
    end
    local generated = 16
    local rcon = 1
    while generated < 176 do
        local a = expanded[generated - 3]
        local b = expanded[generated - 2]
        local c = expanded[generated - 1]
        local d = expanded[generated]
        if generated % 16 == 0 then
            a, b, c, d = b, c, d, a
            a, b, c, d = SBOX[a + 1], SBOX[b + 1], SBOX[c + 1], SBOX[d + 1]
            a = bxor_byte(a, rcon)
            rcon = xtime(rcon)
        end
        expanded[generated + 1] = bxor_byte(expanded[generated - 15], a)
        expanded[generated + 2] = bxor_byte(expanded[generated - 14], b)
        expanded[generated + 3] = bxor_byte(expanded[generated - 13], c)
        expanded[generated + 4] = bxor_byte(expanded[generated - 12], d)
        generated = generated + 4
    end
    return expanded
end

local function add_round_key(state, key, offset)
    for index = 1, 16 do
        state[index] = bxor_byte(state[index], key[offset + index])
    end
end

local function sub_bytes(state)
    for index = 1, 16 do
        state[index] = SBOX[state[index] + 1]
    end
end

local function shift_rows(state)
    local shifted = {
        state[1], state[6], state[11], state[16],
        state[5], state[10], state[15], state[4],
        state[9], state[14], state[3], state[8],
        state[13], state[2], state[7], state[12]
    }
    for index = 1, 16 do
        state[index] = shifted[index]
    end
end

local function mix_columns(state)
    for column = 0, 3 do
        local offset = column * 4 + 1
        local a0, a1 = state[offset], state[offset + 1]
        local a2, a3 = state[offset + 2], state[offset + 3]
        local total = bxor4(a0, a1, a2, a3)
        state[offset] = bxor3(a0, total, xtime(bxor_byte(a0, a1)))
        state[offset + 1] = bxor3(a1, total, xtime(bxor_byte(a1, a2)))
        state[offset + 2] = bxor3(a2, total, xtime(bxor_byte(a2, a3)))
        state[offset + 3] = bxor3(a3, total, xtime(bxor_byte(a3, a0)))
    end
end

local function encrypt_block(block, key)
    local state = {}
    for index = 1, 16 do
        state[index] = string.byte(block, index)
    end
    add_round_key(state, key, 0)
    for round = 1, 9 do
        sub_bytes(state)
        shift_rows(state)
        mix_columns(state)
        add_round_key(state, key, round * 16)
    end
    sub_bytes(state)
    shift_rows(state)
    add_round_key(state, key, 160)
    local output = {}
    for index = 1, 16 do
        output[index] = string.char(state[index])
    end
    return table.concat(output)
end

local function aes_ecb_encrypt(data)
    local padding = 16 - (#data % 16)
    data = data .. string.rep(string.char(padding), padding)
    local key = expand_key(AES_KEY)
    local output = {}
    for index = 1, #data, 16 do
        output[#output + 1] = encrypt_block(string.sub(data, index, index + 15), key)
    end
    return table.concat(output)
end

local function encrypt_text(value)
    return base64_encode(aes_ecb_encrypt(value))
end

local function json_escape(value)
    value = tostring(value)
    value = string.gsub(value, "\\", "\\\\")
    value = string.gsub(value, '"', '\\"')
    value = string.gsub(value, "\r", "\\r")
    value = string.gsub(value, "\n", "\\n")
    value = string.gsub(value, "\t", "\\t")
    return value
end

local function json_string(value)
    return '"' .. json_escape(value) .. '"'
end

local function jsonp_body(response)
    local left = string.find(response, "(", 1, true)
    local right = string.match(response, "^.*()%)%s*;?%s*$")
    if not left or not right or right <= left then
        return nil
    end
    return string.sub(response, left + 1, right - 1)
end

local function json_field(body, key)
    local pattern = '"' .. key .. '"%s*:%s*([^,%}%s]+)'
    local value = string.match(body, pattern)
    if value and string.sub(value, 1, 1) == '"' then
        return string.match(body, '"' .. key .. '"%s*:%s*"([^"]*)"')
    end
    return value
end

local function request_jsonp(base, path, params, js_version)
    local callback = "dr" .. tostring(math.random(1000, 9999))
    local query = {"callback=" .. callback}
    for _, item in ipairs(params) do
        query[#query + 1] = url_encode(item[1]) .. "=" .. url_encode(item[2])
    end
    query[#query + 1] = "jsVersion=" .. url_encode(js_version)
    query[#query + 1] = "v=" .. tostring(math.random(500, 10499))
    query[#query + 1] = "lang=zh"
    local url = string.gsub(base, "/+$", "") .. path .. "?" .. table.concat(query, "&")
    local command = "uclient-fetch -qO- --timeout=" .. tostring(TIMEOUT) .. " --user-agent " .. shell_quote(USER_AGENT) .. " " .. shell_quote(url) .. " 2>/dev/null"
    local pipe = io.popen(command, "r")
    if not pipe then
        return nil, "cannot start uclient-fetch"
    end
    local response = pipe:read("*a")
    local ok, _, code = pipe:close()
    if not ok and code ~= 0 then
        return nil, "uclient-fetch failed"
    end
    local body = jsonp_body(response)
    if not body then
        return nil, "invalid JSONP response"
    end
    return body
end

local function log(message)
    local line = os.date("[%Y-%m-%d %H:%M:%S] ") .. message .. "\n"
    io.stdout:write(line)
    io.stdout:flush()

    if message == "already online" then
        return
    end

    local output = io.open(OTHER_LOG_PATH, "a")
    if output then
        output:write(line)
        output:close()
    end

    local input = io.open(OTHER_LOG_PATH, "r")
    if not input then
        return
    end

    local size = input:seek("end")
    if not size or size <= OTHER_LOG_MAX_BYTES then
        input:close()
        return
    end

    input:seek("set", size - OTHER_LOG_MAX_BYTES)
    local recent = input:read("*a") or ""
    input:close()

    local first_line_end = string.find(recent, "\n", 1, true)
    if first_line_end then
        recent = string.sub(recent, first_line_end + 1)
    end

    local temporary = OTHER_LOG_PATH .. ".tmp"
    local trimmed = io.open(temporary, "w")
    if trimmed then
        trimmed:write(recent)
        trimmed:close()
        os.rename(temporary, OTHER_LOG_PATH)
    end
end

local function build_payload(ip, mac, rcn, is_page_new, login_method)
    local account = ACCOUNT_PREFIX .. USERNAME .. SUFFIX
    local fields = {
        '{"login_method":', tostring(login_method),
        ',"user_account":', json_string(account),
        ',"user_password":', json_string(PASSWORD),
        ',"wlan_user_ip":', json_string(ip),
        ',"wlan_user_ipv6":""',
        ',"wlan_user_mac":', json_string(string.lower(string.gsub(mac, ":", ""))),
        ',"wlan_ac_ip":"","wlan_ac_name":""',
        ',"jsVersion":"4.2.1","login_t":', json_string(LOGIN_T), ',"js_status":"0","is_page":"1"',
        ',"is_page_new":', tostring(is_page_new),
        ',"terminal_type":', tostring(TERMINAL_TYPE), ',"lang":"zh-cn","rcn":', json_string(rcn), '}'
    }
    return table.concat(fields)
end

local function query_page_set(ip, mac)
    local account = USERNAME .. SUFFIX
    local query_payload = table.concat({
        '{"account":', json_string(encrypt_text(account)),
        ',"wlan_user_ip":', json_string(encrypt_text(ip)),
        ',"wlan_user_mac":', json_string(encrypt_text(string.lower(string.gsub(mac, ":", "")))),
        ',"user_agent":', json_string(encrypt_text(string.lower(USER_AGENT))),
        ',"login_t":', json_string(encrypt_text("0")), '}'
    })
    local response, error_message = request_jsonp(PORTAL_URL, "/eportal/portal/duodian/queryPageSet", {
        {"params", encrypt_text(query_payload)}
    }, "4.2.1")
    if not response then
        return false, error_message
    end
    if json_field(response, "result") ~= "1" then
        return false, json_field(response, "msg") or "queryPageSet failed"
    end
    return true
end

local function one_cycle()
    if USERNAME == "" or PASSWORD == "" then
        return false, "credentials are not configured"
    end

    local status, error_message = request_jsonp(BASE_URL, "/drcom/chkstatus", {}, "4.X")
    if not status then
        return false, error_message
    end
    if json_field(status, "result") == "1" and not FORCE_LOGIN then
        return true, "already online"
    end

    local ip = json_field(status, "v46ip") or ""
    local mac = json_field(status, "ss4") or ""
    local vid = json_field(status, "vid") or "1"
    if ip == "" or mac == "" then
        return false, "chkstatus did not return v46ip and ss4"
    end

    local ip_b64 = base64_encode(ip)
    local config, config_error = request_jsonp(PORTAL_URL, "/eportal/portal/page/loadConfig", {
        {"program_index", ""},
        {"wlan_vlan_id", vid},
        {"wlan_user_ip", ip_b64},
        {"wlan_user_ipv6", ""},
        {"wlan_user_ssid", ""},
        {"wlan_user_areaid", ""},
        {"wlan_ac_ip", ""},
        {"wlan_ap_mac", "000000000000"},
        {"gw_id", "000000000000"}
    }, "4.X")
    if not config then
        return false, config_error
    end
    if json_field(config, "code") ~= "1" then
        return false, "loadConfig failed"
    end

    local rcn = json_field(config, "rcn") or ""
    local login_method = tonumber(json_field(config, "login_method") or "1") or 1
    if rcn == "" then
        return false, "loadConfig did not return rcn"
    end

    local page_set_ok, page_set_error = query_page_set(ip, mac)
    if not page_set_ok then
        return false, page_set_error
    end

    local payload = build_payload(ip, mac, rcn, math.random(500, 10499), login_method)
    local encrypted = base64_encode(aes_ecb_encrypt(payload))
    local response, login_error = request_jsonp(PORTAL_URL, "/eportal/portal/login", {
        {"params", encrypted}
    }, "4.2.1")
    if not response then
        return false, login_error
    end
    local result = json_field(response, "result")
    local message = json_field(response, "msg") or "no message"
    return result == "1" or result == "ok", message
end

while true do
    local success, message = one_cycle()
    if success then
        log(message)
    else
        log("login check failed: " .. tostring(message))
    end
    if ONCE then
        os.exit(success and 0 or 1)
    end
    os.execute("sleep " .. tostring(math.max(10, math.floor(INTERVAL))))
end
