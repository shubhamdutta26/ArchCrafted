#!/usr/bin/env python3
"""Opt-in migration of an existing, unmodified personal Hyprland profile."""
import argparse
import importlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

from hypr_stow import FILES, owned, package, sources

app = importlib.import_module('apply-desktop')
ROOT = app.ROOT


def plan(home, root):
    entries = sources(root)
    if owned(home, root):
        return None
    copies = {name: app.current(home, name) for name in FILES}
    for name in FILES:
        if copies[name] is None or copies[name][0] != entries[name][0]:
            raise ValueError(f'Missing or differing personal config: {name}; review manually (no adoption).')
    return copies


def run_stow(home, root):
    executable = shutil.which('stow')
    if not executable:
        raise ValueError('GNU Stow missing; install stow before migration.')
    # Ignore local/global Stow configuration and never fold live directories.
    with tempfile.TemporaryDirectory(prefix='arch-stow-') as tmp:
        env = dict(os.environ, HOME=tmp)
        env.pop('STOW_DIR', None)
        args = [executable, '--no-folding', '--dir', str(package(root).parent),
                '--target', str(home), '--stow', 'hypr']
        subprocess.run([*args, '--simulate'], cwd=tmp, env=env, check=True)
        subprocess.run(args, cwd=tmp, env=env, check=True)


def migrate(home, root, backups):
    copies = plan(home, root)
    if copies is None:
        print('Hyprland already managed by Stow.')
        return
    if not shutil.which('stow'):
        raise ValueError('GNU Stow missing; install stow before migration.')
    backup = app.snapshot(backups, copies)
    print(f'Original copies backed up: {backup}', flush=True)
    removed = []
    try:
        for name in FILES:
            app.safe_path(home, name).unlink()
            removed.append(name)
        run_stow(home, root)
        if not owned(home, root):
            raise ValueError('Stow did not create the expected links.')
    except BaseException:
        for name in removed:
            path = home / name
            try:
                app.safe_path(home, Path(name).parent)
                if path.is_symlink():
                    expected = package(root) / name
                    if Path(os.path.abspath(path.parent / os.readlink(path))) != expected:
                        raise ValueError('Unexpected symlink; manual recovery required.')
                    path.unlink()
                if path.exists():
                    raise ValueError('Unexpected replacement; manual recovery required.')
                app.atomic_file(path, copies[name])
            except (OSError, ValueError) as exc:
                print(f'Cannot recover {name}: {exc}; backup: {backup}', file=sys.stderr)
        raise
    print('Hyprland linked. Generated and local files remain independent.')


def restore_copies(home, root):
    if not owned(home, root):
        raise ValueError('No complete Hyprland Stow package from this checkout.')
    entries = sources(root)
    targets = {name: os.readlink(home / name) for name in FILES}
    removed = []
    try:
        for name in FILES:
            path = home / name
            path.unlink()
            removed.append(name)
            app.atomic_file(path, (entries[name][0], 0o600))
    except BaseException:
        for name in reversed(removed):
            path = home / name
            try:
                if path.exists() and app.read_file(path) != (entries[name][0], 0o600):
                    raise ValueError('Unexpected replacement; manual recovery required.')
                path.unlink(missing_ok=True)
                path.symlink_to(targets[name])
            except (OSError, ValueError) as exc:
                print(f'Cannot restore link {name}: {exc}', file=sys.stderr)
        raise
    print('Hyprland restored to ordinary copies of the current tracked configuration.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--apply', action='store_true')
    actions.add_argument('--restore-copies', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    signal.signal(signal.SIGINT, app.interrupted)
    signal.signal(signal.SIGTERM, app.interrupted)
    try:
        home = app.check_environment()
        if args.apply or args.restore_copies:
            app.require_offline()
            with app.lock(home) as backups:
                if args.restore_copies:
                    restore_copies(home, ROOT)
                else:
                    migrate(home, ROOT, backups)
        elif plan(home, ROOT) is None:
            print('Already managed by Stow; no changes needed.')
        else:
            print(f'{len(FILES)} identical static files eligible for Stow. No live files changed.')
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'Hyprland Stow operation failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
