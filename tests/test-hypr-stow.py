#!/usr/bin/env python3
"""Disposable ownership and migration tests; no live desktop access."""
import importlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True
migration = importlib.import_module('stow-hypr')
app = migration.app
from hypr_stow import FILES, owned, package, sources, without_owned


class StowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'home'
        self.home.mkdir()
        self.root = Path(temp.name) / 'repo'
        shutil.copytree(package(ROOT), package(self.root))
        self.entries = sources(self.root)
        for name, entry in self.entries.items():
            app.atomic_file(self.home / name, (entry[0], 0o600))
        self.backups = app.backup_root(self.home)
        self.local = self.home / '.config/hypr/local.lua'
        self.generated = self.home / '.config/hypr/noctalia.lua'
        self.local.write_bytes(b'-- local')
        self.generated.write_bytes(b'-- generated')

    def link(self, home, root, names=FILES):
        for name in names:
            path = home / name
            path.symlink_to(os.path.relpath(package(root) / name, path.parent))

    def mock_migrate(self):
        with patch.object(migration.shutil, 'which', return_value='/mock/stow'), \
                patch.object(migration, 'run_stow', side_effect=self.link):
            migration.migrate(self.home, self.root, self.backups)

    def assert_copies(self):
        for name, entry in self.entries.items():
            self.assertFalse((self.home / name).is_symlink())
            self.assertEqual(app.current(self.home, name), (entry[0], 0o600))
        self.assertEqual(self.local.read_bytes(), b'-- local')
        self.assertEqual(self.generated.read_bytes(), b'-- generated')

    def test_preview_and_conflict(self):
        self.assertEqual(len(migration.plan(self.home, self.root)), len(FILES))
        self.assert_copies()
        self.assertFalse(list(self.backups.glob('backup-*')))
        (self.home / FILES[0]).write_bytes(b'local edit')
        with self.assertRaisesRegex(ValueError, 'differing'):
            migration.plan(self.home, self.root)
        self.assertEqual((self.home / FILES[0]).read_bytes(), b'local edit')

    def test_migrate_and_restore(self):
        self.mock_migrate()
        self.assertTrue(owned(self.home, self.root))
        self.assertIsNone(migration.plan(self.home, self.root))
        saved = next(self.backups.glob('backup-*'))
        self.assertEqual(len(app.load_snapshot(self.backups, saved.name)), len(FILES))
        self.mock_migrate()  # idempotence, no second backup
        self.assertEqual(len(list(self.backups.glob('backup-*'))), 1)
        migration.restore_copies(self.home, self.root)
        self.assert_copies()

    def test_partial_failure_recovers(self):
        def fail(home, root):
            self.link(home, root, FILES[:3])
            raise subprocess.CalledProcessError(1, 'stow')
        with patch.object(migration.shutil, 'which', return_value='/mock/stow'), \
                patch.object(migration, 'run_stow', side_effect=fail):
            with self.assertRaises(subprocess.CalledProcessError):
                migration.migrate(self.home, self.root, self.backups)
        self.assert_copies()

    def test_restore_failure_recovers_links(self):
        self.mock_migrate()
        original = app.atomic_file
        def fail(path, entry):
            if path == self.home / FILES[1]:
                raise OSError('mock write failure')
            original(path, entry)
        with patch.object(app, 'atomic_file', side_effect=fail):
            with self.assertRaises(OSError):
                migration.restore_copies(self.home, self.root)
        self.assertTrue(owned(self.home, self.root))

    def test_partial_foreign_and_extra_rejected(self):
        path = self.home / FILES[0]
        path.unlink()
        path.symlink_to(self.local)
        with self.assertRaisesRegex(ValueError, 'Partial or foreign'):
            migration.plan(self.home, self.root)
        path.unlink()
        path.write_bytes(self.entries[FILES[0]][0])
        extra = package(self.root) / '.config/hypr/noctalia.lua'
        extra.write_bytes(b'-- extra')
        with self.assertRaisesRegex(ValueError, 'allowlist'):
            migration.plan(self.home, self.root)

    def test_profile_writer_excludes_links_and_raw_rollback_refuses(self):
        self.mock_migrate()
        changes = dict(self.entries, **{'.bashrc': (b'# unrelated\n', 0o600)})
        filtered = without_owned(self.home, self.root, changes)
        self.assertEqual(set(filtered), {'.bashrc'})
        app.transact(self.home, self.backups, filtered)
        self.assertTrue(owned(self.home, self.root))
        with self.assertRaises(ValueError):
            app.transact(self.home, self.backups, self.entries)
        self.assertTrue(owned(self.home, self.root))

    @unittest.skipUnless(shutil.which('stow'), 'GNU Stow unavailable')
    def test_real_stow(self):
        migration.migrate(self.home, self.root, self.backups)
        self.assertTrue(owned(self.home, self.root))
        migration.restore_copies(self.home, self.root)
        self.assert_copies()


if __name__ == '__main__':
    unittest.main(verbosity=2)
