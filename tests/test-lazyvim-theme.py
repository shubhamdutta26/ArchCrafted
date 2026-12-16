#!/usr/bin/env python3
"""Exercise the actual app-theme startup hook with disposable files and mocked IPC."""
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
        self.strata = self.home / '.config/strata'
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.log = self.home / 'ipc.log'
        self.env = dict(os.environ, HOME=str(self.home),
                        XDG_CONFIG_HOME=str(self.home / '.config'),
                        PATH=str(self.bin) + ':' + os.environ['PATH'])
        self.mock('sleep', 'exit 0\n')
        self.mock('logger', 'exit 0\n')
        self.mock('noctalia', '''
[ "$*" = 'msg templates-apply' ] || exit 2
printf 'apply\\n' >> "$HOME/ipc.log"
[ "$(wc -l < "$HOME/ipc.log")" -ge "${READY_AFTER:-1}" ] || exit 0
[ "${GENERATE:-}" = yes ] || exit 1
nvim="$XDG_CONFIG_HOME/nvim"
strata="$XDG_CONFIG_HOME/strata"
if [ -f "$nvim/lazyvim.json" ] && [ "${SKIP_NVIM:-}" != yes ]; then
    [ -d "$nvim/colors" ] || exit 2
    mkdir -p "$nvim/lua/plugins"
    printf 'generated\\n' > "$nvim/colors/noctalia.lua"
    printf 'spec\\n' > "$nvim/lua/plugins/noctalia.lua"
fi
if [ -f "$strata/settings.toml" ] && [ "${SKIP_STRATA:-}" != yes ]; then
    [ -d "$strata/themes" ] || exit 2
    printf 'generated\\n' > "$strata/themes/noctalia.toml"
fi
''')

    def mock(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + body)
        path.chmod(0o700)

    def run_hook(self, generate=False, **overrides):
        return subprocess.run(['sh', '-c', HOOK],
                              env=dict(self.env, GENERATE='yes' if generate else 'no', **overrides),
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
        self.assertEqual(self.log.read_text(), 'apply\n' * 6)
        self.assertIn('theme not generated', result.stderr)

    def add_strata(self):
        self.strata.mkdir()
        (self.strata / 'settings.toml').write_text('theme = "noctalia"')

    def test_strata_only_and_late_download(self):
        self.add_strata()
        self.assertEqual(self.run_hook(generate=True, READY_AFTER='3').returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n' * 3)
        self.assertTrue((self.strata / 'themes/noctalia.toml').is_file())
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n' * 3)
        self.assertFalse((self.config / 'colors').exists())

    def test_lazyvim_success_alone_is_not_completion(self):
        (self.config / 'lazyvim.json').write_text('{}')
        self.add_strata()
        result = self.run_hook(generate=True, SKIP_STRATA='yes')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.log.read_text(), 'apply\n' * 6)
        self.assertTrue((self.config / 'colors/noctalia.lua').is_file())
        self.assertFalse((self.strata / 'themes/noctalia.toml').exists())
        self.assertEqual(self.run_hook(generate=True).returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n' * 7)

    def test_empty_outputs_are_recovered(self):
        (self.config / 'lazyvim.json').write_text('{}')
        self.add_strata()
        for path in (self.config / 'colors/noctalia.lua',
                     self.config / 'lua/plugins/noctalia.lua',
                     self.strata / 'themes/noctalia.toml'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.assertEqual(self.run_hook(generate=True).returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n')

    def test_blocked_output_directory_fails_before_ipc(self):
        (self.config / 'lazyvim.json').write_text('{}')
        (self.config / 'colors').write_text('not a directory')
        self.assertNotEqual(self.run_hook(generate=True).returncode, 0)
        self.assertFalse(self.log.exists())
        self.assertEqual((self.config / 'colors').read_text(), 'not a directory')

    def test_config_path_with_spaces(self):
        self.config = self.home / 'config with spaces' / 'nvim'
        self.config.mkdir(parents=True)
        self.strata = self.config.parent / 'strata'
        self.env['XDG_CONFIG_HOME'] = str(self.config.parent)
        (self.config / 'lazyvim.json').write_text('{}')
        self.add_strata()
        self.assertEqual(self.run_hook(generate=True).returncode, 0)
        self.assertTrue((self.config / 'colors/noctalia.lua').is_file())
        self.assertTrue((self.strata / 'themes/noctalia.toml').is_file())

    def test_both_templates_generated_first_login(self):
        (self.config / 'lazyvim.json').write_text('{}')
        self.add_strata()
        self.assertEqual(self.run_hook(generate=True).returncode, 0)
        self.assertTrue((self.config / 'colors/noctalia.lua').is_file())
        self.assertTrue((self.strata / 'themes/noctalia.toml').is_file())
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertEqual(self.log.read_text(), 'apply\n')


if __name__ == '__main__':
    unittest.main()
