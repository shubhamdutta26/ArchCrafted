"""Portable defaults added to older personal profiles and screenshot directory setup."""
import os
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
