
-- arch-desktop: phase 4 services
-- Export only the session values needed by portals, not the entire environment.
hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP")
end)
