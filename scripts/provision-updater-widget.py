#!/usr/bin/env python3
"""Seed the Noctalia plugin layout during a fresh full installation only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tomllib

from desktop_preferences import dump_toml
from desktop_prompt import safe_path, read_file, atomic_file
from updater_widget_defaults import PLUGIN, SETTINGS
from cheatsheet_categories import CATEGORY_FILE, category_index

WORLD = 'noctalia/world_clock'
CHEATSHEET = 'kenn/keybind-cheatsheet'
CHEATSHEET_SETTINGS = {
    'hyprland_parser': 'lua',
    'hyprland_lua_config': '~/' + CATEGORY_FILE,
}
TAILSCALE = 'davemhammer/tailscale'
HASS = 'pozzoo/hassio'
TIMER = 'archcrafted-repository-check.timer'
CONFIG = '.config/noctalia/config.toml'
STATE = '.local/state/noctalia/settings.toml'
CHEATSHEET_HELPER = '.local/share/archcrafted/cheatsheet-first-login.py'
CHEATSHEET_PENDING = '.local/share/archcrafted/cheatsheet-first-login.lua'
WORLD_ZONES = '.local/state/noctalia/plugins/data/noctalia/world_clock/zones.json'
PERSONAL_ZONES = [{'id': 'Asia/Kolkata', 'label': '', 'on_bar': True}]
CENTER = ['caffeine', 'nightlight', 'notifications', 'clock_gap', 'clock',
          'clock_gap', 'weather', WORLD + ':bar', PLUGIN + ':widget']
END = ['tray', TAILSCALE + ':status', HASS + ':status', 'network', 'bluetooth',
       'volume', 'brightness', 'battery', 'session']


def seed(home, profile, validate):
    if profile not in ('personal', 'vanilla'):
        raise ValueError('Unknown desktop profile.')
    config = safe_path(home, CONFIG)
    # The combined installer runs before first graphical login. Never overwrite
    # GUI settings, existing plugin state, or a live user's plugin choices.
    if read_file(safe_path(home, STATE)) is not None:
        raise ValueError('Existing Noctalia GUI settings; use manual widget setup instead.')
    old = read_file(config)
    data = tomllib.loads(old[0].decode()) if old else {}
    if any(key in data for key in ('include', 'plugins', 'plugin_settings')):
        raise ValueError('Existing Noctalia plugin/include configuration; review manually.')
    if profile == 'vanilla' and old is not None:
        raise ValueError('Existing vanilla Noctalia configuration; review manually.')
    widgets = data.setdefault('widget', {})
    bar = data.setdefault('bar', {}).setdefault('default', {})
    if profile == 'personal':
        # The personal profile has already been applied. Respect captured
        # starter layouts, but place the requested group immediately after clock.
        center = bar.get('center', CENTER[:5])
        end = bar.get('end', [END[0], *END[3:]])
        if any(not isinstance(lane, list) or not all(isinstance(x, str) for x in lane)
               for lane in (center, end)):
            raise ValueError('Unsupported personal bar layout; review manually.')
        additions = CENTER[6:]
        center = [item for item in center if item not in additions]
        if 'clock' not in center:
            center.append('clock')
        at = center.index('clock') + 1
        if at == len(center) or center[at] != 'clock_gap':
            center.insert(at, 'clock_gap')
        widgets.setdefault('clock_gap', {'type': 'spacer', 'length': 12, 'expand': False})
        center[at + 1:at + 1] = additions
        side = END[1:3]
        end = [item for item in end if item not in side]
        at = end.index('tray') + 1 if 'tray' in end else 0
        end[at:at] = side
        bar['center'], bar['end'] = center, end
    else:
        bar['center'] = ['clock', 'weather', WORLD + ':bar', PLUGIN + ':widget']
    widgets.setdefault('weather', {}).setdefault('peek', True)
    data['plugins'] = {
        'enabled': [PLUGIN, WORLD, CHEATSHEET] + ([TAILSCALE, HASS] if profile == 'personal' else []),
        'auto_update': 'none',  # Explicit plugin updates after reviewing upstream changes.
    }
    # Native declarative plugin configuration; no credentials, custom source,
    # background upgrade command, or Polkit policy is added.
    data['plugin_settings'] = {
        PLUGIN: {**SETTINGS, 'ignore_packages': []},
        CHEATSHEET: CHEATSHEET_SETTINGS.copy(),
    }
    # The plugin gets keys and descriptions from hyprctl; only its optional
    # category scan needs a file. Avoid recursively scanning all Hyprland Lua
    # modules in one CPU-budget-limited Noctalia callback (upstream #1263).
    categories = safe_path(home, CATEGORY_FILE)
    old_categories = read_file(categories)
    category_entry = (category_index(profile), 0o600)
    if old_categories is not None and old_categories != category_entry:
        raise ValueError('Existing cheatsheet category file; review manually.')
    # Stage a one-time runtime activation plus a recovery copy of the compact
    # category metadata. No checkout is needed after installation.
    first_login = [
        (safe_path(home, CHEATSHEET_HELPER),
         (Path(__file__).with_name('cheatsheet-first-login.py').read_bytes(), 0o600)),
        (safe_path(home, CHEATSHEET_PENDING), category_entry),
    ]
    first_login_old = {path: read_file(path) for path, _ in first_login}
    for path, contents in first_login:
        if first_login_old[path] not in (None, contents):
            raise ValueError('Existing cheatsheet first-login file; review manually.')
    # The shell format works with both older and newer World Clock revisions.
    # Keep the independent bar clock widget settings unchanged.
    data.setdefault('shell', {})['time_format'] = '{:%I:%M %p}'
    # Seed the personal timezone list only before first use.
    zones = safe_path(home, WORLD_ZONES) if profile == 'personal' else None
    seed_zones = zones is not None and read_file(zones) is None
    zones_entry = ((json.dumps(PERSONAL_ZONES) + '\n').encode(), 0o600)
    entry = (dump_toml(data), 0o600)
    if read_file(config) != old:
        raise ValueError('Noctalia configuration changed during setup.')
    try:
        if read_file(categories) != old_categories:
            raise ValueError('Cheatsheet categories changed during setup.')
        if old_categories is None:
            atomic_file(categories, category_entry)
        for path, contents in first_login:
            if read_file(path) != first_login_old[path]:
                raise ValueError('Cheatsheet first-login file changed during setup.')
            if first_login_old[path] is None:
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                atomic_file(path, contents)
        atomic_file(config, entry)
        validate()
        if seed_zones:
            zones.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if read_file(zones) is not None:
                raise ValueError('World Clock data changed during setup.')
            atomic_file(zones, zones_entry)
    except BaseException:
        if read_file(config) == entry:
            atomic_file(config, old)
        for path, contents in reversed(first_login):
            if first_login_old[path] is None and read_file(path) == contents:
                atomic_file(path, None)
        if old_categories is None and read_file(categories) == category_entry:
            atomic_file(categories, None)
        raise


def native_validate():
    subprocess.run(['noctalia', 'config', 'validate'], check=True, timeout=30)


def enable_timer(run=subprocess.run):
    run(['systemctl', '--user', 'daemon-reload'], check=True, timeout=30)
    run(['systemctl', '--user', 'enable', '--now', TIMER], check=True, timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=('personal', 'vanilla'))
    args = parser.parse_args()
    home = Path.home()
    if (os.getuid() == 0 or not home.is_dir() or home.is_symlink()
            or any(os.environ.get(v) for v in ('WAYLAND_DISPLAY', 'DISPLAY', 'SSH_CONNECTION',
                    'HYPRLAND_INSTANCE_SIGNATURE', 'NOCTALIA_CONFIG_HOME', 'NOCTALIA_STATE_HOME'))
            or os.environ.get('XDG_SESSION_TYPE', 'tty') != 'tty'
            or any(os.environ.get(v) and Path(os.environ[v]) != home / path for v, path in
                   (('XDG_CONFIG_HOME', '.config'), ('XDG_STATE_HOME', '.local/state')))):
        raise SystemExit('Fresh normal-user TTY installation only.')
    try:
        seed(home, args.profile, native_validate)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'Fresh widget configuration failed: {exc}') from exc
    print('Noctalia plugin defaults staged; first-login cheatsheet activation is pending.')
    try:
        enable_timer()
    except (OSError, subprocess.SubprocessError) as exc:
        print(f'WARNING: Repository timer setup incomplete: {exc}; enable it manually after login.')


if __name__ == '__main__':
    main()
