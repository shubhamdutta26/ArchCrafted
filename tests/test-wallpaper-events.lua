local monitors_source, wallpaper_source = assert(arg[1]), assert(arg[2])
local outputs, events, commands = {}, {}, {}
local original_getenv = os.getenv
local function panel(name, attrs)
    local m = {name=name, enabled=true, is_mirror=false}
    for k,v in pairs(attrs or {}) do m[k]=v end
    return m
end
local function load(disabled, verifying)
    ARCH_DESKTOP_SYNC_WALLPAPER = nil
    if disabled then ARCH_DESKTOP_SYNC_WALLPAPER = false end
    os.getenv = function(k)
        if k == "ARCH_DESKTOP_VERIFY_CONFIG" then return verifying and "1" or nil end
        return original_getenv(k)
    end
    events, commands = {}, {}
    hl = {
        monitor = function(rule) assert(rule.output == "") end,
        get_monitors = function() return outputs end,
        on = function(event, callback) events[event] = callback end,
        exec_cmd = function(command) commands[#commands + 1] = command end,
    }
    package.loaded["personal.monitors"] = dofile(monitors_source)
    dofile(wallpaper_source)
end
local dp, hdmi = panel("DP-1"), panel("HDMI-A-1")
load()
local start, hotplug, reload = events["hyprland.start"], events["monitor.layout_changed"], events["config.reloaded"]
outputs = {dp, hdmi}; start(); assert(#commands == 1)
outputs = {hdmi, dp, panel("HEADLESS-1"), panel("FALLBACK"), panel("DP-2",{is_mirror=true})}
hotplug(); reload(); assert(#commands == 1)
outputs = {dp}; hotplug(); assert(#commands == 2)
outputs = {}; hotplug(); assert(#commands == 2)
outputs = {dp}; hotplug(); assert(#commands == 3) -- reconnect same name after zero outputs
assert(commands[1] == commands[2] and commands[2] == commands[3]) -- no stale connector args
load(true); assert(next(events) == nil)
load(false,true); assert(next(events) == nil)
os.getenv = original_getenv
print("PASS: wallpaper event deduplication, reconnect, local opt-out and verifier")
