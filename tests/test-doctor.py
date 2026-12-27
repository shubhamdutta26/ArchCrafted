#!/usr/bin/env python3
"""Local fixture tests for the installed launcher and individual diagnostic probes."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import doctor


class Diagnostics(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.home = self.base / 'desktop user'
        self.home.mkdir()
        self.system = self.base / 'system'
        self.system.mkdir()
        self.state = self.home / '.local/state/arch-desktop'
        self.env = patch.dict(os.environ, HOME=str(self.home), XDG_STATE_HOME='', XDG_CONFIG_HOME='',
                              XDG_DATA_HOME='', HYPRLAND_INSTANCE_SIGNATURE='', NO_COLOR='1',
                              PATH=str(self.base / 'bin') + ':' + os.environ['PATH'])
        self.env.start()
        self.addCleanup(self.env.stop)
        self.runner = doctor.Doctor(self.home, self.system)

    @staticmethod
    def put(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def tool(self, name, body):
        path = self.base / 'bin' / name
        self.put(path, '#!/bin/bash\nset -eu\n' + body + '\n')
        path.chmod(0o700)

    def install(self, profile='personal'):
        run = self.state / 'install.example'
        self.put(self.state / 'install.lock/run', str(run))
        self.put(run / 'complete', '')
        self.put(run / 'desktop-profile', profile)
        doctor.module('install-updater').setup(self.home, ROOT)

    def cli(self, *args):
        return subprocess.run([str(self.home / '.local/bin/archcrafted-doctor'), *args], cwd=self.base,
                              capture_output=True, text=True, timeout=15)

    def status(self, key):
        return next(row['status'] for row in self.runner.rows if row['id'] == key)

    def test_launcher_read_only_json_and_missing_packages(self):
        self.install()
        self.tool('pacman', """case "$*" in
    -Qq) echo git ;;
    '-Q -- pacman-contrib') exit 1 ;;
    *) touch "$HOME/unexpected"; exit 7 ;;
esac""")
        for tool in ('sudo', 'yay', 'curl', 'systemctl', 'noctalia', 'hyprctl', 'git'):
            self.tool(tool, 'touch "$HOME/unexpected"; exit 7')
        def snapshot():
            return {p: p.lstat().st_mtime_ns for p in self.home.rglob('*')}
        before = snapshot()
        result = self.cli('--packages', '--json')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(snapshot(), before)
        report = json.loads(result.stdout)
        self.assertEqual(report['profile'], 'personal')
        self.assertNotIn(str(self.home), result.stdout)
        row = next(r for r in report['checks'] if r['id'] == 'manifest')
        self.assertEqual(row['status'], 'warn')
        self.assertIn('qt6ct', row['message'])
        self.assertIn('pacman-contrib', row['message'])
        self.assertNotIn('brave-bin', row['message'])
        self.assertNotIn('vulkan-nouveau', row['message'])
        self.assertEqual(sum(report['summary'].values()), len(report['checks']))

    def test_json_clean_session_and_exit_codes(self):
        self.install()
        os.environ['HYPRLAND_INSTANCE_SIGNATURE'] = 'mock'
        self.tool('hyprctl', '[[ $* == configerrors ]]')
        self.tool('noctalia', '[[ $* == "config validate" ]]; echo log')
        migration = doctor.module('migrate-desktop')
        for name, entry in migration.candidates(self.home, 'personal', ROOT).items():
            migration.atomic_file(self.home / name, entry)
        self.put(self.home / migration.STATE, '{"profile":"personal","pending":["stale"]}')
        result = self.cli('--desktop', '--json')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(all(r['status'] == 'ok' for r in report['checks']))
        self.tool('hyprctl', 'echo "private error text"')
        result = self.cli('--desktop', '--issues')
        self.assertEqual(result.returncode, 1)
        self.assertIn('hyprctl configerrors', result.stdout)
        self.assertNotIn('private error text', result.stdout)
        self.assertNotIn('Completed personal', result.stdout)
        self.assertEqual(self.cli('--repair').returncode, 2)

    def test_custom_file_preserved(self):
        self.install()
        path = self.home / '.config/hypr/personal/rules.lua'
        self.put(path, 'private content')
        self.runner.profile = 'personal'
        self.runner.desktop('files')
        self.assertEqual(self.status('local-files'), 'info')
        self.assertNotIn('private content', str(self.runner.rows))
        self.assertEqual(path.read_text(), 'private content')

    def test_vanilla_profile_and_pending_marker(self):
        self.install('vanilla')
        self.tool('pacman', 'echo git')
        (self.state / 'upgrade-pending').mkdir()
        report = self.runner.collect(['packages'])
        self.assertEqual(report['profile'], 'vanilla')
        self.assertEqual(self.status('transaction'), 'warn')
        self.assertNotIn('qt6ct', str(report))

    def test_interrupted_record_is_read_only(self):
        record = self.state / 'install.example'
        log = self.state / 'check.example.log'
        self.put(self.state / 'install.lock/run', str(record))
        self.put(record / 'desktop-profile', 'personal')
        self.put(record / 'last-stage', 'Stage 3: applications and reviewed packages.')
        self.put(record / 'log-path', str(log))
        self.put(log, 'private log contents')
        self.runner.installation('installation')
        row = self.runner.rows[-1]
        self.assertEqual(row['status'], 'fail')
        self.assertIn('personal', row['message'])
        self.assertIn('Stage 3', row['message'])
        self.assertIn(str(log), row['hint'])
        self.assertNotIn('private log contents', str(row))
        self.assertIsNone(self.runner.profile)
        self.assertFalse((record / 'complete').exists())

    def test_missing_stage_and_invalid_log(self):
        record = self.state / 'install.older'
        self.put(self.state / 'install.lock/run', str(record))
        self.put(record / 'log-path', '/outside/check.other.log')
        self.runner.installation('installation')
        row = self.runner.rows[-1]
        self.assertEqual(row['status'], 'fail')
        self.assertIn('not recorded', row['message'])
        self.assertNotIn('/outside', row['hint'])

    def test_optional_history_is_not_an_active_failure(self):
        self.install()
        self.put(self.state / 'install.example/personal-package-failures.txt', 'old failure')
        self.runner.installation('installation')
        self.assertEqual(self.status('installation'), 'ok')
        self.assertEqual(self.status('optional-history'), 'info')
        self.assertEqual(self.runner.profile, 'personal')

    def test_invalid_marker_link(self):
        self.install()
        marker = self.state / 'install.lock/run'
        marker.rename(self.state / 'other')
        marker.symlink_to(self.state / 'other')
        self.runner.installation('installation')
        self.assertEqual(self.status('installation'), 'fail')
        self.assertIsNone(self.runner.profile)

    def test_outside_installation_record(self):
        self.put(self.state / 'install.lock/run', str(self.base / 'install.other'))
        self.put(self.base / 'install.other/complete', '')
        self.runner.installation('install')
        self.assertEqual(self.status('install'), 'fail')
        self.assertIsNone(self.runner.profile)

    def test_tty_and_timeout_are_independent(self):
        def timeout(*args):
            raise subprocess.TimeoutExpired(args, 6)
        self.runner.run = timeout
        self.runner.collect(['desktop'])
        self.assertEqual(self.status('hyprland'), 'skip')
        self.assertEqual(self.status('noctalia'), 'warn')

    def test_firewall_oneshot(self):
        for start, expected in ((0, 'fail'), (42, 'ok')):
            data = (f'UnitFileState=enabled\nExecMainStartTimestampMonotonic={start}\n'
                    'Result=success\nExecMainCode=1\nExecMainStatus=0\n')
            self.runner.run = lambda *args: subprocess.CompletedProcess(args, 0, data)
            self.runner.firewall(str(start))
            self.assertEqual(self.status(str(start)), expected)
        self.assertIn('Live rules unverified', self.runner.rows[-1]['message'])

    def test_package_policy(self):
        self.tool('pacman-conf', """if [[ $* == --repo-list ]]; then echo core
else echo 'PackageRequired PackageTrustedOnly'; fi""")
        self.runner.signatures('good')
        self.assertEqual(self.status('good'), 'ok')
        self.tool('pacman-conf', "echo PackageNever")
        self.runner.signatures('bad')
        self.assertEqual(self.status('bad'), 'warn')

    def test_fingerprint_partial_install(self):
        self.put(self.system / 'etc/pam.d/sudo', 'auth include archcrafted-fingerprint')
        self.runner.fingerprint('auth')
        self.assertEqual(self.status('auth'), 'warn')

    def test_failed_unit_and_missing_user_bus(self):
        def run(*args):
            if '--user' in args:
                return subprocess.CompletedProcess(args, 1, '')
            if 'list-units' in args:
                return subprocess.CompletedProcess(args, 0, 'foo.service loaded failed failed example')
            return subprocess.CompletedProcess(args, 0, 'active')
        self.runner.run = run
        self.runner.collect(['services'])
        self.assertEqual(self.status('system-units'), 'fail')
        self.assertEqual(self.status('user-units'), 'skip')
        self.assertEqual(self.status('greetd.service'), 'ok')

    def test_storage_and_clean_issues_view(self):
        self.runner.space('root-space', self.system)
        self.runner.space('home-space', self.home)
        report = dict(checks=self.runner.rows, summary={'warn': 0}, profile=None, version='test')
        report['checks'][1]['message'] = report['checks'][0]['message']
        for row in report['checks']:
            row.update(status='ok', hint='')
        original = json.dumps(report)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            doctor.render(report, system=self.system, home=self.home)
            doctor.render(report, issues=True, system=self.system, home=self.home)
        self.assertIn('Root and home storage', out.getvalue())
        self.assertIn('No warnings or failures detected.', out.getvalue())
        self.assertEqual(json.dumps(report), original)
        out = io.StringIO()
        with patch.object(doctor, 'same_filesystem', return_value=False), contextlib.redirect_stdout(out):
            doctor.render(report)
        self.assertIn('Root storage', out.getvalue())
        self.assertIn('Home storage', out.getvalue())

    def test_btrfs_subvolumes(self):
        def mount(uuid):
            return subprocess.CompletedProcess([], 0, 'btrfs ' + uuid)
        with patch.object(Path, 'stat', side_effect=[os.stat_result((0, 0, i) + (0,) * 7)
                                                    for i in (1, 2, 1, 2)]), patch.object(
                doctor, 'run', side_effect=[mount('a'), mount('a'), mount('a'), mount('b')]):
            self.assertTrue(doctor.same_filesystem(self.system, self.home))
            self.assertFalse(doctor.same_filesystem(self.system, self.home))

    def test_gpu_fallback_and_internal_panel(self):
        message = 'Intel 0x9bc4 (i915), NVIDIA 0x1fb9 (nouveau)'
        self.assertEqual([s for _, s in doctor.graphics_lines(message, self.system)], message.split(', '))
        self.put(self.system / 'usr/share/hwdata/pci.ids',
                 '8086  Intel\n\t9bc4  Test integrated\n\t\t0000 0000  Wrong\n10de  NVIDIA\n\t1fb9  Test discrete\n')
        gpu = list(doctor.graphics_lines(message, self.system))
        self.assertEqual(gpu[0][1], 'Intel Test integrated  0x9bc4 (i915)')
        self.assertEqual(gpu[1][1], 'NVIDIA Test discrete  0x1fb9 (nouveau)')
        row = {'id': 'monitor-eDP-1', 'message': '1920×1080'}
        self.assertEqual(list(doctor.display_lines(row, self.system)), [('Built-in (eDP-1)', '1920×1080')])

    def test_docked_hybrid_machine(self):
        for i, (vendor, driver) in enumerate([('0x8086', 'i915'), ('0x10de', 'nouveau')]):
            p = self.system / 'sys/bus/pci/devices' / str(i)
            for name, value in [('vendor', vendor), ('class', '0x030000'), ('device', '0x1234')]:
                self.put(p / name, value)
            (p / 'driver').symlink_to(self.system / 'drivers' / driver)
        self.put(self.system / 'sys/class/drm/card0-DP-3/status', 'connected')
        self.put(self.system / 'proc/acpi/button/lid/LID/state', 'state: closed')
        for name, value in [('status', 'Discharging'), ('capacity', '62'), ('energy_full', '88'),
                            ('energy_full_design', '100')]:
            self.put(self.system / 'sys/class/power_supply/BAT0' / name, value)
        os.environ['HYPRLAND_INSTANCE_SIGNATURE'] = 'mock'
        data = '[{"name":"DP-3","scale":1.5,"width":2560,"height":1440,"refreshRate":60.0,"serial":"private"}]'
        self.runner.run = lambda *args: subprocess.CompletedProcess(args, 0, data)
        report = self.runner.collect(['hardware'])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            doctor.render(report, system=self.system)
        for phrase in ('Intel', 'i915', 'NVIDIA', 'nouveau', 'DP-3', 'closed', 'Charge (BAT0)', 'Battery health (BAT0)', '88%', 'scale 1.5'):
            self.assertIn(phrase, output.getvalue())
        self.assertNotIn('private', str(report))
        self.assertNotIn('\x1b', output.getvalue())


if __name__ == '__main__':
    unittest.main()
