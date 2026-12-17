#!/usr/bin/env python3
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('install_updater', ROOT / 'scripts/install-updater.py')
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


class Launchers(unittest.TestCase):
    def test_install_and_reuse_from_other_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            updater.setup(home, ROOT)
            updater.setup(home, ROOT)
            for unit in updater.UNITS:
                self.assertEqual((home / '.config/systemd/user' / unit).read_bytes(),
                                 (ROOT / 'systemd/user' / unit).read_bytes())
            for name in updater.NAMES:
                link = home / '.local/bin' / name
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.resolve(), ROOT / 'scripts' / (name + '.sh'))
                result = subprocess.run([str(link), '--help'], cwd=tmp, capture_output=True, text=True, check=True)
                self.assertIn(f'usage: {name}', result.stdout.lower())

    def test_conflict_does_not_overwrite_or_create_first_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            directory = home / '.local/bin'
            directory.mkdir(parents=True)
            conflict = directory / updater.NAMES[1]
            conflict.write_text('personal launcher')
            with self.assertRaises(ValueError):
                updater.setup(home, ROOT)
            self.assertEqual(conflict.read_text(), 'personal launcher')
            self.assertFalse(os.path.lexists(directory / updater.NAMES[0]))

    def test_unit_conflict_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            directory = home / '.config/systemd/user'
            directory.mkdir(parents=True)
            unit = directory / updater.UNITS[1]
            unit.write_text('personal unit')
            with self.assertRaises(ValueError):
                updater.setup(home, ROOT)
            self.assertEqual(unit.read_text(), 'personal unit')
            self.assertFalse((home / '.local/bin').exists())
            self.assertFalse((directory / updater.UNITS[0]).exists())

    def test_reject_symlinked_directory_and_foreign_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / '.local').mkdir()
            (home / 'other').mkdir()
            directory = home / '.local/bin'
            directory.symlink_to(home / 'other')
            with self.assertRaises(ValueError):
                updater.setup(home, ROOT)
            directory.unlink()
            directory.mkdir()
            (directory / updater.NAMES[0]).symlink_to(home / 'missing')
            with self.assertRaises(ValueError):
                updater.setup(home, ROOT)


if __name__ == '__main__':
    unittest.main()
