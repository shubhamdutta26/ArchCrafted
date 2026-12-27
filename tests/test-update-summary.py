"""Read-only updater summary tests. No package writes, sudo or real reboot."""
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
import update_summary as summary


class Summary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / 'test state'
        self.record = self.state / 'migrations/002-desktop.json'
        self.record.parent.mkdir(parents=True)
        self.record.write_text('{"profile":"personal","pending":[]}')
        self.base = dict(linux='7.3-1', systemd='1-1', glibc='1-1', hyprland='1-1')

    def render(self, *, modules=True, recent=(), warnings='', config='clear', shell='valid', **updates):
        with patch.object(summary, 'system_state', return_value=(modules, recent)), \
                patch.dict(os.environ, WAYLAND_DISPLAY='test'):
            rows = summary.report(self.base, self.base | updates, self.state, 'personal', warnings, config, shell)
            return '\n'.join(line for _, line in rows)

    def test_noop_with_pending_animations(self):
        self.record.write_text(json.dumps(dict(profile='personal', pending=['.config/hypr/personal/animations.lua'])))
        text = self.render()
        for part in ('No installed package versions changed', 'No system restart recommended',
                     'Window and workspace animations', 'Ctrl+Alt+F3', 'archcrafted-update --finish',
                     'Ctrl+Alt+F1', 'Restarting alone'):
            self.assertIn(part, text)
        self.assertNotIn('systemctl reboot', text)

    def test_noop_without_pending_files(self):
        self.assertNotIn('--finish', self.render())

    def test_app_and_desktop_changes(self):
        self.assertIn('Close and reopen', self.render(kitty='2'))
        for package in ('hyprland', 'noctalia', 'mesa'):
            text = self.render(**{package: '2'})
            self.assertIn('sign back in', text)
            self.assertNotIn('systemctl reboot', text)

    def test_core_takes_precedence_over_desktop(self):
        for package in ('linux', 'amd-ucode', 'intel-ucode', 'linux-firmware-intel', 'systemd', 'glibc'):
            text = self.render(**{package: '2', 'hyprland': '2'})
            self.assertIn('Restart recommended', text)
            self.assertIn(package, text)
            self.assertNotIn('sign back in', text)

    def test_missing_modules_and_unknown_state(self):
        self.record.write_text('{"profile":"personal","pending":["animations.lua"]}')
        text = self.render(modules=False, linux='7.4-1')
        self.assertNotIn('--finish', text)
        self.assertIn('Leave desktop changes for later', text)
        self.assertIn('Check the boot files', text)
        self.assertIn('stay signed in', text)
        self.assertNotIn('No system restart', text)
        self.assertIn('Restart status unavailable', self.render(recent=None))
        self.assertIsNone(summary.inventory(''))
        self.assertIsNone(summary.inventory('invalid'))

    def test_earlier_update_still_matters(self):
        for package, version in self.base.items():
            desc = self.state / 'local' / f'{package}-{version}' / 'desc'
            desc.parent.mkdir(parents=True)
            timestamp = 105 if package == 'systemd' else 90
            desc.write_text(f'%INSTALLDATE%\n{timestamp}\n')
        recent = summary.since_boot(self.base, self.state, 100)
        self.assertEqual(recent, {'systemd'})
        self.assertIn('Restart recommended', self.render(recent=recent))
        self.assertFalse(summary.since_boot(self.base, self.state, 110))

    def test_incomplete_upgrade_never_recommends_restart(self):
        (self.state / 'upgrade-pending').mkdir()
        text = self.render(linux='2')
        self.assertIn('Upgrade incomplete', text)
        self.assertNotIn('systemctl reboot', text)

    def test_partial_results_and_stale_data(self):
        self.record.write_text('{"profile":"personal","pending":["stale"]}')
        text = self.render(warnings='desktop migration packages', config='pending', shell='plugins')
        for part in ('with warnings', 'configuration files listed', 'optional packages', '--plan', 'plugin updates'):
            self.assertIn(part, text)
        self.assertNotIn('stale', text)
        self.assertNotIn('configuration is valid', self.render(shell='unknown'))
        self.record.write_text('{')
        self.assertIn('--plan', self.render())

    def test_color_and_plain_log(self):
        log = self.state / 'check.fixture.log'
        for no_color in (False, True):
            with patch.dict(os.environ, {'TERM': 'xterm-256color'}, clear=True), \
                    patch.object(summary, 'system_state', return_value=(True, set())), \
                    patch.object(sys, 'argv', ['summary', str(log), 'personal', '', 'clear', 'valid']), \
                    patch.object(sys, 'stdin', io.StringIO('linux 1\n\nlinux 1\n')), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                if no_color:
                    os.environ['NO_COLOR'] = '1'
                out.isatty = lambda: True
                summary.main()
                self.assertEqual('\033[' in out.getvalue(), not no_color)
                self.assertNotIn('\033[', log.read_text())
                self.assertIn('No installed package versions changed', log.read_text())

    def test_preflight_detail_is_logged(self):
        log = self.state / 'check.log'
        code = ('set -eu; source modules/common.sh; source modules/manifests.sh; '
                'LOG_FILE=$1; update_display=true; validate_manifests packages; log "Visible"')
        output = subprocess.check_output(['bash', '-c', code, 'fixture', str(log)], cwd=ROOT, text=True)
        self.assertEqual(output.strip(), 'Visible')
        self.assertIn('unique package names', log.read_text())


if __name__ == '__main__':
    unittest.main()
