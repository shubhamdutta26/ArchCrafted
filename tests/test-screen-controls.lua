-- Exercise the screen-control block with a fake compositor.
local file = assert(io.open(arg[1], "r"))
local text = file:read("*a"); file:close()
local block = assert(text:match("(%-%- Phase 2%.2c%.3:.-)%-%- Phase 2%.2b:"))
local bindings, calls, outputs, focused, zoom = {}, {}, {}, nil, 1
hl = {
    bind = function(key, fn) bindings[key] = fn end,
    get_config = function(key) assert(key == "cursor.zoom_factor"); return zoom end,
    config = function(c) zoom = c.cursor.zoom_factor end,
    get_active_monitor = function() return focused end,
    get_monitors = function() return outputs end,
    monitor = function(rule)
        if rule.output == "" then return end
        calls[#calls + 1] = rule
        for _, m in ipairs(outputs) do
            if m.name == rule.output then
                m.scale = rule.scale
                local x, y = rule.position:match("^(-?%d+)x(-?%d+)$")
                m.x, m.y = tonumber(x), tonumber(y)
            end
        end
    end,
}
package.loaded["personal.monitors"] = dofile(arg[2])
assert(load(block))()
for _ = 1, 20 do bindings["SUPER + CTRL + Z"]() end
assert(zoom == 3)
bindings["SUPER + CTRL + ALT + Z"](); assert(zoom == 1)
local function panel(name, x, y, scale)
    return {name=name, x=x, y=y, scale=scale, width=1920, height=1080,
            refresh_rate=60, enabled=true, transform=0, cm="srgb"}
end
local forward, backward = bindings["SUPER + slash"], bindings["SUPER + ALT + slash"]
local a, b = panel("DP-3",0,0,1), panel("HDMI-A-1",1920,0,1)
outputs, focused = {b,a}, a
forward(); assert(a.scale == 1.25 and b.x == 1536 and b.scale == 1 and #calls == 2)
forward(); assert(a.scale == 1.5 and b.x == 1280)
forward(); assert(a.scale == 2 and b.x == 960) -- 175% is invalid at 1080p.
forward(); assert(a.scale == 1 and b.x == 1920)
backward(); assert(a.scale == 2 and b.x == 960)
forward(); focused = b; calls = {}; forward()
assert(a.scale == 1 and b.scale == 1.25 and b.x == 1920 and #calls == 1)
assert(calls[1].mode == "1920x1080@60.000")
-- Unsupported geometry, rotation and mirrors leave outputs alone.
calls = {}; b.y = 100; forward(); assert(#calls == 0)
b.y = 0; a.transform = 1; forward(); assert(#calls == 0)
a.transform = 0; a.is_mirror = true; forward(); assert(#calls == 0)
a.is_mirror = false; ARCH_DESKTOP_RUNTIME_SCALE = false; forward(); assert(#calls == 0)
ARCH_DESKTOP_RUNTIME_SCALE = nil; outputs = {a}; focused = a; forward(); assert(a.scale == 1.25)
print("PASS: mocked screen zoom and scaling (bounds, cycling, geometry, opt-out)")
