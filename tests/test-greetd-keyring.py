#!/usr/bin/env python3
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('greetd_keyring', Path(__file__).resolve().parents[1] / 'scripts/setup-greetd-keyring.py')
keyring = importlib.util.module_from_spec(spec)
spec.loader.exec_module(keyring)
STOCK = ('#%PAM-1.0\nauth requisite pam_nologin.so\nauth include system-local-login\n'
         'account include system-local-login\nsession include system-local-login\n')


class KeyringTests(unittest.TestCase):
    def test_preserve_and_idempotent(self):
        new = keyring.render(STOCK)
        self.assertEqual(new.replace(keyring.AUTH + '\n', '').replace(keyring.SESSION + '\n', ''), STOCK)
        self.assertLess(new.index('auth include'), new.index(keyring.AUTH))
        self.assertLess(new.index('session include'), new.index(keyring.SESSION))
        self.assertEqual(keyring.render(new), new)

    def test_nonstandard_and_partial_rules_rejected(self):
        for text in (STOCK.replace('system-local-login', 'custom-login'), STOCK + keyring.AUTH + '\n'):
            with self.assertRaises(ValueError):
                keyring.render(text)

    def test_atomic_backup_and_symlink_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'greetd'
            path.write_text(STOCK)
            path.chmod(0o644)
            backups = root / 'backups'
            keyring.apply(path, backups, uid=os.getuid())
            self.assertEqual(path.read_text(), keyring.render(STOCK))
            self.assertEqual(path.stat().st_mode & 0o777, 0o644)
            saved = list(backups.glob('*/greetd'))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0].read_text(), STOCK)
            self.assertEqual(saved[0].stat().st_mode & 0o777, 0o600)
            keyring.apply(path, backups, uid=os.getuid())
            self.assertEqual(len(list(backups.glob('*/greetd'))), 1)
            path.unlink()
            path.symlink_to(saved[0])
            with self.assertRaises(ValueError):
                keyring.apply(path, backups, uid=os.getuid())


if __name__ == '__main__':
    unittest.main()
