#!/usr/bin/env python3
"""Opt-in settings for the existing Noctalia v5 Arch Updater plugin."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

PLUGIN = 'yuuto/arch-updater'
PREFIX = f'plugin_settings."{PLUGIN}".'
# Set terminal first; the custom update command never receives plugin ignore flags.
SETTINGS = {
    'update_mode': 'terminal',
    'flatpak_enabled': False,
    'rollback_auto_ignore': False,
    'aur_check_cmd': '"$HOME/.local/bin/archcrafted-checkupdates" --aur',
    'update_cmd': '"$HOME/.local/bin/archcrafted-update"',
    'aur_helper': 'custom',
    'auto_check_hours': 4,
    'notify_on_updates': True,
}
# Defaults from the reviewed Arch Updater 2.1.1 manifest. IPC can omit
# settings that have not yet been explicitly set in the GUI.
DEFAULTS = {
    'update_mode': 'terminal', 'flatpak_enabled': True,
    'rollback_auto_ignore': False, 'aur_check_cmd': '', 'update_cmd': '',
    'aur_helper': 'auto', 'auto_check_hours': 0, 'notify_on_updates': True,
    'ignore_packages': [],
}
WARNING = ('Clear any plugin-managed ignored packages first; the full ArchCrafted '
           'upgrade does not honor widget-only ignores. Do not use widget rollback '
           'or background update actions. Flatpak and unmanaged AUR maintenance '
           'remain separate. Close other updater/settings windows before applying.')


class MissingSetting(ValueError):
    pass


def ipc(*args):
    result = subprocess.run(['noctalia', 'msg', *args], capture_output=True,
                            text=True, timeout=15, check=False)
    output = result.stdout.strip()
    # The IPC server can return an error string rather than a nonzero CLI exit.
    if args[0] == 'config-get' and output == 'error: path not found: ' + args[1].replace('"', ''):
        raise MissingSetting(args[1])
    if result.returncode or output.startswith('error:') or (args[0] == 'config-set' and output != 'ok'):
        raise ValueError(f'Noctalia rejected {args[0]} {args[1]}: {result.stderr.strip() or result.stdout.strip()}')
    return output


def literal(value):
    # JSON's scalar syntax is also valid TOML for these values.
    return json.dumps(value, ensure_ascii=False)


def get_value(call, key, expected, *, allow_default=False):
    path = PREFIX + key if key != 'plugins.enabled' else key
    try:
        raw = call('config-get', path)
    except MissingSetting:
        if not allow_default or key not in DEFAULTS:
            raise
        return DEFAULTS[key]
    try:
        value = tomllib.loads('value = ' + raw)['value']
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f'Cannot read {key}; configure in the plugin settings UI.') from exc
    if type(value) is not type(expected):
        raise ValueError(f'Unexpected setting type for {key}; configure in the plugin settings UI.')
    return value


def configure(call=ipc, confirm=input):
    # Read every key before writing. Refuse unsupported plugin/IPC versions.
    if PLUGIN not in get_value(call, 'plugins.enabled', []):
        raise ValueError('Enable Arch Updater in Noctalia and add its widget first.')
    previous = {key: get_value(call, key, value, allow_default=True) for key, value in SETTINGS.items()}
    if get_value(call, 'ignore_packages', [], allow_default=True):
        raise ValueError('Clear configured ignored packages manually before integrating.')
    print(WARNING)
    for key, value in SETTINGS.items():
        print(f'{key}: {literal(previous[key])} -> {literal(value)}')
    if confirm('Apply these settings (and confirm panel ignore list is empty)? [y/N] ').lower() != 'y':
        print('No settings changed.')
        return False
    attempted = []
    try:
        for key, value in SETTINGS.items():
            if previous[key] == value:
                continue
            attempted.append(key)
            call('config-set', PREFIX + key, literal(value))
            if get_value(call, key, value) != value:
                raise ValueError(f'Noctalia did not retain {key}.')
    except (OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt):
        failed = []
        for key in reversed(attempted):
            try:
                # Do not overwrite a concurrent edit from another settings client.
                current = get_value(call, key, previous[key], allow_default=True)
                if current == previous[key]:
                    continue
                if current != SETTINGS[key]:
                    failed.append(key)
                    continue
                call('config-set', PREFIX + key, literal(previous[key]))
                if get_value(call, key, previous[key]) != previous[key]:
                    failed.append(key)
            except (OSError, ValueError, subprocess.SubprocessError):
                failed.append(key)
        if failed:
            print('Could not restore effective settings: ' + ', '.join(failed) + '. Review the previous values above in the UI.', file=sys.stderr)
        else:
            print('Previous effective settings restored (GUI overrides may remain).', file=sys.stderr)
        raise
    print('ArchCrafted commands configured. Use the widget Check button, then Update in a terminal.')
    return True


def prerequisites(home, root):
    for name in ('archcrafted-update', 'archcrafted-checkupdates'):
        path = home / '.local/bin' / name
        if not path.is_symlink() or path.resolve() != root / 'scripts' / (name + '.sh') or not os.access(path, os.X_OK):
            raise ValueError('Run bash install.sh --install-updater from this checkout first.')
    for name in ('noctalia', 'checkupdates'):
        if shutil.which(name) is None:
            raise ValueError(f'Missing {name}; install prerequisites first.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Apply settings via Noctalia IPC after confirmation (default: print plan).')
    args = parser.parse_args()
    if not args.apply:
        print(WARNING)
        for key, value in SETTINGS.items():
            print(f'{key} = {literal(value)}')
        return
    if os.getuid() == 0 or not sys.stdin.isatty():
        raise SystemExit('Run as your normal user in an interactive graphical session terminal.')
    try:
        prerequisites(Path.home(), Path(__file__).resolve().parents[1])
        configure()
    except (OSError, ValueError, subprocess.SubprocessError, EOFError, KeyboardInterrupt) as exc:
        raise SystemExit(f'Widget setup incomplete: {exc}') from exc


if __name__ == '__main__':
    main()
