-- Bibata is an XCursor theme, not a native hyprcursor theme.
hl.env("XCURSOR_THEME", "Bibata-Modern-Classic")
hl.env("XCURSOR_SIZE", "24")
hl.config({ cursor = { enable_hyprcursor = false, sync_gsettings_theme = true } })

-- Qt 5 and Qt 6 select their respective installed platform theme plugins.
-- Do not force a toolkit DPI or Qt scale factor; follow the monitor scale.
hl.env("QT_QPA_PLATFORMTHEME", "qt5ct:qt6ct")
-- Import the graphical environment before launching anything that relies on
-- D-Bus activation. Proton requires the session Secret Service (GNOME Keyring).
-- Wait for readiness rather than relying on the order of asynchronous execs.
hl.on("hyprland.start", function()
    hl.exec_cmd([[sh -c '
        for attempt in 1 2 3 4 5 6 7 8 9 10 11 12; do
            if [ -n "${WAYLAND_DISPLAY:-}" ] && timeout 5s dbus-update-activation-environment --systemd QT_QPA_PLATFORMTHEME XCURSOR_THEME XCURSOR_SIZE WAYLAND_DISPLAY XDG_CURRENT_DESKTOP DISPLAY; then
                [ -x /usr/bin/protonvpn-app ] || exit 0
                # Complete PAM keyring initialization in the graphical environment.
                timeout 5s systemctl --user start gnome-keyring-daemon.service >/dev/null 2>&1 || true
                timeout 5s gnome-keyring-daemon --start --components=secrets >/dev/null 2>&1 || true
                if timeout 5s gdbus call --session --dest org.freedesktop.secrets --object-path /org/freedesktop/secrets --method org.freedesktop.DBus.Peer.Ping >/dev/null 2>&1 && [ "$(LC_ALL=C timeout 5s nmcli -t -f RUNNING general 2>/dev/null)" = running ]; then
                    # A fast nonzero exit may mean app initialization is not ready yet.
                    # A normal exit is never restarted; nor is a long-running failed app.
                    started=$(date +%s)
                    if /usr/bin/protonvpn-app; then exit 0; else status=$?; fi
                    logger -t archcrafted-startup "Proton VPN exited with status $status (attempt $attempt)."
                    [ "$(( $(date +%s) - started ))" -lt 15 ] || exit "$status"
                fi
            fi
            sleep 3
        done
        logger -t archcrafted-startup "Session environment, Secret Service, NetworkManager or Proton VPN not ready; startup attempts exhausted."
        exit 1
    ']])
end)
