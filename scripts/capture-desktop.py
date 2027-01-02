#!/usr/bin/env python3
"""Capture a reviewed subset of Noctalia settings."""
import argparse
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

from desktop_preferences import EXTRA, with_defaults, dump_toml
from desktop_prompt import atomic_file

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'profiles/personal'
# Explicit leaf allowlist: never export whole sections that may include commands,
# monitor names, plugin settings, credentials or application-specific state.
PORTABLE = {
    'bar.default': 'auto_hide background_opacity border_width capsule center end margin_edge margin_ends padding position radius reserve_space start thickness widget_spacing',
    'control_center': 'show_session_button show_shortcut_labels sidebar sidebar_section width',
    'theme': 'builtin mode shell_mode source sync_color_scheme',
    'theme.templates': 'builtin_ids community_ids enable_builtin_templates enable_community_templates',
    'widget.bluetooth': 'peek',
    'widget.clock': 'format tooltip_format anchor',
    'widget.clock_gap': 'length',
    'widget.network': 'peek',
    'widget.tray': 'drawer hidden',
    'shell': 'corner_radius_scale',
}
# Extend the explicit allowlist without discarding existing fields.
for section, defaults in EXTRA.items():
    PORTABLE[section] = ' '.join(dict.fromkeys(
        PORTABLE.get(section, '').split() + list(defaults)))



def directory(base, name):
    path = base / name
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f'Expected a regular directory: {path}')
    return path


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Expected a regular file: {path}')
    return path



def table(data, dotted):
    for key in dotted.split('.'):
        data = data.get(key, {})
        if not isinstance(data, dict):
            raise ValueError(f'Expected a TOML table: {dotted}')
    return data


def dump(data):
    return dump_toml(data, portable=True)


def capture_noctalia(destination, temporary):
    original = regular(destination).read_bytes()
    data = with_defaults(tomllib.loads(original.decode()))
    # Noctalia's native exporter merges user configuration and GUI overrides.
    # Keep its raw export in memory only; never print or save it.
    result = subprocess.run(['noctalia', 'config', 'export', '--credentials', 'omit'],
                            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    exported = tomllib.loads(result.stdout.decode())
    if not exported:
        raise ValueError('Noctalia export is empty; refusing to capture.')
    found = 0
    skipped = 0
    for section, fields in PORTABLE.items():
        source = table(exported, section)
        target = table(data, section)
        for key in fields.split():
            if key not in source:
                continue  # Preserve existing profile values for implicit settings.
            value = source[key]
            old = target.get(key)
            if key not in target:
                skipped += 1
                continue
            # Per-widget radius may explicitly inherit from the bar.
            if key == "capsule_radius" and section.startswith("widget."):
                if value == "auto" or (type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 80):
                    target[key] = value if value == "auto" else float(value)
                    found += 1
                else:
                    skipped += 1
                continue
            # An unexpected structured value may contain commands or paths.
            if (type(value) is not type(old) and not (type(old) is float and type(value) is int)) or (isinstance(value, list) and
                                               not all(isinstance(x, str) for x in value)):
                skipped += 1
                continue
            # Preserve only builtin palette selection; custom assets are not captured.
            if section == 'theme' and key == 'source' and value != 'builtin':
                raise ValueError('Non-builtin theme source is not supported by this capture.')
            target[key] = float(value) if type(old) is float else value
            found += 1
    if not found:
        raise ValueError('No supported portable preferences found in export.')
    if skipped:
        print(f'NOTICE: {skipped} settings with unsupported value types were retained from the profile.')
    if table(exported, 'theme').get('source', table(data, 'theme')['source']) != 'builtin':
        raise ValueError('Select a builtin theme before capturing; custom assets are not supported.')
    candidate = original if data == tomllib.loads(original.decode()) else dump(data)
    staged = temporary / 'config.toml'
    staged.write_bytes(candidate)
    # Native validator may emit private values; suppress output on failure and
    # direct the user to validate their local configuration instead.
    subprocess.run(['noctalia', 'config', 'validate', str(staged)], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='update the tracked profile; default is preview')
    parser.add_argument('--noctalia-only', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        profile = directory(directory(ROOT, 'profiles'), 'personal')
        dest = regular(directory(profile, 'noctalia') / 'config.toml')
        if not shutil.which('noctalia'):
            raise ValueError('Noctalia is required for capture.')
        with tempfile.TemporaryDirectory(prefix='desktop-capture-') as temp:
            temporary = Path(temp)
            changes = {}
            changes[dest] = capture_noctalia(dest, temporary)
            changes = {p: b for p, b in changes.items() if p.read_bytes() != b}
            for path, content in changes.items():
                print(f'{"UPDATE" if args.write else "WOULD UPDATE"}: {path.relative_to(ROOT)}')
                if args.write:
                    atomic_file(path, (content, path.stat().st_mode & 0o777))
            print(f'{len(changes)} profile file(s) {"updated" if args.write else "would change"}.')
            print('Review the Git diff for private values and unsupported settings. No live files, Git commits or pushes changed.')
        return 0
    except subprocess.CalledProcessError as exc:
        print(f'Capture failed: {exc.cmd[0]} returned {exc.returncode}. Check the local export/validator.', file=sys.stderr)
    except (OSError, ValueError) as exc:
        print(f'Capture failed: {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
