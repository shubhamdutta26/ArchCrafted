-- Portable fallback. Machine-specific monitor rules belong in local.lua.
-- See https://wiki.hypr.land/configuring/core/monitors/
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = 1,
})

-- Store explicit machine-local panel rules and temporary scale changes.
-- Replaying the same rule on reopen preserves intentional layout settings.
local panel_rules, panel_order, runtime_panel_rules = {}, {}, {}
local activated = false
local function internal(name)
    return type(name) == "string" and
        (name:match("^eDP%-") or name:match("^LVDS%-") or name:match("^DSI%-"))
end

local function copy_rule(rule)
    local result = {}
    for key, value in pairs(rule) do result[key] = value end
    return result
end

-- In local.lua use this instead of hl.monitor for a managed internal panel.
-- Other monitor/device/key rules still use the normal Hyprland API.
local function set_panel_rule(rule)
    assert(type(rule) == "table" and internal(rule.output),
        "set_panel_rule requires an internal connector name")
    assert(not rule.disabled and (not rule.mirror or rule.mirror == ""),
        "For a manually disabled or mirrored internal panel, opt out of auto lid management")
    assert(not activated, "Declare managed panel rules in local.lua before lid activation")
    if not panel_rules[rule.output] then panel_order[#panel_order + 1] = rule.output end
    panel_rules[rule.output] = copy_rule(rule)
end

local function restore_panel(name)
    local rule = runtime_panel_rules[name] or panel_rules[name] or {
        output = name, mode = "preferred", position = "auto", scale = 1,
    }
    rule = copy_rule(rule)
    rule.disabled = false
    hl.monitor(rule)
end

-- Normal visible outputs for the workspace/wallpaper controllers. Unlike
-- lid safety, a nested compositor can legitimately provide non-DRM outputs.
local function usable_name(name)
    return type(name) == "string" and name ~= "" and name ~= "FALLBACK"
        and not name:match("^HEADLESS")
end

local function active_outputs()
    local result = {}
    for _, monitor in ipairs(hl.get_monitors()) do
        if usable_name(monitor.name) and monitor.enabled and not monitor.is_mirror then
            result[#result + 1] = monitor
        end
    end
    return result
end

-- Use the same physical topology predicate at parse time and on every tick.
-- Virtual/fallback/mirrored/disabled outputs are never a safe dock substitute.
local function topology()
    local panels, external = {}, false
    for _, monitor in ipairs(hl.get_monitors({ all = true })) do
        local name, hardware = monitor.name, monitor.hardware_details
        if usable_name(name) and hardware and hardware.backend == "drm" then
            if internal(name) then
                panels[#panels + 1] = monitor
            elseif monitor.enabled and not monitor.is_mirror then
                external = true
            end
        end
    end
    return panels, external
end

-- Activate once, at the end of config parsing after local.lua. This honors
-- existing opt-outs before probing ACPI or applying any lid-specific rule.
local function activate_lid()
    if activated then return end
    activated = true
    local function apply_configured_panels(disabled)
        for _, name in ipairs(panel_order) do
            if not disabled[name] then hl.monitor(copy_rule(panel_rules[name])) end
        end
    end
    if ARCH_DESKTOP_AUTO_LID == false or os.getenv("ARCH_DESKTOP_VERIFY_CONFIG") == "1" then
        apply_configured_panels({})
        return
    end

    -- Discover readable ACPI lid files once; no polling process on desktops.
    -- Lua switch events can be missed on Hyprland 0.57.
    local lid_paths = {}
    local paths = io.popen("printf '%s\\n' /proc/acpi/button/lid/*/state", "r")
    if paths then
        for path in paths:lines() do
            local file = io.open(path, "r")
            if file then
                file:close()
                lid_paths[#lid_paths + 1] = path
            end
        end
        paths:close()
    end
    if #lid_paths == 0 then
        apply_configured_panels({})
        return
    end

    local function lid_closed()
        for _, path in ipairs(lid_paths) do
            local file = io.open(path, "r")
            if file then
                local state = file:read("*a")
                file:close()
                state = state and state:match("state:%s*(%a+)")
                if state == "closed" then return true end
                if state == "open" then return false end
            end
        end
        return nil
    end

    local function sync_laptop_panel()
        if ARCH_DESKTOP_AUTO_LID == false then return end
        local panels, external = topology()
        -- Never intentionally disable the last usable physical display.
        -- If the dock is removed or lid state is unreadable, fail open.
        local disable = lid_closed() == true and external
        for _, panel in ipairs(panels) do
            if disable and panel.enabled then
                hl.monitor({ output = panel.name, disabled = true })
            elseif not disable and not panel.enabled then
                restore_panel(panel.name)
            end
        end
    end

    -- Reassert only the closed panel at parse time. Otherwise let ordinary
    -- configured rules take effect; the timer handles live restoration.
    local panels, external = topology()
    local disabled = {}
    if lid_closed() == true and external then
        for _, panel in ipairs(panels) do
            disabled[panel.name] = true
            hl.monitor({ output = panel.name, disabled = true })
        end
        -- A registered rule must not enable a closed panel during reload.
        for _, name in ipairs(panel_order) do
            if not disabled[name] then
                hl.monitor({ output = name, disabled = true })
                disabled[name] = true
            end
        end
    end
    apply_configured_panels(disabled)

    -- No shell commands per tick, and unchanged outputs are untouched.
    local lid_timer = hl.timer(sync_laptop_panel,
        { timeout = 500, type = "repeat" })
    hl.on("config.unload", function() lid_timer:set_enabled(false) end)
end

-- Runtime scaling (called by personal keybindings).
-- Scale only the focused display, keeping an existing horizontal row contiguous.
-- Avoid custom/rotated/mirrored layouts; local.lua can opt out entirely.
local function cycle_monitor_scale(direction)
    if ARCH_DESKTOP_RUNTIME_SCALE == false then return end
    local focused = hl.get_active_monitor()
    if not focused or not focused.enabled or focused.is_mirror then return end
    local outputs = {}
    for _, m in ipairs(hl.get_monitors()) do
        if m.enabled then
            if m.is_mirror or m.transform ~= 0 or m.vrr_active or
                (m.cm and m.cm ~= "srgb") then return end
            if m.width <= 0 or m.height <= 0 or m.scale <= 0 then return end
            outputs[#outputs + 1] = {
                name = m.name, width = m.width, height = m.height,
                scale = m.scale, x = m.x, y = m.y, refresh = m.refresh_rate,
            }
        end
    end
    table.sort(outputs, function(a, b) return a.x < b.x end)
    local target
    for i, m in ipairs(outputs) do
        if m.name == focused.name then target = m end
        if i > 1 then
            local prev = outputs[i - 1]
            if m.y ~= prev.y or math.abs(m.x - prev.x - prev.width / prev.scale) > 1 then
                return -- Only handle a single display or contiguous top-aligned row.
            end
        end
    end
    if not target then return end
    local levels = {}
    for _, scale in ipairs({ 1, 1.25, 1.5, 1.75, 2 }) do
        -- Skip scales that cannot produce integral logical dimensions.
        local w, h = target.width / scale, target.height / scale
        if math.abs(w - math.floor(w + 0.5)) < 0.0001 and
           math.abs(h - math.floor(h + 0.5)) < 0.0001 then
            levels[#levels + 1] = scale
        end
    end
    if #levels < 2 then return end
    local next_scale
    if direction > 0 then
        next_scale = levels[1]
        for _, scale in ipairs(levels) do
            if scale > target.scale + 0.0001 then next_scale = scale; break end
        end
    else
        next_scale = levels[#levels]
        for i = #levels, 1, -1 do
            if levels[i] < target.scale - 0.0001 then next_scale = levels[i]; break end
        end
    end
    -- Snapshot every output before applying rules; only update changed outputs.
    -- Use the same resolution/refresh and top alignment, not preferred modes.
    local x = outputs[1].x
    for _, m in ipairs(outputs) do
        local scale = m == target and next_scale or m.scale
        if scale ~= m.scale or x ~= m.x then
            local rule = copy_rule(panel_rules[m.name] or {})
            rule.output = m.name
            rule.mode = string.format("%dx%d@%.3f", m.width, m.height, m.refresh)
            rule.position, rule.scale = string.format("%dx%d", x, m.y), scale
            if internal(m.name) then runtime_panel_rules[m.name] = copy_rule(rule) end
            hl.monitor(rule)
        end
        x = x + math.floor(m.width / scale + 0.5)
    end
end
return { cycle_scale = cycle_monitor_scale, activate_lid = activate_lid,
         set_panel_rule = set_panel_rule, active_outputs = active_outputs }
