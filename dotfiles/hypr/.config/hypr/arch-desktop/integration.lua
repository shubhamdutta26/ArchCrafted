
-- arch-desktop: phase 2 integration
-- Suppress only the upstream release-news dialog; updates remain enabled.
hl.config({ ecosystem = { no_update_news = true } })
hl.env("TERMINAL", "kitty")
hl.on("hyprland.start", function()
    hl.exec_cmd("noctalia")
end)
-- 1. Menus and session
hl.bind("SUPER + Space", hl.dsp.exec_cmd("noctalia msg panel-toggle launcher"), { description = "Open application launcher" })
hl.bind("SUPER + L", hl.dsp.exec_cmd("noctalia msg session lock"), { description = "Lock session" })
-- 17. Help
hl.bind("SUPER + K", hl.dsp.exec_cmd("noctalia msg panel-toggle kenn/keybind-cheatsheet:cheatsheet"), { description = "Toggle keybind cheatsheet" })
hl.layer_rule({
    name = "noctalia-no-anim",
    match = { namespace = "^noctalia-(bar-.+|notification|dock|panel|attached-panel|osd|window-switcher)$" },
    no_anim = true,
})
