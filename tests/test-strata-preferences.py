#!/usr/bin/env python3
"""Strata first-install defaults and preservation of existing preferences."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('strata_preferences', ROOT / 'scripts/setup-strata-preferences.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class PreferencesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.path = self.home / '.config/strata/settings.toml'

    def test_fresh_defaults_and_idempotency(self):
        self.assertTrue(app.setup(self.home))
        self.assertEqual(tomllib.loads(self.path.read_text()), {
            'mode': 'theme', 'theme': 'noctalia', 'check_for_updates': True,
            'release_channel': 'stable'})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(app.setup(self.home))

    def test_preserve_existing(self):
        self.path.parent.mkdir(parents=True)
        original = b'# my config\ntheme = "tokyo-night"\nbrowser_mode = "columns"\n'
        self.path.write_bytes(original)
        self.assertFalse(app.setup(self.home))
        self.assertEqual(self.path.read_bytes(), original)

    def test_reject_symlink_and_directory(self):
        self.path.parent.mkdir(parents=True)
        target = self.home / 'other'
        target.write_text('keep')
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            app.setup(self.home)
        self.assertEqual(target.read_text(), 'keep')
        self.path.unlink()
        self.path.mkdir()
        with self.assertRaises(ValueError):
            app.setup(self.home)

    def test_profile_defaults(self):
        for relative in ('config/noctalia/arch-desktop.toml', 'profiles/personal/noctalia/config.toml'):
            data = tomllib.loads((ROOT / relative).read_text())
            self.assertEqual(data['shell'].get('greeter_sync', {}).get('auto_sync', False),
                             relative.startswith('profiles/'))
            self.assertTrue(data['shell']['polkit_agent'])
            self.assertTrue(data['theme']['templates']['enable_community_templates'])
            templates = data['theme']['templates']
            self.assertIn('strata', templates['community_ids'])
            personal = relative.startswith('profiles/')
            for name in ('hyprland', 'kitty', 'qt'):
                self.assertEqual(name in templates['builtin_ids'], personal, (relative, name))
            self.assertEqual('lazyvim' in templates['community_ids'], personal, relative)


if __name__ == '__main__':
    unittest.main()
