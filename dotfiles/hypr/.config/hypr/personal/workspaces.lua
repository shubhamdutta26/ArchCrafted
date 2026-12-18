-- Adaptive global workspace IDs. Edit these counts, then reload Hyprland.
local layouts = {
    single = { 5 },
    dual   = { 5, 5 },
    triple = { 4, 3, 3 },
}

-- Optional: ARCH_DESKTOP_PRIMARY_MONITOR in local.lua (external connector
-- name or exact description). Internal panels deliberately remain last.
-- Otherwise the leftmost external display is primary; internal panels go last.
-- Run the following command in your terminal to identify connected monitors:
--   hyprctl monitors
--
-- For all monitors, including disabled ones:
--   hyprctl monitors all
local primary = ARCH_DESKTOP_PRIMARY_MONITOR
if type(primary) ~= "string" or primary == "" then primary = nil end

-- Keep the existing static rules as the offline verification/startup fallback.
if os.getenv("ARCH_DESKTOP_VERIFY_CONFIG") == "1" then return end

local function internal(name)
    return name:match("^eDP") or name:match("^LVDS") or name:match("^DSI")
end

local function priority(m)
    if internal(m.name) then return 2 end
    if primary and (m.name == primary or m.description == primary) then return 0 end
    return 1
end

local monitor_api = require("personal.monitors")
local function monitors()
    local result = monitor_api.active_outputs()
    table.sort(result, function(a, b)
        local ap, bp = priority(a), priority(b)
        if ap ~= bp then return ap < bp end
        if a.x ~= b.x then return a.x < b.x end
        if a.y ~= b.y then return a.y < b.y end
        return a.name < b.name
    end)
    return result
end

local function counts(n)
    if n == 1 then return layouts.single end
    if n == 2 then return layouts.dual end
    if n == 3 then return layouts.triple end
    -- For additional displays, distribute ten IDs as evenly as possible.
    local result = {}
    for i = 1, n do
        result[i] = math.floor(math.max(10, n) / n)
            + (i <= math.max(10, n) % n and 1 or 0)
    end
    return result
end

for _, layout in pairs(layouts) do
    local total = 0
    for _, count in ipairs(layout) do
        assert(type(count) == "number" and count >= 1 and count % 1 == 0,
            "Workspace counts must be positive integers")
        total = total + count
    end
    assert(total <= 10, "Editable layouts support at most ten workspaces")
end

local observed, applied, pending
local max_id = 10
local function topology(outputs)
    local names = {}
    for i, m in ipairs(outputs) do names[i] = m.name end
    return names, table.concat(names, "|")
end

local function allocation(names)
    local target, first = {}, {}
    local id = 1
    for i, count in ipairs(counts(#names)) do
        first[names[i]] = id
        for _ = 1, count do target[id] = names[i]; id = id + 1 end
    end
    return target, first, id - 1
end

local function register_rules(names, target, first, total)
    max_id = math.max(max_id, total)
    for n = 1, max_id do
        -- Overflow remains accessible but no longer persistent.
        hl.workspace_rule({ workspace = tostring(n),
            monitor = target[n] or names[1], persistent = target[n] ~= nil,
            default = first[target[n] or names[1]] == n })
    end
end

-- Rules are cleared on every config reload. Restore them during parsing,
-- before Hyprland reconciles monitors and persistent workspaces. Do not
-- dispatch any workspace moves from the config parser.
local initial = monitors()
if #initial > 0 then
    local names, signature = topology(initial)
    local target, first, total = allocation(names)
    register_rules(names, target, first, total)
    observed, applied, pending = signature, signature, true
end

local function sync()
    local outputs = monitors()
    if #outputs == 0 then
        observed, applied, pending = nil, nil, nil
        return
    end
    local names, signature = topology(outputs)
    -- Wait for topology changes to settle, including the lid controller.
    if signature ~= observed then
        observed = signature
        return
    end
    if signature == applied and not pending then return end
    local target, first, total = allocation(names)
    if signature ~= applied then
        register_rules(names, target, first, total)
        applied, pending = signature, true
        return -- Allow the compositor to refresh rules before moving workspaces.
    end
    if not pending then return end
    pending = false

    -- Only explicitly move managed IDs. Overflow workspaces may contain
    -- user windows and do not need forced moves after the layout shrinks.
    for n = 1, total do
        local ws = hl.get_workspace(n)
        local destination = target[n]
        if ws and ws.monitor and ws.monitor.name ~= destination then
            hl.dispatch(hl.dsp.workspace.move({ workspace = tostring(n), monitor = destination }))
        end
    end
    -- Repair empty fallback workspaces (including IDs above ten) left by
    -- earlier monitor transitions. Never switch away from occupied overflow
    -- or named/special workspaces. Re-query monitors after dispatching moves.
    for _, m in ipairs(monitors()) do
        local ws = m.active_workspace
        if first[m.name] and ws and type(ws.id) == "number" and ws.id > total
            and ws.name == tostring(ws.id) and ws.is_empty then
            m:set_workspace({ workspace = tostring(first[m.name]) })
        end
    end
end

-- In-process timer; no external daemon, no focus changes on ordinary ticks.
-- Delaying changes avoids dispatching workspace moves inside hotplug callbacks.
local timer = hl.timer(sync, { timeout = 500, type = "repeat" })
hl.on("config.unload", function() timer:set_enabled(false) end)
