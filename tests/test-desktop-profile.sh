#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
stage=$(bash "$ROOT/scripts/stage-desktop-profile.sh")
trap 'rm -rf -- "$stage"' EXIT
for file in gtk-3.0/settings.ini gtk-4.0/settings.ini qt5ct/qt5ct.conf qt6ct/qt6ct.conf; do
    cmp "$ROOT/profiles/personal/$file" "$stage/$file"
done
for module in integration applications services; do
    cmp "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/$module.lua" "$stage/hypr/arch-desktop/$module.lua"
done
hypr=$ROOT/dotfiles/hypr/.config/hypr
for file in hyprland.lua personal/{animations,appearance,environment,input,keybindings,layout,monitors,rules,wallpaper_sync,workspaces}.lua; do
    cmp "$hypr/$file" "$stage/hypr/$file"
done
[[ $(find "$stage/hypr" -type f | wc -l) -eq 14 ]]
cmp "$ROOT/config/noctalia/arch-desktop.toml" "$stage/noctalia/arch-desktop.toml"
[[ ! -e $stage/hypr/noctalia.lua && ! -e $stage/hypr/local.lua ]]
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
env = (p / 'hypr/personal/environment.lua').read_text()
assert 'hl.env("XCURSOR_THEME", "Bibata-Modern-Classic")' in env
assert 'hl.env("XCURSOR_SIZE", "24")' in env
assert 'enable_hyprcursor = false' in env and 'sync_gsettings_theme = true' in env
assert env.count('if /usr/bin/protonvpn-app;') == 1
assert '[ -x /usr/bin/protonvpn-app ]' in env
assert env.index('dbus-update-activation-environment') < env.index('gdbus call') < env.index('if /usr/bin/protonvpn-app;')
assert env.count('hl.on("hyprland.start"') == 2
assert 'systemctl --user start archcrafted-fcitx5.service' in env
assert 'systemctl --user stop archcrafted-fcitx5.service' in env
assert 'hl.env("GTK_IM_MODULE"' not in env and 'hl.env("QT_IM_MODULE"' not in env
assert 'hl.on("hyprland.start"' in env
assert all('protonvpn-app' not in (p / f'hypr/arch-desktop/{module}.lua').read_text() for module in ('integration', 'applications', 'services'))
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
assert {'gtk3', 'gtk4', 'hyprland', 'qt', 'kitty', 'btop'} <= set(c['theme']['templates']['builtin_ids'])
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
assert 'epic-mouse-v1' not in (p / 'hypr/personal/input.lua').read_text()
assert 'ecosystem = { no_update_news = true }' in (p / 'hypr/arch-desktop/integration.lua').read_text()
# Noctalia owns the desktop background; avoid mascot/splash flashes on hotplug.
layout = (p / 'hypr/personal/layout.lua').read_text()
assert 'disable_hyprland_logo   = true' in layout
assert 'disable_splash_rendering = true' in layout
assert 'background_color = "rgb(111111)"' in layout
assert 'force_default_wallpaper = -1' not in layout
# Regression: screenshot shortcut must not also trigger the scratchpad move.
import re
binds = (p / 'hypr/personal/keybindings.lua').read_text()
# Existing action/flag assertions compare the pre-description syntax. Strip
# only metadata, not any action or behavioral flag. The runtime keymap test
# separately checks actual descriptions on all registered bindings.
binds = re.sub(r', \{ description = "[^"]*"(?: \.\. i)? \}', '', binds)
binds = re.sub(r'\{ description = "[^"]*", ', '{ ', binds)
keys = re.findall(r'^\s*hl\.bind\(\s*(mainMod\s*\.\.\s*)?"([^"]+)"', binds, re.M)
normalized = [('SUPER' if mod else '') + key for mod, key in keys]
normalized = [re.sub(r'\s+', '', key).upper() for key in normalized]
# Shared modules load before personal overrides; keep help and the package browser.
entry = (p / 'hypr/hyprland.lua').read_text()
for module in ('integration', 'applications'):
    assert entry.index(f'require("arch-desktop.{module}")') < entry.index('require("personal.keybindings")')
shared = []
for module in ('integration', 'applications', 'services'):
    shared.extend(re.findall(r'hl\.bind\(\s*"([^"]+)"', (p / f'hypr/arch-desktop/{module}.lua').read_text()))
removed = re.findall(r'hl\.unbind\(\s*"([^"]+)"', binds)
retained = {'SUPER + K', 'SUPER + ALT + P'}
assert sorted(key for key in shared if key not in retained) == sorted(removed), 'other shared shortcuts must be explicitly retired'
assert all(shared.count(key) == 1 for key in retained)
assert binds.rindex('hl.unbind(') < binds.index('hl.bind(')
assert len(normalized) == len(set(normalized)), 'duplicate personal shortcuts'
# Audit all registered chords, including the 30 generated numeric workspace
# bindings. Modifier ordering and keysym case must not hide duplicates.
def canonical_chord(chord):
    parts = [part.strip().upper() for part in chord.split('+')]
    assert all(parts), chord
    mods, key = parts[:-1], parts[-1]
    assert len(mods) == len(set(mods)), chord
    assert set(mods) <= {'SUPER', 'CTRL', 'ALT', 'SHIFT'}, chord
    return '+'.join(sorted(mods) + [key])

expanded = []
for line in binds.splitlines():
    if not line.lstrip().startswith('hl.bind('):
        continue
    match = re.match(r'\s*hl\.bind\(\s*(mainMod\s*\.\.\s*)?"([^"]+)"(\s*\.\.\s*key)?\s*,', line)
    assert match, f'unrecognized binding expression: {line}'
    prefix, chord, loop_key = match.groups()
    chord = ('SUPER' if prefix else '') + chord
    if loop_key:
        assert 'for i = 1, 10 do' in binds and 'local key = i % 10' in binds
        expanded.extend(canonical_chord(chord + str(i % 10)) for i in range(1, 11))
    else:
        expanded.append(canonical_chord(chord))
from collections import Counter
collisions = [key for key, count in Counter(expanded).items() if count > 1]
assert not collisions, f'duplicate expanded personal shortcuts: {collisions}'
for digit in range(10):
    for modifiers in ('SUPER', 'SUPER+SHIFT', 'SUPER+SHIFT+ALT'):
        assert canonical_chord(f'{modifiers}+{digit}') in expanded
# Shared bindings except help and the package browser are removed; audit the final
# effective set as well, using the same modifier normalization.
shared_keys = [canonical_chord(key) for key in shared]
assert len(shared_keys) == len(set(shared_keys)), 'duplicate shared shortcuts'
retained_keys = {canonical_chord(key) for key in retained}
assert set(shared_keys) - retained_keys == {canonical_chord(key) for key in removed}
assert not retained_keys.intersection(expanded), 'duplicate retained shared shortcut'
for key in ('SUPER+ALT+L',
            'SUPER+CTRL+COMMA', 'SUPER+SHIFT+ALT+COMMA'):
    assert canonical_chord(key) not in expanded, f'deferred binding active: {key}'
# Phase 2.2c.1: monitor-only bindings; exact dispatchers and all ten chords.
monitor_actions = {
    'CTRL+ALT+TAB': 'hl.dsp.focus({ monitor = "+1" })',
    'CTRL+ALT+SHIFT+TAB': 'hl.dsp.focus({ monitor = "-1" })',
}
for direction, short in zip(('LEFT', 'RIGHT', 'UP', 'DOWN'), 'lrud'):
    monitor_actions[f'SUPER+CTRL+SHIFT+{direction}'] = f'hl.dsp.window.move({{ monitor = "{short}", follow = true }})'
    monitor_actions[f'SUPER+ALT+SHIFT+{direction}'] = f'hl.dsp.workspace.move({{ monitor = "{short}" }})'
for key, action in monitor_actions.items():
    assert expanded.count(canonical_chord(key)) == 1, key
    assert any(key == re.sub(r'\s+', '', ('SUPER' if m.group(1) else '') + m.group(2)).upper()
               and action in line for line in binds.splitlines()
               if (m := re.match(r'hl\.bind\(\s*(mainMod\s*\.\.\s*)?"([^"]+)"', line))), f'wrong monitor action for {key}'
for key in ('SUPER+CTRL+Z', 'SUPER+CTRL+ALT+Z', 'SUPER+SLASH', 'SUPER+ALT+SLASH'):
    assert expanded.count(canonical_chord(key)) == 1, key
print(f'PASS: {len(expanded)} expanded personal chords; no modifier-order collisions')

essential = {
    'SUPER+M': '.local/bin/archcrafted-menu',
    'SUPER+SPACE': 'noctalia msg panel-toggle launcher',
    'SUPER+ESCAPE': 'noctalia msg panel-toggle session',
    'SUPER+CTRL+L': 'noctalia msg session lock',
    'SUPER+RETURN': 'kitty',
    'SUPER+SHIFT+RETURN': 'brave',
    'SUPER+B': 'archcrafted-bookmarks.py',
    'SUPER+SHIFT+B': 'brave',
    'SUPER+SHIFT+ALT+B': 'brave --incognito',
    'SUPER+SHIFT+F': 'xdg-open',
    'SUPER+SHIFT+N': 'kitty nvim',
    'SUPER+SHIFT+R': 'gtk-launch rstudio',
    'SUPER+SHIFT+P': 'gtk-launch positron',
    'SUPER+SHIFT+K': 'gtk-launch zettlr',
    'SUPER+SHIFT+Z': 'gtk-launch zotero',
    'SUPER+W': 'hl.dsp.window.close()',
    'SUPER+Q': 'hl.dsp.window.close()',
    'SUPER+T': 'function()',
}
for key, action in essential.items():
    assert normalized.count(key) == 1, f'missing or duplicate {key}'
    assert any(key == re.sub(r'\s+', '', m.group(1)).upper() and action in line
               for line in binds.splitlines()
               if (m := re.match(r'hl\.bind\("([^"]+)"', line))), f'wrong action for {key}'
for key in ('SUPER+E', 'SUPER+R'):
    assert key not in normalized, f'old shortcut remains: {key}'
# Phase 2.3: verify each panel opens without changing hardware state.
panels = {
    'SUPER+CTRL+A': 'audio',
    'SUPER+CTRL+B': 'bluetooth',
    'SUPER+CTRL+N': 'network',
    'SUPER+CTRL+D': 'monitor',
    'SUPER+CTRL+P': 'power',
    'SUPER+CTRL+ALT+D': 'calendar',
    'SUPER+CTRL+O': '',
    'SUPER+CTRL+H': 'system',
}
for key, tab in panels.items():
    assert normalized.count(key) == 1, f'missing or duplicate {key}'
    command = "noctalia msg panel-toggle control-center" + (" " + tab if tab else "")
    assert any(key == re.sub(r'\s+', '', m.group(1)).upper()
               and f'hl.dsp.exec_cmd("{command}")' in line
               for line in binds.splitlines()
               if (m := re.match(r'hl\.bind\("([^"]+)"', line))), f'wrong panel for {key}'

# Phase 2.4: single focused-app clipboard dispatch, terminal-safe mapping.
for key in ('A', 'C', 'X', 'V'):
    assert normalized.count('SUPER+' + key) == 1
    assert f'hl.bind("SUPER + {key}", clipboard_shortcut("{key}"))' in binds
assert normalized.count('SUPER+CTRL+V') == 1
assert 'hl.bind("SUPER + CTRL + V", hl.dsp.exec_cmd("noctalia msg panel-toggle clipboard"))' in binds
assert 'local window = hl.get_active_window()' in binds
assert 'class == "kitty" or class == "org.kovidgoyal.kitty"' in binds
assert 'hl.env("TERMINAL", "kitty")' in (p / 'hypr/arch-desktop/integration.lua').read_text()
assert 'scale    = 1' in (p / 'hypr/personal/monitors.lua').read_text()
assert 'zoom_factor = 1' in (p / 'hypr/personal/appearance.lua').read_text()
kitty = (p / 'kitty/kitty.conf').read_text().splitlines()
assert c['shell']['font_family'] == 'Maple Mono NF'
assert 'font_family Maple Mono NF' in kitty
assert 'disable_ligatures never' in kitty
assert 'if not window then return end' in binds
assert 'if terminal and (key == "A" or key == "X") then return end' in binds
assert 'terminal and "CTRL + SHIFT" or "CTRL"' in binds
assert 'hl.dispatch(hl.dsp.send_shortcut({ mods = mods, key = key }))' in binds
assert c['shell']['clipboard_enabled'] is True

# Phase 2.5: verify exact Noctalia commands, lock behavior and repeat flags.
media = {
    'XF86AudioRaiseVolume': ('volume-up 5%', True),
    'XF86AudioLowerVolume': ('volume-down 5%', True),
    'ALT + XF86AudioRaiseVolume': ('volume-up 1%', True),
    'ALT + XF86AudioLowerVolume': ('volume-down 1%', True),
    'XF86AudioMute': ('volume-mute', False),
    'XF86AudioMicMute': ('mic-mute', False),
    'XF86MonBrightnessUp': ('brightness-up current 5%', True),
    'XF86MonBrightnessDown': ('brightness-down current 5%', True),
    'ALT + XF86MonBrightnessUp': ('brightness-up current 1%', True),
    'ALT + XF86MonBrightnessDown': ('brightness-down current 1%', True),
    'SHIFT + XF86MonBrightnessUp': ('brightness-set current 100%', False),
    'SHIFT + XF86MonBrightnessDown': ('brightness-set current 5%', False),
    'XF86AudioNext': ('media next', False),
    'XF86AudioPause': ('media pause', False),
    'XF86AudioPlay': ('media toggle', False),
    'XF86AudioPrev': ('media previous', False),
    'ALT + XF86AudioPlay': ('media next', False),
    'ALT + SHIFT + XF86AudioPlay': ('media previous', False),
    'SHIFT + XF86AudioPlay': ('media next-player', False),
}
for key, (command, repeat) in media.items():
    canonical = re.sub(r'\s+', '', key).upper()
    assert normalized.count(canonical) == 1, f'missing or duplicate {key}'
    flags = 'locked = true, repeating = true' if repeat else 'locked = true'
    assert f'hl.bind("{key}", hl.dsp.exec_cmd("noctalia msg {command}"), {{ {flags} }})' in binds, key
assert not re.search(r'\b(?:brightnessctl|playerctl|wpctl)\b', binds)

# Phase 2.2a: check new native dispatchers and preserve existing controls.
window_actions = {
    'SUPER+F': 'hl.dsp.window.fullscreen({ mode = "fullscreen"',
    'SUPER+CTRL+F': 'hl.dsp.window.fullscreen_state({ internal = 0, client = 2',
    'ALT+TAB': 'hl.dsp.window.cycle_next({ next = true })',
    'ALT+SHIFT+TAB': 'hl.dsp.window.cycle_next({ next = false })',
    'SUPER+TAB': 'workspace = "m+1"',
    'SUPER+SHIFT+TAB': 'workspace = "m-1"',
    'SUPER+CTRL+TAB': 'workspace = "previous_per_monitor"',
    'SUPER+MOUSE_DOWN': 'workspace = "m+1"',
    'SUPER+MOUSE_UP': 'workspace = "m-1"',
}
for direction in ('left', 'right', 'up', 'down'):
    window_actions['SUPER+' + direction.upper()] = f'hl.dsp.focus({{ direction = "{direction}" }})'
    window_actions['SUPER+SHIFT+' + direction.upper()] = f'hl.dsp.window.swap({{ direction = "{direction}" }})'
for key, action in window_actions.items():
    assert normalized.count(key) == 1, f'missing or duplicate {key}'
    assert any(key == re.sub(r'\s+', '', ('SUPER' if m.group(1) else '') + m.group(2)).upper()
               and action in line for line in binds.splitlines()
               if (m := re.match(r'hl\.bind\(\s*(mainMod\s*\.\.\s*)?"([^"]+)"', line))), f'wrong action for {key}'
assert 'for i = 1, 10 do' in binds and 'local key = i % 10' in binds
for modifiers, action in ((' + ', 'hl.dsp.focus({ workspace = i })'),
                          (' + SHIFT + ', 'move_and_follow_workspace(i)'),
                          (' + SHIFT + ALT + ', 'hl.dsp.window.move({ workspace = i, follow = false })')):
    assert f'hl.bind(mainMod .. "{modifiers}" .. key, {action})' in binds
# Phase 2.2b: verify exact dispatcher arguments and reserve old scratchpad chord.
assert 'SUPER+SHIFT+S' not in normalized
batch = {
    'SUPER+S': 'hl.dsp.workspace.toggle_special("magic")',
    'SUPER+ALT+S': 'hl.dsp.window.move({ workspace = "special:magic", follow = false })',
    'SUPER+G': 'hl.dsp.group.toggle()',
    'SUPER+ALT+G': 'hl.dsp.window.move({ out_of_group = true })',
    'SUPER+ALT+TAB': 'hl.dsp.group.next()',
    'SUPER+ALT+SHIFT+TAB': 'hl.dsp.group.prev()',
    'SUPER+ALT+MOUSE_DOWN': 'hl.dsp.group.next()',
    'SUPER+ALT+MOUSE_UP': 'hl.dsp.group.prev()',
    'SUPER+CTRL+LEFT': 'hl.dsp.group.prev()',
    'SUPER+CTRL+RIGHT': 'hl.dsp.group.next()',
}
for i in range(1, 6):
    batch[f'SUPER+ALT+{i}'] = f'hl.dsp.group.active({{ index = {i} }})'
for direction in ('left', 'right', 'up', 'down'):
    batch['SUPER+ALT+' + direction.upper()] = f'hl.dsp.window.move({{ into_group = "{direction}" }})'
for mod, step in (('', 50), ('ALT+', 10), ('CTRL+', 100)):
    for key, x in (('MINUS', step), ('EQUAL', -step)):
        batch[f'SUPER+{mod}{key}'] = f'hl.dsp.window.resize({{ x = {x}, y = 0, relative = true }})'
for key, y in (('MINUS', -50), ('EQUAL', 50)):
    batch[f'SUPER+SHIFT+{key}'] = f'hl.dsp.window.resize({{ x = 0, y = {y}, relative = true }})'
for key, action in batch.items():
    assert normalized.count(key) == 1, f'missing or duplicate {key}'
    assert any(key == re.sub(r'\s+', '', ('SUPER' if m.group(1) else '') + m.group(2)).upper()
               and action in line for line in binds.splitlines()
               if (m := re.match(r'hl\.bind\(\s*(mainMod\s*\.\.\s*)?"([^"]+)"', line))), f'wrong action for {key}'
# Phase 2.6: all capture and notification actions use documented Noctalia IPC.
capture_notifications = {
    'Print': 'screenshot-region --annotate',
    'SHIFT + Print': 'screenshot-fullscreen',
    'CTRL + Print': 'screenshot-window --annotate',
    'SUPER + CTRL + ALT + C': 'screenshot-region --annotate',
    'SUPER + CTRL + C': 'screenshot-annotate',
    'SUPER + Print': 'color-pick',
    'SUPER + comma': 'panel-toggle control-center notifications',
    'SUPER + SHIFT + comma': 'notification-clear-active',
    'SUPER + CTRL + ALT + comma': 'notification-dnd-toggle',
}
for key, command in capture_notifications.items():
    canonical = re.sub(r'\s+', '', key).upper()
    assert normalized.count(canonical) == 1, f'missing or duplicate {key}'
    # Do not expose screen capture or notification history on the lock screen.
    assert f'hl.bind("{key}", hl.dsp.exec_cmd("noctalia msg {command}"))' in binds, key
assert 'notification-clear-history' not in binds
for key in ('SUPER+CTRL+COMMA', 'SUPER+ALT+COMMA', 'SUPER+SHIFT+ALT+COMMA', 'SUPER+CTRL+PRINT', 'ALT+SHIFT+D'):
    assert key not in normalized, f'deferred or retired shortcut unexpectedly assigned: {key}'
# Keep the physical Calculator key on Noctalia.
assert normalized.count('SUPER+SHIFT+Q') == 1
assert 'hl.bind("SUPER + SHIFT + Q", hl.dsp.exec_cmd("gnome-calculator"))' in binds
optional = {
    'XF86Calculator': 'panel-toggle launcher /calc',
    'SUPER + SHIFT + T': 'panel-toggle control-center system',
}
for key, command in optional.items():
    assert normalized.count(re.sub(r'\s+', '', key).upper()) == 1
    assert f'hl.bind("{key}", hl.dsp.exec_cmd("noctalia msg {command}"))' in binds
# Phase 2.7: only appearance settings are changed; no layout/monitor dispatch.
assert '-- hl.bind("SUPER + CTRL + comma", hl.dsp.exec_cmd("noctalia msg notification-invoke-latest"))' in binds
appearance = {
    'SUPER + CTRL + T': 'settings-open theme',
    'SUPER + CTRL + W': 'panel-toggle wallpaper',
    'SUPER + SHIFT + Space': 'bar-toggle',
    'SUPER + CTRL + I': 'caffeine-toggle',
}
for key, command in appearance.items():
    assert normalized.count(re.sub(r'\s+', '', key).upper()) == 1
    assert f'hl.bind("{key}", hl.dsp.exec_cmd("noctalia msg {command}"))' in binds
for key in ('SUPER+BACKSPACE', 'SUPER+SHIFT+BACKSPACE', 'SUPER+CTRL+ALT+F'):
    assert normalized.count(key) == 1
assert 'hl.dsp.window.tag({ tag = "arch-desktop-translucent" })' in binds
assert 'match = { tag = "arch-desktop-translucent" }, opacity = "0.85 override"' in binds
phase27 = binds.split('-- Phase 2.7:', 1)[1]
assert 'hl.get_config("general.gaps_in")' in phase27
assert 'hl.get_config("general.gaps_out")' in phase27
assert 'hl.config({ general = saved_gaps })' in phase27
assert 'gaps_in = 0, gaps_out = 0' in phase27
assert 'noctalia msg bar-hide' in phase27 and 'noctalia msg bar-show' in phase27
assert 'layout =' not in phase27 and 'hl.workspace_rule' not in phase27
PY
if command -v luac >/dev/null 2>&1; then
    while IFS= read -r -d '' file; do
        luac -p "$file"
    done < <(find "$stage/hypr" -type f -name '*.lua' -print0)
else
    printf 'SKIP: luac not installed\n'
fi
if command -v lua >/dev/null 2>&1; then
    lua "$ROOT/tests/test-appearance.lua" "$stage/hypr"
    lua "$ROOT/tests/test-laptop-lid.lua" "$stage/hypr/personal/monitors.lua"
    lua "$ROOT/tests/test-workspaces.lua" "$stage/hypr/personal/workspaces.lua"
    lua "$ROOT/tests/test-screen-controls.lua" "$stage/hypr/personal/keybindings.lua" "$stage/hypr/personal/monitors.lua"
    lua "$ROOT/tests/test-window-animations.lua" "$stage/hypr/personal/keybindings.lua" "$stage/hypr/personal/animations.lua"
    lua "$ROOT/tests/test-terminal-clipboard.lua" "$stage/hypr/personal/keybindings.lua"
    lua "$ROOT/tests/test-keybind-cheatsheet.lua" "$stage/hypr"
elif command -v texlua >/dev/null 2>&1; then
    texlua "$ROOT/tests/test-appearance.lua" "$stage/hypr"
    texlua "$ROOT/tests/test-laptop-lid.lua" "$stage/hypr/personal/monitors.lua"
    texlua "$ROOT/tests/test-workspaces.lua" "$stage/hypr/personal/workspaces.lua"
    texlua "$ROOT/tests/test-screen-controls.lua" "$stage/hypr/personal/keybindings.lua" "$stage/hypr/personal/monitors.lua"
    texlua "$ROOT/tests/test-window-animations.lua" "$stage/hypr/personal/keybindings.lua" "$stage/hypr/personal/animations.lua"
    texlua "$ROOT/tests/test-terminal-clipboard.lua" "$stage/hypr/personal/keybindings.lua"
    texlua "$ROOT/tests/test-keybind-cheatsheet.lua" "$stage/hypr"
else
    printf 'SKIP: Lua interpreter not installed (mocked laptop lid test)\n'
fi
printf 'PASS: desktop profile staging and portable configuration\n'
