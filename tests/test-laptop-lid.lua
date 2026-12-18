-- Mock kernel lid reads and Hyprland 0.57 monitor API; no real display changes.
local source, entry = assert(arg[1]), assert(arg[2])
local old_open, old_popen, old_getenv = io.open, io.popen, os.getenv
local state, have_lid, monitors, calls, tick, unload, probes, module
local function panel(name, enabled, mirror, backend)
    return {name = name, enabled = enabled, is_mirror = mirror or false,
            hardware_details = {backend = backend or "drm"},
            x = 0, y = 0, width = 1920, height = 1080, scale = 1,
            refresh_rate = 60, transform = 0, cm = "srgb"}
end
local function load_module(lid, initial, verifying, local_config)
    state, have_lid, monitors, calls, tick, unload, probes = lid, lid ~= nil, initial, {}, nil, nil, 0
    ARCH_DESKTOP_AUTO_LID = nil
    os.getenv = function(name)
        if name == "ARCH_DESKTOP_VERIFY_CONFIG" then return verifying and "1" or nil end
        return old_getenv(name)
    end
    io.popen = function()
        probes = probes + 1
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
                if m.name == rule.output then
                    m.enabled = not rule.disabled
                    m.scale = rule.scale or m.scale
                end
            end
        end,
        get_monitors = function(opts)
            if opts then assert(opts.all); return monitors end
            local active = {}
            for _, m in ipairs(monitors) do if m.enabled then active[#active + 1] = m end end
            return active
        end,
        get_active_monitor = function() return monitors[1] end,
        timer = function(fn, opts)
            assert(opts.timeout == 500 and opts.type == "repeat")
            tick = fn
            return {set_enabled = function(_, enabled) assert(not enabled); tick = nil end}
        end,
        on = function(event, fn) assert(event == "config.unload"); unload = fn end,
    }
    -- Exercise the actual config entrypoint and late local.lua load order.
    local old_require = require
    require = function(name)
        if name == "personal.monitors" then
            if not module then module = dofile(source) end
            return module
        elseif name == "local" then
            assert(module and #calls == 0 and probes == 0 and not tick,
                "lid controller acted before local.lua")
            if local_config then local_config(module) end
            return true
        elseif name == "noctalia" then
            return {apply_theme = function() end}
        elseif name == "personal.workspaces" then
            assert(module, "workspace setup before monitor module")
        end
        return true
    end
    module = nil
    dofile(entry)
    require = old_require
end
local function expect(n, name, disabled)
    assert(#calls == n, "unexpected monitor update count: " .. #calls)
    if n > 0 then
        assert(calls[n].output == name and calls[n].disabled == disabled)
        if disabled then
            assert(calls[n].scale == nil and calls[n].position == nil)
        else
            assert(calls[n].scale == 1 and calls[n].position == "auto")
        end
    end
end
load_module("closed", {panel("eDP-1", true), panel("DP-3", true), panel("HDMI-A-1", true)})
expect(1, "eDP-1", true) -- closed at startup: parse-time rule
tick(); expect(1, "eDP-1", true) -- no churn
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
load_module("closed", {panel("eDP-1", true), panel("DP-3", true)}, true)
assert(not tick and not unload); expect(0) -- verifier must not register timer or cleanup
load_module("closed", {panel("eDP-1", true), panel("DP-3", true)})
assert(tick and unload); expect(1, "eDP-1", true)
tick(); expect(1, "eDP-1", true) -- ordinary runtime unchanged
-- Reload must preserve the disabled panel even if already disabled.
load_module("closed", {panel("eDP-1", false), panel("DP-3", true)})
expect(1, "eDP-1", true); tick(); expect(1, "eDP-1", true)
-- A virtual display or a mirror is not a safe physical dock replacement.
load_module("closed", {panel("eDP-1", true), panel("HEADLESS-1", true, false, "headless"), panel("DP-4", true, true)})
expect(0); tick(); expect(0)
-- A closed-lid opt-out must work from the very first config parse/reload.
for _, enabled in ipairs({true, false}) do
    load_module("closed", {panel("eDP-1", enabled), panel("DP-3", true)}, false,
        function() ARCH_DESKTOP_AUTO_LID = false end)
    expect(0); assert(not tick and not unload and probes == 0)
    assert(monitors[1].enabled == enabled)
end
-- Synthetic FALLBACK and even mislabeled headless outputs are not external.
load_module("closed", {panel("eDP-1", true), panel("FALLBACK", true), panel("HEADLESS-1", true)})
expect(0); tick(); expect(0)
-- A deliberately configured panel rule survives close, reopen, last-dock
-- removal, and a config reload with the panel already disabled.
local function custom_rule(m)
    m.set_panel_rule({output = "eDP-1", mode = "preferred", position = "1920x120", scale = 1.25, vrr = 1})
end
local function expect_custom(n)
    assert(#calls == n)
    local rule = calls[n]
    assert(rule.output == "eDP-1" and not rule.disabled and rule.mode == "preferred"
        and rule.position == "1920x120" and rule.scale == 1.25 and rule.vrr == 1)
end
load_module("open", {panel("eDP-1", true), panel("DP-3", true)}, false, custom_rule)
expect_custom(1)
state = "closed"; tick(); expect(2, "eDP-1", true)
state = "open"; tick(); expect_custom(3)
state = "closed"; tick(); expect(4, "eDP-1", true)
table.remove(monitors, 2); tick(); expect_custom(5)
load_module("closed", {panel("eDP-1", false), panel("DP-3", true)}, false, custom_rule)
expect(1, "eDP-1", true) -- no intermediate configured-enable rule on reload
state = "open"; tick(); expect_custom(2)
-- Temporary scaling also survives a lid cycle until the next config reload.
load_module("open", {panel("eDP-1", true), panel("DP-3", true)})
monitors[2].x = 1920
module.cycle_scale(1)
assert(calls[1].output == "eDP-1" and calls[1].scale == 1.25)
state = "closed"; tick()
state = "open"; tick()
local restored = calls[#calls]
assert(restored.output == "eDP-1" and restored.scale == 1.25 and restored.position == "0x0")
-- Registration is idempotent and explicit local rules remain usable when
-- opted out; manual rules must not activate the timer.
load_module("closed", {panel("eDP-1", true), panel("DP-3", true)}, false, function(m)
    ARCH_DESKTOP_AUTO_LID = false
    custom_rule(m)
end)
expect_custom(1); assert(not tick and probes == 0)
load_module("open", {panel("eDP-1", true), panel("DP-3", true)})
module.activate_lid(); assert(probes == 1); expect(0)
io.open, io.popen, os.getenv = old_open, old_popen, old_getenv
print("PASS: laptop lid startup, close/open, dock hotplug, safety fallback, no churn, early opt-out, explicit/runtime panel rules and verification guard")
