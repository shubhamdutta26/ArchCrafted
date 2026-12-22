-- Portable fallback. Machine-specific monitor rules belong in local.lua.
-- See https://wiki.hypr.land/configuring/core/monitors/
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = 1,
})

-- Clamshell mode: read the kernel's actual lid state, including when logging
-- in with the lid already closed. Lua switch events can be missed on 0.57.
-- Discover readable ACPI lid files once; no polling process on desktops.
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

-- Scale each panel had when it was disabled, so reopening the lid restores it.
local panel_scales = {}

local function sync_laptop_panel()
    -- Optional opt-out in machine-specific local.lua.
    if ARCH_DESKTOP_AUTO_LID == false then return end
    local closed = lid_closed()
    local panels, external = {}, false
    for _, monitor in ipairs(hl.get_monitors({ all = true })) do
        local name = monitor.name
        local hardware = monitor.hardware_details
        if name and hardware and hardware.backend == "drm" then
            if name:match("^eDP%-") or name:match("^LVDS%-") or name:match("^DSI%-") then
                panels[#panels + 1] = { name = name, enabled = monitor.enabled, scale = monitor.scale }
            elseif monitor.enabled and not monitor.is_mirror then
                external = true
            end
        end
    end
    -- Never intentionally disable the last usable physical display. If the
    -- lid is unreadable or the dock is removed, fall back to the laptop panel.
    local disable = closed == true and external
    for _, panel in ipairs(panels) do
        if panel.enabled == disable then
            if disable then panel_scales[panel.name] = panel.scale end
            -- Hyprland merges this into the output's existing rule, so mode,
            -- position and transform from local.lua survive. Omitted when
            -- disabling; a nil scale keeps the rule's current value.
            local scale
            if not disable then
                scale = panel_scales[panel.name] or ARCH_DESKTOP_PANEL_SCALE
            end
            hl.monitor({ output = panel.name, disabled = disable, scale = scale })
        end
    end
end

-- Hyprland 0.57.2 can crash while tearing down timers in --verify-config.
-- Reload clears runtime monitor rules before this module is parsed. Keep a
-- closed internal panel disabled during that reload, even if it is already
-- disabled. Otherwise the catch-all rule can briefly enable it and relocate
-- workspaces/focus before the lid timer has a chance to run.
if #lid_paths > 0 and os.getenv("ARCH_DESKTOP_VERIFY_CONFIG") ~= "1"
    and lid_closed() then
    local panels, external = {}, false
    for _, m in ipairs(hl.get_monitors({ all = true })) do
        local name, hardware = m.name, m.hardware_details
        if name and hardware and hardware.backend == "drm" then
            if name:match("^eDP%-") or name:match("^LVDS%-") or name:match("^DSI%-") then
                panels[#panels + 1] = name
            elseif name ~= "FALLBACK" and m.enabled and not m.is_mirror then
                external = true
            end
        end
    end
    if external then
        for _, name in ipairs(panels) do
            -- Default scale for reopening; a rule in local.lua overrides it.
            hl.monitor({ output = name, disabled = true, scale = 1 })
        end
    end
end

-- Skip runtime registration only in an explicitly marked validation process.
if #lid_paths > 0 and os.getenv("ARCH_DESKTOP_VERIFY_CONFIG") ~= "1" then
    -- A small in-process timer avoids depending on switch callback delivery.
    -- No shell commands are run per tick, and unchanged outputs are untouched.
    local lid_timer = hl.timer(sync_laptop_panel, { timeout = 500, type = "repeat" })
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
            hl.monitor({ output = m.name,
                         mode = string.format("%dx%d@%.3f", m.width, m.height, m.refresh),
                         position = string.format("%dx%d", x, m.y), scale = scale })
        end
        x = x + math.floor(m.width / scale + 0.5)
    end
end
return { cycle_scale = cycle_monitor_scale }
