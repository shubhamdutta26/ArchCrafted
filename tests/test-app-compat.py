#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('compat', ROOT / 'scripts/app-compat.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

class CompatTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / 'home'
        self.system = Path(tmp.name) / 'system'
        self.home.mkdir()
        self.system.mkdir()
        for name, exe in app.LAUNCHERS.items():
            (self.system / name).write_bytes(b'[Desktop Entry]\nExec=' + exe + b' %F\n[Desktop Action new]\nExec=' + exe + b' --new-window %U\n')

    def test_preserve_arguments_and_actions(self):
        for name, exe in app.LAUNCHERS.items():
            new = app.launcher((self.system / name).read_bytes(), exe)
            self.assertIn(exe + b' --ozone-platform=x11 %F', new)
            self.assertIn(exe + b' --ozone-platform=x11 --new-window %U', new)
        self.assertIn(b'DBusActivatable=false', app.launcher(b'Exec=zettlr\nDBusActivatable=true\n', b'zettlr'))

    def test_apply_idempotent(self):
        changes = app.plan(self.home, self.system)
        self.assertEqual(len(changes), 5)
        app.apply(self.home, changes)
        self.assertEqual(app.plan(self.home, self.system), {})

    def test_flags(self):
        old = (b'# comment\n--foo\n', 0o644)
        self.assertEqual(app.brave_flags(old), (old[0]+app.FLAG+b'\n', old[1]))
        with self.assertRaises(ValueError):
            app.brave_flags((b'--ozone-platform=wayland\n', 0o600))

    def test_existing_custom_preserved(self):
        name = self.home / '.local/share/applications/zettlr.desktop'
        name.parent.mkdir(parents=True)
        name.write_text('custom')
        with self.assertRaises(ValueError):
            app.plan(self.home, self.system)
        self.assertEqual(name.read_text(), 'custom')
        self.assertFalse((self.home / '.config').exists())

    def test_optional_missing(self):
        (self.system / 'rstudio.desktop').unlink()
        self.assertEqual(len(app.plan(self.home, self.system)), 4)

    def test_rollback_on_failure(self):
        changes = app.plan(self.home, self.system)
        original = app.atomic_file
        failed = False
        def fail(path, entry):
            nonlocal failed
            if path == self.home / '.local/share/applications/zettlr.desktop' and not failed:
                failed = True
                raise OSError('simulated')
            return original(path, entry)
        with patch.object(app, 'atomic_file', side_effect=fail), self.assertRaises(OSError):
            app.apply(self.home, changes)
        self.assertFalse((self.home / '.config/brave-flags.conf').exists())

    def test_rollback_continues_when_one_restore_fails(self):
        changes = app.plan(self.home, self.system)
        original = app.atomic_file
        target = self.home / '.local/share/applications/zettlr.desktop'

        def fail(path, entry):
            if path == target:
                raise OSError('original write failure' if entry else 'restore failure')
            return original(path, entry)

        with patch.object(app, 'atomic_file', side_effect=fail):
            with self.assertRaisesRegex(OSError, 'original write failure'):
                app.apply(self.home, changes)
        self.assertFalse((self.home / '.config/brave-flags.conf').exists())
        backups = self.home / '.local/state/arch-desktop/app-compat'
        self.assertEqual(len(list(backups.glob('backup-*'))), 1)

if __name__ == '__main__':
    unittest.main()
