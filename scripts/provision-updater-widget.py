#!/usr/bin/env python3
"""Seed the Noctalia plugin layout during a fresh full installation only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tomllib

from desktop_preferences import dump_toml
from desktop_prompt import safe_path, read_file, atomic_file
from updater_widget_defaults import PLUGIN, SETTINGS
from cheatsheet_categories import CATEGORY_FILE, category_index
from noctalia_plugin_lock import CORE, LOCK, load_lock, prepare, source_config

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
WORLD_ZONES = '.local/state/noctalia/plugins/data/noctalia/world_clock/zones.json'
PERSONAL_ZONES = [{'id': 'Asia/Kolkata', 'label': '', 'on_bar': True}]
CENTER = ['caffeine', 'nightlight', 'notifications', 'clock_gap', 'clock',
          'clock_gap', 'weather', WORLD + ':bar', PLUGIN + ':widget']
END = ['tray', TAILSCALE + ':status', HASS + ':status', 'network', 'bluetooth',
       'volume', 'brightness', 'battery', 'session']


def seed(home, profile, validate, reviewed=None):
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
    reviewed_path, available = reviewed if reviewed else (None, ())
    enabled = list(CORE) if set(CORE) <= set(available) else []
    local_plugins = safe_path(home, '.local/share/noctalia/plugins')
    if local_plugins.exists() and (not local_plugins.is_dir() or any(local_plugins.iterdir())):
        raise ValueError('Existing local Noctalia plugin source; review manually.')
    # The integrations are available from a reviewed personal path source,
    # but each machine must opt in via Noctalia Settings.
    additions = ['weather'] + ([WORLD + ':bar', PLUGIN + ':widget'] if enabled else [])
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
        center = [item for item in center if item not in CENTER[6:]]
        if 'clock' not in center:
            center.append('clock')
        at = center.index('clock') + 1
        if at == len(center) or center[at] != 'clock_gap':
            center.insert(at, 'clock_gap')
        widgets.setdefault('clock_gap', {'type': 'spacer', 'length': 12, 'expand': False})
        center[at + 1:at + 1] = additions
        end = [item for item in end if item not in END[1:3]]
        bar['center'], bar['end'] = center, end
    else:
        bar['center'] = ['clock', *additions]
    # Do not retain stale plugin widget references from a captured starter.
    for lane in ('start', 'center', 'end'):
        if lane in bar:
            if not isinstance(bar[lane], list) or not all(isinstance(x, str) for x in bar[lane]):
                raise ValueError('Unsupported bar lane; review manually.')
            allowed_widgets = {WORLD + ':bar', PLUGIN + ':widget'} if enabled else set()
            bar[lane] = [item for item in bar[lane]
                         if '/' not in item or item in allowed_widgets]
    widgets.setdefault('weather', {}).setdefault('peek', True)
    data['plugins'] = {
        'enabled': enabled,
        'auto_update': 'none',
        'source': source_config(reviewed_path if enabled else None),
    }
    # Native declarative plugin configuration; no credentials, custom source,
    # background upgrade command, or Polkit policy is added.
    if enabled:
        data['plugin_settings'] = {
            PLUGIN: {**SETTINGS, 'ignore_packages': []},
            CHEATSHEET: CHEATSHEET_SETTINGS.copy(),
        }
    # The plugin gets keys and descriptions from hyprctl; only its optional
    # category scan needs a file. Avoid recursively scanning all Hyprland Lua
    # modules in one CPU-budget-limited Noctalia callback (upstream #1263).
    categories = safe_path(home, CATEGORY_FILE) if enabled else None
    old_categories = read_file(categories) if enabled else None
    category_entry = (category_index(profile), 0o600) if enabled else None
    if enabled and old_categories is not None and old_categories != category_entry:
        raise ValueError('Existing cheatsheet category file; review manually.')
    # The shell format works with both older and newer World Clock revisions.
    # Keep the independent bar clock widget settings unchanged.
    data.setdefault('shell', {})['time_format'] = '{:%I:%M %p}'
    # Seed the personal timezone list only before first use.
    zones = safe_path(home, WORLD_ZONES) if profile == 'personal' and enabled else None
    seed_zones = zones is not None and read_file(zones) is None
    zones_entry = ((json.dumps(PERSONAL_ZONES) + '\n').encode(), 0o600)
    entry = (dump_toml(data), 0o600)
    if read_file(config) != old:
        raise ValueError('Noctalia configuration changed during setup.')
    try:
        if enabled:
            if read_file(categories) != old_categories:
                raise ValueError('Cheatsheet categories changed during setup.')
            if old_categories is None:
                atomic_file(categories, category_entry)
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
        if enabled and old_categories is None and read_file(categories) == category_entry:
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
                    'HYPRLAND_INSTANCE_SIGNATURE', 'NOCTALIA_CONFIG_HOME', 'NOCTALIA_STATE_HOME', 'NOCTALIA_DATA_HOME'))
            or os.environ.get('XDG_SESSION_TYPE', 'tty') != 'tty'
            or any(os.environ.get(v) and Path(os.environ[v]) != home / path for v, path in
                   (('XDG_CONFIG_HOME', '.config'), ('XDG_STATE_HOME', '.local/state'), ('XDG_DATA_HOME', '.local/share')))):
        raise SystemExit('Fresh normal-user TTY installation only.')
    reviewed = None
    if LOCK.exists() or LOCK.is_symlink():
        try:
            reviewed = prepare(home, load_lock(LOCK), args.profile)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError, tarfile.TarError) as exc:
            print(f'WARNING: Reviewed plugin source not available: {exc}. Using built-in bar.')
    else:
        print('WARNING: No reviewed Noctalia plugin lock; using built-in bar.')
    try:
        try:
            seed(home, args.profile, native_validate, reviewed)
        except subprocess.SubprocessError:
            if not reviewed:
                raise
            print('WARNING: Reviewed configuration did not validate; retrying built-in bar.')
            reviewed = None
            seed(home, args.profile, native_validate)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'Fresh widget configuration failed: {exc}') from exc
    if reviewed:
        print('Reviewed core Noctalia plugins staged from local path source; integrations are opt-in.')
    else:
        print('No third-party plugins enabled. Native updater remains available from a terminal.')
    try:
        enable_timer()
    except (OSError, subprocess.SubprocessError) as exc:
        print(f'WARNING: Repository timer setup incomplete: {exc}; enable it manually after login.')


if __name__ == '__main__':
    main()
