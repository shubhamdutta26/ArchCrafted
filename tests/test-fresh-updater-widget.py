#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('provision', ROOT / 'scripts/provision-updater-widget.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class FreshWidgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.config = self.home / p.CONFIG
        self.config.parent.mkdir(parents=True)
        self.validate = Mock()

    def personal(self):
        self.config.write_bytes((ROOT / 'profiles/personal/noctalia/config.toml').read_bytes())

    def data(self):
        return tomllib.loads(self.config.read_text())

    def test_personal_layout(self):
        self.personal()
        before = self.data()
        p.seed(self.home, 'personal', self.validate)
        after = self.data()
        self.assertEqual(after['bar']['default']['center'], p.CENTER)
        self.assertEqual(after['bar']['default']['end'], p.END)
        self.assertEqual(after['bar']['default']['start'], ['workspaces'])
        self.assertEqual(after['theme'], before['theme'])
        self.assertEqual(after['wallpaper'], before['wallpaper'])
        self.assertEqual(after['plugins']['enabled'], [p.PLUGIN, p.WORLD, p.CHEATSHEET, p.TAILSCALE, p.HASS])
        self.assertEqual(after['plugins']['auto_update'], 'none')
        self.assertEqual(after['plugin_settings'], {p.PLUGIN: {**p.SETTINGS, 'ignore_packages': []}})
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        self.validate.assert_called_once()

    def test_captured_layout_preserves_other_widgets(self):
        self.personal()
        data = self.data()
        data['bar']['default']['center'] = ['media', 'clock', 'clock_gap', 'weather', p.WORLD + ':bar', 'volume']
        data['bar']['default']['end'] = ['tray', 'battery', p.TAILSCALE + ':status']
        self.config.write_bytes(p.dump_toml(data))
        p.seed(self.home, 'personal', self.validate)
        bar = self.data()['bar']['default']
        self.assertEqual(bar['center'], ['media', 'clock', 'clock_gap', 'weather', p.WORLD + ':bar', p.PLUGIN + ':widget', 'volume'])
        self.assertEqual(bar['end'], ['tray', p.TAILSCALE + ':status', p.HASS + ':status', 'battery'])

    def test_vanilla_layout(self):
        p.seed(self.home, 'vanilla', self.validate)
        after = self.data()
        self.assertEqual(after['plugins']['enabled'], [p.PLUGIN, p.WORLD, p.CHEATSHEET])
        self.assertEqual(after['bar']['default']['center'], ['clock', 'weather', p.WORLD + ':bar', p.PLUGIN + ':widget'])
        self.assertNotIn('end', after['bar']['default'])
        self.assertTrue(after['widget']['weather']['peek'])

    def test_existing_settings_not_overwritten(self):
        self.personal()
        p.seed(self.home, 'personal', self.validate)
        old = self.config.read_bytes()
        with self.assertRaises(ValueError):
            p.seed(self.home, 'personal', self.validate)
        self.assertEqual(self.config.read_bytes(), old)
        state = self.home / p.STATE
        state.parent.mkdir(parents=True)
        state.write_text('[plugins]\nenabled = []\n')
        with self.assertRaises(ValueError):
            p.seed(self.home, 'personal', self.validate)
        self.assertEqual(self.config.read_bytes(), old)

    def test_validation_failure_restores(self):
        self.personal()
        old = self.config.read_bytes()
        self.validate.side_effect = subprocess.CalledProcessError(1, 'noctalia')
        with self.assertRaises(subprocess.CalledProcessError):
            p.seed(self.home, 'personal', self.validate)
        self.assertEqual(self.config.read_bytes(), old)
        self.config.unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            p.seed(self.home, 'vanilla', self.validate)
        self.assertFalse(self.config.exists())

    def test_symlink_rejected(self):
        target = self.home / 'private'
        target.write_text('untouched')
        self.config.symlink_to(target)
        with self.assertRaises(ValueError):
            p.seed(self.home, 'vanilla', self.validate)
        self.assertEqual(target.read_text(), 'untouched')

    def test_timer(self):
        run = Mock()
        p.enable_timer(run)
        self.assertEqual([x.args[0] for x in run.call_args_list], [
            ['systemctl', '--user', 'daemon-reload'],
            ['systemctl', '--user', 'enable', '--now', p.TIMER]])


if __name__ == '__main__':
    unittest.main()
