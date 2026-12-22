-- Mock kernel lid reads and Hyprland 0.57 monitor API; no real display changes.
local source = assert(arg[1])
local old_open, old_popen, old_getenv = io.open, io.popen, os.getenv
local state, have_lid, monitors, calls, tick, unload
local function panel(name, enabled, mirror, backend)
    return {name = name, enabled = enabled, is_mirror = mirror or false,
            hardware_details = {backend = backend or "drm"}}
end
local function load_module(lid, initial, verifying)
    state, have_lid, monitors, calls, tick, unload = lid, lid ~= nil, initial, {}, nil, nil
    ARCH_DESKTOP_AUTO_LID = nil
    os.getenv = function(name)
        if name == "ARCH_DESKTOP_VERIFY_CONFIG" then return verifying and "1" or nil end
        return old_getenv(name)
    end
    io.popen = function()
        return {lines = function()
            local done = false
            return function()
                if done then return end
                done = true
                return "/proc/acpi/button/lid/LID0/state"
            end
        end, close = function() end}
    end
    io.open = function(path, mode)
        if path == "/proc/acpi/button/lid/LID0/state" then
            if not have_lid then return nil end
            return {close = function() end, read = function() return state and "state: " .. state end}
        end
        return old_open(path, mode)
    end
    hl = {
        monitor = function(rule)
            if rule.output == "" then assert(rule.scale == 1); return end -- default scale
            calls[#calls + 1] = rule
            for _, m in ipairs(monitors) do
                if m.name == rule.output then m.enabled = not rule.disabled end
            end
        end,
        get_monitors = function(opts) assert(opts.all); return monitors end,
        timer = function(fn, opts)
            assert(opts.timeout == 500 and opts.type == "repeat")
            tick = fn
            return {set_enabled = function(_, enabled) assert(not enabled); tick = nil end}
        end,
        on = function(event, fn) assert(event == "config.unload"); unload = fn end,
    }
    dofile(source)
end
local function expect(n, name, disabled, parse_rule)
    assert(#calls == n, "unexpected monitor update count: " .. #calls)
    if n > 0 then
        assert(calls[n].output == name and calls[n].disabled == disabled)
        if parse_rule then
            assert(calls[n].scale == 1)
        else
            -- Never overwrite a user's mode/position from local.lua.
            assert(calls[n].mode == nil and calls[n].position == nil)
        end
    end
end
load_module("closed", {panel("eDP-1", true), panel("DP-3", true), panel("HDMI-A-1", true)})
expect(1, "eDP-1", true, true) -- closed at startup: parse-time rule
tick(); expect(1, "eDP-1", true, true) -- no churn
state = "open"; tick(); expect(2, "eDP-1", false)
state = "closed"; tick(); expect(3, "eDP-1", true)
table.remove(monitors, 3); tick(); expect(3, "eDP-1", true)
table.remove(monitors, 2); tick(); expect(4, "eDP-1", false) -- last external removed
monitors[2] = panel("DP-3", true); tick(); expect(5, "eDP-1", true)
state = nil; tick(); expect(6, "eDP-1", false) -- read failure: fail open
unload(); assert(tick == nil)
load_module("closed", {panel("eDP-2", true), panel("DP-3", false), panel("HEADLESS-1", true, false, "headless"), panel("DP-4", true, true)})
tick(); expect(0) -- no independent external output
monitors[2].enabled = true; tick(); expect(1, "eDP-2", true)
ARCH_DESKTOP_AUTO_LID = false; state = "open"; tick(); expect(1, "eDP-2", true)
load_module(nil, {panel("DP-3", true)}); assert(not tick); expect(0)
load_module("open", {panel("eDP-1", true), panel("HDMI-A-1", true)}); tick(); expect(0)
-- Reopening the lid restores the panel's previous scale, not 1.
load_module("open", {panel("eDP-1", true), panel("DP-3", true)})
monitors[1].scale = 1.5
state = "closed"; tick(); state = "open"; tick()
assert(calls[#calls].disabled == false and calls[#calls].scale == 1.5)
load_module("closed", {panel("eDP-1", true), panel("DP-3", true)}, true)
assert(not tick and not unload); expect(0) -- verifier must not register timer or cleanup
load_module("closed", {panel("eDP-1", true), panel("DP-3", true)})
assert(tick and unload); expect(1, "eDP-1", true, true)
tick(); expect(1, "eDP-1", true, true) -- ordinary runtime unchanged
-- Reload must preserve the disabled panel even if already disabled.
load_module("closed", {panel("eDP-1", false), panel("DP-3", true)})
expect(1, "eDP-1", true, true); tick(); expect(1, "eDP-1", true, true)
-- A virtual display or a mirror is not a safe physical dock replacement.
load_module("closed", {panel("eDP-1", true), panel("HEADLESS-1", true, false, "headless"), panel("DP-4", true, true)})
expect(0); tick(); expect(0)
io.open, io.popen, os.getenv = old_open, old_popen, old_getenv
print("PASS: laptop lid startup, close/open, dock hotplug, safety fallback, no churn, opt-out and verification guard")
