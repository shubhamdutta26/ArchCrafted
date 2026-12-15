#!/usr/bin/env python3
"""Capture a reviewed subset of Noctalia and modular Hyprland settings."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

from desktop_preferences import EXTRA, with_defaults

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

MODULES = ('appearance', 'animations', 'environment', 'input', 'keybindings', 'layout', 'rules')


def directory(base, name):
    path = base / name
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f'Expected a regular directory: {path}')
    return path


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Expected a regular file: {path}')
    return path


def config_home():
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')


def table(data, dotted):
    for key in dotted.split('.'):
        data = data.get(key, {})
        if not isinstance(data, dict):
            raise ValueError(f'Expected a TOML table: {dotted}')
    return data


def scalar(value):
    if type(value) is str:
        # JSON and TOML basic strings share these escapes; DEL needs escaping too.
        return json.dumps(value, ensure_ascii=False).replace('\x7f', '\\u007f')
    if type(value) is bool:
        return str(value).lower()
    if type(value) is int or (type(value) is float and math.isfinite(value)):
        return repr(value)
    if type(value) is list and all(type(x) in (str, bool, int, float, dict) for x in value):
        return '[' + ', '.join(scalar(x) for x in value) + ']'
    if type(value) is dict and all(type(x) is str for x in value.values()):
        # Trusted tracked wallpaper presets; not imported from the live export.
        return '{ ' + ', '.join(scalar(k) + ' = ' + scalar(v) for k, v in value.items()) + ' }'
    raise ValueError('Unsupported value in portable TOML; review the source settings.')


def dump(data):
    lines = ['# Portable Noctalia preferences; updated by capture-desktop.sh.']

    def emit(node, keys):
        values = {k: v for k, v in node.items() if not isinstance(v, dict)}
        if values:
            if keys:
                lines.extend(('', '[' + '.'.join(scalar(k) for k in keys) + ']'))
            for key, value in values.items():
                lines.append(f'{scalar(key)} = {scalar(value)}')
        for key, child in node.items():
            if isinstance(child, dict):
                emit(child, (*keys, key))

    emit(data, ())
    result = '\n'.join(lines) + '\n'
    if tomllib.loads(result) != data:
        raise ValueError('TOML round-trip check failed.')
    return result.encode()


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


def capture_hyprland(config, profile, temporary):
    live = directory(config, 'hypr')
    expected = regular(profile / 'hyprland.lua').read_bytes()
    if regular(live / 'hyprland.lua').read_bytes() != expected:
        raise ValueError('Live Hyprland entry point is not the modular profile. Use --noctalia-only until it is deployed; migrate other changes manually.')
    integration = directory(live, 'arch-desktop')
    for name in ('integration', 'applications', 'services'):
        if regular(integration / f'{name}.lua').read_bytes() != regular(directory(profile, 'arch-desktop') / f'{name}.lua').read_bytes():
            raise ValueError('Live installer integration differs; refusing full capture.')
    source = directory(live, 'personal')
    dest = directory(profile, 'personal')
    changes = {}
    for name in MODULES:
        filename = f'{name}.lua'
        content = regular(source / filename).read_bytes()
        if not content.strip():
            raise ValueError(f'Empty portable module: {filename}')
        text = content.decode()
        # This is a guard against common mistakes, not a general Lua secret scanner.
        if re.search(r'\bhl\.(?:monitor|device)\s*\(|/(?:home|Users|run/user)/', text):
            raise ValueError(f'Move machine-specific settings out of {filename} and into local.lua.')
        staged = temporary / filename
        staged.write_bytes(content)
        if shutil.which('luac'):
            subprocess.run(['luac', '-p', str(staged)], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        changes[regular(dest / filename)] = content
    return changes


def replace(path, content):
    # Stage in the same directory so replacement is atomic per file.
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.capture-', delete=False) as output:
        tmp = Path(output.name)
        try:
            output.write(content)
            output.close()
            os.chmod(tmp, path.stat().st_mode & 0o777)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='update the tracked profile; default is preview')
    parser.add_argument('--noctalia-only', action='store_true', help='skip Hyprland until the modular profile is deployed')
    args = parser.parse_args()
    try:
        profile = directory(directory(ROOT, 'profiles'), 'personal')
        dest = regular(directory(profile, 'noctalia') / 'config.toml')
        if not shutil.which('noctalia'):
            raise ValueError('Noctalia is required for capture.')
        with tempfile.TemporaryDirectory(prefix='desktop-capture-') as temp:
            temporary = Path(temp)
            changes = {}
            if not args.noctalia_only:
                hypr = ROOT
                for part in ('dotfiles', 'hypr', '.config', 'hypr'):
                    hypr = directory(hypr, part)
                changes.update(capture_hyprland(config_home(), hypr, temporary))
            changes[dest] = capture_noctalia(dest, temporary)
            changes = {p: b for p, b in changes.items() if p.read_bytes() != b}
            for path, content in changes.items():
                print(f'{"UPDATE" if args.write else "WOULD UPDATE"}: {path.relative_to(ROOT)}')
                if args.write:
                    replace(path, content)
            print(f'{len(changes)} profile file(s) {"updated" if args.write else "would change"}.')
            if args.noctalia_only:
                print('Hyprland skipped by request.')
            elif not shutil.which('luac'):
                print('NOTICE: luac unavailable; verify staged Lua with Hyprland before committing.')
            print('Review the Git diff for private values and unsupported settings. No live files, Git commits or pushes changed.')
        return 0
    except subprocess.CalledProcessError as exc:
        print(f'Capture failed: {exc.cmd[0]} returned {exc.returncode}. Check the local export/validator or Lua syntax.', file=sys.stderr)
    except (OSError, ValueError) as exc:
        print(f'Capture failed: {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
