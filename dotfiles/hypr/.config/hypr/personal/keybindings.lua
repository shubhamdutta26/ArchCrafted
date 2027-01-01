-- Personal keymap: Omarchy-inspired modifier planes.
local mainMod = "SUPER"

-- Retire the shared vanilla shortcuts, retaining help and the package manager.
-- Exact spelling matches config/hypr/{integration,applications}.lua.
hl.unbind("SUPER + Space")
hl.unbind("SUPER + L")
hl.unbind("SUPER + E")
hl.unbind("SUPER + B")

-- 1. Menus and session
-- Phase 2.1: menus and session controls.
hl.bind("SUPER + Space", hl.dsp.exec_cmd("noctalia msg panel-toggle launcher"), { description = "Open application launcher" })
hl.bind("SUPER + Escape", hl.dsp.exec_cmd("noctalia msg panel-toggle session"), { description = "Open session menu" })
hl.bind("SUPER + CTRL + L", hl.dsp.exec_cmd("noctalia msg session lock"), { description = "Lock session" })

-- 2. System controls
-- Phase 2.3: native Noctalia control center panels.
hl.bind("SUPER + CTRL + A", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center audio"), { description = "Open audio controls" })
hl.bind("SUPER + CTRL + B", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center bluetooth"), { description = "Open Bluetooth controls" })
hl.bind("SUPER + CTRL + N", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center network"), { description = "Open network controls" })
hl.bind("SUPER + CTRL + D", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center monitor"), { description = "Open monitor controls" })
hl.bind("SUPER + CTRL + P", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center power"), { description = "Open power controls" })
hl.bind("SUPER + CTRL + ALT + D", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center calendar"), { description = "Open calendar" })
hl.bind("SUPER + CTRL + O", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center"), { description = "Open control center" })
hl.bind("SUPER + CTRL + H", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center system"), { description = "Open system monitor" })

-- 3. Clipboard
-- Phase 2.4: send clipboard shortcuts to the focused application only.
-- Kitty uses Ctrl+Shift+C/V; never send Ctrl+C, Ctrl+A or Ctrl+X there.
local function clipboard_shortcut(key)
    return function()
        local window = hl.get_active_window()
        if not window then return end
        local class = (window.class or ""):lower()
        if class == "" then return end
        local terminal = class == "kitty" or class == "org.kovidgoyal.kitty"
            or class == "archcrafted-packages"
        if terminal and (key == "A" or key == "X") then return end
        local mods = terminal and "CTRL + SHIFT" or "CTRL"
        hl.dispatch(hl.dsp.send_shortcut({ mods = mods, key = key }))
    end
end
hl.bind("SUPER + A", clipboard_shortcut("A"), { description = "Select all" })
hl.bind("SUPER + C", clipboard_shortcut("C"), { description = "Copy" })
hl.bind("SUPER + X", clipboard_shortcut("X"), { description = "Cut" })
hl.bind("SUPER + V", clipboard_shortcut("V"), { description = "Paste" })
hl.bind("SUPER + CTRL + V", hl.dsp.exec_cmd("noctalia msg panel-toggle clipboard"), { description = "Open clipboard history" })

-- 4. Applications
-- Phase 2.1: application launching.
hl.bind("SUPER + Return", hl.dsp.exec_cmd("kitty"), { description = "Open terminal" })
hl.bind("SUPER + SHIFT + Return", hl.dsp.exec_cmd("brave"), { description = "Open Brave" })
hl.bind("SUPER + B", hl.dsp.exec_cmd('python3 "$HOME/.local/share/archcrafted-bookmarks/archcrafted-bookmarks.py"'), { description = "Search browser bookmarks" })
hl.bind("SUPER + SHIFT + B", hl.dsp.exec_cmd("brave"), { description = "Open Brave" })
hl.bind("SUPER + SHIFT + ALT + B", hl.dsp.exec_cmd("brave --incognito"), { description = "Open Brave private window" })
hl.bind("SUPER + SHIFT + F", hl.dsp.exec_cmd("xdg-open \"$HOME\""), { description = "Open file manager" })
hl.bind("SUPER + SHIFT + N", hl.dsp.exec_cmd("kitty nvim"), { description = "Open LazyVim" })

-- Personal research applications: use desktop entries to retain launcher overrides.
hl.bind("SUPER + SHIFT + R", hl.dsp.exec_cmd("gtk-launch rstudio"), { description = "Open RStudio" })
hl.bind("SUPER + SHIFT + P", hl.dsp.exec_cmd("gtk-launch positron"), { description = "Open Positron" })
hl.bind("SUPER + SHIFT + K", hl.dsp.exec_cmd("gtk-launch zettlr"), { description = "Open Zettlr" })
hl.bind("SUPER + SHIFT + Z", hl.dsp.exec_cmd("gtk-launch zotero"), { description = "Open Zotero" })
hl.bind("SUPER + M", hl.dsp.exec_cmd('"$HOME/.local/bin/archcrafted-menu"'), { description = "ArchCrafted tools" })

hl.bind("SUPER + SHIFT + Q", hl.dsp.exec_cmd("gnome-calculator"), { description = "Open GNOME Calculator" })
hl.bind("XF86Calculator", hl.dsp.exec_cmd("noctalia msg panel-toggle launcher /calc"), { description = "Open calculator" })
hl.bind("SUPER + SHIFT + T", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center system"), { description = "Open activity monitor" })

-- 5. Window management
-- Phase 2.1: basic window actions.
hl.bind("SUPER + W", hl.dsp.window.close(), { description = "Close window" })
hl.bind("SUPER + Q", hl.dsp.window.close(), { description = "Close window" })
-- Phase 3.6: center and resize only when entering floating mode.
-- Use logical monitor dimensions so HiDPI and external displays behave alike.
hl.bind("SUPER + T", function()
    local window = hl.get_active_window()
    if not window then return end
    if window.floating then
        hl.dispatch(hl.dsp.window.float({ action = "unset" }))
        return
    end
    local monitor = hl.get_active_monitor()
    if not monitor or monitor.scale <= 0 then return end
    local width, height = monitor.width, monitor.height
    if monitor.transform % 2 == 1 then width, height = height, width end
    local w = math.floor(width / monitor.scale * 0.75 + 0.5)
    local h = math.floor(height / monitor.scale * 0.75 + 0.5)
    if w <= 0 or h <= 0 then return end
    hl.dispatch(hl.dsp.window.float({ action = "set" }))
    -- Fullscreen or application constraints can prevent floating. Never
    -- resize a tiled window or a different window if the transition fails.
    local active = hl.get_active_window()
    if not active or active.address ~= window.address or not active.floating then return end
    -- Restore the calculator's portrait shape when returning from tiling.
    if active.class == "org.gnome.Calculator" then
        w, h = 420, 600
    end
    hl.dispatch(hl.dsp.window.resize({ x = w, y = h, relative = false }))
    hl.dispatch(hl.dsp.window.center())
end, { description = "Toggle centered floating window" })

-- Phase 2.2a: fullscreen and window navigation.
-- Keep the global default and monitor assignments intact. Never target the
-- workspace behind a visible scratchpad.
local function regular_workspace()
    if hl.get_active_special_workspace() then return end
    local ws = hl.get_active_workspace()
    if ws and ws.id > 0 then return ws end
end

local function toggle_layout()
    local ws = regular_workspace()
    if not ws then return end
    local next_layout = { dwindle = "scrolling", scrolling = "dwindle" }
    local layout = next_layout[ws.tiled_layout]
    if layout then
        hl.workspace_rule({ workspace = tostring(ws.id), layout = layout })
    end
end

local function scrolling_action(message)
    return function()
        local ws = regular_workspace()
        if ws and ws.tiled_layout == "scrolling" then
            hl.dispatch(hl.dsp.layout(message))
        end
    end
end

hl.bind("SUPER + L", toggle_layout, { description = "Toggle Dwindle / Scrolling on this workspace" })
hl.bind("SUPER + CTRL + mouse_up", scrolling_action("focus l"), { description = "Scrolling: focus left column" })
hl.bind("SUPER + CTRL + mouse_down", scrolling_action("focus r"), { description = "Scrolling: focus right column" })
hl.bind("SUPER + ALT + bracketleft", scrolling_action("colresize -conf"), { description = "Scrolling: narrower column preset" })
hl.bind("SUPER + ALT + bracketright", scrolling_action("colresize +conf"), { description = "Scrolling: wider column preset" })

hl.bind(mainMod .. " + P", hl.dsp.window.pseudo(), { description = "Toggle pseudotiling" })
hl.bind(mainMod .. " + J", hl.dsp.layout("togglesplit"), { description = "Toggle split orientation" }) -- dwindle only
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }), { description = "Toggle fullscreen" })
hl.bind(mainMod .. " + CTRL + F", hl.dsp.window.fullscreen_state({ internal = 0, client = 2, action = "toggle" }), { description = "Toggle client fullscreen" })
hl.bind("ALT + Tab", hl.dsp.window.cycle_next({ next = true }), { description = "Focus next window" })
hl.bind("ALT + SHIFT + Tab", hl.dsp.window.cycle_next({ next = false }), { description = "Focus previous window" })

-- Directional focus and swapping.
hl.bind(mainMod .. " + left", hl.dsp.focus({ direction = "left" }), { description = "Focus window left" })
hl.bind(mainMod .. " + SHIFT + left", hl.dsp.window.swap({ direction = "left" }), { description = "Swap window left" })
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }), { description = "Focus window right" })
hl.bind(mainMod .. " + SHIFT + right", hl.dsp.window.swap({ direction = "right" }), { description = "Swap window right" })
hl.bind(mainMod .. " + up", hl.dsp.focus({ direction = "up" }), { description = "Focus window up" })
hl.bind(mainMod .. " + SHIFT + up", hl.dsp.window.swap({ direction = "up" }), { description = "Swap window up" })
hl.bind(mainMod .. " + down", hl.dsp.focus({ direction = "down" }), { description = "Focus window down" })
hl.bind(mainMod .. " + SHIFT + down", hl.dsp.window.swap({ direction = "down" }), { description = "Swap window down" })

-- Suppress the workspace slide only for a last-window move to an empty
-- workspace. Keep the leaves disabled for a few compositor frames so the
-- animation engine can finish the transition before restoring the defaults.
local workspace_animation_generation = 0
local function set_workspace_slide(enabled)
    for _, leaf in ipairs({ "workspacesIn", "workspacesOut" }) do
        hl.animation({ leaf = leaf, enabled = enabled, speed = 3.0,
            bezier = "easeInOutCubic", style = "slide" })
    end
end

-- Reveal an occupied destination before inserting a tiled window. This lets
-- the normal windowsMove geometry animation run on a visible layout, instead
-- of masking it with a workspace slide. Do not float or resize windows manually.
local function has_visible_tile(id)
    for _, candidate in ipairs(hl.get_workspace_windows(id)) do
        if not candidate.floating and not candidate.hidden and not candidate.pinned then
            return true
        end
    end
    return false
end

local function move_and_follow_workspace(id)
    return function()
        local window = hl.get_active_window()
        if not window then return end
        local source = hl.get_active_workspace()
        local target = hl.get_workspace(id)
        local instant = source and window.workspace and source.id == window.workspace.id
            and source.id ~= id and source.windows == 1 and not source.special
            and not window.pinned and (not target or (target.is_empty and not target.visible
                and target.monitor and source.monitor and target.monitor.id == source.monitor.id))
        local insert = source and window.workspace and source.id == window.workspace.id
            and source.id ~= id and not source.special and not window.pinned
            and not window.floating and target and not target.special and not target.visible
            and not target.is_empty and target.monitor and source.monitor
            and target.monitor.id == source.monitor.id and has_visible_tile(id)
        if instant or insert then
            workspace_animation_generation = workspace_animation_generation + 1
            local generation = workspace_animation_generation
            set_workspace_slide(false)
            hl.timer(function()
                if generation == workspace_animation_generation then
                    set_workspace_slide(true)
                end
            end, { timeout = 100, type = "oneshot" })
        end
        if insert then
            -- Capture the original window before focus changes. The destination
            -- is now visible when the compositor recalculates the tiled layout.
            hl.dispatch(hl.dsp.focus({ workspace = id }))
            hl.dispatch(hl.dsp.window.move({ window = window, workspace = id, follow = true }))
            return
        end
        hl.dispatch(hl.dsp.window.move({ workspace = id, follow = true }))
    end
end

-- 6. Workspaces
-- Keep existing global workspace IDs; 0 maps to workspace 10.
for i = 1, 10 do
    local key = i % 10
    hl.bind(mainMod .. " + " .. key, hl.dsp.focus({ workspace = i }), { description = "Focus workspace " .. i })
    hl.bind(mainMod .. " + SHIFT + " .. key, move_and_follow_workspace(i), { description = "Move window and follow to workspace " .. i })
    hl.bind(mainMod .. " + SHIFT + ALT + " .. key, hl.dsp.window.move({ workspace = i, follow = false }), { description = "Move window silently to workspace " .. i })
end

-- Relative workspace navigation on the focused monitor.
hl.bind(mainMod .. " + Tab", hl.dsp.focus({ workspace = "m+1" }), { description = "Focus next workspace on monitor" })
hl.bind(mainMod .. " + SHIFT + Tab", hl.dsp.focus({ workspace = "m-1" }), { description = "Focus previous workspace on monitor" })
hl.bind(mainMod .. " + CTRL + Tab", hl.dsp.focus({ workspace = "previous_per_monitor" }), { description = "Focus former workspace on monitor" })
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "m+1" }), { description = "Focus next workspace on monitor" })
hl.bind(mainMod .. " + mouse_up", hl.dsp.focus({ workspace = "m-1" }), { description = "Focus previous workspace on monitor" })

-- 7. Monitors
-- Phase 2.2c.1: monitor management only; use compositor output positions.
-- Keep layout, scaling and global workspace numbering unchanged.
hl.bind(mainMod .. " + CTRL + SHIFT + left", hl.dsp.window.move({ monitor = "l", follow = true }), { description = "Move window to left monitor and follow" })
hl.bind(mainMod .. " + ALT + SHIFT + left", hl.dsp.workspace.move({ monitor = "l" }), { description = "Move workspace to left monitor" })
hl.bind(mainMod .. " + CTRL + SHIFT + right", hl.dsp.window.move({ monitor = "r", follow = true }), { description = "Move window to right monitor and follow" })
hl.bind(mainMod .. " + ALT + SHIFT + right", hl.dsp.workspace.move({ monitor = "r" }), { description = "Move workspace to right monitor" })
hl.bind(mainMod .. " + CTRL + SHIFT + up", hl.dsp.window.move({ monitor = "u", follow = true }), { description = "Move window to upper monitor and follow" })
hl.bind(mainMod .. " + ALT + SHIFT + up", hl.dsp.workspace.move({ monitor = "u" }), { description = "Move workspace to upper monitor" })
hl.bind(mainMod .. " + CTRL + SHIFT + down", hl.dsp.window.move({ monitor = "d", follow = true }), { description = "Move window to lower monitor and follow" })
hl.bind(mainMod .. " + ALT + SHIFT + down", hl.dsp.workspace.move({ monitor = "d" }), { description = "Move workspace to lower monitor" })
hl.bind("CTRL + ALT + Tab", hl.dsp.focus({ monitor = "+1" }), { description = "Focus next monitor" })
hl.bind("CTRL + ALT + SHIFT + Tab", hl.dsp.focus({ monitor = "-1" }), { description = "Focus previous monitor" })

-- 8. Display scaling and zoom
-- Phase 2.2c.3: cursor magnification and runtime display scaling.
-- The zoom factor is compositor-wide; Hyprland chooses the magnified output.
hl.bind("SUPER + CTRL + Z", function()
    local current = hl.get_config("cursor.zoom_factor")
    hl.config({ cursor = { zoom_factor = math.min(3, math.max(1, current + 0.25)) } })
end, { description = "Increase cursor magnification" })
hl.bind("SUPER + CTRL + ALT + Z", function()
    hl.config({ cursor = { zoom_factor = 1 } })
end, { description = "Reset cursor magnification" })

hl.bind("SUPER + slash", function() require("personal.monitors").cycle_scale(1) end, { description = "Cycle display scale forward" })
hl.bind("SUPER + ALT + slash", function() require("personal.monitors").cycle_scale(-1) end, { description = "Cycle display scale backward" })

-- 9. Scratchpad
-- Phase 2.2b: scratchpad (retain the existing special workspace name).
hl.bind(mainMod .. " + S", hl.dsp.workspace.toggle_special("magic"), { description = "Toggle scratchpad" })
hl.bind(mainMod .. " + ALT + S", hl.dsp.window.move({ workspace = "special:magic", follow = false }), { description = "Move window to scratchpad silently" })

-- 10. Window resizing
-- Keyboard resizing: normal 50px, fine 10px, coarse 100px.
-- The active layout determines which edge moves.
hl.bind(mainMod .. " + minus", hl.dsp.window.resize({ x = 50, y = 0, relative = true }), { description = "Resize horizontally +50 px", repeating = true })
hl.bind(mainMod .. " + equal", hl.dsp.window.resize({ x = -50, y = 0, relative = true }), { description = "Resize horizontally -50 px", repeating = true })
hl.bind(mainMod .. " + SHIFT + minus", hl.dsp.window.resize({ x = 0, y = -50, relative = true }), { description = "Resize vertically -50 px", repeating = true })
hl.bind(mainMod .. " + SHIFT + equal", hl.dsp.window.resize({ x = 0, y = 50, relative = true }), { description = "Resize vertically +50 px", repeating = true })
hl.bind(mainMod .. " + ALT + minus", hl.dsp.window.resize({ x = 10, y = 0, relative = true }), { description = "Resize horizontally +10 px", repeating = true })
hl.bind(mainMod .. " + ALT + equal", hl.dsp.window.resize({ x = -10, y = 0, relative = true }), { description = "Resize horizontally -10 px", repeating = true })
hl.bind(mainMod .. " + CTRL + minus", hl.dsp.window.resize({ x = 100, y = 0, relative = true }), { description = "Resize horizontally +100 px", repeating = true })
hl.bind(mainMod .. " + CTRL + equal", hl.dsp.window.resize({ x = -100, y = 0, relative = true }), { description = "Resize horizontally -100 px", repeating = true })

-- 11. Window groups
-- Native tabbed window groups.
hl.bind(mainMod .. " + G", hl.dsp.group.toggle(), { description = "Toggle window group" })
hl.bind(mainMod .. " + ALT + G", hl.dsp.window.move({ out_of_group = true }), { description = "Remove window from group" })
hl.bind(mainMod .. " + ALT + Tab", hl.dsp.group.next(), { description = "Focus next group tab" })
hl.bind(mainMod .. " + ALT + SHIFT + Tab", hl.dsp.group.prev(), { description = "Focus previous group tab" })
hl.bind(mainMod .. " + ALT + mouse_down", hl.dsp.group.next(), { description = "Focus next group tab" })
hl.bind(mainMod .. " + ALT + mouse_up", hl.dsp.group.prev(), { description = "Focus previous group tab" })
hl.bind(mainMod .. " + ALT + 1", hl.dsp.group.active({ index = 1 }), { description = "Focus group tab 1" })
hl.bind(mainMod .. " + ALT + 2", hl.dsp.group.active({ index = 2 }), { description = "Focus group tab 2" })
hl.bind(mainMod .. " + ALT + 3", hl.dsp.group.active({ index = 3 }), { description = "Focus group tab 3" })
hl.bind(mainMod .. " + ALT + 4", hl.dsp.group.active({ index = 4 }), { description = "Focus group tab 4" })
hl.bind(mainMod .. " + ALT + 5", hl.dsp.group.active({ index = 5 }), { description = "Focus group tab 5" })
hl.bind(mainMod .. " + ALT + left", hl.dsp.window.move({ into_group = "left" }), { description = "Move window into left group" })
hl.bind(mainMod .. " + ALT + right", hl.dsp.window.move({ into_group = "right" }), { description = "Move window into right group" })
hl.bind(mainMod .. " + ALT + up", hl.dsp.window.move({ into_group = "up" }), { description = "Move window into upper group" })
hl.bind(mainMod .. " + ALT + down", hl.dsp.window.move({ into_group = "down" }), { description = "Move window into lower group" })
hl.bind(mainMod .. " + CTRL + left", hl.dsp.group.prev(), { description = "Focus previous group tab" })
hl.bind(mainMod .. " + CTRL + right", hl.dsp.group.next(), { description = "Focus next group tab" })

-- 12. Mouse window management
-- Move/resize windows with mainMod + LMB/RMB and dragging
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(), { description = "Drag window", mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { description = "Resize window with mouse", mouse = true })

-- 13. Media and hardware
-- Phase 2.5: native Noctalia hardware and MPRIS controls.
-- Preserve locked-session media keys; repeat only incremental adjustments.
-- Minimum shortcut deliberately uses 5%, not zero.
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("noctalia msg volume-up 5%"), { description = "Increase volume 5%", locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("noctalia msg volume-down 5%"), { description = "Decrease volume 5%", locked = true, repeating = true })
hl.bind("ALT + XF86AudioRaiseVolume", hl.dsp.exec_cmd("noctalia msg volume-up 1%"), { description = "Increase volume 1%", locked = true, repeating = true })
hl.bind("ALT + XF86AudioLowerVolume", hl.dsp.exec_cmd("noctalia msg volume-down 1%"), { description = "Decrease volume 1%", locked = true, repeating = true })
hl.bind("XF86AudioMute", hl.dsp.exec_cmd("noctalia msg volume-mute"), { description = "Toggle output mute", locked = true })
hl.bind("XF86AudioMicMute", hl.dsp.exec_cmd("noctalia msg mic-mute"), { description = "Toggle microphone mute", locked = true })
hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("noctalia msg brightness-up current 5%"), { description = "Increase brightness 5%", locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("noctalia msg brightness-down current 5%"), { description = "Decrease brightness 5%", locked = true, repeating = true })
hl.bind("ALT + XF86MonBrightnessUp", hl.dsp.exec_cmd("noctalia msg brightness-up current 1%"), { description = "Increase brightness 1%", locked = true, repeating = true })
hl.bind("ALT + XF86MonBrightnessDown", hl.dsp.exec_cmd("noctalia msg brightness-down current 1%"), { description = "Decrease brightness 1%", locked = true, repeating = true })
hl.bind("SHIFT + XF86MonBrightnessUp", hl.dsp.exec_cmd("noctalia msg brightness-set current 100%"), { description = "Set brightness to 100%", locked = true })
hl.bind("SHIFT + XF86MonBrightnessDown", hl.dsp.exec_cmd("noctalia msg brightness-set current 5%"), { description = "Set brightness to 5%", locked = true })
hl.bind("XF86AudioNext", hl.dsp.exec_cmd("noctalia msg media next"), { description = "Next track", locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("noctalia msg media pause"), { description = "Pause playback", locked = true })
hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("noctalia msg media toggle"), { description = "Toggle playback", locked = true })
hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("noctalia msg media previous"), { description = "Previous track", locked = true })
hl.bind("ALT + XF86AudioPlay", hl.dsp.exec_cmd("noctalia msg media next"), { description = "Next track", locked = true })
hl.bind("ALT + SHIFT + XF86AudioPlay", hl.dsp.exec_cmd("noctalia msg media previous"), { description = "Previous track", locked = true })
hl.bind("SHIFT + XF86AudioPlay", hl.dsp.exec_cmd("noctalia msg media next-player"), { description = "Cycle active media player", locked = true })

-- 14. Screenshots
-- Phase 2.6: screenshots and annotation; keep existing output preferences.
hl.bind("Print", hl.dsp.exec_cmd("noctalia msg screenshot-region --annotate"), { description = "Capture and annotate region" })
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("noctalia msg screenshot-fullscreen"), { description = "Capture focused monitor" })
hl.bind("CTRL + Print", hl.dsp.exec_cmd("noctalia msg screenshot-window --annotate"), { description = "Capture and annotate focused window" })
hl.bind("SUPER + CTRL + ALT + C", hl.dsp.exec_cmd("noctalia msg screenshot-region --annotate"), { description = "Capture and annotate region" })
-- Native editor is an alternative to Omarchy's capture menu, not a menu.
hl.bind("SUPER + CTRL + C", hl.dsp.exec_cmd("noctalia msg screenshot-annotate"), { description = "Open screenshot annotation editor" })
hl.bind("SUPER + Print", hl.dsp.exec_cmd("noctalia msg color-pick"), { description = "Pick color to clipboard" })

-- 15. Notifications
-- Phase 2.6: notification actions. Never clear notification history here.
hl.bind("SUPER + comma", hl.dsp.exec_cmd("noctalia msg panel-toggle control-center notifications"), { description = "Open notification history" })
hl.bind("SUPER + SHIFT + comma", hl.dsp.exec_cmd("noctalia msg notification-clear-active"), { description = "Dismiss active notifications" })
-- Deferred: invoking a notification default action did not work in live testing.
-- hl.bind("SUPER + CTRL + comma", hl.dsp.exec_cmd("noctalia msg notification-invoke-latest"))
hl.bind("SUPER + CTRL + ALT + comma", hl.dsp.exec_cmd("noctalia msg notification-dnd-toggle"), { description = "Toggle Do Not Disturb" })

-- 16. Appearance and toggles
-- Phase 2.7: appearance controls. Do not change the active tiling layout.
hl.bind("SUPER + CTRL + T", hl.dsp.exec_cmd("noctalia msg settings-open theme"), { description = "Open theme settings" })
hl.bind("SUPER + CTRL + W", hl.dsp.exec_cmd("noctalia msg panel-toggle wallpaper"), { description = "Open wallpaper picker" })
hl.bind("SUPER + SHIFT + Space", hl.dsp.exec_cmd("noctalia msg bar-toggle"), { description = "Toggle bar visibility" })
-- Caffeine inhibits idle actions (including idle lock), not manual locking.
hl.bind("SUPER + CTRL + I", hl.dsp.exec_cmd("noctalia msg caffeine-toggle"), { description = "Toggle caffeine" })

-- Tag only the focused window; removing the tag restores normal opacity rules.
hl.window_rule({ match = { tag = "arch-desktop-translucent" }, opacity = "0.85 override" })
hl.bind("SUPER + BackSpace", hl.dsp.window.tag({ tag = "arch-desktop-translucent" }), { description = "Toggle focused window opacity" })

-- Save the current gaps (including asymmetric values) before hiding them.
-- These are runtime-only settings and reset when the Hyprland config reloads.
local saved_gaps = nil
local function toggle_gaps()
    if saved_gaps then
        hl.config({ general = saved_gaps })
        saved_gaps = nil
        return false
    end
    saved_gaps = {
        gaps_in = hl.get_config("general.gaps_in"),
        gaps_out = hl.get_config("general.gaps_out"),
    }
    hl.config({ general = { gaps_in = 0, gaps_out = 0 } })
    return true
end
hl.bind("SUPER + SHIFT + BackSpace", toggle_gaps, { description = "Toggle window gaps" })
-- Use the gap state to choose explicit bar hide/show, not a second toggle.
hl.bind("SUPER + CTRL + ALT + F", function()
    local hidden = toggle_gaps()
    hl.dispatch(hl.dsp.exec_cmd(hidden and "noctalia msg bar-hide" or "noctalia msg bar-show"))
end, { description = "Toggle bar and window gaps" })
