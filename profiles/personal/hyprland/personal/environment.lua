-- Bibata is an XCursor theme, not a native hyprcursor theme.
hl.env("XCURSOR_THEME", "Bibata-Modern-Classic")
hl.env("XCURSOR_SIZE", "24")
hl.config({ cursor = { enable_hyprcursor = false, sync_gsettings_theme = true } })

-- Qt 5 and Qt 6 select their respective installed platform theme plugins.
-- Do not force a toolkit DPI or Qt scale factor; follow the monitor scale.
hl.env("QT_QPA_PLATFORMTHEME", "qt5ct:qt6ct")
hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd QT_QPA_PLATFORMTHEME XCURSOR_THEME XCURSOR_SIZE")
end)

-- Launch the VPN GUI once per graphical login, only if the optional package
-- is installed. Proton itself handles credentials and auto-connect settings.
hl.on("hyprland.start", function()
    hl.exec_cmd("sh -c 'if [ -x /usr/bin/protonvpn-app ]; then exec /usr/bin/protonvpn-app; fi'")
end)
