#!/usr/bin/env python3
"""Read-only doctor fixtures: no installed Arch system, sudo or network needed."""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import os
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('doctor', ROOT / 'scripts/archcrafted-doctor.py')
doctor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doctor)


def result(args, stdout='', code=0, stderr=''):
    return subprocess.CompletedProcess(args, code, stdout, stderr)


class DoctorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / 'home'
        self.system = self.base / 'system'
        self.state = self.home / '.local/state/arch-desktop'
        for path in (self.home, self.system / 'boot', self.system / 'efi',
                     self.system / 'var/lib/pacman', self.system / 'var/cache/pacman/pkg',
                     self.system / 'sys/bus/pci/devices', self.state):
            path.mkdir(parents=True, exist_ok=True)
        self.write_system('etc/os-release', 'ID=arch\n')
        self.write_system('proc/1/comm', 'systemd\n')
        self.write_system('proc/meminfo', 'MemTotal: 8388608 kB\nMemAvailable: 6291456 kB\n')
        self.write_system('proc/uptime', '1000.0 3532.0\n')
        stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
        self.write_system('var/log/pacman.log', f'[{stamp}] [ALPM] transaction completed\nPRIVATE_TOKEN\n')
        self.env = {'HOME': str(self.home), 'PATH': str(self.home / '.local/bin'),
                    'HYPRLAND_INSTANCE_SIGNATURE': 'PRIVATE_SESSION'}
        self.commands = []
        sig = 'PackageRequired\nPackageTrustedOnly\nDatabaseOptional\n'
        self.responses = {
            ('pacman-conf', 'DBPath'): '/var/lib/pacman/\n',
            ('pacman-conf', 'CacheDir'): '/var/cache/pacman/pkg/\n',
            ('pacman-conf', 'LogFile'): '/var/log/pacman.log\n',
            ('pacman-conf', 'SigLevel'): sig,
            ('pacman-conf', '--repo-list'): 'core\nextra\n',
            ('pacman-conf', '--repo', 'core', 'SigLevel'): sig,
            ('pacman-conf', '--repo', 'extra', 'SigLevel'): sig,
            ('pacman', '-Dk'): 'No database errors have been found!\n',
            ('pacman', '-Qq'): 'foo\nbar\n',
            ('pacman', '-Qeq'): 'foo\n',
            ('systemctl', '--failed', '--no-pager', '--no-legend', '--plain'): '',
            ('systemctl', '--user', '--failed', '--no-pager', '--no-legend', '--plain'): '',
            ('systemctl', '--user', 'show', 'archcrafted-repository-check.timer',
             '--property=LoadState,ActiveState,UnitFileState'): 'LoadState=loaded\nActiveState=active\nUnitFileState=enabled\n',
            ('hyprctl', 'configerrors'): '',
            ('noctalia', 'config', 'validate'): '✓ Config is valid\n',
        }
        for unit in ('NetworkManager.service', 'greetd.service', 'nftables.service'):
            self.responses[('systemctl', 'is-enabled', unit)] = 'enabled\n'
        for unit in ('NetworkManager.service', 'greetd.service'):
            self.responses[('systemctl', 'is-active', unit)] = 'active\n'

    def write_system(self, path, text):
        target = self.system / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def probe(self, *args, timeout):
        self.commands.append(args)
        self.assertGreater(timeout, 0)
        self.assertIn(args, self.responses, 'Unexpected or potentially mutating command')
        output = self.responses[args]
        if output is None or isinstance(output, subprocess.CompletedProcess):
            return output
        return result(args, output)

    def new(self):
        return doctor.Doctor(self.home, ROOT, self.system, self.env, self.probe)

    def collect(self):
        with patch.object(doctor.platform, 'machine', return_value='x86_64'), \
             patch.object(doctor, 'disk_result', return_value=('PASS', '20.00 GiB available, 20% used')):
            return {label: (level, detail) for level, label, detail in self.new().collect()}

    def records(self, status='complete', end=None):
        install = self.state / 'install.123'
        update = self.state / 'update.456'
        lock = self.state / 'install.lock'
        for path in (install, update, lock):
            path.mkdir(mode=0o700)
        (lock / 'run').write_text(str(install) + '\n')
        (install / 'complete').touch()
        (install / 'desktop-profile').write_text('personal\n')
        (self.state / 'update.latest').write_text(str(update) + '\n')
        (update / 'status').write_text(status + '\n')
        if end is not None:
            (update / 'end.utc').write_text(datetime.fromtimestamp(end, timezone.utc).isoformat())
            (update / 'reboot-candidates.txt').write_text('linux PRIVATE_VERSION\n')
        return update

    def snapshot(self):
        return {str(p.relative_to(self.base)): (p.lstat().st_mode,
                os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None,
                p.lstat().st_mtime_ns) for p in self.base.rglob('*')}

    def test_healthy_and_unavailable_probes_are_distinct_and_nonmutating(self):
        self.records(end=time.time() - 2000)
        directory = self.home / '.local/bin'
        directory.mkdir(parents=True)
        for name in doctor.LAUNCHERS:
            (directory / name).symlink_to(ROOT / 'scripts' / (name + '.sh'))
        before = self.snapshot()
        rows = self.collect()
        for key in ('Platform', 'Package signatures', 'Local package database', 'Pacman transaction',
                    'Noctalia configuration', 'Hyprland configuration', 'Latest ArchCrafted update',
                    'Reboot advice', 'Repository notification timer', *doctor.LAUNCHERS):
            self.assertEqual(rows[key][0], 'PASS', key)
        for key in ('AUR freshness', 'Live firewall', 'Backup and encryption'):
            self.assertEqual(rows[key][0], 'UNKNOWN', key)
        self.assertFalse(any(level == 'FAIL' for level, _ in rows.values()))
        self.assertNotIn('PRIVATE_', str(rows))
        self.assertNotIn(str(self.base), str(rows))
        self.assertEqual(before, self.snapshot())

    def test_lock_prevents_database_probes_and_weak_policy_fails(self):
        (self.system / 'var/lib/pacman/db.lck').touch()
        self.responses[('pacman-conf', '--repo', 'extra', 'SigLevel')] = 'PackageOptional PackageTrustAll'
        rows = self.collect()
        self.assertEqual(rows['Pacman transaction'][0], 'FAIL')
        self.assertEqual(rows['Local package database'][0], 'UNKNOWN')
        self.assertEqual(rows['Package signatures'][0], 'FAIL')
        self.assertNotIn(('pacman', '-Dk'), self.commands)
        self.assertNotIn(('pacman', '-Qq'), self.commands)

    def test_timeouts_failed_services_and_private_output(self):
        self.responses[('pacman', '-Dk')] = None
        self.responses[('systemctl', '--failed', '--no-pager', '--no-legend', '--plain')] = 'PRIVATE_SERVICE failed\n'
        self.responses[('systemctl', '--user', '--failed', '--no-pager', '--no-legend', '--plain')] = result((), code=1, stderr='PRIVATE_DBUS')
        self.responses[('hyprctl', 'configerrors')] = 'PRIVATE_PATH: parsing error'
        self.responses[('noctalia', 'config', 'validate')] = result((), code=0, stderr='WARN PRIVATE_TOKEN\n')
        rows = self.collect()
        self.assertEqual(rows['Local package database'][0], 'UNKNOWN')
        self.assertEqual(rows['System failed units'][0], 'WARN')
        self.assertEqual(rows['User failed units'][0], 'UNKNOWN')
        self.assertEqual(rows['Hyprland configuration'][0], 'WARN')
        self.assertEqual(rows['Noctalia configuration'][0], 'WARN')
        self.assertNotIn('PRIVATE_', str(rows))

    def test_noctalia_errors_and_unavailable_hyprland(self):
        self.env.pop('HYPRLAND_INSTANCE_SIGNATURE')
        self.responses[('noctalia', 'config', 'validate')] = result((), code=1, stderr='PRIVATE_CONFIG')
        rows = self.collect()
        self.assertEqual(rows['Noctalia configuration'][0], 'FAIL')
        self.assertEqual(rows['Hyprland configuration'][0], 'UNKNOWN')
        self.assertNotIn(('hyprctl', 'configerrors'), self.commands)

    def test_record_failure_pending_reboot_and_invalid_pointer(self):
        update = self.records(status='failed', end=time.time() - 10)
        (update / 'pacdiff.txt').write_text('PRIVATE_FILE\n')
        rows = self.collect()
        self.assertEqual(rows['Latest ArchCrafted update'][0], 'FAIL')
        self.assertEqual(rows['Reboot advice'][0], 'WARN')
        self.assertEqual(rows['Update follow-up'][0], 'WARN')
        self.assertNotIn('PRIVATE_', str(rows))
        (self.state / 'update.latest').write_text(str(self.base / 'secret'))
        rows = self.collect()
        self.assertEqual(rows['Update record'][0], 'WARN')
        self.assertNotIn('Latest ArchCrafted update', rows)

    def test_reject_record_symlink_and_fifo(self):
        update = self.records()
        (update / 'status').unlink()
        (update / 'status').symlink_to(self.system / 'etc/os-release')
        self.assertEqual(self.collect()['Update record'][0], 'WARN')
        (update / 'status').unlink()
        os.mkfifo(update / 'status')
        self.assertEqual(self.collect()['Update record'][0], 'WARN')

    def test_unknown_database_path_unreviewed_repo_and_nvidia(self):
        self.responses[('pacman-conf', 'DBPath')] = None
        self.responses[('pacman-conf', '--repo-list')] = 'core\nPRIVATE_REPO\n'
        dev = self.system / 'sys/bus/pci/devices/test'
        dev.mkdir()
        (dev / 'class').write_text('0x030000\n')
        (dev / 'vendor').write_text('0x10de\n')
        rows = self.collect()
        self.assertEqual(rows['Pacman transaction'][0], 'UNKNOWN')
        self.assertEqual(rows['Package signatures'][0], 'FAIL')
        self.assertEqual(rows['Graphics hardware'][0], 'WARN')
        self.assertNotIn('PRIVATE_', str(rows))

    def test_disk_thresholds_and_transaction_tail(self):
        fake = SimpleNamespace(f_blocks=10000, f_bfree=2000, f_bavail=2000, f_frsize=1048576)
        with patch.object(doctor.os, 'statvfs', return_value=fake):
            self.assertEqual(doctor.disk_result(self.home, 5 * doctor.GIB, doctor.GIB)[0], 'WARN')
            self.assertEqual(doctor.disk_result(self.home, 5 * doctor.GIB, 3 * doctor.GIB)[0], 'FAIL')
            self.assertEqual(doctor.disk_result(self.home, doctor.GIB, 64 * doctor.MIB)[0], 'PASS')
        t = '[2026-12-17T20:00:00-0500] [ALPM] transaction completed'
        self.assertEqual(doctor.parse_transaction(t)[1], 'completed')
        self.assertEqual(doctor.parse_transaction(t + '\n[2026-12-17T20:01:00-0500] [ALPM] transaction started')[1], 'started')
        self.assertIsNone(doctor.parse_transaction('unrelated'))

    def test_non_arch_does_not_probe_and_exhausted_budget(self):
        self.write_system('etc/os-release', 'ID=debian\n')
        self.assertEqual(self.collect()['Platform'][0], 'FAIL')
        self.assertEqual(self.commands, [])
        instance = self.new()
        instance.deadline = time.monotonic() - 1
        self.assertIsNone(instance.run('not-a-command'))
        self.assertEqual(self.commands, [])

    def test_entrypoints_dispatch_without_preflight_or_log(self):
        directory = self.base / 'bin'
        directory.mkdir()
        python = directory / 'python3'
        python.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        python.chmod(0o755)
        env = dict(os.environ, HOME=str(self.home),
                   XDG_STATE_HOME=str(self.base / 'uncreated-state'),
                   PATH=str(directory) + os.pathsep + os.environ['PATH'])
        before = self.snapshot()
        for entry in (ROOT / 'install.sh', ROOT / 'scripts/archcrafted-update.sh'):
            proc = subprocess.run(['bash', str(entry), '--doctor'], capture_output=True,
                                  text=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.splitlines(),
                             ['-B', str(ROOT / 'scripts/archcrafted-doctor.py')])
            bad = subprocess.run(['bash', str(entry), '--doctor', '--plan'], capture_output=True, env=env)
            self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(before, self.snapshot())

    def test_signature_consistency(self):
        self.assertTrue(doctor.signature_ok('PackageRequired PackageTrustedOnly DatabaseOptional'))
        for value in ('PackageRequired PackageTrustAll', 'PackageNever',
                      'PackageRequired PackageTrustedOnly PackageOptional'):
            self.assertFalse(doctor.signature_ok(value))


if __name__ == '__main__':
    unittest.main()
