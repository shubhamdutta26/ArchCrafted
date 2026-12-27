
-- arch-desktop: phase 2 integration
-- Suppress only the upstream release-news dialog; updates remain enabled.
hl.config({ ecosystem = { no_update_news = true } })

-- Nouveau can lose the hardware cursor on external outputs of hybrid GPUs.
-- Inspect bound DRM primary-device drivers once per config load, regardless
-- of whether the external monitor is connected yet. Leave other GPUs alone.
do
    for card = 0, 63 do
        local file = io.open("/sys/class/drm/card" .. card .. "/device/uevent", "r")
        if file then
            local device = file:read("*a")
            file:close()
            if device and ("\n" .. device .. "\n"):find("\nDRIVER=nouveau\n", 1, true) then
                hl.config({ cursor = { no_hardware_cursors = 1 } })
                break
            end
        end
    end
end

hl.env("TERMINAL", "kitty")
hl.on("hyprland.start", function()
    hl.exec_cmd("noctalia")
end)
-- 1. Menus and session
hl.bind("SUPER + Space", hl.dsp.exec_cmd("noctalia msg panel-toggle launcher"), { description = "Open application launcher" })
hl.bind("SUPER + L", hl.dsp.exec_cmd("noctalia msg session lock"), { description = "Lock session" })
-- 17. Help
-- Keep the picker self-contained for copied, Stow and vanilla configurations.
-- Only send display text. Discard selections, including arbitrary typed input.
local shortcutPicker = [=[hyprctl binds -j | python3 -I -c '
import json, sys
mods = [(64, "Super"), (4, "Ctrl"), (8, "Alt"), (1, "Shift"),
        (32, "Mod3"), (128, "Mod5"), (2, "Caps Lock"), (16, "Mod2")]
for b in json.load(sys.stdin):
    title = " ".join((b.get("description") or "").split())
    if not title:
        continue
    key = b.get("key") or "code:" + str(b.get("keycode", 0))
    keys = [label for bit, label in mods if b["modmask"] & bit]
    keys.append(" ".join(key.split()))
    print(title, " + ".join(keys), sep="\t")
' | noctalia dmenu -p "Keyboard Shortcuts" >/dev/null]=]
hl.bind("SUPER + K", hl.dsp.exec_cmd(shortcutPicker), { description = "Show keyboard shortcuts" })
hl.layer_rule({
    name = "noctalia-no-anim",
    match = { namespace = "^noctalia-(bar-.+|notification|dock|panel|attached-panel|osd|window-switcher)$" },
    no_anim = true,
})
