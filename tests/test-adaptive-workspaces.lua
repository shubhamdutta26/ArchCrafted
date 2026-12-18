-- Exercise actual monitor filter and workspace controller with fake outputs.
local monitors_source, workspace_source = assert(arg[1]), assert(arg[2])
local outputs, workspaces, rules, writes, moves, switches, tick, unload
local original_getenv = os.getenv
local function panel(name, x, properties)
    local m = {name = name, x = x or 0, y = 0, enabled = true, is_mirror = false,
        description = name .. " description"}
    for k, v in pairs(properties or {}) do m[k] = v end
    function m:set_workspace(rule)
        switches[#switches + 1] = {monitor = self.name, workspace = rule.workspace}
        self.active_workspace = workspaces[tonumber(rule.workspace)]
    end
    return m
end
local function workspace(id, monitor, empty, name)
    return {id = id, name = name or tostring(id), monitor = monitor, is_empty = empty}
end
local function load(initial, primary, verifying, existing)
    outputs, workspaces, rules, writes, moves, switches = initial, existing or {}, {}, {}, {}, {}
    tick, unload = nil, nil
    ARCH_DESKTOP_PRIMARY_MONITOR = primary
    os.getenv = function(key)
        if key == "ARCH_DESKTOP_VERIFY_CONFIG" then return verifying and "1" or nil end
        return original_getenv(key)
    end
    hl = {
        monitor = function(rule) assert(rule.output == "") end,
        get_monitors = function() return outputs end,
        workspace_rule = function(rule)
            rules[tonumber(rule.workspace)] = rule
            writes[#writes + 1] = rule
        end,
        get_workspace = function(id) return workspaces[id] end,
        dsp = {workspace = {move = function(rule) return rule end}},
        dispatch = function(rule)
            assert(rule.workspace and rule.monitor, "unexpected focus dispatch")
            moves[#moves + 1] = rule
            local ws = assert(workspaces[tonumber(rule.workspace)])
            for _, output in ipairs(outputs) do
                if output.name == rule.monitor then ws.monitor = output; return end
            end
            error("dispatch to missing output")
        end,
        timer = function(callback, opts)
            assert(opts.type == "repeat" and opts.timeout == 500)
            tick = callback
            return {set_enabled = function(_, value) assert(not value); tick = nil end}
        end,
        on = function(event, fn) assert(event == "config.unload"); unload = fn end,
    }
    package.loaded["personal.monitors"] = dofile(monitors_source)
    dofile(workspace_source)
    assert(#moves == 0 and #switches == 0, "parse-time focus/workspace movement")
end
local function expect_layout(names, counts)
    local n = 1
    for i, name in ipairs(names) do
        for j = 1, counts[i] do
            local rule = assert(rules[n], "missing rule " .. n)
            assert(rule.monitor == name and rule.persistent and rule.default == (j == 1),
                "bad allocation at workspace " .. n)
            n = n + 1
        end
    end
    for id, rule in pairs(rules) do
        if id >= n then assert(not rule.persistent and not rule.default) end
    end
end
local dp, hdmi, internal = panel("DP-1", 0), panel("HDMI-A-1", 1920), panel("eDP-1", 3840)
load({internal}); expect_layout({"eDP-1"}, {5})
load({hdmi, dp}); expect_layout({"DP-1", "HDMI-A-1"}, {5,5})
load({panel("HDMI-A-2",1920), hdmi}); expect_layout({"HDMI-A-1","HDMI-A-2"}, {5,5})
load({panel("DP-2",1920), dp}); expect_layout({"DP-1","DP-2"}, {5,5})
load({internal, hdmi, dp}); expect_layout({"DP-1","HDMI-A-1","eDP-1"}, {4,3,3})
load({internal, hdmi, dp}, "HDMI-A-1"); expect_layout({"HDMI-A-1","DP-1","eDP-1"}, {4,3,3})
load({internal, hdmi, dp}, hdmi.description); expect_layout({"HDMI-A-1","DP-1","eDP-1"}, {4,3,3})
load({internal, hdmi, dp}, "not-connected"); expect_layout({"DP-1","HDMI-A-1","eDP-1"}, {4,3,3})
load({internal, hdmi, dp}, "eDP-1"); expect_layout({"DP-1","HDMI-A-1","eDP-1"}, {4,3,3})
load({dp, hdmi, panel("eDP-1",3840,{enabled=false}), panel("FALLBACK",0),
    panel("HEADLESS-1",0), panel("DP-2",0,{is_mirror=true})})
expect_layout({"DP-1","HDMI-A-1"}, {5,5})
load({dp, hdmi, panel("DP-2",3840), internal}); expect_layout({"DP-1","HDMI-A-1","DP-2","eDP-1"}, {3,3,2,2})

-- A reload with a stable, correctly allocated topology never moves focus.
local existing = {}
for i = 1, 10 do existing[i] = workspace(i, i <= 5 and dp or hdmi, false) end
dp.active_workspace, hdmi.active_workspace = existing[2], existing[7]
load({hdmi, dp}, nil, false, existing); tick()
assert(#moves == 0 and #switches == 0 and #writes == 10)
for _ = 1, 10 do tick() end
assert(#writes == 10 and #moves == 0 and #switches == 0)

-- One-tick dock/lid transients must not register or dispatch intermediate rules.
outputs = {dp, hdmi, internal}; tick()
outputs = {hdmi, dp}; tick(); tick()
assert(#writes == 10 and #moves == 0)
outputs = {internal, hdmi, dp}; tick(); assert(#writes == 10)
tick(); expect_layout({"DP-1","HDMI-A-1","eDP-1"}, {4,3,3})
assert(#moves == 0 and #writes == 20)
tick(); assert(#moves == 4) -- 5 -> HDMI, 8..10 -> eDP
assert(existing[5].monitor == hdmi and existing[8].monitor == internal)
tick(); assert(#moves == 4 and #writes == 20)
-- Closing lid restores the two-monitor assignment; no churn on settled ticks.
internal.enabled = false; tick(); tick(); expect_layout({"DP-1","HDMI-A-1"}, {5,5})
tick(); assert(existing[5].monitor == dp and existing[8].monitor == hdmi)
local last = #moves; tick(); assert(#moves == last)
internal.enabled = true

-- An empty numeric overflow can be repaired, but occupied or named overflow
-- must not be switched away from, and only managed IDs may be moved.
local empty = workspace(12, dp, true)
local occupied = workspace(13, hdmi, false)
dp.active_workspace, hdmi.active_workspace = empty, occupied
load({dp, hdmi}, nil, false, {[12]=empty,[13]=occupied}); tick()
assert(#switches == 1 and switches[1].monitor == "DP-1" and switches[1].workspace == "1" and #moves == 0)
local named = workspace(14, dp, true, "research")
dp.active_workspace = named
load({dp, hdmi}, nil, false, {[14]=named,[13]=occupied}); tick()
assert(#switches == 0 and #moves == 0)
local many, names, counts = {}, {}, {}
for i = 1, 11 do
    many[i] = panel("DP-" .. i, i * 1920)
    names[i], counts[i] = many[i].name, 1
end
local overflow = workspace(11, many[11], false)
load(many, nil, false, {[11]=overflow}); expect_layout(names,counts); tick()
outputs = {many[1],many[2]}; tick(); tick(); expect_layout({names[1],names[2]},{5,5}); tick()
assert(#moves == 0 and not rules[11].persistent and not rules[11].default)

-- Zero-output intervals and disabled verification must not dispatch anything.
load({}); assert(tick and #writes == 0); tick()
outputs = {dp}; tick(); tick(); expect_layout({"DP-1"},{5}); tick()
unload(); assert(not tick)
load({dp}, nil, true); assert(not tick and #writes == 0)
os.getenv = original_getenv
print("PASS: adaptive workspace layouts, primary, rapid hotplug, overflow, stable reload and verifier")
