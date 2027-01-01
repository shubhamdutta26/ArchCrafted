#!/usr/bin/env python3
"""Shared safe configuration writes and Starship initialization for Bash."""
import contextlib
import fcntl
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

BEGIN = b'# >>> arch-desktop starship >>>'
END = b'# <<< arch-desktop starship <<<'
BLOCK = BEGIN + b'\nif [[ $- == *i* ]] && command -v starship >/dev/null 2>&1; then\n    eval "$(starship init bash)"\nfi\n' + END + b'\n'


def checked_user_home():
    """Validate the shared desktop and Git setup paths before planning changes."""
    if os.getuid() == 0:
        raise ValueError('Run as your normal user, not sudo.')
    home = Path.home()
    if home.is_symlink() or not home.is_dir():
        raise ValueError('Expected a regular home directory.')
    for var, path in [('XDG_CONFIG_HOME', '.config'), ('XDG_STATE_HOME', '.local/state')]:
        if os.environ.get(var) and Path(os.environ[var]) != home / path:
            raise ValueError('Only standard XDG paths are supported.')
    return home


def safe_path(home, relative):
    path = home
    parts = Path(relative).parts
    if not parts or Path(relative).is_absolute() or '..' in parts:
        raise ValueError('Unsafe relative path')
    for i, part in enumerate(parts):
        path = path / part
        if path.is_symlink():
            raise ValueError(f'Symlinked destination: {path}')
        if path.exists():
            info = path.stat()
            if info.st_uid != os.getuid():
                raise ValueError(f'Not owned by current user: {path}')
            if i < len(parts) - 1 and not stat.S_ISDIR(info.st_mode):
                raise ValueError(f'Expected directory: {path}')
    return path


def read_file(path):
    if not path.exists():
        return None
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'Expected regular file: {path}')
    return path.read_bytes(), stat.S_IMODE(path.stat().st_mode)


def atomic_file(path, entry):
    if entry is None:
        path.unlink(missing_ok=True)
        return
    content, mode = entry
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.arch-desktop-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
            os.fchmod(f.fileno(), mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


@contextlib.contextmanager
def locked_state(home, state):
    """Share the existing lock protocol; reject special files as well as links."""
    path = safe_path(home, state.relative_to(home) / 'lock')
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('Invalid configuration lock.')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield state
    finally:
        os.close(fd)


def write_changes(home, changes, backup, *, writer=atomic_file):
    """Write pre-backed-up (old, new) entries; recover attempted writes on failure."""
    attempted = []
    try:
        for name, (old, new) in changes.items():
            path = safe_path(home, name)
            if read_file(path) != old:
                raise ValueError(f'File changed during operation: {name}')
            attempted.append(name)
            writer(path, new)
    except BaseException:
        errors = []
        for name in reversed(attempted):
            try:
                writer(safe_path(home, name), changes[name][0])
            except (OSError, ValueError):
                errors.append(name)
        if errors:
            print(f'Automatic recovery incomplete: {errors}; backup: {backup}', file=sys.stderr)
        else:
            print('Automatic file rollback completed.', file=sys.stderr)
        raise


def external_bashrc(home):
    """A linked rc belongs to the user. Never include it in automatic writes."""
    rc = home / '.bashrc'
    if not rc.is_symlink():
        return False
    if not rc.is_file():
        raise ValueError('Broken or non-file ~/.bashrc symlink.')
    return True


def prompt_entry(existing):
    old, mode = existing or (b'', 0o600)
    if BEGIN in old or END in old:
        if old.count(BEGIN) != 1 or old.count(END) != 1 or BLOCK not in old:
            raise ValueError('Modified Starship managed block; review ~/.bashrc manually.')
        return existing
    if re.search(rb'(?m)^[ \t]*[^#\n]*\bstarship[ \t]+init[ \t]+bash\b', old):
        return existing  # Respect an existing manual initialization.
    return (old + (b'\n' if old and not old.endswith(b'\n') else b'') + b'\n' + BLOCK, mode)


def verify_bash(entry):
    if entry is not None:
        subprocess.run(['bash', '-n'], input=entry[0], check=True)


def main():
    # Used only at the end of the fresh base installation.
    if os.getuid() == 0:
        raise SystemExit('Run as your normal user.')
    home = Path.home()
    if external_bashrc(home):
        print('Leaving linked ~/.bashrc to personal dotfiles.')
        return
    path = safe_path(home, '.bashrc')
    old = read_file(path)
    new = prompt_entry(old)
    verify_bash(new)
    if old != new:
        state = safe_path(home, '.local/state/arch-desktop')
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        backup = Path(tempfile.mkdtemp(prefix='prompt-', dir=state))
        if old is not None:
            atomic_file(backup / 'bashrc', (old[0], 0o600))
        else:
            (backup / 'bashrc-was-absent').touch(mode=0o600)
        atomic_file(path, new)
        print(f'Starship Bash prompt enabled. Previous shell configuration: {backup}')


if __name__ == '__main__':
    main()
