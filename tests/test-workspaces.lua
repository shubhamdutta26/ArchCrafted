-- Mock docking sequences against personal/workspaces.lua; no real displays.
local path = assert(arg[1])
local monitors, workspaces, tick
local function monitor(name, x)
    return {name = name, x = x, y = 0, enabled = true, is_mirror = false,
            set_workspace = function() end}
end
local laptop, external = monitor("eDP-1", 1920), monitor("DP-1", 0)
local function load_module(source)
    monitors, workspaces = {external, laptop}, {}
    for n = 1, 10 do workspaces[n] = {id = n, monitor = n <= 5 and external or laptop} end
    hl = {
        get_monitors = function() return monitors end,
        get_workspace = function(n) return workspaces[n] end,
        workspace_rule = function() end,
        timer = function(fn) tick = fn; return {set_enabled = function() end} end,
        on = function() end,
        dsp = {workspace = {move = function(a) return a end}},
        dispatch = function(a) workspaces[tonumber(a.workspace)].monitor = {name = a.monitor} end,
    }
    assert(load(source))()
    tick()
end
local file = assert(io.open(path))
local source = file:read("*a")
file:close()

-- A monitor that drops and returns before the change settles.
load_module(source)
monitors = {laptop}
for n = 1, 5 do workspaces[n].monitor = laptop end
tick()
monitors = {external, laptop}
tick(); tick(); tick()
for n = 1, 10 do
    assert(workspaces[n].monitor.name == (n <= 5 and "DP-1" or "eDP-1"), "stranded: " .. n)
end

-- primary = the laptop panel must be honoured.
local changed, count = source:gsub("local primary = nil", 'local primary = "eDP-1"')
assert(count == 1)
load_module(changed)
-- Loading applies the policy on the first tick.
tick(); tick(); tick()
for n = 1, 10 do
    assert(workspaces[n].monitor.name == (n <= 5 and "eDP-1" or "DP-1"), "primary ignored: " .. n)
end
print("PASS: workspace reconnect flap and explicit primary display")
