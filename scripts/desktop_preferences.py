"""Portable defaults added to older personal profiles and screenshot directory setup."""
import datetime
import json
import math
import os
import tomllib
from pathlib import Path

from desktop_prompt import safe_path

SCREENSHOT_DIR = 'Pictures/Screenshots'
WALLPAPER_DIR = 'Pictures/Wallpapers'
WALLPAPER_SETTING = '~/' + WALLPAPER_DIR
SCREENSHOT_SETTING = '~/' + SCREENSHOT_DIR

# New defaults are added only where a previously captured profile has no value.
# The screenshot path is intentionally fixed and portable; do not export local paths.
EXTRA = {
    'bar.default': {'capsule_radius': 4.0, 'shadow': False},
    'shell': {'corner_radius_scale': 0.0, 'font_family': 'Maple Mono NF'},
    'shell.animation': {'enabled': True, 'speed': 1.2},
    'widget.workspaces': {'style': 'regular', 'capsule_radius': 4.0,
                          'active_pill_size': 1.0, 'inactive_pill_size': 1.0},
    'widget.volume': {'show_label': False},
    'widget.battery': {'show_label': False},
    'widget.active_window': {'capsule_radius': 4.0, 'max_length': 180,
                             'title_scroll': 'on_hover'},
    'shell.screenshot': {'save_to_file': True, 'format': 'png',
                         'filename_pattern': 'screenshot_%Y%m%d_%H%M%S',
                         'copy_to_clipboard': True, 'freeze_screen': True,
                         'show_cursor': False, 'annotate': False},
}


def with_defaults(data):
    for section, values in EXTRA.items():
        target = data
        for key in section.split('.'):
            target = target.setdefault(key, {})
            if not isinstance(target, dict):
                raise ValueError(f'Expected a TOML table: {section}')
        for key, value in values.items():
            target.setdefault(key, value)
    data['shell']['screenshot']['directory'] = SCREENSHOT_SETTING
    wallpaper = data.setdefault('wallpaper', {})
    if not isinstance(wallpaper, dict):
        raise ValueError('Expected a TOML table: wallpaper')
    wallpaper['directory'] = WALLPAPER_SETTING
    return data


def dump_toml(data, *, portable=False):
    """Serialize Noctalia settings with the existing apply/capture policies."""
    def quote(value):
        return json.dumps(value, ensure_ascii=False).replace('\x7f', '\\u007f')

    def value_string(value):
        if isinstance(value, str):
            return quote(value)
        if isinstance(value, bool):
            return str(value).lower()
        if isinstance(value, (int, float)):
            if not portable or isinstance(value, int) or math.isfinite(value):
                return repr(value)
        if not portable and isinstance(value, (datetime.date, datetime.time, datetime.datetime)):
            return value.isoformat()
        if isinstance(value, list) and (not portable or all(
                type(x) in (str, bool, int, float, dict) for x in value)):
            return '[' + ', '.join(value_string(x) for x in value) + ']'
        if isinstance(value, dict) and (not portable or all(type(x) is str for x in value.values())):
            return '{ ' + ', '.join(quote(k) + ' = ' + value_string(v) for k, v in value.items()) + ' }'
        raise ValueError('Unsupported TOML value; review the source settings.')

    lines = ['# Portable Noctalia preferences; updated by capture-desktop.sh.' if portable
             else '# Merged by arch-desktop; unrelated local settings retained.']

    def emit(node, keys):
        fields = [(k, v) for k, v in node.items() if not isinstance(v, dict)]
        if keys and (fields or not portable):
            lines.extend(('', '[' + '.'.join(quote(k) for k in keys) + ']'))
        lines.extend(quote(k) + ' = ' + value_string(v) for k, v in fields)
        for key, child in node.items():
            if isinstance(child, dict):
                emit(child, (*keys, key))

    emit(data, ())
    result = '\n'.join(lines) + '\n'
    if tomllib.loads(result) != data:
        raise ValueError('TOML round-trip check failed; no files changed.')
    return result.encode()


def screenshot_path(home):
    path = safe_path(home, SCREENSHOT_DIR)
    if path.exists() and not path.is_dir():
        raise ValueError(f'Expected screenshot directory: {path}')
    return path


def ensure_screenshots(home):
    path = screenshot_path(home)
    if not path.exists():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        print(f'Created screenshot directory: {path}')
    return path


def wallpaper_path(home):
    path = safe_path(home, WALLPAPER_DIR)
    if path.exists() and not path.is_dir():
        raise ValueError(f'Expected wallpaper directory: {path}')
    return path


def ensure_wallpapers(home):
    path = wallpaper_path(home)
    if not path.exists():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        print(f'Created wallpaper directory: {path}')
    return path


if __name__ == '__main__':
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user, not sudo.')
    ensure_screenshots(Path.home())
