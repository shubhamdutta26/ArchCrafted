"""Read-only diagnostics for an installed ArchCrafted machine."""
import argparse
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / 'scripts'))
GROUPS = ('system', 'packages', 'desktop', 'services', 'security', 'hardware')
LEVELS = ('fail', 'warn', 'skip', 'info', 'ok')


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def run(*args):
    env = dict(os.environ, LC_ALL='C', SYSTEMD_COLORS='0', SYSTEMD_PAGER='cat')
    for var in ('BASH_ENV', 'ENV', 'CDPATH'):
        env.pop(var, None)
    return subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, errors='replace', timeout=6)


def clean(text):
    return ''.join(c if c.isprintable() else ' ' for c in text).strip()


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Unexpected file type')
    return path.read_text().strip()


class Doctor:
    def __init__(self, home, system=Path('/'), command=run):
        self.home, self.fs, self.run = home, system, command
        self.state = Path(os.getenv('XDG_STATE_HOME') or home / '.local/state') / 'arch-desktop'
        self.rows = []
        self.profile = None
        self.group = 'system'

    def add(self, key, status, message, hint=''):
        self.rows.append(dict(group=self.group, id=clean(key), status=status,
                              message=clean(message), hint=clean(hint)))

    def probe(self, key, fn, *args):
        try:
            fn(key, *args)
        except subprocess.TimeoutExpired:
            self.add(key, 'warn', 'Check timed out', 'Retry this group when the system is idle.')
        except FileNotFoundError:
            self.add(key, 'warn', 'Required command or file unavailable', 'Check installed packages and paths.')
        except PermissionError:
            self.add(key, 'skip', 'Access denied to this user')
        except (OSError, ImportError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError):
            self.add(key, 'warn', 'Could not verify this check', 'Review the configuration and command availability.')

    def installation(self, key):
        marker = self.state / 'install.lock/run'
        invalid = 'Keep install.lock and review docs/INSTALLATION.md before updating.'
        if not os.path.lexists(marker.parent):
            self.add(key, 'warn', 'No usable installation record', 'Check the user account and XDG state directory.')
            return
        if self.state.is_symlink() or marker.parent.is_symlink() or marker.is_symlink() or not marker.is_file():
            self.add(key, 'fail', 'Invalid installation record', invalid)
            return
        directory = Path(read(marker))
        complete = directory / 'complete'
        if (directory == marker.parent or directory.parent != self.state
                or not re.fullmatch(r'install\.[A-Za-z0-9_-]+', directory.name)
                or directory.is_symlink() or not directory.is_dir() or complete.is_symlink()
                or (complete.exists() and not complete.is_file())):
            self.add(key, 'fail', 'Invalid installation record', invalid)
            return
        if not complete.exists():
            def detail(name, pattern):
                try:
                    value = read(directory / name)
                    if re.fullmatch(pattern, value):
                        return value
                except (OSError, ValueError):
                    pass
                return ''

            profile = detail('desktop-profile', 'personal|vanilla') or 'unknown profile'
            stage = detail('last-stage', r'Stage [1-5]: [a-zA-Z ,.-]+') or 'not recorded'
            log = detail('log-path', re.escape(str(self.state)) + r'/check\.[A-Za-z0-9_-]+\.log')
            self.add(key, 'fail', f'Incomplete installation ({profile}). Last stage started: {stage}',
                     f'Record: {directory}. Review {log or self.state / "check.*.log"}. '
                     'If the installer stopped, keep install.lock and restore the pre-install snapshot or verified backup.')
            return
        path = directory / 'desktop-profile'
        profile = read(path) if os.path.lexists(path) else 'vanilla'
        if profile not in ('vanilla', 'personal'):
            self.add(key, 'fail', 'Unrecognized installation profile', 'Inspect the desktop-profile record.')
            return
        self.profile = profile
        self.add(key, 'ok', f'Completed {profile} installation')
        failures = directory / 'personal-package-failures.txt'
        if not failures.is_symlink() and failures.is_file():
            self.add('optional-history', 'info', 'Optional package failures recorded at install time',
                     f'Historical report: {failures}. Packages may have been repaired since then.')

    def space(self, key, path):
        size = shutil.disk_usage(path)
        free = size.free / 2**30
        low = free < 5
        self.add(key, 'warn' if low else 'ok', f'{free:.1f} GiB available',
                 'Check disk usage before a large upgrade.' if low else '')

    def kernel(self, key):
        release = os.uname().release
        present = (self.fs / 'usr/lib/modules' / release).is_dir()
        self.add(key, 'info' if present else 'warn', release if present else f'Module directory absent for {release}',
                 'Check the kernel upgrade and boot files before rebooting.' if not present else '')

    def quiet_boot(self, key):
        level, message = module('quiet_boot').status(self.fs)
        self.add(key, level, message, 'Review docs/QUIET-BOOT.md.' if level == 'warn' else '')

    def snapshots(self, key):
        if (self.fs / 'var/lib/archcrafted-snapshots.setup-incomplete').exists():
            self.add(key, 'fail', 'Snapshot setup incomplete', 'Review docs/SNAPSHOTS.md before relying on rollback.')
            return
        hooks = self.fs / 'etc/pacman.d/hooks'
        count = sum((hooks / name).is_file() for name in
                    ('04-archcrafted-boot-backup.hook', 'zy-archcrafted-boot-backup.hook'))
        self.add(key, 'warn' if count == 1 else 'info',
                 ['Optional ArchCrafted boot hooks absent', 'Only one boot hook found',
                  'Both boot hooks present. Recovery untested.'][count],
                 'Review docs/SNAPSHOTS.md.' if count == 1 else '')

    def packages(self, key):
        if not self.profile:
            self.add(key, 'skip', 'Installation profile unavailable')
            return
        # Reuse the updater's actual list, including its separate prerequisite.
        result = self.run('bash', '-c', '''
set -eu
ROOT=$1
source "$ROOT/modules/common.sh"
source "$ROOT/modules/manifests.sh"
source "$ROOT/modules/migrations.sh"
migration_missing "$2"
if ! pacman -Q -- pacman-contrib >/dev/null 2>&1; then echo pacman-contrib; fi
''', 'doctor', str(ROOT), self.profile)
        if result.returncode:
            self.add(key, 'warn', 'Package inventory unavailable', 'Check pacman -Qq and the local manifests.')
        elif result.stdout.strip():
            self.add(key, 'warn', 'Missing: ' + ', '.join(result.stdout.split()), 'Run archcrafted-update --plan.')
        else:
            self.add(key, 'ok', 'Required official packages installed')

    def upgrade(self, key):
        busy = (self.fs / 'var/lib/pacman/db.lck').exists()
        pending = os.path.lexists(self.state / 'upgrade-pending')
        if busy or pending:
            self.add(key, 'warn', 'Package operation active or unfinished',
                     'Wait for running transactions. If interrupted, review /var/log/pacman.log before retrying.')
        else:
            self.add(key, 'ok', 'No pending upgrade marker or Pacman lock')

    def config_files(self, key):
        # Count only. Avoid reading file contents or following directory links.
        errors = []
        count = sum(name.endswith(('.pacnew', '.pacsave', '.pacorig'))
                    for _, _, names in os.walk(self.fs / 'etc', onerror=errors.append) for name in names)
        self.add(key, 'warn' if count else 'info',
                 f'{count} pending package configuration file(s) visible under /etc' +
                 (' (partial scan)' if errors else ''), 'Review pacdiff -o before merging.' if count else '')

    def launchers(self, key):
        installer = module('install-updater')
        try:
            missing = installer.setup(self.home, ROOT, preview=True)
        except ValueError:
            self.add(key, 'warn', 'Custom launcher, unit or different checkout', 'Inspect ~/.local/bin and user units.')
            return
        self.add(key, 'warn' if missing else 'ok',
                 'Missing: ' + ', '.join(p.name for p in missing) if missing else 'Updater launchers and units match',
                 'Run bash install.sh --install-updater in the trusted checkout.' if missing else '')

    def desktop(self, key):
        if not self.profile:
            self.add(key, 'skip', 'Installation profile unavailable')
            return
        if (self.state != self.home / '.local/state/arch-desktop' or
                Path(os.getenv('XDG_CONFIG_HOME') or self.home / '.config') != self.home / '.config' or
                Path(os.getenv('XDG_DATA_HOME') or self.home / '.local/share') != self.home / '.local/share'):
            self.add(key, 'skip', 'Custom XDG paths. Compare managed files manually.')
            return
        migration = module('migrate-desktop')
        with contextlib.redirect_stdout(io.StringIO()) as notes:
            *_, changes, conflicts = migration.inspect_files(self.home, self.profile)
        if notes.getvalue():
            self.add('layout', 'info' if 'Stow' in notes.getvalue() else 'warn', notes.getvalue())
        if changes:
            self.add(key, 'warn', 'Pending: ' + ', '.join(changes), 'Review archcrafted-update --plan.')
        if conflicts:
            self.add('local-files', 'info', 'Local or unknown versions: ' + ', '.join(conflicts),
                     'Preserved by default. Review archcrafted-update --plan.')
        if not changes and not conflicts:
            self.add(key, 'ok' if not notes.getvalue() else 'info', 'Checked managed copies match')

    def session(self, key):
        if not os.getenv('HYPRLAND_INSTANCE_SIGNATURE'):
            self.add(key, 'skip', 'No Hyprland session in this terminal')
            return
        result = self.run('hyprctl', 'configerrors')
        if result.returncode:
            self.add(key, 'warn', 'Hyprland IPC unavailable', 'Check hyprctl version in the desktop.')
        elif result.stdout.strip().lower() not in ('', 'ok', '[]'):
            self.add(key, 'fail', 'Hyprland reported configuration errors', 'Run hyprctl configerrors.')
        else:
            self.add(key, 'ok', 'No live Hyprland configuration errors')

    def noctalia(self, key):
        result = self.run('noctalia', 'config', 'validate')
        if result.returncode:
            self.add(key, 'fail', 'Noctalia validation failed', 'Run noctalia config validate.')
        else:
            self.add(key, 'ok', 'Noctalia configuration validates')

    def failed_units(self, key, user):
        args = ['--user'] if user else []
        result = self.run('systemctl', *args, 'list-units', '--failed', '--plain', '--no-legend', '--no-pager')
        if result.returncode:
            self.add(key, 'skip' if user else 'warn', 'Service manager unavailable', 'Retry after a local login.')
            return
        names = [line.split()[0] for line in result.stdout.splitlines() if line.strip()]
        self.add(key, 'fail' if names else 'ok', ', '.join(names) if names else 'No failed units',
                 'Run systemctl ' + ('--user ' if user else '') + '--failed.' if names else '')

    def service(self, key):
        result = self.run('systemctl', 'is-active', key)
        if result.returncode == 0 and result.stdout.strip() == 'active':
            self.add(key, 'ok', 'Active')
        else:
            self.add(key, 'warn', 'Inactive or unavailable', f'Run systemctl status {key}.')

    def firewall(self, key):
        fields = ('UnitFileState', 'ExecMainStartTimestampMonotonic', 'Result', 'ExecMainCode', 'ExecMainStatus')
        result = self.run('systemctl', 'show', '--property=' + ','.join(fields), 'nftables.service')
        props = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
        if result.returncode or not all(k in props for k in fields):
            self.add(key, 'warn', 'Cannot confirm firewall loader status', 'Inspect systemctl status nftables.')
        elif (props['UnitFileState'] == 'enabled' and int(props[fields[1]]) > 0 and props['Result'] == 'success'
              and props['ExecMainCode'] == '1' and props['ExecMainStatus'] == '0'):
            self.add(key, 'ok', 'nftables enabled and loaded successfully. Live rules unverified.')
        else:
            self.add(key, 'fail', 'Expected nftables startup checks failed', 'Inspect systemctl status nftables.')

    def signatures(self, key):
        result = self.run('bash', '-c', '''
source "$1/modules/common.sh"
source "$1/modules/security.sh"
security_package_policy
''', 'doctor', str(ROOT))
        if not result.returncode:
            self.add(key, 'ok', 'Pacman repositories and signature settings match installer policy')
        else:
            self.add(key, 'warn', 'Pacman policy differs or cannot be read', 'Review pacman-conf and docs/SECURITY.md.')

    def fingerprint(self, key):
        pam = module('setup-fingerprint')
        folder = self.fs / 'etc/pam.d'
        files = [folder / name for name in ('sudo', 'polkit-1', 'archcrafted-fingerprint')]
        contents = [pam.rules(read(p)) if os.path.lexists(p) else [] for p in files]
        if not contents[2] and not any('archcrafted-fingerprint' in rule for rules in contents for rule in rules):
            self.add(key, 'info', 'No ArchCrafted administrative fingerprint stack detected')
            return
        helper = self.fs / pam.HELPER_REL
        expected = [pam.rules(pam.managed(pam.SUDO)), pam.rules(pam.managed(pam.POLKIT)), pam.rules(pam.PAM)]
        if (contents != expected or not helper.is_file() or helper.is_symlink()
                or helper.read_text() != pam.HELPER or helper.stat().st_uid or helper.stat().st_mode & 0o022):
            self.add(key, 'warn', 'Fingerprint files differ from the reviewed configuration', 'Review docs/SECURITY.md.')
        else:
            self.add(key, 'ok', 'Managed PAM rules and helper match. Authentication untested.')

    def graphics(self, key):
        vendors = {'0x8086': 'Intel', '0x10de': 'NVIDIA', '0x1002': 'AMD'}
        devices = []
        for pci in sorted((self.fs / 'sys/bus/pci/devices').glob('*')):
            if not (pci / 'class').is_file() or not read(pci / 'class').startswith('0x03'):
                continue
            vendor, device = read(pci / 'vendor'), read(pci / 'device')
            driver = pci / 'driver'
            bound = driver.resolve().name if driver.is_symlink() else 'unbound'
            devices.append(f'{vendors.get(vendor, vendor)} {device} ({bound})')
        unbound = any('(unbound)' in name for name in devices)
        self.add(key, 'warn' if unbound else ('info' if devices else 'skip'),
                 ', '.join(devices) or 'No PCI display adapters visible',
                 'Check lspci -k for unbound display devices.' if unbound else '')

    def panels(self, key):
        paths = sorted((self.fs / 'sys/class/drm').glob('card*-*/status'))
        panels = [p.parent.name for p in paths if read(p) == 'connected']
        self.add(key, 'info' if paths else 'skip', ', '.join(panels) or 'No connected DRM outputs visible')
        if os.getenv('HYPRLAND_INSTANCE_SIGNATURE'):
            result = self.run('hyprctl', '-j', 'monitors')
            if result.returncode:
                self.add('monitors', 'warn', 'Cannot query live outputs', 'Run hyprctl monitors.')
                return
            for monitor in json.loads(result.stdout):
                self.add('monitor-' + monitor['name'], 'info',
                         f"{monitor['width']}×{monitor['height']} @ {monitor['refreshRate']:.2f} Hz, scale {monitor['scale']}")

    def battery(self, key):
        batteries = sorted((self.fs / 'sys/class/power_supply').glob('BAT*'))
        if not batteries:
            self.add(key, 'skip', 'No laptop battery exposed')
        for item in batteries:
            status = read(item / 'status')
            percent = read(item / 'capacity')
            text = f'{item.name} {percent}% ({status})'
            for measure in ('energy', 'charge'):
                full, design = (item / (measure + suffix) for suffix in ('_full', '_full_design'))
                if full.is_file() and design.is_file() and int(read(design)) > 0:
                    text += f', full capacity {100 * int(read(full)) / int(read(design)):.0f}% of design'
                    break
            self.add(key + '-' + item.name, 'info', text)

    def lid(self, key):
        paths = list((self.fs / 'proc/acpi/button/lid').glob('*/state'))
        self.add(key, 'info' if paths else 'skip',
                 ', '.join(read(p).split(':')[-1].strip() for p in paths) or 'No ACPI lid exposed')

    def collect(self, groups):
        if set(groups).intersection(('system', 'desktop', 'packages')):
            self.probe('installation', self.installation)
        checks = {
            'system': [('root-space', self.space, self.fs), ('home-space', self.space, self.home),
                       ('kernel', self.kernel), ('snapshots', self.snapshots), ('quiet-boot', self.quiet_boot)],
            'packages': [('transaction', self.upgrade), ('manifest', self.packages),
                         ('configuration', self.config_files), ('launchers', self.launchers)],
            'desktop': [('desktop-files', self.desktop), ('hyprland', self.session), ('noctalia', self.noctalia)],
            'services': [('system-units', self.failed_units, False), ('user-units', self.failed_units, True),
                         ('NetworkManager.service', self.service), ('greetd.service', self.service)],
            'security': [('firewall', self.firewall), ('package-policy', self.signatures),
                         ('fingerprint', self.fingerprint)],
            'hardware': [('graphics', self.graphics), ('connectors', self.panels), ('lid', self.lid), ('battery', self.battery)]
        }
        for group in GROUPS:
            if group in groups:
                self.group = group
                for check in checks[group]:
                    self.probe(*check)
        totals = {level: sum(row['status'] == level for row in self.rows) for level in LEVELS}
        return dict(schema=1, version=read(ROOT / 'VERSION'), profile=self.profile,
                    checks=self.rows, summary=totals)


LABELS = {
    'root-space': 'Root storage', 'home-space': 'Home storage',
    'transaction': 'Package transaction', 'manifest': 'Required packages',
    'configuration': 'Package config files', 'desktop-files': 'Managed files',
    'local-files': 'Local changes', 'system-units': 'System services',
    'user-units': 'User services', 'package-policy': 'Package signatures',
    'NetworkManager.service': 'NetworkManager', 'greetd.service': 'Login service',
    'connectors': 'Connected outputs', 'lid': 'Laptop lid',
}


def same_filesystem(root, home):
    # Separate Btrfs subvolumes may have different device numbers.
    try:
        if root.stat().st_dev == home.stat().st_dev:
            return True
        def btrfs_uuid(path):
            result = run('findmnt', '--noheadings', '--output', 'FSTYPE,UUID', '--target', str(path))
            fields = result.stdout.split()
            if not result.returncode and len(fields) == 2 and fields[0] == 'btrfs' and fields[1] != '-':
                return fields[1]
            return None
        first = btrfs_uuid(root)
        return bool(first and first == btrfs_uuid(home))
    except (OSError, subprocess.TimeoutExpired):
        return False


def pci_models(system, wanted):
    """Look up only the requested vendor/device pairs in the local PCI database."""
    models = {}
    for location in ('usr/share/hwdata/pci.ids', 'usr/share/misc/pci.ids'):
        try:
            with (system / location).open(encoding='utf-8', errors='replace') as db:
                vendor = None
                for line in db:
                    if not line.strip() or line.startswith('#'):
                        continue
                    if not line.startswith('\t'):
                        vendor = line[:4].lower()
                    elif not line.startswith('\t\t'):
                        fields = line.split(None, 1)
                        if len(fields) == 2:
                            pair = vendor, fields[0].lower()
                            if pair in wanted:
                                models[pair] = clean(fields[1])
                                if models.keys() == wanted:
                                    return models
        except OSError:
            continue
    return models


def graphics_lines(message, system):
    vendors = {'Intel': '8086', 'NVIDIA': '10de', 'AMD': '1002'}
    devices = message.split(', ')
    pairs = {}
    for item in devices:
        match = re.fullmatch(r'(Intel|NVIDIA|AMD|0x[\da-f]{4}) 0x([\da-f]{4}) \([^)]+\)', item)
        if match:
            name, device = match.groups()
            pairs[item] = (vendors.get(name, name[2:]), device)
    models = pci_models(system, set(pairs.values())) if pairs else {}
    for item in devices:
        model = models.get(pairs.get(item))
        if model:
            vendor, rest = item.split(' ', 1)
            if not model.lower().startswith(vendor.lower() + ' '):
                model = vendor + ' ' + model
            item = f'{model}  {rest}'
        yield 'Graphics', item


def display_lines(row, system):
    key, text = row['id'], row['message']
    if key == 'graphics':
        yield from graphics_lines(text, system)
    elif key.startswith('monitor-'):
        name = key.removeprefix('monitor-')
        kind = 'Built-in' if name.startswith(('eDP-', 'LVDS-', 'DSI-')) else 'Display'
        yield f'{kind} ({name})', text
    elif key.startswith('battery-'):
        name = key.removeprefix('battery-')
        charge, _, health = text.removeprefix(name + ' ').partition(', full capacity ')
        yield f'Charge ({name})', charge
        if health:
            yield f'Battery health ({name})', health + ' capacity'
    else:
        yield LABELS.get(key, key.replace('-', ' ').capitalize()), text


def render(report, issues=False, *, system=Path('/'), home=None):
    colors = {'ok': '32', 'warn': '33', 'fail': '31', 'info': '36', 'skip': '90'}
    color = sys.stdout.isatty() and 'NO_COLOR' not in os.environ and os.getenv('TERM') != 'dumb'
    title = 'ArchCrafted Doctor  ' + clean(report['version'])
    if report['profile']:
        title += '  /  ' + report['profile']
    print(title)
    storage = {r['id']: (r['status'], r['message'], r['hint']) for r in report['checks']
               if r['id'] in ('root-space', 'home-space')}
    shared = (len(storage) == 2 and storage['root-space'] == storage['home-space']
              and storage['root-space'][1].endswith('GiB available')
              and same_filesystem(system, home or Path.home()))
    group = None
    for row in report['checks']:
        if issues and row['status'] not in ('warn', 'fail'):
            continue
        if shared and row['id'] == 'home-space':
            continue
        if group != row['group']:
            group = row['group']
            print('\n' + group.upper())
        level = row['status']
        badge = level.upper().ljust(4)
        if color:
            badge = f'\033[{colors[level]}m{badge}\033[0m'
        for index, (label, text) in enumerate(display_lines(row, system)):
            if shared and row['id'] == 'root-space':
                label = 'Root and home storage'
            print(f"  {badge if not index else '    '}  {label:<23} {text}")
        if row['hint']:
            print(' ' * 32 + row['hint'])
    if issues and group is None:
        print('\nNo warnings or failures detected.')
    print('\n' + '   '.join(f'{count} {level.upper()}' for level, count in report['summary'].items()))


def main():
    parser = argparse.ArgumentParser(prog='archcrafted-doctor', description=__doc__, allow_abbrev=False)
    for group in GROUPS:
        parser.add_argument('--' + group, action='store_true', help='inspect ' + group + ' diagnostics')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--issues', action='store_true', help='show warnings and failures plus totals')
    output.add_argument('--json', action='store_true', help='emit a single JSON report')
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Run as your ordinary desktop user.')
    groups = [g for g in GROUPS if getattr(args, g)] or GROUPS
    report = Doctor(Path.home()).collect(groups)
    if args.json:
        print(json.dumps(report, ensure_ascii=True))
    else:
        render(report, args.issues)
    return 1 if report['summary']['fail'] or report['summary']['warn'] else 0


if __name__ == '__main__':
    sys.exit(main())
