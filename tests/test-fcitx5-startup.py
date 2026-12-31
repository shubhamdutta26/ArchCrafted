#!/usr/bin/env python3
"""Run the personal Fcitx5 startup command with disposable shell fixtures."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = (ROOT / 'dotfiles/hypr/.config/hypr/personal/environment.lua').read_text()
COMMAND = re.search(r"hl\.exec_cmd\(\[=\[sh -c '(.*?)'\]=\]\)", LUA, re.S).group(1)


class ComposeStartup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.log = self.home / 'calls'
        self.log.touch()
        self.env = dict(os.environ, HOME=str(self.home),
                        PATH=str(self.bin) + ':' + os.environ['PATH'],
                        WAYLAND_DISPLAY='wayland-test')
        self.mock('fcitx5', 'exit 0')
        (self.home / '.XCompose').write_text('private fixture')
        unit = self.home / '.config/systemd/user/archcrafted-fcitx5.service'
        unit.parent.mkdir(parents=True)
        unit.touch()
        self.mock('sleep', 'exit 0')
        self.mock('logger', 'echo warning >> "$HOME/calls"')
        self.mock('dbus-update-activation-environment', '''
[ "$*" = '--systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP DISPLAY' ] || exit 2
echo env >> "$HOME/calls"
[ "$(grep -c '^env$' "$HOME/calls")" -ge "${ENV_AFTER:-1}" ]
''')
        self.mock('systemctl', '''
echo "$*" >> "$HOME/calls"
if [ "$*" = "--user start archcrafted-fcitx5.service" ]; then
    [ "${FAIL_START:-0}" = 0 ]
    exit $?
fi
''')

    def mock(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o700)

    def start(self, **overrides):
        command = COMMAND.replace('/usr/bin/fcitx5', str(self.bin / 'fcitx5'))
        result = subprocess.run(['sh', '-c', command], env=dict(self.env, **overrides),
                                capture_output=True, text=True, timeout=10)
        return result.returncode, self.log.read_text().splitlines()

    def test_import_before_start(self):
        self.assertEqual(self.start(ENV_AFTER='2'), (0, [
            'env', 'env', '--user daemon-reload',
            '--user start archcrafted-fcitx5.service',
            '--user is-active --quiet archcrafted-fcitx5.service']))

    def test_missing_compose_skips(self):
        (self.home / '.XCompose').unlink()
        self.assertEqual(self.start(), (0, []))

    def test_opt_out_skips(self):
        marker = self.home / '.config/archcrafted/disable-fcitx5'
        marker.parent.mkdir(parents=True)
        marker.touch()
        self.assertEqual(self.start(), (0, []))

    def test_failure_bounded(self):
        self.assertEqual(self.start(FAIL_START='1'), (1, [
            'env', '--user daemon-reload',
            '--user start archcrafted-fcitx5.service'] * 5 + ['warning']))

    def test_session_service_policy(self):
        unit = (ROOT / 'systemd/user/archcrafted-fcitx5.service').read_text()
        for value in ('PartOf=graphical-session.target', 'ConditionEnvironment=WAYLAND_DISPLAY',
                      'Environment=XCOMPOSEFILE=%h/.XCompose', 'Restart=on-failure',
                      'StartLimitBurst=3', 'ExecStart=/usr/bin/fcitx5 -D --disable clipboard,notificationitem'):
            self.assertIn(value, unit)
        self.assertIn('systemctl --user stop archcrafted-fcitx5.service', LUA)
        for name in ('GTK_IM_MODULE', 'QT_IM_MODULE', 'OZONE_PLATFORM'):
            self.assertNotIn('hl.env("' + name + '"', LUA)


if __name__ == '__main__':
    unittest.main()
