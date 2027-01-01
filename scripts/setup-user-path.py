#!/usr/bin/env python3
"""Install user PATH integration without replacing existing shell preferences."""
import os
from pathlib import Path
import tempfile

from desktop_prompt import atomic_file, external_bashrc, read_file, safe_path, verify_bash

BEGIN = b'# >>> arch-desktop user path >>>'
END = b'# <<< arch-desktop user path <<<'
BLOCK = BEGIN + b'''
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$PATH:$HOME/.local/bin" ;;
esac
''' + END + b'\n'
ENV = b'# arch-desktop: user executable path\nPATH=${PATH:-/usr/local/sbin:/usr/local/bin:/usr/bin}:${HOME}/.local/bin\n'


def bash_entry(existing):
    old, mode = existing or (b'', 0o600)
    if BEGIN in old or END in old:
        if old.count(BEGIN) != 1 or old.count(END) != 1 or BLOCK not in old:
            raise ValueError('Modified managed PATH block; review ~/.bashrc manually.')
        return existing
    return (old + (b'\n' if old and not old.endswith(b'\n') else b'') + b'\n' + BLOCK, mode)


def setup(home):
    env = safe_path(home, '.config/environment.d/90-arch-desktop-path.conf')
    previous = read_file(env)
    if previous is not None and previous[0] != ENV:
        raise ValueError('Existing unmanaged environment.d file; refusing to replace it.')
    paths, old, new = [env], [previous], [previous or (ENV, 0o600)]
    if not external_bashrc(home):
        paths.append(safe_path(home, '.bashrc'))
        old.append(read_file(paths[-1]))
        new.append(bash_entry(old[-1]))
        verify_bash(new[-1])
    if old == new:
        return None
    state = safe_path(home, '.local/state/arch-desktop')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = Path(tempfile.mkdtemp(prefix='user-path-', dir=state))
    for path, entry in zip(paths, old):
        name = path.name.lstrip('.')
        if entry is None:
            (backup / (name + '-was-absent')).touch(mode=0o600)
        else:
            atomic_file(backup / name, (entry[0], 0o600))
    changed = []
    try:
        for path, before, after in zip(paths, old, new):
            if before != after:
                atomic_file(path, after)
                changed.append((path, before))
    except Exception:
        for path, before in reversed(changed):
            atomic_file(path, before)
        raise
    return backup


if __name__ == '__main__':
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user.')
    if os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config')) != str(Path.home() / '.config'):
        raise SystemExit('Standard XDG configuration path required.')
    backup = setup(Path.home())
    if backup:
        print(f'User PATH configured. Previous configuration: {backup}')
    else:
        print('User PATH configuration already installed.')
