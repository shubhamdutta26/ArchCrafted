#!/usr/bin/env python3
"""Local, read-only ArchCrafted health snapshot. Never repair or update."""
import argparse
from collections import Counter
from datetime import datetime
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
GIB = 1024 ** 3
MIB = 1024 ** 2
REPOS = {'core', 'extra', 'multilib'}
LAUNCHERS = ('archcrafted-update', 'archcrafted-checkupdates', 'archcrafted-checkrepo')


def query(*args, timeout=8):
    """Return a completed local probe or None; never forward raw diagnostics."""
    env = dict(os.environ, LC_ALL='C', SYSTEMD_COLORS='0', SYSTEMD_PAGER='cat',
               NO_COLOR='1', PYTHONDONTWRITEBYTECODE='1')
    try:
        return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, errors='replace', env=env, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def successful(result):
    return result is not None and result.returncode == 0


def signature_ok(output):
    # Match modules/security.sh: required, trusted package signatures;
    # database signatures may be optional under the official Arch policy.
    levels = set(output.split())
    return {'PackageRequired', 'PackageTrustedOnly'} <= levels and not (
        {'PackageOptional', 'PackageNever', 'PackageTrustAll'} & levels)


def read_regular(path, limit=4096, *, owner=None, tail=False):
    """Bounded, no-follow read of known files; no FIFO/device access."""
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('Not an expected regular file.')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino)
                or (owner is not None and (info.st_uid != owner or info.st_mode & 0o022))):
            raise ValueError('Not an expected regular file.')
        if tail:
            stream.seek(max(0, info.st_size - limit))
        elif info.st_size > limit:
            raise ValueError('Oversized record.')
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Oversized record.')
        return data.decode('utf-8', errors='replace')


def owned_directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError('Unsafe state directory.')


def record_directory(state, kind):
    """Only accept a direct, owned install/update record under the state root."""
    owned_directory(state)
    if kind == 'install':
        owned_directory(state / 'install.lock')
        pointer = state / 'install.lock/run'
    else:
        pointer = state / 'update.latest'
    name = read_regular(pointer, owner=os.getuid()).strip()
    path = Path(name)
    if path.parent != state or not re.fullmatch(kind + r'\.[A-Za-z0-9]+', path.name):
        raise ValueError('Invalid record pointer.')
    owned_directory(path)
    return path


def parse_transaction(log):
    """Most recent visible ALPM transaction event in a bounded log tail."""
    for line in reversed(log.splitlines()):
        match = re.fullmatch(r'\[([^\]]+)\] \[ALPM\] transaction (started|completed)', line)
        if match:
            stamp = datetime.fromisoformat(match[1])
            if stamp.tzinfo is None:
                raise ValueError('Timestamp missing timezone.')
            return stamp.timestamp(), match[2]
    return None


def disk_result(path, warn, fail):
    fs = os.statvfs(path)
    if fs.f_blocks <= 0 or fs.f_frsize <= 0:
        raise ValueError('Unknown filesystem capacity.')
    available = fs.f_bavail * fs.f_frsize
    used = (fs.f_blocks - fs.f_bfree) * fs.f_frsize
    percent = round(100 * used / max(1, available + used))
    level = 'FAIL' if available < fail else 'WARN' if available < warn or percent >= 95 else 'PASS'
    return level, f'{available / GIB:.2f} GiB available, {percent}% used'


class Doctor:
    def __init__(self, home, root=ROOT, system=Path('/'), env=None, run=query):
        self.home, self.root, self.system = home, root, system
        self.env = os.environ if env is None else env
        self.probe = run
        self.deadline = time.monotonic() + 45
        self.results = []
        self.state = Path(self.env.get('XDG_STATE_HOME') or home / '.local/state') / 'arch-desktop'
        self.db = self.log = None
        self.cache = []
        self.lock_clear = False

    def run(self, *args, timeout=8):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            return None
        return self.probe(*args, timeout=min(timeout, remaining))

    def add(self, level, label, message):
        self.results.append((level, label, message))

    def path(self, absolute):
        return self.system / str(absolute).lstrip('/')

    def platform_check(self):
        try:
            os_release = read_regular(self.path('/etc/os-release').resolve())
            arch = re.search(r'^ID=(arch|"arch")$', os_release, re.M)
            pid1 = self.path('/proc/1/comm').read_text().strip()
        except (OSError, ValueError):
            self.add('UNKNOWN', 'Platform', 'Cannot establish OS and init system.')
            return False
        if not arch or platform.machine() != 'x86_64' or pid1 != 'systemd' or self.path('/run/archiso/bootmnt').exists():
            self.add('FAIL', 'Platform', 'Expected installed Arch Linux x86_64 with systemd (not a live ISO).')
            return False
        self.add('PASS', 'Platform', 'Installed Arch Linux x86_64 with systemd.')
        return True

    def config_paths(self):
        for key, attr in (('DBPath', 'db'), ('LogFile', 'log'), ('CacheDir', 'cache')):
            result = self.run('pacman-conf', key)
            paths = result.stdout.strip().splitlines() if successful(result) else []
            if not paths or any(not Path(p).is_absolute() or any(ord(c) < 32 for c in p) for p in paths):
                continue
            if attr == 'cache':
                self.cache = [self.path(p) for p in paths]
            elif len(paths) == 1:
                setattr(self, attr, self.path(paths[0]))

    def storage(self):
        targets = [('Root filesystem', self.path('/'), 5 * GIB, GIB),
                   ('Home filesystem', self.home, GIB, 128 * MIB),
                   ('Boot directory', self.path('/boot'), 256 * MIB, 64 * MIB)]
        efi = self.path('/efi')
        if efi.is_dir():
            targets.append(('EFI directory', efi, 256 * MIB, 64 * MIB))
        if self.cache:
            for index, path in enumerate(self.cache, 1):
                targets.append((f'Pacman cache {index}', path, 5 * GIB, GIB))
        else:
            self.add('UNKNOWN', 'Pacman cache', 'Configured cache location not available.')
        for label, path, warn, fail in targets:
            try:
                if not path.is_dir():
                    raise ValueError('Missing directory.')
                level, detail = disk_result(path, warn, fail)
                if label in ('Boot directory', 'EFI directory') and not path.is_mount():
                    detail += '; not detected as a separate mount, confirm boot layout'
                self.add(level, label, detail)
            except (OSError, ValueError):
                self.add('UNKNOWN', label, 'Filesystem capacity unavailable.')

    def packages(self):
        global_policy = self.run('pacman-conf', 'SigLevel')
        repos = self.run('pacman-conf', '--repo-list')
        if not successful(global_policy) or not successful(repos):
            self.add('UNKNOWN', 'Package signatures', 'Effective policy could not be read.')
        elif not signature_ok(global_policy.stdout) or not set(repos.stdout.split()) <= REPOS or not repos.stdout.split():
            self.add('FAIL', 'Package signatures', 'Weak global signature policy or unreviewed/absent repository.')
        else:
            policies = [self.run('pacman-conf', '--repo', repo, 'SigLevel') for repo in repos.stdout.split()]
            if any(not successful(p) for p in policies):
                self.add('UNKNOWN', 'Package signatures', 'At least one repository policy unavailable.')
            elif any(not signature_ok(p.stdout.strip() or global_policy.stdout) for p in policies):
                self.add('FAIL', 'Package signatures', 'A repository overrides the required trusted package policy.')
            else:
                self.add('PASS', 'Package signatures', 'Required trusted signatures for configured official repositories.')
        if self.db is None or not self.db.is_dir():
            self.add('UNKNOWN', 'Pacman transaction', 'Configured database path unavailable.')
        else:
            try:
                (self.db / 'db.lck').lstat()
                self.add('FAIL', 'Pacman transaction', 'Database is locked. Do not start another package manager or remove the lock.')
            except FileNotFoundError:
                self.lock_clear = True
                self.add('PASS', 'Pacman transaction', 'No database lock observed (point-in-time only).')
            except OSError:
                self.add('UNKNOWN', 'Pacman transaction', 'Cannot determine database lock status.')
        if not self.lock_clear:
            self.add('UNKNOWN', 'Local package database', 'Skipped while lock status is not clear.')
        else:
            consistency = self.run('pacman', '-Dk', timeout=15)
            if consistency is None:
                self.add('UNKNOWN', 'Local package database', 'Consistency probe unavailable or timed out.')
            elif consistency.returncode != 0:
                self.add('FAIL', 'Local package database', 'Consistency probe did not pass; inspect pacman -Dk locally.')
            else:
                self.add('PASS', 'Local package database', 'Consistency probe passed.')
            all_pkgs = self.run('pacman', '-Qq')
            explicit = self.run('pacman', '-Qeq')
            if successful(all_pkgs) and successful(explicit):
                self.add('PASS', 'Package baseline',
                         f'{len(all_pkgs.stdout.splitlines())} installed, {len(explicit.stdout.splitlines())} explicit (not a bloat score).')
            else:
                self.add('UNKNOWN', 'Package baseline', 'Package counts unavailable.')
        try:
            latest = parse_transaction(read_regular(self.log, 65536, tail=True)) if self.log else None
            if latest is None:
                raise ValueError('No event.')
            timestamp, outcome = latest
            age = (time.time() - timestamp) / 86400
            if age < -1:
                raise ValueError('Unexpected time.')
            if outcome == 'started':
                self.add('WARN', 'Recent package activity', 'Last visible transaction has no completion in the log tail.')
            else:
                self.add('WARN' if age > 30 else 'PASS', 'Recent package activity',
                         f'Last visible completed transaction {max(0, int(age))} days ago (not a freshness guarantee).')
        except (OSError, ValueError):
            self.add('UNKNOWN', 'Recent package activity', 'No readable completed transaction in the bounded log tail.')
        self.add('UNKNOWN', 'AUR freshness', 'No persistent check timestamp is recorded; run archcrafted-checkupdates separately when online.')

    def services(self):
        for flags, label in (((), 'System failed units'), (('--user',), 'User failed units')):
            result = self.run('systemctl', *flags, '--failed', '--no-pager', '--no-legend', '--plain')
            if not successful(result):
                self.add('UNKNOWN', label, 'Service manager unavailable.')
                continue
            count = len([line for line in result.stdout.splitlines() if line.strip()])
            self.add('WARN' if count else 'PASS', label, f'{count} failed units; inspect systemctl locally if nonzero.')
        for unit in ('NetworkManager.service', 'greetd.service', 'nftables.service'):
            result = self.run('systemctl', 'is-enabled', unit)
            if result is None:
                self.add('UNKNOWN', unit, 'Unit status unavailable.')
            elif result.returncode == 0 and result.stdout.strip() == 'enabled':
                self.add('PASS', unit, 'Enabled at boot (not a runtime or filtering test).')
            elif result.stdout.strip() in ('disabled', 'masked', 'not-found', 'static', 'enabled-runtime', 'indirect'):
                self.add('WARN', unit, 'Not persistently enabled as expected.')
            else:
                self.add('UNKNOWN', unit, 'Unit enablement could not be established.')
            if unit in ('NetworkManager.service', 'greetd.service'):
                live = self.run('systemctl', 'is-active', unit)
                if successful(live) and live.stdout.strip() == 'active':
                    self.add('PASS', unit + ' runtime', 'Active.')
                elif live is not None and live.stdout.strip() in ('inactive', 'failed', 'activating', 'deactivating'):
                    self.add('WARN', unit + ' runtime', 'Not active; inspect systemctl locally.')
                else:
                    self.add('UNKNOWN', unit + ' runtime', 'Runtime status unavailable.')
        timer = self.run('systemctl', '--user', 'show', 'archcrafted-repository-check.timer',
                         '--property=LoadState,ActiveState,UnitFileState')
        if not successful(timer):
            self.add('UNKNOWN', 'Repository notification timer', 'User timer status unavailable.')
        else:
            values = dict(line.split('=', 1) for line in timer.stdout.splitlines() if '=' in line)
            ready = (values.get('LoadState') == 'loaded' and values.get('ActiveState') == 'active'
                     and values.get('UnitFileState') == 'enabled')
            self.add('PASS' if ready else 'WARN', 'Repository notification timer',
                     'Enabled and active.' if ready else 'Not both enabled and active; notification timer is optional.')

    def desktop(self):
        if self.env.get('HYPRLAND_INSTANCE_SIGNATURE'):
            result = self.run('hyprctl', 'configerrors')
            if not successful(result):
                self.add('UNKNOWN', 'Hyprland configuration', 'Live compositor query unavailable.')
            elif result.stdout.strip() or result.stderr.strip():
                self.add('WARN', 'Hyprland configuration', 'Nonempty diagnostics; inspect hyprctl configerrors locally.')
            else:
                self.add('PASS', 'Hyprland configuration', 'No reported parsing errors.')
        else:
            self.add('UNKNOWN', 'Hyprland configuration', 'No current Hyprland session in this terminal.')
        result = self.run('noctalia', 'config', 'validate', timeout=12)
        if result is None:
            self.add('UNKNOWN', 'Noctalia configuration', 'Validator unavailable or timed out.')
        elif result.returncode != 0:
            self.add('FAIL', 'Noctalia configuration', 'Validator did not pass; inspect noctalia config validate locally.')
        elif re.search(r'^\s*(WARN(?:ING)?|ERROR)\b', result.stdout + '\n' + result.stderr, re.M | re.I):
            self.add('WARN', 'Noctalia configuration', 'Validator reported diagnostics; inspect locally.')
        elif 'Config is valid' in result.stdout or 'Config is valid' in result.stderr:
            self.add('PASS', 'Noctalia configuration', 'Validator reports valid configuration.')
        else:
            self.add('UNKNOWN', 'Noctalia configuration', 'Validator exited successfully but expected summary was absent.')

    def security(self):
        target = self.path('/etc/nftables.conf')
        try:
            info = target.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o644:
                raise ValueError('Unexpected metadata.')
            content = read_regular(target, 65536, owner=0)
            mode = next((name for name, template in (('closed', 'nftables.conf'),
                         ('LocalSend enabled', 'nftables-personal.conf'))
                         if content == (self.root / 'config/security' / template).read_text()), None)
            dropin = self.path('/etc/systemd/system/NetworkManager.service.d/10-arch-desktop-firewall.conf')
            dropinfo = dropin.lstat()
            if (not stat.S_ISREG(dropinfo.st_mode) or dropinfo.st_uid != 0
                    or stat.S_IMODE(dropinfo.st_mode) != 0o644
                    or read_regular(dropin, owner=0) != (self.root / 'config/security/10-arch-desktop-firewall.conf').read_text()):
                raise ValueError('Unexpected boot dependency.')
            if mode is None:
                raise ValueError('Unmanaged template.')
            self.add('WARN' if mode != 'closed' else 'PASS', 'Saved firewall',
                     'LocalSend enabled; trusted LANs only.' if mode != 'closed' else 'Closed reviewed template and boot dependency match.')
        except (OSError, ValueError):
            self.add('UNKNOWN', 'Saved firewall', 'Managed template/boot dependency not verified; may be customized or absent.')
        self.add('UNKNOWN', 'Live firewall', 'Requires privileged native check; run scripts/localsend-firewall.sh --check separately.')
        self.add('UNKNOWN', 'Backup and encryption', 'Verify actual independent restore and disk protection separately.')

    def records(self):
        if not self.state.is_absolute():
            self.add('UNKNOWN', 'Installation and update records', 'Invalid state directory location.')
            return
        try:
            install = record_directory(self.state, 'install')
            marker = read_regular(install / 'complete', owner=os.getuid())
            if marker != '':
                raise ValueError('Unexpected completion marker.')
            profile = read_regular(install / 'desktop-profile', owner=os.getuid()).strip()
            if profile not in ('personal', 'vanilla'):
                raise ValueError('Unknown profile.')
            self.add('PASS', 'Installation record', f'Completed {profile} profile recorded.')
        except FileNotFoundError:
            self.add('UNKNOWN', 'Installation record', 'Completion not established; do not rerun the full installer on a working system.')
        except (OSError, ValueError):
            self.add('WARN', 'Installation record', 'Invalid or unreadable record; inspect private state.')
        try:
            update = record_directory(self.state, 'update')
            status = read_regular(update / 'status', owner=os.getuid()).strip()
            if status not in ('complete', 'optional-failures', 'running', 'failed', 'interrupted'):
                raise ValueError('Unknown update status.')
            level = 'PASS' if status == 'complete' else 'WARN' if status == 'optional-failures' else 'FAIL'
            self.add(level, 'Latest ArchCrafted update', f'{status}; inspect archcrafted-update --status if not complete.')
            for name, message in (('pacdiff.txt', 'Configuration files need review (pacdiff).'),
                                  ('diagnostic-warnings.txt', 'Previous update diagnostics incomplete.')):
                try:
                    info = (update / name).lstat()
                    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                        raise ValueError('Unsafe diagnostic marker.')
                    if info.st_size:
                        self.add('WARN', 'Update follow-up', message)
                except FileNotFoundError:
                    pass
            candidates = update / 'reboot-candidates.txt'
            try:
                candidate = candidates.lstat()
                if not stat.S_ISREG(candidate.st_mode) or candidate.st_uid != os.getuid():
                    raise ValueError('Unsafe candidate file.')
                if candidate.st_size:
                    end = datetime.fromisoformat(read_regular(update / 'end.utc', owner=os.getuid()).strip().replace('Z', '+00:00'))
                    if end.tzinfo is None:
                        raise ValueError('Missing timezone.')
                    uptime = float(self.path('/proc/uptime').read_text().split()[0])
                    if time.time() - uptime < end.timestamp():
                        self.add('WARN', 'Reboot advice', 'Previous update identified reboot candidates; reboot after resolving issues.')
                    else:
                        self.add('PASS', 'Reboot advice', 'Machine booted after the recorded update; other upgrades not assessed.')
            except FileNotFoundError:
                pass
        except FileNotFoundError:
            self.add('UNKNOWN', 'Latest ArchCrafted update', 'No complete local update record available.')
        except (OSError, ValueError, IndexError, OverflowError):
            self.add('WARN', 'Update record', 'Invalid or incomplete record; inspect private state.')

    def baseline(self):
        try:
            fields = {}
            for line in self.path('/proc/meminfo').read_text().splitlines():
                match = re.fullmatch(r'(MemTotal|MemAvailable):\s+(\d+) kB', line)
                if match:
                    fields[match[1]] = int(match[2])
            total, available = fields['MemTotal'], fields['MemAvailable']
            if not 0 <= available <= total or not total:
                raise ValueError('Invalid memory counters.')
            self.add('PASS', 'Memory baseline', f'{(total - available) / 1048576:.2f} / {total / 1048576:.2f} GiB in use (availability estimate).')
        except (OSError, ValueError, KeyError):
            self.add('UNKNOWN', 'Memory baseline', 'Memory counters unavailable.')
        kernel = platform.release()
        if self.path('/usr/lib/modules').is_dir() and not self.path('/usr/lib/modules').joinpath(kernel).is_dir():
            self.add('WARN', 'Running kernel', 'Matching module directory absent; check whether a reboot is pending.')
        try:
            devices = list(self.path('/sys/bus/pci/devices').iterdir())
            nvidia = any((dev / 'class').read_text().startswith('0x03') and
                         (dev / 'vendor').read_text().strip() == '0x10de' for dev in devices)
            if nvidia:
                self.add('WARN', 'Graphics hardware', 'NVIDIA detected; verify supported driver, suspend and external displays manually.')
            else:
                self.add('PASS' if devices else 'UNKNOWN', 'Graphics hardware',
                         'No NVIDIA display controller detected by PCI scan.' if devices else 'No PCI devices visible.')
        except OSError:
            self.add('UNKNOWN', 'Graphics hardware', 'PCI inspection incomplete; driver compatibility not assessed.')

    def launchers(self):
        for name in LAUNCHERS:
            link = self.home / '.local/bin' / name
            expected = self.root / 'scripts' / (name + '.sh')
            try:
                active = shutil.which(name, path=self.env.get('PATH', ''))
                good = link.is_symlink() and link.resolve(strict=True) == expected.resolve(strict=True) and os.access(link, os.X_OK)
                if good and active and Path(active).resolve(strict=True) == expected.resolve(strict=True):
                    self.add('PASS', name, 'Launcher resolves to this reviewed source and is on PATH.')
                else:
                    self.add('WARN', name, 'Missing, shadowed or from another source; inspect links before reinstalling.')
            except (OSError, RuntimeError):
                self.add('WARN', name, 'Broken or unresolved launcher; inspect before reinstalling.')

    def collect(self):
        if self.platform_check():
            self.config_paths()
            self.storage()
            self.packages()
            self.services()
            self.desktop()
            self.security()
            self.records()
            self.baseline()
            self.launchers()
        return self.results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Run as your ordinary user, not root or sudo.')
    rows = Doctor(Path.home()).collect()
    print('ArchCrafted doctor — local snapshot; no repair, sudo or update checks')
    for level, label, detail in rows:
        print(f'{level:7} {label}: {detail}')
    totals = Counter(level for level, _, _ in rows)
    print('Summary: ' + ', '.join(f'{totals[level]} {level}' for level in ('PASS', 'WARN', 'FAIL', 'UNKNOWN')))
    print('No failures is not a production certification. Review warnings and unknowns before updating.')
    print('Back up before substantial updates; native hardware and live-security acceptance are separate.')
    return int(totals['FAIL'] > 0)


if __name__ == '__main__':
    raise SystemExit(main())
