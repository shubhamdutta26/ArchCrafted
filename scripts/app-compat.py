#!/usr/bin/env python3
"""Personal-profile native Wayland and Compose compatibility for selected apps."""
import argparse
import os
from pathlib import Path
import shlex
import sys
import tempfile

from desktop_prompt import atomic_file, read_file, safe_path, write_changes, locked_state

ROOT = Path(__file__).resolve().parents[1]
LAUNCHERS = {
    'zettlr.desktop': b'zettlr',
    'positron.desktop': b'/usr/bin/positron',
    'positron.UrlHandler.desktop': b'/usr/bin/positron',
    'rstudio.desktop': b'/usr/lib/rstudio/rstudio',
    'signal-desktop.desktop': b'signal-desktop',
}
# Preserve known package executable spellings; do not parse arbitrary wrappers.
EXECUTABLES = {
    b'zettlr': (b'zettlr', b'/usr/bin/zettlr'),
    b'/usr/bin/positron': (b'/usr/bin/positron', b'positron'),
    b'/usr/lib/rstudio/rstudio': (b'/usr/lib/rstudio/rstudio', b'/usr/bin/rstudio', b'rstudio'),
    b'signal-desktop': (b'signal-desktop', b'/usr/bin/signal-desktop'),
}
LEGACY = b'--ozone-platform=x11'
FLAGS = (b'--ozone-platform=wayland', b'--enable-wayland-ime',
         b'--wayland-text-input-version=3')
FLAG = b' '.join(FLAGS)
KEYS = (b'--ozone-platform', b'--ozone-platform-hint', b'--enable-wayland-ime',
        b'--disable-wayland-ime', b'--wayland-text-input-version')
UNIT = '.config/systemd/user/archcrafted-fcitx5.service'
STATE = '.local/state/arch-desktop/app-compat'
AUTOSTART = '.config/autostart/org.fcitx.Fcitx5.desktop'
HIDE_AUTOSTART = (b'[Desktop Entry]\nType=Application\nName=Fcitx 5\nHidden=true\n',
                  0o600)


def command_options(command):
    # Reject conflicts even if they are quoted or on a multi-flag line.
    words = [w.encode() for w in shlex.split(command.decode())]
    return [w for w in words if w.split(b'=', 1)[0] in KEYS]


def launcher(content, executable, *, legacy=False, migrate=False, native=False):
    count = 0
    result = []
    for line in content.splitlines(keepends=True):
        if line.startswith(b'Exec='):
            command = line[5:].rstrip(b'\r\n')
            exe = command.split(b' ', 1)[0]
            if exe not in EXECUTABLES[executable]:
                raise ValueError('Unexpected upstream launcher command; review manually.')
            tail = line[5 + len(exe):]
            options = command_options(command)
            if native:
                if not tail.startswith(b' ' + FLAG) or options != list(FLAGS):
                    raise ValueError('Not an intact native launcher; review manually.')
                count += 1
                result.append(line)
                continue
            if migrate:
                # The old helper inserted this exact prefix into every Exec.
                # Edit only those tokens, preserving stale upstream fields and
                # local metadata instead of replacing the whole desktop file.
                if not tail.startswith(b' ' + LEGACY) or options != [LEGACY]:
                    raise ValueError('Not an intact legacy launcher; review manually.')
                tail = tail[1 + len(LEGACY):]
            elif options:
                raise ValueError('Unexpected upstream Wayland flags; review manually.')
            line = b'Exec=' + exe + b' ' + (LEGACY if legacy else FLAG) + tail
            count += 1
        elif line.rstrip(b'\r\n') == b'DBusActivatable=true':
            line = line.replace(b'=true', b'=false', 1)
        result.append(line)
    if not count:
        raise ValueError('No Exec command in launcher.')
    return b''.join(result)


def browser_flags(old):
    content, mode = old or (b'', 0o600)
    lines = content.splitlines(keepends=True)
    options = []
    for line in lines:
        if not line.lstrip().startswith(b'#'):
            options.extend(command_options(line.rstrip(b'\r\n')))
    if len(options) != len(set(options)) or any(w not in (*FLAGS, LEGACY) for w in options):
        raise ValueError('Conflicting or duplicate Ozone/IME flags; review the flags file manually.')
    if LEGACY in options:
        if FLAGS[0] in options or sum(line.strip() == LEGACY for line in lines) != 1:
            raise ValueError('Conflicting or combined X11 flags; review the flags file manually.')
        lines = [line.replace(LEGACY, FLAGS[0], 1) if line.strip() == LEGACY else line
                 for line in lines]
        options = [FLAGS[0] if w == LEGACY else w for w in options]
    content = b''.join(lines)
    missing = [flag for flag in FLAGS if flag not in options]
    if missing:
        content += (b'\n' if content and not content.endswith(b'\n') else b'')
        content += b'\n'.join(missing) + b'\n'
    return content, mode


def unit_config(home):
    unit = (ROOT / 'systemd/user/archcrafted-fcitx5.service').read_bytes()
    previous = unit.replace(b'--disable clipboard,notificationitem\n', b'--disable clipboard\n')
    old = read_file(safe_path(home, UNIT))
    if old and old[0] not in (unit, previous):
        raise ValueError(f'Existing custom unit: {UNIT}; review manually.')
    return unit, old[1] if old else 0o644


def tray_plan(home):
    old = read_file(safe_path(home, UNIT))
    if not old:
        return {}
    new = unit_config(home)
    return {UNIT: (old, new)} if old != new else {}


def plan(home, system=Path('/usr/share/applications')):
    changes = {}

    def add(name, new):
        old = read_file(safe_path(home, name))
        if old is not None and old[0] == new[0]:
            return
        changes[name] = old, new

    # Both browsers are required by the personal installer. Preserve unrelated
    # flags, and only replace the exact old ArchCrafted X11 setting.
    for browser in ('brave', 'chromium'):
        name = '.config/' + browser + '-flags.conf'
        add(name, browser_flags(read_file(safe_path(home, name))))
    for filename, executable in LAUNCHERS.items():
        source = read_file(system / filename)
        if source is None:
            print(f'SKIP: {filename} (application not installed)')
            continue
        name = '.local/share/applications/' + filename
        old = read_file(safe_path(home, name))
        new = launcher(source[0], executable)
        if old is not None and old[0] not in (source[0], new):
            if old[0] == launcher(source[0], executable, legacy=True):
                pass  # Exact old override: regenerate from the current package.
            else:
                try:
                    new = launcher(old[0], executable, migrate=True)
                except ValueError:
                    try:
                        # A previous in-place migration kept other launcher
                        # fields. Accept it unchanged, never clobber them.
                        new = launcher(old[0], executable, native=True)
                    except ValueError as exc:
                        raise ValueError(f'Existing custom or stale launcher: {name}; review manually.') from exc
                else:
                    print(f'Migrating X11 flags only in existing launcher: {name}')
        add(name, (new, old[1] if old else 0o644))
    add(UNIT, unit_config(home))
    # Prevent the packaged XDG autostart from racing the supervised instance.
    # Preserve a custom override of the packaged autostart.
    old = read_file(safe_path(home, AUTOSTART))
    if old and old[0] != HIDE_AUTOSTART[0]:
        raise ValueError(f'Existing custom autostart: {AUTOSTART}; review manually.')
    add(AUTOSTART, HIDE_AUTOSTART)
    return changes


def fcitx_available():
    return Path('/usr/bin/fcitx5').is_file()


def state_dir(home):
    state = safe_path(home, STATE)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not state.is_dir() or state.stat().st_mode & 0o077:
        raise ValueError('Expected private compatibility backup directory.')
    return state


def apply(home, changes):
    if not changes:
        print('No changes required.')
        return
    state = state_dir(home)
    backup = Path(tempfile.mkdtemp(prefix='backup-', dir=state))
    for name, (old, _) in changes.items():
        if old is not None:
            atomic_file(backup / name, (old[0], 0o600))
        else:
            atomic_file(backup / (name + '.was-absent'), (b'', 0o600))
    print(f'Backup: {backup}', flush=True)
    write_changes(home, changes, backup, writer=atomic_file)
    print(f'{len(changes)} file(s) updated. Restart the affected applications.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--tray-only', action='store_true', help='Update only an existing stock Fcitx5 service')
    args = parser.parse_args()
    try:
        home = Path.home()
        if os.getuid() == 0 or home.is_symlink() or home.stat().st_uid != os.getuid():
            raise ValueError('Run as the normal user.')
        for var, relative in [('XDG_CONFIG_HOME', '.config'), ('XDG_DATA_HOME', '.local/share'), ('XDG_STATE_HOME', '.local/state')]:
            if os.environ.get(var) and Path(os.environ[var]) != home / relative:
                raise ValueError(f'Nonstandard {var}; review manually.')
        if args.tray_only and args.apply:
            with locked_state(home, state_dir(home)):
                apply(home, tray_plan(home))
            return 0
        if args.apply:
            if not fcitx_available():
                raise ValueError('Install fcitx5 through the personal package migration first.')
            if not safe_path(home, '.XCompose').is_file():
                raise ValueError('Expected existing ~/.XCompose; install the personal Compose helper first.')
            with locked_state(home, state_dir(home)):
                apply(home, plan(home))
            print('Sign out and back in after deploying the updated personal environment.lua to start Fcitx5.')
        else:
            changes = tray_plan(home) if args.tray_only else plan(home)
            for name in changes:
                print(f'WOULD UPDATE: {name}')
            print(f'{len(changes)} file(s) would change. No live files changed.')
        return 0
    except (OSError, ValueError) as exc:
        print(f'Compatibility setup failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
