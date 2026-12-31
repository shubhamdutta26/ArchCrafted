
-- arch-desktop: phase 4 services
-- Import display variables before systemd evaluates desktop entry conditions.
-- A session target pulls in the passive XDG target without enabling apps globally.
hl.on("hyprland.start", function()
    hl.exec_cmd([[sh -c '
        for attempt in 1 2 3 4 5; do
            if [ -n "${WAYLAND_DISPLAY:-}" ] && [ -n "${XDG_CURRENT_DESKTOP:-}" ] &&
                timeout 5s dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP DISPLAY XDG_SESSION_TYPE HYPRLAND_INSTANCE_SIGNATURE &&
                timeout 15s systemctl --user daemon-reload &&
                timeout 10s systemctl --user start --no-block archcrafted-autostart.target; then
                exit 0
            fi
            sleep 2
        done
        logger -t archcrafted-startup "XDG autostart failed. Inspect systemctl --user status archcrafted-autostart.target"
        exit 1
    ']])
end)
