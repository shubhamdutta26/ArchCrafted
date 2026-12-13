#!/usr/bin/env python3
"""Exercise the actual profile startup hook with disposable files and mocked IPC."""
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROFILE = tomllib.loads((ROOT / 'profiles/personal/noctalia/config.toml').read_text())
HOOKS = PROFILE['hooks']['started']
HOOK = HOOKS[1]


class LazyVimThemeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.config = self.home / '.config/nvim'
        self.config.mkdir(parents=True)
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.log = self.home / 'ipc.log'
        self.env = dict(os.environ, HOME=str(self.home),
                        XDG_CONFIG_HOME=str(self.home / '.config'),
                        PATH=str(self.bin) + ':' + os.environ['PATH'])
        self.mock('sleep', 'exit 0\n')
        self.mock('noctalia', '''
[ "$*" = 'msg templates-apply' ] || exit 2
printf 'apply\\n' >> "$HOME/ipc.log"
[ "${GENERATE:-}" = yes ] || exit 1
nvim="$XDG_CONFIG_HOME/nvim"
[ -d "$nvim/colors" ] || exit 2
mkdir -p "$nvim/lua/plugins"
printf 'generated\\n' > "$nvim/colors/noctalia.lua"
printf 'spec\\n' > "$nvim/lua/plugins/noctalia.lua"
''')

    def mock(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + body)
        path.chmod(0o700)

    def run_hook(self, generate=False):
        return subprocess.run(['sh', '-c', HOOK],
                              env=dict(self.env, GENERATE='yes' if generate else 'no'),
                              capture_output=True, text=True, timeout=10)

    def test_greeter_hook_preserved(self):
        self.assertEqual(HOOKS[0], 'if [ -x /usr/bin/arch-desktop-greeter-apply-theme ]; then /usr/bin/arch-desktop-greeter-apply-theme; fi')

    def test_missing_lazyvim_skips(self):
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertFalse(self.log.exists())
        self.assertFalse((self.config / 'colors').exists())

    def test_first_login_generates_and_subsequent_login_skips(self):
        (self.config / 'lazyvim.json').write_text('{}')
        self.assertEqual(self.run_hook(generate=True).returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n')
        self.assertEqual((self.config / 'colors/noctalia.lua').read_text(), 'generated\n')
        self.assertEqual((self.config / 'lua/plugins/noctalia.lua').read_text(), 'spec\n')
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n')

    def test_bounded_retries_and_failure_reporting(self):
        (self.config / 'lazyvim.json').write_text('{}')
        result = self.run_hook()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.log.read_text(), 'apply\n' * 3)
        self.assertIn('theme not generated', result.stderr)


if __name__ == '__main__':
    unittest.main()
