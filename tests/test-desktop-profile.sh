#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
stage=$(bash "$ROOT/scripts/stage-desktop-profile.sh")
trap 'rm -rf -- "$stage"' EXIT
for file in gtk-3.0/settings.ini gtk-4.0/settings.ini qt5ct/qt5ct.conf qt6ct/qt6ct.conf; do
    cmp "$ROOT/profiles/personal/$file" "$stage/$file"
done
cmp "$ROOT/config/noctalia/arch-desktop.toml" "$stage/noctalia/arch-desktop.toml"
[[ ! -e $stage/umbriel ]]
python3 - "$stage" <<'PY'
import pathlib
import sys
import tomllib
p = pathlib.Path(sys.argv[1])
c = tomllib.loads((p / 'noctalia/config.toml').read_text())
assert 'position' in c['bar']['default']
assert c['bar']['default']['shadow'] is True
bar = c['bar']['default']
assert bar['margin_edge'] == bar['margin_ends'] == bar['widget_spacing'] == 10
assert bar['background_opacity'] == 0.94 and bar['radius'] == 0
assert 'background_opacity 0.94' in (p / 'kitty/kitty.conf').read_text().splitlines()
assert c['wallpaper']['directory'] == '~/Pictures/Wallpapers'
assert c['wallpaper']['default']['path'] == '~/Pictures/Wallpapers/nord/astronaut.png'
assert c['wallpaper']['transition'] == ['fade']
assert c['wallpaper']['transition_duration'] == 800
assert c['wallpaper']['fill_mode'] == 'crop'
assert c['wallpaper']['automation']['enabled'] is False
assert c['theme']['builtin'] == 'Nord' and c['theme']['mode'] == 'dark'
assert c['shell']['greeter_sync']['auto_sync'] is True
assert len(c['wallpaper']['favorite']) == 6
assert len({f['path'] for f in c['wallpaper']['favorite']}) == 6
assert all(f['path'] != '~/Pictures/Wallpapers/default.png' for f in c['wallpaper']['favorite'])
assert c['wallpaper']['favorite'][0] == {'path': '~/Pictures/Wallpapers/nord/astronaut.png', 'theme_mode': 'dark', 'palette_source': 'builtin', 'builtin_palette': 'Nord'}
for toolkit in ('gtk-3.0', 'gtk-4.0'):
    settings = (p / toolkit / 'settings.ini').read_text()
    assert 'gtk-cursor-theme-name=Bibata-Modern-Classic' in settings
    assert 'gtk-cursor-theme-size=24' in settings
# Native quick-toggle prototype: clock anchor and clickable DND.
assert c['bar']['default']['center'] == ['caffeine', 'nightlight', 'notifications', 'clock_gap', 'clock']
assert 'notifications' not in c['bar']['default']['end']
assert c['widget']['clock']['anchor'] is True
assert c['widget']['clock']['format'] == '{:%A, %B %-d · %-I:%M %p}'
assert c['widget']['clock_gap'] == {'type': 'spacer', 'length': 12, 'expand': False}
assert (p / 'xdg-terminals.list').read_text() == 'kitty.desktop\n'
assert c['widget']['notifications']['actions']['left'] == 'notification-dnd-toggle'
assert c['widget']['notifications']['actions']['right'] == 'panel-toggle control-center notifications'
assert c['theme']['source'] == 'builtin'
assert c['theme']['sync_color_scheme'] is True
assert c['theme']['templates']['enable_builtin_templates'] is True
assert {'gtk3', 'gtk4', 'qt', 'kitty', 'btop'} <= set(c['theme']['templates']['builtin_ids'])
assert not (p / 'kitty/themes/noctalia.conf').exists()
assert 'include themes/noctalia.conf' not in (p / 'kitty/kitty.conf').read_text().splitlines()
assert c['lockscreen']['enabled'] and c['lockscreen']['lock_before_suspend']
assert c['idle']['behavior']['lock']['enabled']
assert c['shell']['polkit_agent']
assert type(c['shell']['animation']['enabled']) is bool
assert type(c['shell']['animation']['speed']) is float and c['shell']['animation']['speed'] > 0
assert c['lockscreen_widgets']['widget_order'] == []
assert 'widget' not in c['lockscreen_widgets']
assert not c['lockscreen_widgets']['enabled']
assert 'eDP-1' not in (p / 'noctalia/config.toml').read_text()
PY
printf 'PASS: desktop profile staging and portable configuration\n'
