#!/usr/bin/env python3
"""Reconcile the fresh-install cheatsheet once Noctalia IPC is available."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tomllib

PLUGIN = 'kenn/keybind-cheatsheet'
CONFIG = '.config/noctalia/config.toml'
CATEGORY = '.config/noctalia/archcrafted-keybind-categories.lua'
HELPER = '.local/share/archcrafted/cheatsheet-first-login.py'
PENDING = '.local/share/archcrafted/cheatsheet-first-login.lua'


def restore_categories(path, data):
    # A previously generated or user-edited file always wins. Link the
    # complete temporary file atomically, without replacing an existing path.
    if path.exists() or path.is_symlink():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(data)
        tmp.flush()
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            pass


def run_ipc(*args):
    try:
        return subprocess.run(['noctalia', 'msg', *args], capture_output=True,
                              text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def reconcile(home, ipc=run_ipc, sleep=time.sleep, attempts=45):
    pending = home / PENDING
    if not pending.is_file() or pending.is_symlink():
        return True
    config = tomllib.loads((home / CONFIG).read_text(encoding='utf-8'))
    # Never re-enable a plugin explicitly removed from the installer's config.
    if PLUGIN not in config.get('plugins', {}).get('enabled', []):
        pending.unlink()
        return True
    restore_categories(home / CATEGORY, pending.read_bytes())
    for _ in range(attempts):
        status = ipc('status')
        if status is not None and status.returncode == 0:
            result = ipc('plugins', 'enable', PLUGIN)
            if result is not None and result.returncode == 0:
                # The native command acknowledges background export; the
                # live acceptance test verifies actual panel registration.
                pending.unlink()
                return True
        sleep(1)
    return False


if __name__ == '__main__':
    try:
        if not reconcile(Path.home()):
            sys.exit('ArchCrafted: cheatsheet activation not acknowledged; will retry next login.')
    except (OSError, ValueError) as exc:
        sys.exit(f'ArchCrafted: cheatsheet first-login setup failed: {exc}')
