-- See https://wiki.hypr.land/configuring/core/rules/

-- Keep the first five global workspaces available even when empty.
-- Do not bind them to physical monitors; the profile is portable.
for id = 1, 5 do
    hl.workspace_rule({ workspace = tostring(id), persistent = true })
end

-- Example window rules that are useful

local suppressMaximizeRule = hl.window_rule({
    -- Ignore maximize requests from all apps. You'll probably like this.
    name  = "suppress-maximize-events",
    match = { class = ".*" },

    suppress_event = "maximize",
})
-- suppressMaximizeRule:set_enabled(false)

hl.window_rule({
    -- Fix some dragging issues with XWayland
    name  = "fix-xwayland-drags",
    match = {
        class      = "^$",
        title      = "^$",
        xwayland   = true,
        float      = true,
        fullscreen = false,
        pin        = false,
    },

    no_focus = true,
})

-- Layer rules also return a handle.
-- local overlayLayerRule = hl.layer_rule({
--     name  = "no-anim-overlay",
--     match = { namespace = "^my-overlay$" },
--     no_anim = true,
-- })
-- overlayLayerRule:set_enabled(false)

-- Set only the initial geometry. Super+T can still tile this window.
hl.window_rule({
    name = "archcrafted-gnome-calculator",
    match = { class = "^org[.]gnome[.]Calculator$" },
    float = true,
    center = true,
    size = { "420", "600" },
})

-- Hyprland-run windowrule
hl.window_rule({
    name  = "move-hyprland-run",
    match = { class = "hyprland-run" },

    move  = "20 monitor_h-120",
    float = true,
})

-- The scratchpad inherits the normal theme and border. Keep its larger inset.
hl.workspace_rule({
    workspace = "special:magic",
    gaps_out = 30,
})
