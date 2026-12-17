"""Ownership checks for the exact static Hyprland package."""
import os
from pathlib import Path

from desktop_prompt import read_file, safe_path

HYPR = '.config/hypr/'
LUA = ('hyprland.lua', *('personal/' + name + '.lua' for name in
       ('monitors', 'environment', 'appearance', 'animations', 'layout', 'input', 'keybindings', 'rules',
        'workspaces', 'wallpaper_sync')),
       *('arch-desktop/' + name + '.lua' for name in ('integration', 'applications', 'services')))
FILES = tuple(HYPR + name for name in LUA)


def package(root):
    return root / 'dotfiles/hypr'


def sources(root):
    """Reject extra files, directories and links before invoking Stow."""
    base = safe_path(root, 'dotfiles/hypr')
    expected_dirs = {str(parent) for name in FILES for parent in Path(name).parents if str(parent) != '.'}
    actual_files, actual_dirs = set(), set()
    for path in base.rglob('*'):
        relative = str(path.relative_to(base))
        safe_path(base, relative)
        if path.is_dir():
            actual_dirs.add(relative)
        elif path.is_file():
            actual_files.add(relative)
        else:
            raise ValueError(f'Unexpected package entry: {path}')
    if actual_files != set(FILES) or actual_dirs != expected_dirs:
        raise ValueError('Hyprland package differs from the exact static allowlist; review extra or missing entries.')
    entries = {name: read_file(base / name) for name in FILES}
    if any(not entry or not entry[0].strip() for entry in entries.values()):
        raise ValueError('Empty or missing Hyprland source.')
    return entries


def owned(home, root):
    """Return true only for a complete, exact package linked to this checkout."""
    paths = []
    for name in FILES:
        relative = Path(name)
        paths.append(safe_path(home, relative.parent) / relative.name)
    if not any(path.is_symlink() for path in paths):
        return False
    sources(root)
    for path, name in zip(paths, FILES):
        expected = package(root) / name
        if (not path.is_symlink() or path.lstat().st_uid != os.getuid()
                or Path(os.path.abspath(path.parent / os.readlink(path))) != expected):
            raise ValueError(f'Partial or foreign Hyprland Stow ownership: {path}; review manually.')
    return True


def without_owned(home, root, changes):
    """Profile apply validates the Lua inputs, but Stow owns their live paths."""
    if not owned(home, root):
        return changes
    return {name: entry for name, entry in changes.items() if name not in FILES}
