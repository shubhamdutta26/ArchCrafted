#!/usr/bin/env python3
"""Preview or install low-priority Git defaults; never manage identity or credentials."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from desktop_prompt import atomic_file, checked_user_home, read_file, safe_path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = '.config/git/config'
DEFAULTS = '.config/git/arch-desktop.conf'
BEGIN = b'# >>> arch-desktop git defaults >>>'
END = b'# <<< arch-desktop git defaults <<<'
BLOCK = BEGIN + b'\n[include]\n    path = arch-desktop.conf\n' + END + b'\n\n'


def verify_git(data):
    # Parse without following existing includes, and never print config contents.
    result = subprocess.run(['git', 'config', '--file', '-', '--no-includes', '--list'],
                            input=data, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError('Invalid Git configuration; review it locally.')


def build(home):
    path = safe_path(home, CONFIG)
    defaults_path = safe_path(home, DEFAULTS)
    old_config = read_file(path)
    old_defaults = read_file(defaults_path)
    source = read_file(ROOT / 'config/git/config')
    if not source:
        raise ValueError('Git defaults template missing.')
    data = source[0]
    verify_git(data)
    old, mode = old_config or (b'', 0o600)
    verify_git(old)
    if BEGIN in old or END in old:
        if old.count(BEGIN) != 1 or old.count(END) != 1 or not old.startswith(BLOCK):
            raise ValueError('Modified Git defaults include block; review manually.')
        new = old
    else:
        if old_defaults is not None and old_defaults[0] != data:
            raise ValueError('Existing unmanaged arch-desktop.conf; review manually.')
        # Git reads the include at this position. Explicit user values later in
        # this file, ~/.gitconfig and repository-local configuration win.
        new = BLOCK + old
    verify_git(new)
    # Never overwrite an unrelated pre-existing defaults file. A previously
    # installed, marked file is managed and can be updated from the repository.
    if old_defaults and old_defaults[0] != data and not old_defaults[0].startswith(b'# Arch Desktop defaults. '):
        raise ValueError('Existing unmanaged arch-desktop.conf; review manually.')
    return {DEFAULTS: (data, 0o600), CONFIG: (new, mode)}


def apply(home, changes):
    original = {name: read_file(safe_path(home, name)) for name in changes}
    changes = {name: entry for name, entry in changes.items() if entry != original[name]}
    if not changes:
        print('Git defaults already configured.')
        return
    state = safe_path(home, '.local/state/arch-desktop')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not state.is_dir() or state.stat().st_mode & 0o077:
        raise ValueError('Git backup parent must be private (0700).')
    backup = Path(tempfile.mkdtemp(prefix='git-config-', dir=state))
    for name in changes:
        entry = original[name]
        filename = Path(name).name
        if entry is None:
            (backup / (filename + '.was-absent')).touch(mode=0o600)
        else:
            atomic_file(backup / filename, (entry[0], 0o600))
    print(f'Git configuration backup: {backup}', flush=True)
    attempted = []
    try:
        for name, entry in changes.items():
            attempted.append(name)
            atomic_file(safe_path(home, name), entry)
    except BaseException:
        for name in reversed(attempted):
            try:
                atomic_file(safe_path(home, name), original[name])
            except (OSError, ValueError):
                print(f'Could not restore {name}; recover from {backup}', file=sys.stderr)
        raise
    print('Git defaults configured. Existing identity and authentication settings retained.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='install defaults; otherwise preview')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        home = checked_user_home()
        if 'GIT_CONFIG_GLOBAL' in os.environ:
            raise ValueError('Custom GIT_CONFIG_GLOBAL is set; review manually.')
        changes = build(home)
        if args.apply:
            apply(home, changes)
        else:
            count = 0
            for name, entry in changes.items():
                if read_file(safe_path(home, name)) != entry:
                    print(f'WOULD UPDATE: {name}')
                    count += 1
            print(f'{count} Git file(s) would change. No files changed.')
        return 0
    except (OSError, ValueError) as exc:
        print(f'Git setup failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
