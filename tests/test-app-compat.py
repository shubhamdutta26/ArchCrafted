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
            self.assertIn(exe + b' ' + app.FLAG + b' %F', new)
            self.assertIn(exe + b' ' + app.FLAG + b' --new-window %U', new)
        self.assertIn(b'DBusActivatable=false', app.launcher(b'Exec=zettlr\nDBusActivatable=true\n', b'zettlr'))

    def test_apply_idempotent(self):
        changes = app.plan(self.home, self.system)
        self.assertEqual(len(changes), len(app.LAUNCHERS) + 4)
        app.apply(self.home, changes)
        self.assertEqual(app.plan(self.home, self.system), {})

    def test_flags(self):
        old = (b'# comment\n--foo\n', 0o644)
        self.assertEqual(app.browser_flags(old), (old[0]+b'\n'.join(app.FLAGS)+b'\n', old[1]))
        legacy = (b'# comment\n--ozone-platform=x11\n--foo\n', 0o644)
        desired = app.browser_flags(legacy)
        self.assertEqual(desired[0], b'# comment\n--ozone-platform=wayland\n--foo\n' + b'\n'.join(app.FLAGS[1:])+b'\n')
        self.assertEqual(app.browser_flags(desired), desired)
        for flags in (b'--ozone-platform=x11 --foo', b'--ozone-platform=auto',
                      b'--disable-wayland-ime', b'--wayland-text-input-version=1',
                      b'--ozone-platform=wayland\n--ozone-platform=x11',
                      b'--ozone-platform=wayland --ozone-platform=wayland'):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                app.browser_flags((flags, 0o600))

    def test_legacy_migrate_and_preserve_compose(self):
        compose = self.home / '.XCompose'
        compose.write_bytes(b'private compose fixture')
        for filename, executable in app.LAUNCHERS.items():
            name = self.home / '.local/share/applications' / filename
            name.parent.mkdir(parents=True, exist_ok=True)
            source = (self.system / filename).read_bytes()
            name.write_bytes(app.launcher(source, executable, legacy=True))
        # The historical launcher can be stale after an AUR upgrade. Keep its
        # other metadata and replace only its old injected Exec flags.
        stale = self.home / '.local/share/applications/positron.desktop'
        stale.write_bytes(stale.read_bytes() + b'# user comment\n')
        changes = app.plan(self.home, self.system)
        self.assertNotIn('.XCompose', changes)
        app.apply(self.home, changes)
        self.assertEqual(compose.read_bytes(), b'private compose fixture')
        self.assertIn(b'# user comment', stale.read_bytes())
        self.assertNotIn(app.LEGACY, stale.read_bytes())
        self.assertEqual(app.plan(self.home, self.system), {})
        self.assertTrue((self.home / app.UNIT).exists())
        self.assertIn(b'Hidden=true', (self.home / app.AUTOSTART).read_bytes())

    def test_tray_only(self):
        self.assertFalse(app.tray_plan(self.home))
        unit = self.home / app.UNIT
        unit.parent.mkdir(parents=True, exist_ok=True)
        current = (ROOT / 'systemd/user/archcrafted-fcitx5.service').read_bytes()
        unit.write_bytes(current.replace(b',notificationitem', b''))
        changes = app.tray_plan(self.home)
        self.assertEqual(list(changes), [app.UNIT])
        app.apply(self.home, changes)
        self.assertEqual(unit.read_bytes(), current)
        self.assertFalse(app.tray_plan(self.home))
        unit.write_bytes(current + b'# local change')
        with self.assertRaises(ValueError):
            app.tray_plan(self.home)

    def test_modified_unit_and_autostart_preserved(self):
        for name in (app.UNIT, app.AUTOSTART):
            target = self.home / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('custom')
            with self.assertRaises(ValueError):
                app.plan(self.home, self.system)
            self.assertEqual(target.read_text(), 'custom')
            target.unlink()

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
        self.assertEqual(len(app.plan(self.home, self.system)), len(app.LAUNCHERS) + 3)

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
