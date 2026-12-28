-- Mock the floating shortcut and animation registration, not compositor timing.
local function read(path)
    local f = assert(io.open(path, "r"))
    local s = f:read("*a"); f:close(); return s
end
local block = assert(read(arg[1]):match("(%-%- Phase 3%.6:.-)%-%- Phase 2%.2a:"))
local binding, window, monitor, calls, reject, change_focus
local leaves = {}
hl = {
    bind = function(key, fn) assert(key == "SUPER + T"); binding = fn end,
    get_active_window = function() return window end,
    get_active_monitor = function() return monitor end,
    dsp = { window = {
        float = function(args) return { action = "float", args = args } end,
        resize = function(args) return { action = "resize", args = args } end,
        center = function() return { action = "center" } end,
    } },
    dispatch = function(call)
        calls[#calls + 1] = call
        if call.action == "float" and not reject then
            window.floating = call.args.action == "set"
            if change_focus then window = { address = "other", floating = true } end
        end
    end,
    curve = function() end,
    animation = function(a) leaves[a.leaf] = a end,
}
assert(load(block))()
local function setup(scale, transform, floating)
    window = { address = "test", floating = floating }
    monitor = { width = 1920, height = 1080, scale = scale, transform = transform }
    calls, reject, change_focus = {}, false, false
end
setup(1, 0, false); binding()
assert(#calls == 3 and calls[1].args.action == "set")
assert(calls[2].args.x == 1440 and calls[2].args.y == 810 and calls[2].args.relative == false)
assert(calls[3].action == "center")
calls = {}; binding(); assert(#calls == 1 and calls[1].args.action == "unset")
setup(1.5, 0, false); binding()
assert(calls[2].args.x == 960 and calls[2].args.y == 540)
setup(1, 1, false); binding(); assert(calls[2].args.x == 810 and calls[2].args.y == 1440)
setup(1, 0, true)
window.class = "org.gnome.Calculator"
binding()
assert(#calls == 1 and calls[1].args.action == "unset")
calls = {}
binding()
assert(calls[1].args.action == "set" and calls[3].action == "center")
assert(calls[2].args.x == 420 and calls[2].args.y == 600)
setup(1, 0, false); reject = true; binding(); assert(#calls == 1)
setup(1, 0, false); change_focus = true; binding(); assert(#calls == 1)
setup(1, 0, false); window = nil; binding(); assert(#calls == 0)
setup(1, 0, false); monitor = nil; binding(); assert(#calls == 0)
setup(0, 0, false); binding(); assert(#calls == 0)
assert(load(read(arg[2])))()
assert(leaves.windowsMove.enabled and leaves.windowsMove.speed == 3.2 and leaves.windowsMove.bezier == "easeOutQuint")
for _, leaf in ipairs({"specialWorkspace", "specialWorkspaceIn", "specialWorkspaceOut"}) do
    assert(leaves[leaf].enabled and leaves[leaf].style == "slidefadevert -50%")
end
-- Opening and closing use matched geometry and opacity durations.
for _, entry in ipairs({
    {"windowsIn", "fadeIn", 2.5, "easeOutQuint"},
    {"windowsOut", "fadeOut", 1.8, "easeInOutCubic"},
}) do
    local geometry, fade = leaves[entry[1]], leaves[entry[2]]
    assert(geometry.enabled and geometry.style == "popin 95%" and geometry.spring == nil)
    assert(fade.enabled and geometry.speed == entry[3] and fade.speed == entry[3])
    assert(geometry.bezier == entry[4] and fade.bezier == entry[4])
end
assert(leaves.border.enabled and leaves.border.speed == 2.0 and leaves.border.bezier == "easeOutQuint")
-- Normal workspace entry and exit use the same directional slide and easing.
for _, leaf in ipairs({"workspaces", "workspacesIn", "workspacesOut"}) do
    local a = leaves[leaf]
    assert(a.enabled and a.style == "slide" and a.speed == 2.5)
    assert(a.bezier == "easeInOutCubic" and a.spring == nil)
end
assert(leaves.specialWorkspace.speed == 3.0 and leaves.specialWorkspace.bezier == "easeOutQuint")
assert(leaves.specialWorkspaceIn.speed == 3.0 and leaves.specialWorkspaceIn.bezier == "easeOutQuint")
assert(leaves.specialWorkspaceOut.speed == 2.3 and leaves.specialWorkspaceOut.bezier == "easeInOutCubic")
for _, entry in ipairs({
    {"layersIn", "fadeLayersIn", 2.0, "easeOutQuint"},
    {"layersOut", "fadeLayersOut", 1.5, "easeInOutCubic"},
}) do
    local geometry, fade = leaves[entry[1]], leaves[entry[2]]
    assert(geometry.enabled and fade.enabled and geometry.style == "fade")
    assert(geometry.speed == entry[3] and fade.speed == entry[3])
    assert(geometry.bezier == entry[4] and fade.bezier == entry[4])
end
assert(leaves.layers.enabled and leaves.layers.speed == 2.0)
print("PASS: mocked floating geometry, tiling and window/scratchpad/workspace/layer animations")
