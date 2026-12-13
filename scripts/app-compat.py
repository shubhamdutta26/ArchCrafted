#!/usr/bin/env python3
"""Personal-profile XCompose compatibility for selected Chromium/Electron apps."""
import argparse
import os
from pathlib import Path
import re
import sys
import tempfile

from desktop_prompt import atomic_file, read_file, safe_path

LAUNCHERS = {
    'zettlr.desktop': b'zettlr',
    'positron.desktop': b'/usr/bin/positron',
    'positron.UrlHandler.desktop': b'/usr/bin/positron',
    'rstudio.desktop': b'/usr/lib/rstudio/rstudio',
}
FLAG = b'--ozone-platform=x11'


def launcher(content, executable):
    count = 0
    result = []
    for line in content.splitlines(keepends=True):
        if line.startswith(b'Exec='):
            command = line[5:].rstrip(b'\r\n')
            if command.split(b' ', 1)[0] != executable or b'--ozone-platform' in command:
                raise ValueError('Unexpected upstream launcher command; review manually.')
            line = b'Exec=' + executable + b' ' + FLAG + line[5 + len(executable):]
            count += 1
        elif line.rstrip(b'\r\n') == b'DBusActivatable=true':
            line = line.replace(b'=true', b'=false', 1)
        result.append(line)
    if not count:
        raise ValueError('No Exec command in upstream launcher.')
    return b''.join(result)


def brave_flags(old):
    content, mode = old or (b'', 0o600)
    options = [line.strip() for line in content.splitlines()
               if not line.lstrip().startswith(b'#') and re.search(rb'(?:^|\s)--ozone-platform(?:[=\s]|$)', line)]
    if options == [FLAG]:
        return content, mode
    if options:
        raise ValueError('Conflicting or duplicate Brave Ozone flags; review brave-flags.conf manually.')
    return content + (b'\n' if content and not content.endswith(b'\n') else b'') + FLAG + b'\n', mode


def plan(home, system=Path('/usr/share/applications')):
    changes = {}
    def add(name, new):
        old = read_file(safe_path(home, name))
        if old is not None and old[0] == new[0]:
            return
        changes[name] = old, new
    name = '.config/brave-flags.conf'
    add(name, brave_flags(read_file(safe_path(home, name))))
    for filename, executable in LAUNCHERS.items():
        source = read_file(system / filename)
        if source is None:
            print(f'SKIP: {filename} (application not installed)')
            continue
        name = '.local/share/applications/' + filename
        old = read_file(safe_path(home, name))
        new = launcher(source[0], executable)
        if old is not None and old[0] not in (source[0], new):
            raise ValueError(f'Existing custom or stale launcher: {name}; review manually.')
        add(name, (new, old[1] if old else 0o644))
    return changes


def apply(home, changes):
    if not changes:
        print('No changes required.')
        return
    state = safe_path(home, '.local/state/arch-desktop/app-compat')
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not state.is_dir() or state.stat().st_mode & 0o077:
        raise ValueError('Expected private compatibility backup directory.')
    backup = Path(tempfile.mkdtemp(prefix='backup-', dir=state))
    for name, (old, _) in changes.items():
        if old is not None:
            atomic_file(backup / name, (old[0], 0o600))
        else:
            atomic_file(backup / (name + '.was-absent'), (b'', 0o600))
    print(f'Backup: {backup}', flush=True)
    attempted = []
    try:
        for name, (old, new) in changes.items():
            path = safe_path(home, name)
            if read_file(path) != old:
                raise ValueError(f'File changed during operation: {name}')
            attempted.append(name)
            atomic_file(path, new)
    except BaseException:
        for name in reversed(attempted):
            atomic_file(safe_path(home, name), changes[name][0])
        raise
    print(f'{len(changes)} file(s) updated. Restart the affected applications.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        home = Path.home()
        if os.getuid() == 0 or home.is_symlink() or home.stat().st_uid != os.getuid():
            raise ValueError('Run as the normal user.')
        for var, relative in [('XDG_CONFIG_HOME', '.config'), ('XDG_DATA_HOME', '.local/share'), ('XDG_STATE_HOME', '.local/state')]:
            if os.environ.get(var) and Path(os.environ[var]) != home / relative:
                raise ValueError(f'Nonstandard {var}; review manually.')
        changes = plan(home)
        if args.apply:
            apply(home, changes)
        else:
            for name in changes:
                print(f'WOULD UPDATE: {name}')
            print(f'{len(changes)} file(s) would change. No live files changed.')
        return 0
    except (OSError, ValueError) as exc:
        print(f'Compatibility setup failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
