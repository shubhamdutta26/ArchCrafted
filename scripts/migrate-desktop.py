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
import tempfile

from cheatsheet_categories import CATEGORY_FILE, category_index
from desktop_prompt import atomic_file, read_file, safe_path, write_changes
from hypr_stow import FILES, HYPR, owned, sources

ROOT = Path(__file__).resolve().parents[1]
STATE = '.local/state/arch-desktop/migrations/002-desktop.json'
MAIN = HYPR + 'hyprland.lua'
BOUNDARY = b'\n-- arch-desktop: phase 2 integration\n'


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


desktop = load_script('apply-desktop')


def digest(entry):
    return hashlib.sha256(entry[0]).hexdigest() if entry else None


def candidates(home, profile, root):
    browser = read_file(safe_path(root, 'scripts/archcrafted-packages.sh'))
    if not browser or not browser[0].strip():
        raise ValueError('Missing package browser source.')
    files = {desktop.PACKAGE_BROWSER: (browser[0], 0o700),
             CATEGORY_FILE: (category_index(profile, root), 0o600)}
    if profile == 'personal' and owned(home, root):
        print('Hyprland is linked to this checkout through Stow. Keeping links.')
        return files
    stock = sources(root)
    if profile == 'personal':
        files.update({name: (entry[0], 0o600) for name, entry in stock.items()})
    else:
        # Preserve the upstream template prefix. A changed tail always requires
        # comparison with the recorded full file or an explicit manual decision.
        old = desktop.current(home, MAIN)
        if old and old[0].count(BOUNDARY) == 1:
            tail = b''.join(stock[HYPR + 'arch-desktop/' + part + '.lua'][0]
                            for part in ('integration', 'applications', 'services'))
            files[MAIN] = (old[0].split(BOUNDARY)[0] + tail, old[1])
        else:
            print('Vanilla Hyprland template missing or unrecognized. Preserving it.')
    return files


def validate(home, entries):
    with tempfile.TemporaryDirectory(prefix='archcrafted-verify-') as tmp:
        stage = Path(tmp)
        for name, entry in entries.items():
            if name in FILES and entry:
                atomic_file(stage / name, entry)
        for extra in ('local.lua', 'noctalia.lua'):
            entry = desktop.current(home, HYPR + extra)
            if entry:
                atomic_file(stage / HYPR / extra, entry)
        result = subprocess.run(['Hyprland', '--verify-config', '-c', str(stage / MAIN)],
                                env=dict(os.environ, ARCH_DESKTOP_VERIFY_CONFIG='1'),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45)
        if result.returncode or b'config ok' not in result.stdout.lower():
            raise ValueError('Staged Hyprland verification failed. Live files unchanged.\n' +
                             result.stdout.decode(errors='replace'))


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
    return path, saved, known, desired, before, changes, conflicts


def reconcile(home, profile, mode, root=ROOT):
    if mode == 'finish':
        desktop.require_offline()
    path, saved, known, desired, before, changes, conflicts = inspect_files(home, profile, root)
    pending = set(conflicts) | set(changes)
    for name in conflicts:
        print(f'Local or unknown version preserved by default: {name}')
        if mode == 'finish' and review(name, before[name], desired[name]):
            changes[name] = desired[name]
    for name in changes:
        print(f'Proposed desktop update: {name}')
    if not changes and not conflicts:
        print('Managed desktop files are current.')
    if mode == 'plan':
        return
    hypr = {name for name in changes if name in FILES}
    if hypr and mode != 'finish':
        try:
            desktop.require_offline()
        except ValueError:
            print('Hyprland changes deferred until logout.')
            for name in hypr:
                del changes[name]
    if changes and not ask('Back up and apply the following files: ' + ', '.join(changes)):
        changes.clear()
    if changes:
        if desktop.PACKAGE_BROWSER in changes:
            subprocess.run(['bash', '-n'], input=changes[desktop.PACKAGE_BROWSER][0], check=True)
        if set(changes) & set(FILES):
            validate(home, {**before, **changes})
        if any(desktop.current(home, name) != old for name, old in before.items()):
            raise ValueError('Configuration changed during review. Retry.')
        backup = desktop.snapshot(desktop.backup_root(home), {n: before[n] for n in changes})
        print(f'Desktop backup: {backup}', flush=True)
        write_changes(home, {n: (before[n], new) for n, new in changes.items()}, backup)
        for name, new in changes.items():
            if desktop.current(home, name) != new:
                raise ValueError(f'Cannot verify {name}. Check backup {backup}.')
            known[name] = digest(new)
        print(f'Applied {len(changes)} desktop file(s).')
    pending = sorted(pending.difference(changes))
    result = {'profile': profile, 'installed': known, 'pending': pending}
    entry = (json.dumps(result, sort_keys=True, indent=2).encode() + b'\n', 0o600)
    if saved != entry:
        atomic_file(path, entry)
    if pending:
        print(f'{len(pending)} desktop file(s) left unchanged. For review, log out and run '
              'archcrafted-update --finish from a local TTY.')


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


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except (ValueError, OSError, EOFError, subprocess.SubprocessError) as exc:
        sys.exit(f'Desktop migration stopped: {exc}')
