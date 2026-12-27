#!/usr/bin/env python3
"""Test Git defaults using real Git and isolated home directories."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('git_setup', ROOT / 'scripts/setup-git.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class GitSetupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_CONFIG')}
        self.env.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'), GIT_CONFIG_NOSYSTEM='1')

    def put(self, relative, content, mode=0o600):
        setup.atomic_file(self.home / relative, (content, mode))

    def git(self, *args):
        return subprocess.check_output(['git', 'config', '--includes', *args], cwd=self.home, env=self.env).decode().strip()

    def test_setup_path_guards(self):
        env = {'HOME': str(self.home), 'NOCTALIA_CONFIG_HOME': 'custom'}
        with (
            patch('os.getuid', return_value=1000),
            patch('os.umask'),
            patch.object(sys, 'argv', ['setup-git.py']),
            patch.dict(os.environ, env, clear=True),
            patch.object(setup, 'build', return_value={}) as build,
        ):
            for key in ('XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'GIT_CONFIG_GLOBAL'):
                with self.subTest(key=key), patch.dict(os.environ, {key: 'custom'}), patch('sys.stderr'):
                    self.assertEqual(setup.main(), 1)
            build.assert_not_called()
            self.assertEqual(setup.main(), 0)
            build.assert_called_once_with(self.home)

    def test_fresh_and_idempotent(self):
        changes = setup.build(self.home)
        self.assertFalse((self.home / '.config').exists())
        setup.apply(self.home, changes)
        self.assertEqual(self.git('--get', 'core.editor'), 'nvim')
        self.assertEqual(self.git('--get', 'alias.lg'), 'log --graph --oneline --decorate --all')
        self.assertEqual(self.git('--get', 'init.defaultBranch'), 'main')
        for name in ('user.name', 'user.email', 'credential.helper'):
            self.assertNotIn(name, self.git('--list'))
        root = self.home / '.local/state/arch-desktop'
        backups = list(root.glob('git-config-*'))
        self.assertEqual(len(backups), 1)
        self.assertTrue((backups[0] / 'config.was-absent').exists())
        self.assertEqual(backups[0].stat().st_mode & 0o777, 0o700)
        setup.apply(self.home, setup.build(self.home))
        self.assertEqual(list(root.glob('git-config-*')), backups)

    def test_preserve_user_config_and_credentials(self):
        original = b'[user]\n name = Test User\n email = test@example.invalid\n[core]\n editor = vi\n[credential]\n helper = test-helper\n[alias]\n lg = log\n'
        legacy = b'[pull]\n rebase = false\n'
        self.put(setup.CONFIG, original, 0o640)
        self.put('.gitconfig', legacy)
        setup.apply(self.home, setup.build(self.home))
        self.assertEqual((self.home / setup.CONFIG).read_bytes(), setup.BLOCK + original)
        self.assertEqual((self.home / setup.CONFIG).stat().st_mode & 0o777, 0o640)
        self.assertEqual((self.home / '.gitconfig').read_bytes(), legacy)
        for name, expected in [('user.name', 'Test User'), ('user.email', 'test@example.invalid'), ('core.editor', 'vi'), ('credential.helper', 'test-helper'), ('alias.lg', 'log'), ('pull.rebase', 'false')]:
            self.assertEqual(self.git('--get', name), expected)
        backup = next((self.home / '.local/state/arch-desktop').glob('git-config-*'))
        self.assertEqual((backup / 'config').read_bytes(), original)
        self.assertEqual((backup / 'config').stat().st_mode & 0o777, 0o600)

    def test_invalid_and_unmanaged_files(self):
        self.put(setup.CONFIG, b'[invalid\n')
        with self.assertRaises(ValueError):
            setup.build(self.home)
        self.put(setup.CONFIG, b'')
        self.put(setup.DEFAULTS, b'[core]\n editor = vi\n')
        with self.assertRaises(ValueError):
            setup.build(self.home)
        self.assertEqual((self.home / setup.DEFAULTS).read_bytes(), b'[core]\n editor = vi\n')

    def test_symlink_rejected(self):
        self.put('other', b'[user]\n name = Example\n')
        (self.home / '.config/git').mkdir(parents=True)
        (self.home / setup.CONFIG).symlink_to(self.home / 'other')
        with self.assertRaises(ValueError):
            setup.build(self.home)
        self.assertTrue((self.home / setup.CONFIG).is_symlink())

    def test_write_failure_recovers(self):
        original = b'[user]\n name = Example\n'
        self.put(setup.CONFIG, original)
        changes = setup.build(self.home)
        real = setup.atomic_file
        def fail(path, entry):
            if path == self.home / setup.CONFIG and entry == changes[setup.CONFIG]:
                raise OSError('simulated write failure')
            real(path, entry)
        with patch.object(setup, 'atomic_file', side_effect=fail):
            with self.assertRaises(OSError):
                setup.apply(self.home, changes)
        self.assertEqual((self.home / setup.CONFIG).read_bytes(), original)
        self.assertFalse((self.home / setup.DEFAULTS).exists())

    def test_modified_managed_block_rejected(self):
        self.put(setup.CONFIG, setup.BLOCK.replace(b'arch-desktop.conf', b'other.conf'))
        with self.assertRaises(ValueError):
            setup.build(self.home)


if __name__ == '__main__':
    unittest.main()
