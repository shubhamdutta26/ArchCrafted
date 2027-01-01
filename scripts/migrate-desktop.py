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
import tomllib

from desktop_prompt import atomic_file, read_file, safe_path, write_changes, locked_state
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


WAYLAND_STAMP = '.local/state/arch-desktop/migrations/005-native-wayland'
WAYLAND_ENV = HYPR + 'personal/environment.lua'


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
        print('Fcitx5 and the updated personal environment.lua are required before switching launchers.')
        return
    if not app.fcitx_available():
        print('Native Wayland migration deferred: include fcitx5 in the full package upgrade.')
        return
    if not owned(home, ROOT):
        env = desktop.current(home, WAYLAND_ENV)
        source = read_file(ROOT / 'dotfiles/hypr' / WAYLAND_ENV)
        if not env or env[0] != source[0]:
            print('Native Wayland migration deferred: deploy personal/environment.lua via archcrafted-update --finish.')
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


# One-time transition from the former community plugin. Do not manage plugins
# the user chooses to install again after this migration.
OLD_PLUGIN = 'kenn/keybind-cheatsheet'
PICKER_REVIEW = '004-keyboard-shortcuts'
INTEGRATION = HYPR + 'arch-desktop/integration.lua'


def without_plugin(entry):
    """Edit the two relevant TOML fields only. Reject ambiguous edits."""
    data = desktop.toml_data(entry)
    plugins = data.get('plugins', {})
    if not isinstance(plugins, dict):
        raise ValueError('Invalid Noctalia plugin configuration.')
    enabled = plugins.get('enabled', [])
    settings = data.get('plugin_settings', {})
    if not isinstance(enabled, list) or not isinstance(settings, dict):
        raise ValueError('Invalid Noctalia plugin settings.')
    if OLD_PLUGIN not in enabled and OLD_PLUGIN not in settings:
        return entry
    if 'include' in data:
        raise ValueError('Review custom Noctalia plugin configuration manually.')
    text = entry[0].decode()
    plugin = re.escape(OLD_PLUGIN)
    if OLD_PLUGIN in enabled:
        data['plugins']['enabled'] = [p for p in enabled if p != OLD_PLUGIN]
        # Restrict removal to the enabled array and verify the complete TOML below.
        pattern = r"""(?m)^[ \t]*["']?enabled["']?\s*=\s*\[[^\]]*\]"""
        item = rf"""(["']){plugin}\1[ \t]*,?"""
        text = re.sub(pattern, lambda match: re.sub(item, '', match[0]), text)
    if OLD_PLUGIN in settings:
        del settings[OLD_PLUGIN]
        if not settings:
            del data['plugin_settings']
        section = rf"""(?m)^[ \t]*\[\s*["']?plugin_settings["']?\s*\.\s*["']{plugin}["']"""
        text = re.sub(section + r'[^\n]*\n(?:^(?![ \t]*\[).*(?:\n|\Z))*', '', text)
    actual = tomllib.loads(text)
    if actual.get('plugin_settings') == {} and 'plugin_settings' not in data:
        del actual['plugin_settings']
    if actual != data:
        raise ValueError('Unrecognized plugin settings. No cleanup performed.')
    return text.encode(), entry[1]


def legacy_files(home, known):
    edits = {}
    for name in (BAR_CONFIG, desktop.OVERRIDE):
        old = desktop.current(home, name)
        new = without_plugin(old)
        if old != new:
            edits[name] = (old, new)
    for name in desktop.RETIRED_FILES:
        old = desktop.current(home, name)
        if not old:
            continue
        if digest(old) in {
                '8be189a3e519f3025972012a647fea5a79b4b9ae35736b50358852f427102044',
                'c45868b1aeed4ee72b09c8d0f25fd53fee332f8dfcd8147e5c320f782887d216',
                '974a55fed4b84fd46a771427c9764b40223b0dad243bd0b8a20c676deb093cbe',
                known.get(desktop.CATEGORY_FILE)}:
            edits[name] = (old, None)
        else:
            print(f'Keeping modified legacy file: {name}')
    # Never touch the shared git source cache or unrelated plugins.
    base = '.local/state/noctalia/plugins/'
    directories = []
    for sub in ('materialized', 'data'):
        parent = safe_path(home, base + sub)
        # A source may add one directory above the author/plugin pair.
        paths = [parent / OLD_PLUGIN]
        if sub == 'materialized':
            paths.extend(parent.glob('*/' + OLD_PLUGIN))
        for path in paths:
            name = str(path.relative_to(home))
            if safe_path(home, name).is_dir():
                directories.append(name)
    return edits, sorted(directories)


def retire_plugin(home, profile, root, mode, known, desired):
    edits, directories = legacy_files(home, known)
    if not edits and not directories:
        return True
    print('Retire old Keybind Cheatsheet after switching Super+K to Noctalia dmenu.')
    if mode != 'finish':
        print('After logging out, run archcrafted-update --finish to complete the switch.')
        return False
    name = MAIN if profile == 'vanilla' else INTEGRATION
    if name in desired:
        live = desktop.current(home, name)
        ready = live and live[0] == desired[name][0]
    else:
        ready = profile == 'personal' and owned(home, root)
    if not ready:
        print('Keeping plugin until the managed Super+K binding is installed.')
        return False
    for item in [*edits, *directories]:
        print(f'  {item}')
    if not ask('Back up and remove the old shortcuts plugin and its settings?'):
        return False
    check_picker()
    if legacy_files(home, known) != (edits, directories):
        raise ValueError('Plugin files changed during review. Retry.')
    backup = desktop.snapshot(desktop.backup_root(home), {n: pair[0] for n, pair in edits.items()})
    print(f'Shortcuts backup: {backup}', flush=True)
    moved = []
    try:
        for item in directories:
            dest = backup / 'retired' / item
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            safe_path(home, item).rename(dest)
            moved.append((item, dest))
        if edits:
            write_changes(home, edits, backup)
    except BaseException:
        for item, dest in reversed(moved):
            dest.rename(safe_path(home, item))
        raise
    print('Old plugin removed. Press Super+K after signing in.')
    return True


def check_picker():
    result = subprocess.run(['noctalia', 'dmenu', '--help'], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=10)
    if result.returncode or b'--prompt' not in result.stdout + result.stderr:
        raise ValueError('Update Noctalia for dmenu support before switching Super+K.')


def reconcile(home, profile, mode, root=ROOT):
    if mode == 'finish':
        try:
            desktop.require_offline()
        except ValueError as exc:
            raise ValueError(f'{exc} Save your work, log out, press Ctrl+Alt+F3, '
                             'sign in and run archcrafted-update --finish again.') from exc
    path, saved, known, desired, before, changes, conflicts = inspect_files(home, profile, root)
    retired = bool(saved and json.loads(saved[0]).get('shortcuts_v1') is True)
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
        if not retired:
            retire_plugin(home, profile, root, mode, known, desired)
        return
    offline = set(changes).intersection((*FILES, BAR_CONFIG))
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
        if set(changes) & set(FILES):
            validate(home, {**before, **changes})
            if INTEGRATION in changes or (profile == 'vanilla' and MAIN in changes):
                check_picker()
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
    if not retired:
        try:
            retired = retire_plugin(home, profile, root, mode, known, desired)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f'Shortcut cleanup deferred: {exc}')
        if not retired:
            pending.add(PICKER_REVIEW)
    if retired:
        known.pop(desktop.CATEGORY_FILE, None)
    pending = sorted(pending.difference(changes))
    result = {'profile': profile, 'installed': known, 'pending': pending, 'shortcuts_v1': retired}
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
