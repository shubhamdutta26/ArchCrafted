#!/usr/bin/env python3
"""Preview, apply, or roll back the personal desktop profile (local user only)."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import tomllib

from install_personal_wallpapers import plan_wallpapers, install_wallpapers
from hypr_stow import HYPR, LUA, owned, without_owned

from desktop_prompt import (atomic_file, external_bashrc, prompt_entry, read_file, safe_path, verify_bash,
                            checked_user_home, locked_state, write_changes)
from personal_shell import personal_entry
from desktop_preferences import (ensure_screenshots, screenshot_path, with_defaults,
                                 ensure_wallpapers, wallpaper_path, dump_toml as dump)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'profiles/personal'
NOCT = '.config/noctalia/'
# Exact previous installer-managed bytes, not arbitrary user configuration.
LEGACY_INTEGRATION = (b'# Only integration settings; leave appearance and other defaults upstream.\n'
                      b'[shell]\npolkit_agent = true\nsetup_wizard_enabled = false\n')
PRE_SYNC_INTEGRATION = (LEGACY_INTEGRATION +
                        b'\n# Keep privileged login-screen changes explicit.\n'
                        b'[shell.greeter_sync]\nauto_sync = false\n\n'
                        b'# Vanilla defaults; the personal profile may select additional templates.\n'
                        b'[theme.templates]\nenable_community_templates = true\ncommunity_ids = ["strata"]\n')
PRE_APP_THEMES_INTEGRATION = (LEGACY_INTEGRATION +
                              b'\n'
                              b'# Greeter auto-sync defaults to off upstream; personal profile opts in.\n'
                              b'\n'
                              b'# Vanilla defaults; the personal profile may select additional templates.\n'
                              b'[theme.templates]\n'
                              b'enable_community_templates = true\n'
                              b'community_ids = ["strata"]\n')
KITTY = '.config/kitty/kitty.conf'
KITTY_THEME = '.config/kitty/themes/noctalia.conf'
KITTY_THEME_INCLUDE = b'include themes/noctalia.conf\n'
XDG_TERMINALS = '.config/xdg-terminals.list'
FONTCONF = '.config/fontconfig/conf.d/60-arch-desktop-fonts.conf'
TOOLKIT_FONTS = ('.config/gtk-3.0/settings.ini', '.config/gtk-4.0/settings.ini',
                 '.config/qt5ct/qt5ct.conf', '.config/qt6ct/qt6ct.conf')
OVERRIDE = '.local/state/noctalia/settings.toml'
BACKUPS = '.local/state/arch-desktop/desktop-backups'
# Keep older snapshots restorable even after retiring plugin metadata.
CATEGORY_FILE = '.config/noctalia/archcrafted-keybind-categories.lua'
RETIRED_FILES = (CATEGORY_FILE, '.local/share/archcrafted/cheatsheet-first-login.py',
                 '.local/share/archcrafted/cheatsheet-first-login.lua')
AUTOSTART = '.config/systemd/user/archcrafted-autostart.target'
PACKAGE_BROWSER = '.local/share/archcrafted/package-browser.sh'
BOOKMARKS = '.local/share/archcrafted-bookmarks/archcrafted-bookmarks.py'
BOOKMARK_UNITS = tuple('.config/systemd/user/archcrafted-bookmarks.' + ext for ext in ('service', 'timer'))
NVIM_THEME = ('.config/nvim/colors/archcrafted_nord.lua',
              '.config/nvim/lua/plugins/zz_archcrafted_theme.lua')
ALLOWED = {*(HYPR + name for name in LUA), NOCT + 'config.toml',
           NOCT + 'arch-desktop.toml', OVERRIDE, FONTCONF, KITTY, XDG_TERMINALS,
           '.config/mimeapps.list', '.config/environment.d/90-archcrafted-defaults.conf',
           '.local/share/applications/archcrafted-lazyvim.desktop', *RETIRED_FILES, AUTOSTART, PACKAGE_BROWSER,
           BOOKMARKS, *BOOKMARK_UNITS, *TOOLKIT_FONTS, *NVIM_THEME, '.bashrc'}


def check_environment():
    home = checked_user_home()
    if any(os.environ.get(v) for v in ('NOCTALIA_CONFIG_HOME', 'NOCTALIA_STATE_HOME')):
        raise ValueError('Custom Noctalia directories are not supported.')
    return home


def require_offline():
    if (not sys.stdin.isatty() or any(os.environ.get(v) for v in
            ('WAYLAND_DISPLAY', 'DISPLAY', 'HYPRLAND_INSTANCE_SIGNATURE', 'SSH_CONNECTION'))
            or os.environ.get('XDG_SESSION_TYPE', 'tty') != 'tty'):
        raise ValueError('Log out of the graphical desktop and use a local TTY.')
    for name in ('Hyprland', 'hyprland', 'noctalia'):
        result = subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', name], stdout=subprocess.DEVNULL)
        if result.returncode != 1:
            raise ValueError(f'Process {name} is running or could not be checked. Log out first.')


def current(home, relative):
    return read_file(safe_path(home, relative))


def toml_data(entry):
    return tomllib.loads(entry[0].decode()) if entry else {}


def overlay(old, new):
    for key, value in new.items():
        if isinstance(value, dict):
            if not isinstance(old.get(key), dict):
                old[key] = {}
            overlay(old[key], value)
        else:
            old[key] = value
    return old


def prune(old, managed):
    for key, value in managed.items():
        if key not in old:
            continue
        if isinstance(value, dict) and isinstance(old[key], dict):
            prune(old[key], value)
            if not old[key]:
                del old[key]
        else:
            del old[key]
    return old


def source(path):
    entry = read_file(path)
    if not entry or not entry[0].strip():
        raise ValueError(f'Missing or empty profile source: {path}')
    return entry[0]


def merge_toolkit_settings(existing, defaults, palette_path=None):
    # QSettings INI values may contain percent signs, escaped strings or commas.
    # Do not interpolate or lowercase keys; leave unrelated values intact.
    def parse(raw):
        ini = configparser.ConfigParser(interpolation=None, delimiters=('=',))
        ini.optionxform = str
        try:
            ini.read_string(raw.decode('utf-8'))
        except configparser.Error as exc:
            raise ValueError(f'Toolkit INI requires manual review: {exc}') from exc
        return ini
    old = parse(existing[0]) if existing else parse(b'')
    new = parse(defaults)
    if palette_path is not None:
        # Qt reads an absolute path; resolve it for this installation only.
        # Quote INI values containing special characters for QSettings.
        path = str(palette_path).replace('\\', '\\\\').replace('"', '\\"')
        if any(c in path for c in ',;= "\\'):
            path = '"' + path + '"'
        if any(c in path for c in '\r\n'):
            raise ValueError('Qt palette path contains a newline; review manually.')
        new.set('Appearance', 'color_scheme_path', path)
    changed = existing is None
    for section in new.sections():
        if not old.has_section(section):
            old.add_section(section)
            changed = True
        for key, value in new.items(section):
            if old.get(section, key, fallback=None) != value:
                old.set(section, key, value)
                changed = True
    if not changed:
        return existing
    from io import StringIO
    out = StringIO()
    old.write(out, space_around_delimiters=False)
    return (out.getvalue().encode('utf-8'), existing[1] if existing else 0o600)


def bookmark_files(root):
    script = source(root / 'scripts/archcrafted-bookmarks.py')
    compile(script, 'archcrafted-bookmarks.py', 'exec')
    return {BOOKMARKS: (script, 0o700),
            **{name: (source(root / 'systemd/user' / Path(name).name), 0o600)
               for name in BOOKMARK_UNITS}}


def build(home, *, greeter_sync=True, require_lazyvim=False):
    owned(home, ROOT)  # Reject partial or foreign links before any assets are written.
    changes = {name: (source(PROFILE / name.removeprefix('.config/')), 0o600)
               for name in (FONTCONF, KITTY)}
    changes[AUTOSTART] = (source(ROOT / 'systemd/user/archcrafted-autostart.target'), 0o644)
    changes.update(bookmark_files(ROOT))
    changes[PACKAGE_BROWSER] = (source(ROOT / "scripts/archcrafted-packages.sh"), 0o700)
    # The combined installer bootstraps LazyVim before deploying this profile.
    # Don't create an editor config when LazyVim isn't installed, or replace
    # an unrelated user's file. Noctalia retains ownership of its outputs.
    # A full personal installation has already run lazyvim_install. Its
    # bootstrap evidence, not the optional starter metadata, is authoritative.
    if require_lazyvim:
        for name in ('.config/nvim/init.lua', '.config/nvim/lazy-lock.json'):
            entry = current(home, name)
            if not entry or not entry[0].strip():
                raise ValueError(f'LazyVim bootstrap incomplete: {name}')
    if require_lazyvim or current(home, '.config/nvim/lazyvim.json') is not None:
        for name in NVIM_THEME:
            entry = (source(PROFILE / name.removeprefix('.config/')), 0o600)
            existing = current(home, name)
            if existing is not None and existing[0] != entry[0]:
                raise ValueError(f'Existing personal theme file differs: {name}; review manually.')
            changes[name] = entry
    # Noctalia adds the include on first generation. Retain it on profile
    # reapplication when a palette is already present, without managing the
    # generated file or referencing a missing palette on first login.
    if (home / KITTY_THEME).is_file():
        raw, mode = changes[KITTY]
        if KITTY_THEME_INCLUDE.strip() not in raw.splitlines():
            changes[KITTY] = (raw.rstrip(b'\n') + b'\n' + KITTY_THEME_INCLUDE, mode)
    changes[XDG_TERMINALS] = (source(ROOT / "config/xdg-terminals.list"), 0o600)
    for name in TOOLKIT_FONTS:
        palette_path = (home / Path(name).parent / 'colors/noctalia.conf'
                        if name.endswith(('qt5ct.conf', 'qt6ct.conf')) else None)
        changes[name] = merge_toolkit_settings(current(home, name),
            source(PROFILE / name.removeprefix('.config/')), palette_path)
    # Only known files are managed; generated theme and local.lua remain untouched.
    for name in LUA:
        src = ROOT / 'dotfiles/hypr/.config/hypr' / name
        changes[HYPR + name] = (source(src), 0o600)
    config_dir = safe_path(home, '.config/noctalia')
    if config_dir.exists():
        for path in config_dir.glob('*.toml'):
            if path.name not in ('config.toml', 'arch-desktop.toml'):
                raise ValueError(f'Additional Noctalia TOML: {path}; review manually.')
    personal = source(PROFILE / 'noctalia/config.toml')
    integration = source(ROOT / 'config/noctalia/arch-desktop.toml')
    old_config = current(home, NOCT + 'config.toml')
    old_state = current(home, OVERRIDE)
    old_data = toml_data(old_config)
    state_data = toml_data(old_state)
    old_integration = current(home, NOCT + 'arch-desktop.toml')
    if old_integration and old_integration[0] not in (integration, LEGACY_INTEGRATION, PRE_SYNC_INTEGRATION,
                                                 PRE_APP_THEMES_INTEGRATION):
        raise ValueError('Existing Noctalia installer integration differs; review manually.')
    if 'include' in old_data or 'include' in state_data:
        raise ValueError('Custom Noctalia includes require manual review.')
    defaults = tomllib.loads(integration.decode())
    # Theme integration is a default, not a forced replacement of the profile's
    # template list. Other integration settings remain authoritative.
    theme_defaults = defaults.pop('theme', {})
    managed = overlay({'theme': theme_defaults}, with_defaults(tomllib.loads(personal.decode())))
    managed = overlay(managed, defaults)
    if not greeter_sync:
        managed.setdefault('shell', {}).setdefault('greeter_sync', {})['auto_sync'] = False
    # A provisioned updater layout is user-owned after first login; applying
    # the personal profile must not remove those widgets or GUI lane edits.
    if any('yuuto/arch-updater' in data.get('plugin_settings', {})
           or 'yuuto/arch-updater' in data.get('plugins', {}).get('enabled', [])
           for data in (old_data, state_data)):
        for lane in ('center', 'end', 'start'):
            managed.get('bar', {}).get('default', {}).pop(lane, None)
    # Preserve unrelated machine-local settings, but explicitly apply profile
    # and integration values. GUI overrides for these keys must not win.
    # A declared initial wallpaper is a fallback, not a reset of a user's choice.
    initial_wallpaper = managed['wallpaper'].pop('default', {})
    # Favorites are starter presets, not a reset of local favorites or removals.
    initial_favorites = managed['wallpaper'].pop('favorite', [])
    merged = overlay(old_data, managed)
    merged['wallpaper'].setdefault('favorite', initial_favorites)
    for key, value in initial_wallpaper.items():
        merged['wallpaper'].setdefault('default', {}).setdefault(key, value)
    changes[NOCT + 'config.toml'] = (old_config[0] if old_config and merged == toml_data(old_config) else dump(merged), 0o600)
    changes[NOCT + 'arch-desktop.toml'] = (integration, 0o600)
    remaining = prune(state_data, managed)
    if old_state is not None and remaining != toml_data(old_state):
        changes[OVERRIDE] = (dump(remaining), 0o600) if remaining else None
    if not external_bashrc(home):
        changes['.bashrc'] = personal_entry(prompt_entry(current(home, '.bashrc')))
    return changes


def validate(home, changes):
    with tempfile.TemporaryDirectory(prefix='arch-desktop-verify-') as tmp:
        stage = Path(tmp)
        for name, entry in changes.items():
            if name.startswith(HYPR):
                atomic_file(stage / 'hypr' / name[len(HYPR):], entry)
            elif name.startswith(NOCT):
                atomic_file(stage / 'noctalia' / name[len(NOCT):], entry)
        state = changes.get(OVERRIDE, current(home, OVERRIDE))
        if state:
            atomic_file(stage / 'state/noctalia/settings.toml', state)
        for name in ('local.lua', 'noctalia.lua'):
            entry = current(home, HYPR + name)
            if entry:
                atomic_file(stage / 'hypr' / name, entry)
        env = dict(os.environ, NOCTALIA_CONFIG_HOME=str(stage), NOCTALIA_STATE_HOME=str(stage / 'state'))
        result = subprocess.run(['noctalia', 'config', 'validate'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            print((result.stdout + result.stderr).decode(errors='replace'), file=sys.stderr)
            raise ValueError('Staged merged Noctalia configuration failed validation; review diagnostics locally.')
        result = subprocess.run(['Hyprland', '--verify-config', '-c', str(stage / 'hypr/hyprland.lua')],
                                env=dict(os.environ, ARCH_DESKTOP_VERIFY_CONFIG='1'),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode or b'config ok' not in result.stdout.lower():
            print(result.stdout.decode(errors='replace'), file=sys.stderr)
            raise ValueError('Staged Hyprland configuration failed validation; review diagnostics locally.')
        verify_bash(changes.get('.bashrc'))


def backup_root(home):
    root = safe_path(home, BACKUPS)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not root.is_dir() or root.stat().st_mode & 0o077:
        raise ValueError('Backup directory must be private (0700).')
    return root


def lock(home):
    return locked_state(home, backup_root(home))


def snapshot(root, entries):
    backup = Path(tempfile.mkdtemp(prefix='backup-', dir=root))
    meta = {}
    for i, (name, entry) in enumerate(entries.items()):
        if entry is None:
            meta[name] = None
        else:
            content, mode = entry
            filename = f'{i}.bin'
            atomic_file(backup / filename, (content, 0o600))
            meta[name] = {'file': filename, 'mode': mode}
    atomic_file(backup / 'manifest.json', (json.dumps(meta, indent=2).encode(), 0o600))
    return backup


def load_snapshot(root, ident):
    if not re.fullmatch(r'backup-[a-zA-Z0-9_-]+', ident):
        raise ValueError('Use a backup ID from --list-backups.')
    directory = root / ident
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('Backup not found or unsafe.')
    meta = json.loads(source(directory / 'manifest.json'))
    if not isinstance(meta, dict) or not meta or not set(meta) <= ALLOWED:
        raise ValueError('Invalid backup manifest.')
    entries = {}
    for name, item in meta.items():
        if item is None:
            entries[name] = None
        else:
            filename, mode = item['file'], item['mode']
            if not re.fullmatch(r'[0-9]+\.bin', filename) or type(mode) is not int or not 0 <= mode <= 0o777:
                raise ValueError('Invalid backup file or mode.')
            entry = read_file(directory / filename)
            if entry is None:
                raise ValueError('Backup data missing.')
            entries[name] = (entry[0], mode)
    return entries


def transact(home, root, changes):
    before = {name: current(home, name) for name in changes}
    changes = {name: entry for name, entry in changes.items() if entry != before[name]}
    if not changes:
        print('No changes required.')
        return
    original = {name: before[name] for name in changes}
    backup = snapshot(root, original)
    print(f'Backup: {backup}\nRollback ID: {backup.name}', flush=True)
    write_changes(home, {name: (original[name], entry) for name, entry in changes.items()},
                  backup, writer=atomic_file)
    print(f'{len(changes)} files updated. Log in again to load the desktop.')


def interrupted(signum, frame):
    raise InterruptedError(f'Interrupted by signal {signum}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--apply', action='store_true', help='apply the validated profile after logout')
    actions.add_argument('--rollback', metavar='BACKUP_ID', help='restore previous file contents after logout')
    actions.add_argument('--list-backups', action='store_true')
    parser.add_argument('--no-greeter-sync', action='store_true',
                        help='disable automatic greeter sync when using the official fallback')
    parser.add_argument('--require-lazyvim', action='store_true',
                        help='require the bootstrapped editor and deploy both fallback files')
    args = parser.parse_args()
    if args.no_greeter_sync and (args.rollback or args.list_backups):
        parser.error('--no-greeter-sync is for profile preview or apply only')
    if args.require_lazyvim and (args.rollback or args.list_backups):
        parser.error('--require-lazyvim is for profile preview or apply only')
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        home = check_environment()
        if args.list_backups:
            root = safe_path(home, BACKUPS)
            if root.is_dir():
                for item in sorted(root.glob('backup-*'), key=lambda p: p.stat().st_mtime, reverse=True):
                    if not item.is_symlink() and (item / 'manifest.json').is_file():
                        print(item.name)
            return 0
        if args.apply or args.rollback:
            require_offline()
            with lock(home) as root:
                if args.rollback:
                    changes = load_snapshot(root, args.rollback)
                    if any(name.startswith(HYPR) for name in changes) and owned(home, ROOT):
                        raise ValueError('Restore ordinary copies using stow-hypr.py --restore-copies before rolling back Hyprland.')
                else:
                    if not shutil.which('starship'):
                        raise ValueError('Starship missing. Install with sudo pacman -Syu --needed starship first.')
                    changes = build(home, greeter_sync=not args.no_greeter_sync,
                                    require_lazyvim=args.require_lazyvim)
                    validate(home, changes)
                    changes = without_owned(home, ROOT, changes)
                    assets = plan_wallpapers(home, ROOT / "wallpapers")
                    ensure_screenshots(home)
                    ensure_wallpapers(home)
                    install_wallpapers(home, assets)
                transact(home, root, changes)
                if args.require_lazyvim:
                    for name in NVIM_THEME:
                        if current(home, name) != changes[name]:
                            raise ValueError(f'LazyVim fallback verification failed: {name}')
        else:
            changes = build(home, greeter_sync=not args.no_greeter_sync,
                                    require_lazyvim=args.require_lazyvim)
            validate(home, changes)
            changes = without_owned(home, ROOT, changes)
            if not screenshot_path(home).exists():
                print("WOULD CREATE DIRECTORY: Pictures/Screenshots")
            if not wallpaper_path(home).exists():
                print("WOULD CREATE DIRECTORY: Pictures/Wallpapers")
            for relative, _ in plan_wallpapers(home, ROOT / "wallpapers"):
                print(f"WOULD COPY WALLPAPER: {relative}")
            changed = [name for name, entry in changes.items() if current(home, name) != entry]
            for name in changed:
                print(f'WOULD UPDATE: {name}')
            print(f'{len(changed)} file(s) would change. No live files changed.')
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print(f'Desktop operation failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
