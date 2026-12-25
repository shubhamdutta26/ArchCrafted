#!/usr/bin/env python3
"""Apply editable application defaults without replacing unrelated user settings."""
import argparse
import configparser
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from desktop_prompt import atomic_file, locked_state, read_file, safe_path, write_changes

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = ROOT / 'config/defaults'
SECTION = 'Default Applications'
MIME = '.config/mimeapps.list'
LAUNCHER = '.local/share/applications/archcrafted-lazyvim.desktop'
ENV = '.config/environment.d/90-archcrafted-defaults.conf'
BTOP = '.config/btop/btop.conf'


def parse(data):
    parser = configparser.ConfigParser(interpolation=None, strict=False, delimiters=('=',))
    parser.optionxform = str
    parser.read_string(data.decode('utf-8'))
    return parser


def associations(data):
    parser = parse(data)
    return dict(parser[SECTION]) if parser.has_section(SECTION) else {}


def merge(data, wanted, replace=False):
    """Preserve all unrelated lines, comments, association lists and sections."""
    existing = associations(data)
    pending = {key: value for key, value in wanted.items()
               if key not in existing or (replace and existing[key] != value)}
    if not pending:
        return data
    lines = data.decode('utf-8').splitlines(keepends=True)
    if lines and not lines[-1].endswith('\n'):
        lines[-1] += '\n'
    inside = False
    found = False
    out = []
    for line in lines:
        header = re.fullmatch(r'\s*\[([^]]+)\]\s*', line)
        if header:
            if inside and pending:
                out.extend(f'{key}={value}\n' for key, value in pending.items())
                pending.clear()
            inside = header[1] == SECTION
            found |= inside
        if inside and not line.lstrip().startswith(('#', ';')) and '=' in line:
            key = line.split('=', 1)[0].strip()
            if key in wanted and key in existing and replace and existing[key] != wanted[key]:
                if key in pending:
                    out.append(f'{key}={pending.pop(key)}\n')
                continue
        out.append(line)
    if pending:
        if not found:
            out.extend(['\n' if out else '', f'[{SECTION}]\n'])
        out.extend(f'{key}={value}\n' for key, value in pending.items())
    result = ''.join(out).encode()
    updated = associations(result)
    for key, value in wanted.items():
        expected = value if replace or key not in existing else existing[key]
        if updated.get(key) != expected:
            raise ValueError(f'MIME merge verification failed: {key}')
    return result


def other_user_choices(home):
    """Respect user-level desktop-specific and legacy MIME preferences."""
    keys = set()
    for relative in ('.config', '.local/share/applications'):
        directory = home / relative
        if not directory.is_dir():
            continue
        for file in sorted(directory.glob('*mimeapps.list')):
            if file == home / MIME:
                continue
            data = read_file(file)
            if data:
                keys.update(associations(data[0]))
    return keys


def plan(home, mode):
    paths = {name: safe_path(home, name) for name in (MIME, LAUNCHER, ENV)}
    if mode == 'fresh':
        paths[BTOP] = safe_path(home, BTOP)
    old = {name: read_file(path) for name, path in paths.items()}
    wanted = associations((DEFAULTS / 'mimeapps.list').read_bytes())
    if not wanted:
        raise ValueError('No default applications configured.')
    for key, value in wanted.items():
        if not re.fullmatch(r'[a-zA-Z0-9.+_-]+/[a-zA-Z0-9.+_-]+', key):
            raise ValueError(f'Invalid MIME type: {key}')
        if not re.fullmatch(r'[a-zA-Z0-9._-]+\.desktop;', value):
            raise ValueError(f'Expected a single desktop ID: {value}')
    desktop_dirs = [home / '.local/share/applications']
    desktop_dirs += [Path(p) / 'applications' for p in
                     (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':') if p]
    new = old.copy()
    # Noctalia generates the actual palette on graphical login. Seed only
    # the selection for btop; its other settings remain upstream defaults.
    if mode == 'fresh' and old[BTOP] is None:
        new[BTOP] = ((DEFAULTS / 'btop.conf').read_bytes(), 0o600)
    launcher = (DEFAULTS / 'archcrafted-lazyvim.desktop').read_bytes()
    if 'archcrafted-lazyvim.desktop;' in wanted.values():
        if not all(shutil.which(cmd) for cmd in ('kitty', 'nvim')):
            raise ValueError('LazyVim launcher requires kitty and nvim.')
        if old[LAUNCHER] is not None and old[LAUNCHER][0] != launcher:
            raise ValueError('Existing modified LazyVim launcher; review manually.')
        new[LAUNCHER] = old[LAUNCHER] or (launcher, 0o644)
    protected = other_user_choices(home) if mode != 'fresh' else set()
    current = old[MIME] or (b'', 0o600)
    explicit = associations(current[0])
    selected = {}
    for key, value in wanted.items():
        if key in protected or (mode != 'fresh' and key in explicit):
            print(f'Keeping user preference: {key}')
            continue
        desktop = value[:-1]
        if desktop != 'archcrafted-lazyvim.desktop' and not any(
                (directory / desktop).is_file() for directory in desktop_dirs):
            if mode == 'fresh':
                raise ValueError(f'Missing desktop entry: {desktop}')
            print(f'Skipping unavailable application: {desktop}')
            continue
        selected[key] = value
        print(f'Default: {key} -> {desktop}')
    merged = merge(current[0], selected, replace=mode == 'fresh')
    if merged != current[0]:
        new[MIME] = (merged, current[1])
    if old[ENV] is None:
        new[ENV] = ((DEFAULTS / 'environment.conf').read_bytes(), 0o600)
    else:
        print('Keeping existing editor environment file.')
    return {name: (old[name], new[name]) for name in paths if old[name] != new[name]}, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--plan', action='store_true', help='Preview missing defaults (default).')
    group.add_argument('--apply', action='store_true', help='Fill missing user defaults only.')
    group.add_argument('--fresh', action='store_true', help='Installer only: set all managed defaults.')
    args = parser.parse_args()
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user, not sudo.')
    home = Path.home()
    for variable, standard in (('XDG_CONFIG_HOME', home / '.config'),
                               ('XDG_DATA_HOME', home / '.local/share'),
                               ('XDG_STATE_HOME', home / '.local/state')):
        if os.environ.get(variable) and Path(os.environ[variable]) != standard:
            raise SystemExit(f'Nonstandard {variable}; review defaults manually.')
    mode = 'fresh' if args.fresh else 'apply'
    if not (args.apply or args.fresh):
        changes, _ = plan(home, mode)
        print('Would update: ' + (', '.join(changes) or 'nothing'))
        return
    state = safe_path(home, '.local/state/arch-desktop')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with locked_state(home, state):
        changes, selected = plan(home, mode)
        if changes:
            backup = Path(tempfile.mkdtemp(prefix='default-apps-', dir=state))
            for name, (old, _) in changes.items():
                if old is None:
                    atomic_file(backup / (name + '.was-absent'), (b'', 0o600))
                else:
                    atomic_file(backup / name, (old[0], 0o600))
            write_changes(home, changes, backup)
            print(f'Previous configuration: {backup}')
        if (home / LAUNCHER).is_file():
            subprocess.run(['update-desktop-database', str(home / '.local/share/applications')], check=True)
        if args.fresh:
            for key, value in selected.items():
                actual = subprocess.check_output(['xdg-mime', 'query', 'default', key], text=True).strip()
                if actual != value[:-1]:
                    raise ValueError(f'Default verification failed for {key}: {actual!r}')
    print('Application defaults configured. Editor environment takes effect after login.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, configparser.Error, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc)) from exc
