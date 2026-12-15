#!/usr/bin/env python3
"""Exercise the exact Hyprland startup shell command with disposable mocks."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = (ROOT / 'profiles/personal/hyprland/personal/environment.lua').read_text()
COMMAND = re.search(r"hl\.exec_cmd\(\[\[sh -c '(.*?)'\]\]\)", LUA, re.S).group(1)


class ProtonStartup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.log = self.home / 'calls'
        self.env = dict(os.environ, HOME=str(self.home),
                        PATH=str(self.bin) + ':' + os.environ['PATH'])
        self.mock('sleep', 'exit 0')
        self.mock('logger', 'echo warning >> "$HOME/calls"')
        self.mock('dbus-update-activation-environment', '''
[ "$*" = '--systemd QT_QPA_PLATFORMTHEME XCURSOR_THEME XCURSOR_SIZE WAYLAND_DISPLAY XDG_CURRENT_DESKTOP' ] || exit 2
echo env >> "$HOME/calls"
[ "$(grep -c '^env$' "$HOME/calls")" -ge "${ENV_AFTER:-1}" ]
''')
        self.mock('gdbus', '''
echo secrets >> "$HOME/calls"
[ "$(grep -c '^secrets$' "$HOME/calls")" -ge "${SECRET_AFTER:-1}" ]
''')
        self.mock('protonvpn-app', 'echo vpn >> "$HOME/calls"')

    def mock(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o700)

    def run_startup(self, **overrides):
        # Redirect only the absolute optional app path to the test fixture.
        command = COMMAND.replace('/usr/bin/protonvpn-app', str(self.bin / 'protonvpn-app'))
        result = subprocess.run(['sh', '-c', command], env=dict(self.env, **overrides),
                                capture_output=True, text=True, timeout=10)
        return result.returncode, self.log.read_text().splitlines()

    def test_order_and_single_launch(self):
        self.assertEqual(self.run_startup(), (0, ['env', 'secrets', 'vpn']))

    def test_slow_dbus_and_keyring(self):
        self.assertEqual(self.run_startup(ENV_AFTER='2', SECRET_AFTER='3'),
                         (0, ['env', 'env', 'secrets', 'env', 'secrets', 'env', 'secrets', 'vpn']))

    def test_missing_optional_package(self):
        (self.bin / 'protonvpn-app').unlink()
        self.assertEqual(self.run_startup(), (0, ['env']))

    def test_secret_service_failure_is_bounded(self):
        self.assertEqual(self.run_startup(SECRET_AFTER='99'),
                         (1, ['env', 'secrets'] * 12 + ['warning']))

    def test_dbus_failure_does_not_launch(self):
        self.assertEqual(self.run_startup(ENV_AFTER='99'), (1, ['env'] * 12 + ['warning']))


if __name__ == '__main__':
    unittest.main()
