
-- arch-desktop: phase 3 applications
-- 4. Applications
hl.bind("SUPER + E", hl.dsp.exec_cmd("xdg-open \"$HOME\""), { description = "Open file manager" })
hl.bind("SUPER + B", hl.dsp.exec_cmd("brave"), { description = "Open Brave" })

-- Use Kitty's live theme; target only this dedicated application class.
hl.bind("SUPER + ALT + P", hl.dsp.exec_cmd("kitty --class archcrafted-packages --title 'Package Manager' \"$HOME/.local/share/archcrafted/package-browser.sh\""), { description = "Package Manager" })
hl.window_rule({
    name = "archcrafted-packages",
    match = { class = "^archcrafted-packages$" },
    float = true,
    center = true,
    size = { "monitor_w*0.8", "monitor_h*0.75" },
})
