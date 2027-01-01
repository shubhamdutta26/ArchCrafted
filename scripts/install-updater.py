#!/usr/bin/env python3
"""Install user-owned launchers pointing to the reviewed local checkout."""
import os
from pathlib import Path

from desktop_prompt import safe_path, read_file, atomic_file

NAMES = ('archcrafted-update', 'archcrafted-checkupdates', 'archcrafted-checkrepo', 'archcrafted-doctor', 'archcrafted-menu')
UNITS = ('archcrafted-repository-check.service', 'archcrafted-repository-check.timer')


def setup(home, root, *, preview=False):
    directory = safe_path(home, '.local/bin')
    links = [(directory / name, root / 'scripts' / (name + '.sh')) for name in NAMES]
    for link, source in links:
        if not source.is_file() or source.is_symlink() or not os.access(source, os.X_OK):
            raise ValueError(f'Missing executable: {source}')
        if link.is_symlink() and os.readlink(link) == str(source):
            continue
        if link.exists() or link.is_symlink():
            raise ValueError(f'Existing unmanaged launcher: {link}; review manually.')
    # Install inactive, opt-in user units; never overwrite unmanaged units.
    unit_entries = []
    for name in UNITS:
        path = safe_path(home, Path('.config/systemd/user') / name)
        source = root / 'systemd/user' / name
        content = source.read_bytes()
        old = read_file(path)
        if old is not None and old[0] != content:
            raise ValueError(f'Existing unmanaged or modified unit: {path}; review manually.')
        unit_entries.append((path, content, old))
    if preview:
        return ([link for link, _ in links if not link.is_symlink()] +
                [path for path, _, old in unit_entries if old is None])
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    created = []
    created_units = []
    try:
        for link, source in links:
            if link.is_symlink() and os.readlink(link) == str(source):
                continue
            link.symlink_to(source)
            created.append((link, source))
        for path, content, old in unit_entries:
            if old is None:
                if read_file(path) is not None:
                    raise ValueError(f'Unit appeared during setup: {path}')
                created_units.append((path, content))
                atomic_file(path, (content, 0o644))
    except BaseException:
        for path, content in reversed(created_units):
            if read_file(path) == (content, 0o644):
                path.unlink()
        for link, source in reversed(created):
            if link.is_symlink() and os.readlink(link) == str(source):
                link.unlink()
        raise


if __name__ == '__main__':
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user.')
    try:
        setup(Path.home(), Path(__file__).resolve().parents[1])
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    print('ArchCrafted updater commands installed in ~/.local/bin.')
    print('Repository notification units installed; enable the timer explicitly if desired.')
