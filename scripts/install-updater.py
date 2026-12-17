#!/usr/bin/env python3
"""Install user-owned launchers pointing to the reviewed local checkout."""
import os
from pathlib import Path

from desktop_prompt import safe_path

NAMES = ('archcrafted-update', 'archcrafted-checkupdates')


def setup(home, root):
    directory = safe_path(home, '.local/bin')
    links = [(directory / name, root / 'scripts' / (name + '.sh')) for name in NAMES]
    for link, source in links:
        if not source.is_file() or source.is_symlink() or not os.access(source, os.X_OK):
            raise ValueError(f'Missing executable: {source}')
        if link.is_symlink() and os.readlink(link) == str(source):
            continue
        if link.exists() or link.is_symlink():
            raise ValueError(f'Existing unmanaged launcher: {link}; review manually.')
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    created = []
    try:
        for link, source in links:
            if link.is_symlink() and os.readlink(link) == str(source):
                continue
            link.symlink_to(source)
            created.append((link, source))
    except BaseException:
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
