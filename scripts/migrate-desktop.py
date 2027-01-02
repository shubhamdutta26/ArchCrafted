"""Reconcile only known copied desktop files, with explicit review of conflicts."""
import contextlib
import difflib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

from desktop_prompt import atomic_file, read_file, safe_path, write_changes, locked_state

ROOT = Path(__file__).resolve().parents[1]
STATE = '.local/state/arch-desktop/migrations/002-desktop.json'


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


desktop = load_script('apply-desktop')
BAR_CONFIG = desktop.NOCT + 'config.toml'


def digest(entry):
    return hashlib.sha256(entry[0]).hexdigest() if entry else None


def candidates(home, profile, root):
    browser = read_file(safe_path(root, 'scripts/archcrafted-packages.sh'))
    if not browser or not browser[0].strip():
        raise ValueError('Missing package browser source.')
    target = desktop.source(root / 'systemd/user/archcrafted-autostart.target')
    files = {desktop.PACKAGE_BROWSER: (browser[0], 0o700),
             desktop.AUTOSTART: (target, 0o644)}
    if profile == 'personal':
        files.update(desktop.bookmark_files(root))
    return files


def ask(question):
    return input(question + ' [y/N] ').strip().lower() in ('y', 'yes')


def review(name, old, new):
    before, after = (item[0].decode(errors='replace').splitlines() if item else []
                     for item in (old, new))
    for line in difflib.unified_diff(before, after, 'installed', 'checkout', lineterm=''):
        # Avoid printing terminal controls from user files.
        print(''.join(c if c.isprintable() else ' ' for c in line))
    return ask(f'Replace {name} with the checkout version?')


def launchers_migration(home, mode):
    setup = load_script('install-updater').setup
    try:
        absent = setup(home, ROOT, preview=True)
    except ValueError as exc:
        print(f'Launcher setup skipped. {exc}')
        return
    if absent:
        print('Missing updater files: ' + ', '.join(path.name for path in absent))
        if mode != 'plan' and ask('Install missing launchers and user unit files without enabling timers?'):
            setup(home, ROOT)
            if setup(home, ROOT, preview=True):
                raise ValueError('Incomplete updater launcher setup.')


def defaults_migration(home, mode):
    """One review per defaults revision. Never override existing MIME choices."""
    defaults = load_script('setup-default-apps')
    stamp = safe_path(home, '.local/state/arch-desktop/migrations/003-defaults')
    files = ['mimeapps.list', 'environment.conf', 'archcrafted-lazyvim.desktop']
    signature = hashlib.sha256(b'\0'.join((defaults.DEFAULTS / f).read_bytes() for f in files))
    version = (signature.hexdigest().encode(), 0o600)
    if read_file(stamp) == version:
        return
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            changes, selected = defaults.plan(home, 'apply')
    except ValueError as exc:
        print(f'Application defaults left unchanged. {exc}')
        return
    if changes:
        print('Missing application defaults: ' + ', '.join(changes))
        for mime, target in selected.items():
            print(f'  {mime} -> {target}')
    if mode == 'plan':
        return
    if changes:
        answer = input('Fill missing defaults? [y]es / [n]o for this revision / Enter to defer: ').lower().strip()
        if answer in ('n', 'no'):
            atomic_file(stamp, version)
            return
        if answer not in ('y', 'yes'):
            return
        backup = desktop.snapshot(desktop.backup_root(home), {n: pair[0] for n, pair in changes.items()})
        print(f'Defaults backup: {backup}', flush=True)
        write_changes(home, changes, backup)
        if any(desktop.current(home, n) != pair[1] for n, pair in changes.items()):
            raise ValueError(f'Application defaults verification failed. Check {backup}.')
    if changes:
        atomic_file(stamp, version)


WAYLAND_STAMP = '.local/state/arch-desktop/migrations/005-native-wayland'


def wayland_migration(home, profile, mode):
    """One reviewed personal migration; do not undo a later XWayland opt-out."""
    if profile != 'personal':
        return
    if read_file(safe_path(home, WAYLAND_STAMP)):
        app = load_script('app-compat')
        try:
            changes = app.tray_plan(home)
        except ValueError as exc:
            print(f'Fcitx5 tray update deferred. {exc}')
            return
        if changes:
            print('Proposed change to the Fcitx5 service removes the keyboard tray icon.')
            if mode != 'plan' and ask('Back up and update the Fcitx5 service?'):
                with locked_state(home, app.state_dir(home)):
                    if app.tray_plan(home) != changes:
                        raise ValueError('Fcitx5 service changed during review. Retry.')
                    app.apply(home, changes)
                print('Sign out and back in to apply the tray change.')
        return
    # Never create or regenerate the user's public/private Compose data here.
    if not safe_path(home, '.XCompose').is_file():
        print('Native Wayland migration deferred: personal Compose file unavailable.')
        return
    app = load_script('app-compat')
    try:
        changes = app.plan(home)
    except (OSError, ValueError) as exc:
        print(f'Native Wayland migration deferred: {exc}')
        return
    for name in changes:
        print(f'Proposed native Wayland update: {name}')
    if mode == 'plan':
        print('Fcitx5 is required before switching launchers.')
        return
    if not app.fcitx_available():
        print('Native Wayland migration deferred: include fcitx5 in the full package upgrade.')
        return
    if changes and not ask('Back up and switch selected apps to native Wayland with Fcitx5?'):
        return
    with locked_state(home, app.state_dir(home)):
        if app.plan(home) != changes:
            raise ValueError('Application compatibility files changed during review. Retry.')
        app.apply(home, changes)
    atomic_file(safe_path(home, WAYLAND_STAMP), (b'complete\n', 0o600))
    print('Native Wayland setup complete. Sign out and back in, then test Compose and the selected apps.')


def bar_update(home):
    """Change only the two previous stock bar values, preserving TOML formatting."""
    try:
        old = desktop.current(home, BAR_CONFIG)
        if not old:
            return None
        data = desktop.toml_data(old)
        gui = desktop.toml_data(desktop.current(home, desktop.OVERRIDE))
        if 'include' in data or 'include' in gui:
            return None
        bar = data['bar']['default']
        overrides = gui.get('bar', {}).get('default', {})
        if (bar.get('position') != 'top' or bar.get('margin_ends') != 10 or
                {'position', 'margin_ends', 'margin_edge', 'background_opacity'} & overrides.keys()):
            return None
        if bar.get('margin_edge') != 8 or bar.get('background_opacity') != 0.85:
            return None
        # Target only the installer's serialized fields. Reject ambiguous matches
        # or changes anywhere else, including multiline strings and other bars.
        text = old[0].decode()
        for key, value in (('margin_edge', 10), ('background_opacity', 0.94)):
            pattern = rf'(?m)^("{key}" = ){re.escape(str(bar[key]))}(?=[ \t]*(?:#.*)?\r?$)'
            text, count = re.subn(pattern, rf'\g<1>{value}', text)
            if count != 1:
                return None
            bar[key] = value
        if tomllib.loads(text) != data:
            return None
        return old, (text.encode(), old[1])
    except (KeyError, ValueError, AttributeError, TypeError, OSError):
        # An unsupported or user-managed bar must not block Lua updates.
        return None


def inspect_files(home, profile, root=ROOT):
    """Compare current bytes with the checkout without trusting stale pending entries."""
    path = safe_path(home, STATE)
    saved = read_file(path)
    record = json.loads(saved[0]) if saved else {}
    if not isinstance(record, dict) or record.get('profile', profile) != profile:
        raise ValueError('Invalid or mismatched desktop migration record.')
    known = record.get('installed', {})
    if not isinstance(known, dict) or any(not isinstance(v, str) or
                                          not re.fullmatch('[a-f0-9]{64}', v)
                                          for v in known.values()):
        raise ValueError('Invalid desktop file fingerprints.')
    desired = candidates(home, profile, root)
    before = {name: desktop.current(home, name) for name in desired}
    changes, conflicts = {}, []
    for name, new in desired.items():
        old = before[name]
        if old and old[0] == new[0] and (name != desktop.PACKAGE_BROWSER or old[1] & 0o100):
            known[name] = digest(new)
        elif (old is None and name not in known) or (old and digest(old) == known.get(name)):
            changes[name] = new
        else:
            conflicts.append(name)
    if profile == 'personal' and not record.get('bar_inset_v1'):
        update = bar_update(home)
        if update:
            before[BAR_CONFIG], changes[BAR_CONFIG] = update
    return path, saved, known, desired, before, changes, conflicts


def reconcile(home, profile, mode, root=ROOT):
    if mode == 'finish':
        try:
            desktop.require_offline()
        except ValueError as exc:
            raise ValueError(f'{exc} Save your work, log out, press Ctrl+Alt+F3, '
                             'sign in and run archcrafted-update --finish again.') from exc
    path, saved, known, desired, before, changes, conflicts = inspect_files(home, profile, root)
    pending = set(conflicts) | set(changes)
    for name in conflicts:
        print(f'Local or unknown version preserved by default: {name}')
        if mode == 'finish' and review(name, before[name], desired[name]):
            changes[name] = desired[name]
    for name in changes:
        detail = ' (bar only, 10 px top margin and 94% opacity)' if name == BAR_CONFIG else ''
        print(f'Proposed desktop update: {name}{detail}')
    if not changes and not conflicts:
        print('Managed desktop files are current.')
    if mode == 'plan':
        return
    offline = set(changes).intersection((BAR_CONFIG,))
    if offline and mode != 'finish':
        try:
            desktop.require_offline()
        except ValueError:
            print('Desktop files in use. Save your work and log out when ready to review them.')
            for name in offline:
                del changes[name]
    if BAR_CONFIG in changes and not ask('Include the Noctalia bar (10 px top margin and 94% opacity)?'):
        del changes[BAR_CONFIG]
        pending.discard(BAR_CONFIG)
    if changes and not ask('Back up and apply the following files: ' + ', '.join(changes)):
        changes.clear()
    if changes:
        if desktop.PACKAGE_BROWSER in changes:
            subprocess.run(['bash', '-n'], input=changes[desktop.PACKAGE_BROWSER][0], check=True)
        if BAR_CONFIG in changes and bar_update(home) != (before[BAR_CONFIG], changes[BAR_CONFIG]):
            raise ValueError('Bar configuration changed during review. Retry.')
        if any(desktop.current(home, name) != old for name, old in before.items()):
            raise ValueError('Configuration changed during review. Retry.')
        backup = desktop.snapshot(desktop.backup_root(home), {n: before[n] for n in changes})
        print(f'Desktop backup: {backup}', flush=True)
        write_changes(home, {n: (before[n], new) for n, new in changes.items()}, backup)
        for name, new in changes.items():
            if desktop.current(home, name) != new:
                raise ValueError(f'Cannot verify {name}. Check backup {backup}.')
            if name != BAR_CONFIG:
                known[name] = digest(new)
        print(f'Desktop files updated and verified: {len(changes)}.')
    pending = sorted(pending.difference(changes))
    result = {'profile': profile, 'installed': known, 'pending': pending}
    if profile == 'personal' and BAR_CONFIG not in pending:
        result['bar_inset_v1'] = True
    entry = (json.dumps(result, sort_keys=True, indent=2).encode() + b'\n', 0o600)
    if saved != entry:
        atomic_file(path, entry)
    if mode == 'finish':
        if pending:
            print(f'Kept your existing files: {len(pending)}. You can review them later with archcrafted-update --plan.')
        else:
            print('Desktop review complete. No desktop changes are pending.')


def main(profile, mode):
    if profile not in ('personal', 'vanilla') or mode not in ('plan', 'apply', 'finish'):
        raise ValueError('Invalid migration arguments.')
    home = desktop.check_environment()
    if os.environ.get('XDG_DATA_HOME') and Path(os.environ['XDG_DATA_HOME']) != home / '.local/share':
        raise ValueError('Custom XDG data directory. Review desktop files manually.')
    os.umask(0o077)
    with contextlib.nullcontext() if mode == 'plan' else desktop.lock(home):
        reconcile(home, profile, mode)
        if mode != 'finish':
            launchers_migration(home, mode)
            defaults_migration(home, mode)
        wayland_migration(home, profile, mode)
        if mode == 'finish':
            print('Type exit, then press Ctrl+Alt+F1 to return to the login screen on most PCs.')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except (ValueError, OSError, EOFError, subprocess.SubprocessError) as exc:
        sys.exit(f'Desktop migration stopped: {exc}')
