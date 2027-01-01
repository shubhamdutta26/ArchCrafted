"""Read-only restart guidance for a completed ArchCrafted package run."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

CORE = {'linux', 'amd-ucode', 'intel-ucode', 'systemd', 'glibc'}
DESKTOP = {'hyprland', 'noctalia', 'mesa', 'aquamarine', 'libinput', 'wayland'}
LABELS = {
    '004-keyboard-shortcuts': 'Remove the old keyboard shortcuts plugin',
    'integration.lua': 'Desktop shortcuts and launcher',
    'animations.lua': 'Window and workspace animations',
    'appearance.lua': 'Window appearance',
    'config.toml': 'Panel appearance',
    'keybindings.lua': 'Keyboard shortcuts',
    'monitors.lua': 'Display settings',
    'workspaces.lua': 'Workspace layout',
    'archcrafted-bookmarks.py': 'Browser bookmark search',
    'package-browser.sh': 'Package manager',
    'rules.lua': 'Window rules',
    'hyprland.lua': 'Desktop configuration',
}
COLORS = {'ok': 32, 'info': 34, 'review': 33, 'error': 31}


def inventory(text):
    packages = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 2 or not re.fullmatch(r'[a-zA-Z0-9@._+-]+', fields[0]):
            return None
        name, version = fields
        if name in packages or '/' in version:
            return None
        packages[name] = version
    return packages or None


def core_package(name):
    return name in CORE or name == 'linux-firmware' or name.startswith('linux-firmware-')


def since_boot(packages, db, boot):
    """Include earlier updates without keeping a separate restart flag."""
    recent = set()
    now = time.time()
    if not 0 < boot <= now or not {'linux', 'glibc', 'systemd'} <= packages.keys():
        raise ValueError('Incomplete system inventory')
    for name, version in packages.items():
        if not core_package(name):
            continue
        desc = db / 'local' / f'{name}-{version}' / 'desc'
        lines = desc.read_text().splitlines()
        installed = int(lines[lines.index('%INSTALLDATE%') + 1])
        if not 0 < installed <= now:
            raise ValueError('Unexpected package timestamp')
        if installed >= boot:
            recent.add(name)
    return recent


def system_state(packages):
    root = Path('/usr/lib/modules') / os.uname().release
    modules = (root / 'modules.dep').is_file()
    try:
        database = subprocess.check_output(['pacman-conf', 'DBPath'], text=True,
                                           timeout=5, stderr=subprocess.DEVNULL).strip()
        if not database.startswith('/'):
            raise ValueError('Unknown database path')
        boot = next(int(row.split()[1]) for row in Path('/proc/stat').read_text().splitlines()
                    if row.startswith('btime '))
        recent = since_boot(packages, Path(database), boot)
    except (OSError, ValueError, IndexError, StopIteration, subprocess.SubprocessError):
        recent = None
    return modules, recent


def pending_files(state, profile):
    try:
        path = state / 'migrations' / '002-desktop.json'
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            return None
        data = json.loads(path.read_text())
        pending = data['pending']
        if (data['profile'] == profile and isinstance(pending, list)
                and all(isinstance(item, str) and item.isprintable() and item for item in pending)):
            return pending
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def desktop_steps(pending):
    count = len(pending)
    yield 'info', f'Optional desktop review ({count} pending)'
    for item in pending[:5]:
        yield '', '  - ' + LABELS.get(Path(item).name, item)
    if count > 5:
        yield '', f'  Plus {count - 5} more. See archcrafted-update --plan.'
    yield '', 'You can keep your current files. To review the proposed changes:'
    yield '', '  1. Save your work and log out of the desktop. Do not just lock it.'
    yield '', '  2. Press Ctrl+Alt+F3 and sign in with your usual account.'
    yield '', '  3. Run archcrafted-update --finish and review the prompts.'
    yield '', '  4. Type exit. Press Ctrl+Alt+F1 to return to login on most PCs.'
    yield '', 'Restarting alone will not apply these files.'


def guidance(changed, modules, recent, session):
    core = {name for name in changed or () if core_package(name)} | (recent or set())
    desktop = sorted(DESKTOP.intersection(changed or ()))
    if not modules:
        if 'linux' in core:
            yield 'review', 'Kernel updated. Check the boot files before restarting.'
        else:
            yield 'review', 'Check the kernel before restarting.'
        yield '', 'The running kernel has no module index. This can happen after a kernel upgrade.'
        yield '', 'Review the kernel and boot image output for errors. Run archcrafted-doctor --system.'
        yield '', 'If the kernel and boot files installed successfully, save your work and run systemctl reboot.'
        yield '', 'If you saw errors or are unsure, stay signed in and resolve them first.'
    elif core:
        reason = ', '.join(sorted(core)[:4])
        if len(core) > 4:
            reason += f' and {len(core) - 4} more'
        yield 'review', 'Restart recommended'
        yield '', f'System components changed since startup ({reason}).'
        yield '', 'Save your work, then choose Restart in the session menu or run systemctl reboot.'
    elif recent is None or changed is None:
        yield 'review', 'Restart status unavailable'
        yield '', 'Review the package output and run archcrafted-doctor --system.'
    else:
        yield 'ok', 'No system restart recommended.'
    if not core and modules and desktop and session:
        yield 'review', 'Save your work, log out and sign back in to reload ' + ', '.join(desktop) + '.'
    elif changed and not core and modules and (not desktop or not session):
        yield '', 'Close and reopen any updated applications that are still running.'


def report(before, after, state, profile, warnings, config, shell):
    changed = None
    if before and after:
        changed = {n for n in before.keys() | after.keys() if before.get(n) != after.get(n)}
    yield '', ''
    if os.path.lexists(state / 'upgrade-pending'):
        yield 'error', 'Upgrade incomplete. Review /var/log/pacman.log before restarting or installing packages.'
        return
    if warnings:
        yield 'review', 'Update finished with warnings'
    else:
        yield 'ok', 'Update complete'
    if changed is None:
        yield 'review', 'Could not compare installed package versions.'
    elif changed:
        yield '', f'Packages changed: {len(changed)} (including additions and removals).'
    else:
        yield '', 'No installed package versions changed.'
    if config == 'clear':
        yield '', 'No pending package configuration files found.'
    elif config == 'pending':
        yield 'review', 'Review the configuration files listed above before replacing any settings.'
    else:
        yield 'review', 'Configuration file check unavailable. Run sudo pacdiff -o to check manually.'
    if shell == 'plugins':
        yield 'review', 'Noctalia configuration is valid. Check plugin updates in Noctalia Settings.'
    elif shell == 'valid':
        yield '', 'Noctalia configuration is valid.'
    else:
        yield 'review', 'Review the Noctalia warning above before signing out.'
    if 'packages' in warnings:
        yield 'review', 'Some optional packages need attention. Review the package warnings above.'
    if 'migration' in warnings:
        yield 'review', 'Some settings could not be updated. Run archcrafted-update --plan.'
    yield '', ''
    modules, recent = system_state(after or {})
    yield from guidance(changed, modules, recent, bool(os.getenv('WAYLAND_DISPLAY')))
    pending = None if 'desktop' in warnings else pending_files(state, profile)
    if pending:
        yield '', ''
        if not modules or shell == 'unknown':
            yield 'review', 'Leave desktop changes for later. Resolve the warnings before signing out.'
            yield '', 'Preview the proposed changes with archcrafted-update --plan.'
        else:
            yield from desktop_steps(pending)
    elif pending is None and 'desktop' not in warnings:
        yield 'review', 'Check pending desktop changes with archcrafted-update --plan.'


def main():
    logfile, profile, warnings, config, shell = sys.argv[1:]
    before, _, after = sys.stdin.read().partition('\n\n')
    rows = list(report(inventory(before), inventory(after), Path(logfile).parent,
                       profile, warnings, config, shell))
    rows += [('', ''), ('info', f'Update log: {logfile}')]
    color = sys.stdout.isatty() and os.getenv('TERM', 'dumb') != 'dumb' and 'NO_COLOR' not in os.environ
    for level, line in rows:
        if color and level:
            print(f'\033[1;{COLORS[level]}m{line}\033[0m')
        else:
            print(line)
    try:
        with open(logfile, 'a') as log:
            for _, line in rows:
                print(line, file=log)
    except OSError:
        print('Could not append the summary to the update log.', file=sys.stderr)


if __name__ == '__main__':
    main()
