#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
repo=$TMP/repo
mkdir -p "$repo/scripts" "$TMP/bin" "$TMP/live" "$TMP/state"
cp -R "$ROOT/profiles" "$ROOT/config" "$repo/"
cp "$ROOT/scripts/capture-desktop.sh" "$ROOT/scripts/capture-desktop.py" "$ROOT/scripts/desktop_preferences.py" "$ROOT/scripts/desktop_prompt.py" "$repo/scripts/"
export XDG_CONFIG_HOME="$TMP/live" XDG_STATE_HOME="$TMP/state"
export PATH="$TMP/bin:$PATH" MOCK_EXPORT="$TMP/export.toml"
profile=$repo/profiles/personal
# Normalize only the disposable fixture so tests also pass after user capture.
python3 - "$repo" <<'PYFIXTURE'
import pathlib, runpy, sys, tomllib
root = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / 'scripts'))
module = runpy.run_path(str(root / 'scripts/capture-desktop.py'))
p = root / 'profiles/personal/noctalia/config.toml'
data = tomllib.loads(p.read_text())
data['bar']['default'].update(thickness=36, position='top')
data['bar']['default'].pop('shadow', None)
data['theme']['mode'] = 'dark'
data['shell'].pop('font_family', None)
# Exercise migration from a profile without the new portable title settings.
for key in ('max_length', 'title_scroll'):
    data['widget']['active_window'].pop(key, None)
# Exercise migration from profiles without icon-only label preferences.
for widget in ('volume', 'battery'):
    data['widget'].pop(widget, None)
p.write_bytes(module['dump'](data))
PYFIXTURE
original=$TMP/original.toml
cp "$profile/noctalia/config.toml" "$original"
cat > "$TMP/bin/noctalia" <<'MOCK'
#!/usr/bin/env bash
set -eu
case "$*" in
    'config export --credentials omit') cat "$MOCK_EXPORT" ;;
    'config validate '*) [[ ${MOCK_INVALID:-0} == 0 ]] && python3 -c 'import sys,tomllib; tomllib.load(open(sys.argv[1], "rb"))' "$3" ;;
    *) exit 99 ;;
esac
MOCK
chmod +x "$TMP/bin/noctalia"
cat > "$MOCK_EXPORT" <<'TOML'
[bar.default]
thickness = 42
position = "bottom"
capsule_radius = 3
shadow = true
[widget.workspaces]
active_pill_size = 1.5
capsule_radius = "auto"
[widget.volume]
show_label = true
[widget.battery]
show_label = false
[widget.active_window]
capsule_radius = 3
max_length = 210
title_scroll = "none"
[theme]
builtin = "Catppuccin"
mode = "light"
[lockscreen]
enabled = false
[shell]
polkit_agent = false
corner_radius_scale = 0.5
font_family = "Maple Mono NF"
[shell.animation]
enabled = false
speed = 0.8
[shell.screenshot]
format = "webp"
annotate = true
directory = "/home/private/SECRET-DO-NOT-CAPTURE"
pipe_command = "SECRET-DO-NOT-CAPTURE"
[lockscreen_widgets.widget."login@eDP-1"]
output = "eDP-1"
[wallpaper]
favorite = [{path = "/home/private/SECRET-DO-NOT-CAPTURE"}]
[calendar]
password = "SECRET-DO-NOT-CAPTURE"
TOML
mkdir -p "$XDG_CONFIG_HOME/hypr" "$XDG_CONFIG_HOME/noctalia"
printf '%s\n' 'legacy entry' > "$XDG_CONFIG_HOME/hypr/hyprland.lua"
printf '%s\n' 'private state' > "$XDG_STATE_HOME/state.toml"
capture() { bash "$repo/scripts/capture-desktop.sh" "$@"; }
if capture --write > "$TMP/out" 2>&1; then echo 'FAIL: legacy accepted'; exit 1; fi
cmp "$original" "$profile/noctalia/config.toml"
capture --noctalia-only > "$TMP/out"
grep -q 'WOULD UPDATE' "$TMP/out"
cmp "$original" "$profile/noctalia/config.toml"
if MOCK_INVALID=1 capture --noctalia-only --write > "$TMP/out" 2>&1; then echo 'FAIL: invalid accepted'; exit 1; fi
cmp "$original" "$profile/noctalia/config.toml"
capture --noctalia-only --write
python3 - "$profile/noctalia/config.toml" <<'PY'
import sys, tomllib
p = tomllib.load(open(sys.argv[1], 'rb'))
assert p['bar']['default']['thickness'] == 42
assert p['bar']['default']['position'] == 'bottom'
assert p['theme']['mode'] == 'light'
assert p['bar']['default']['capsule_radius'] == 3.0
assert p['bar']['default']['shadow'] is True
assert p['widget']['workspaces']['active_pill_size'] == 1.5
assert p['widget']['workspaces']['capsule_radius'] == 'auto'
assert p['widget']['volume']['show_label'] is True
assert p['widget']['battery']['show_label'] is False
assert p['widget']['active_window']['capsule_radius'] == 3.0
assert p['widget']['active_window']['max_length'] == 210
assert p['widget']['active_window']['title_scroll'] == 'none'
assert p['shell']['corner_radius_scale'] == 0.5
assert p['shell']['font_family'] == 'Maple Mono NF'
assert p['shell']['animation'] == {'enabled': False, 'speed': 0.8}
assert p['shell']['screenshot']['format'] == 'webp'
assert p['shell']['screenshot']['annotate']
assert p['shell']['screenshot']['directory'] == '~/Pictures/Screenshots'
assert 'pipe_command' not in p['shell']['screenshot']
assert p['lockscreen']['enabled'] and p['shell']['polkit_agent']
assert len(p['wallpaper']['favorite']) == 6
assert p['wallpaper']['favorite'][0]['path'] == '~/Pictures/Wallpapers/nord/astronaut.png'
assert p['shell']['greeter_sync']['auto_sync'] is True
assert 'calendar' not in p
assert 'widget' not in p['lockscreen_widgets']
PY
if grep -Eq 'SECRET-DO-NOT-CAPTURE|eDP-1' "$profile/noctalia/config.toml"; then exit 1; fi
capture --noctalia-only > "$TMP/out"
grep -Fq '0 profile file(s) would change' "$TMP/out"
grep -qx 'legacy entry' "$XDG_CONFIG_HOME/hypr/hyprland.lua"
grep -qx 'private state' "$XDG_STATE_HOME/state.toml"
# Install only into the disposable fixture, never the real live config.
cp -R "$profile/hyprland/." "$XDG_CONFIG_HOME/hypr/"
mkdir "$XDG_CONFIG_HOME/hypr/arch-desktop"
cp "$repo"/config/hypr/*.lua "$XDG_CONFIG_HOME/hypr/arch-desktop/"
printf '\n-- personal edit\n' >> "$XDG_CONFIG_HOME/hypr/personal/appearance.lua"
printf '%s\n' '-- generated' > "$XDG_CONFIG_HOME/hypr/noctalia.lua"
printf '%s\n' '-- private local settings' > "$XDG_CONFIG_HOME/hypr/local.lua"
printf '\n-- machine monitor edit\n' >> "$XDG_CONFIG_HOME/hypr/personal/monitors.lua"
capture > "$TMP/out"
grep -Fq 'WOULD UPDATE: profiles/personal/hyprland/personal/appearance.lua' "$TMP/out"
if cmp -s "$profile/hyprland/personal/appearance.lua" "$XDG_CONFIG_HOME/hypr/personal/appearance.lua"; then exit 1; fi
capture --write
cmp "$profile/hyprland/personal/appearance.lua" "$XDG_CONFIG_HOME/hypr/personal/appearance.lua"
[[ ! -e $profile/hyprland/local.lua && ! -e $profile/hyprland/noctalia.lua ]]
if cmp -s "$profile/hyprland/personal/monitors.lua" "$XDG_CONFIG_HOME/hypr/personal/monitors.lua"; then exit 1; fi
printf '\nhl.device({ name = "machine" })\n' >> "$XDG_CONFIG_HOME/hypr/personal/input.lua"
if capture --write > "$TMP/out" 2>&1; then echo 'FAIL: device config accepted'; exit 1; fi
cp "$profile/hyprland/personal/input.lua" "$XDG_CONFIG_HOME/hypr/personal/input.lua"
rm "$XDG_CONFIG_HOME/hypr/personal/input.lua"
ln -s "$profile/hyprland/personal/input.lua" "$XDG_CONFIG_HOME/hypr/personal/input.lua"
if capture --write > "$TMP/out" 2>&1; then echo 'FAIL: symlink accepted'; exit 1; fi
printf 'PASS: capture preview, explicit writes, GUI export filtering, security preservation, modular capture and rejection paths\n'
