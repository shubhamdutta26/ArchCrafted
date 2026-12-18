#!/usr/bin/env python3
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch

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
        self.reviewed = (self.home / "reviewed", (*p.CORE, p.TAILSCALE, p.HASS))

    def personal(self):
        self.config.write_bytes((ROOT / 'profiles/personal/noctalia/config.toml').read_bytes())

    def data(self):
        return tomllib.loads(self.config.read_text())

    def assert_categories(self, profile, data):
        categories = self.home / p.CATEGORY_FILE
        self.assertEqual(data['plugin_settings'][p.CHEATSHEET], {
            'hyprland_parser': 'lua',
            'hyprland_lua_config': '~/' + p.CATEGORY_FILE,
        })
        self.assertEqual(categories.read_bytes(), p.category_index(profile))
        self.assertEqual(categories.stat().st_mode & 0o777, 0o600)

    def test_personal_layout(self):
        self.personal()
        before = self.data()
        p.seed(self.home, 'personal', self.validate, self.reviewed)
        after = self.data()
        self.assertEqual(after['bar']['default']['center'], p.CENTER)
        self.assertEqual(after['bar']['default']['end'], [p.END[0], *p.END[3:]])
        self.assertEqual(after['bar']['default']['start'], ['workspaces'])
        self.assertEqual(after['theme'], before['theme'])
        self.assertEqual(after['wallpaper'], before['wallpaper'])
        self.assertEqual(after['plugins']['enabled'], list(p.CORE))
        self.assertEqual(after['plugins']['auto_update'], 'none')
        self.assertEqual(after['plugins']['source'][-1]['location'], str(self.reviewed[0]))
        self.assertTrue(all(not item['enabled'] for item in after['plugins']['source'][:-1]))
        self.assertEqual(after['plugin_settings'], {
            p.PLUGIN: {**p.SETTINGS, 'ignore_packages': []},
            p.CHEATSHEET: p.CHEATSHEET_SETTINGS,
        })
        self.assert_categories('personal', after)
        self.assertEqual(after['shell']['time_format'], '{:%I:%M %p}')
        self.assertEqual(after['widget'].get('clock'), before['widget'].get('clock'))
        zones = self.home / p.WORLD_ZONES
        self.assertEqual(json.loads(zones.read_text()), [
            {'id': 'Asia/Kolkata', 'label': '', 'on_bar': True}])
        self.assertEqual(zones.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        self.validate.assert_called_once()

    def test_captured_layout_preserves_other_widgets(self):
        self.personal()
        data = self.data()
        data['bar']['default']['center'] = ['media', 'clock', 'clock_gap', 'weather', p.WORLD + ':bar', 'volume']
        data['bar']['default']['end'] = ['tray', 'battery', p.TAILSCALE + ':status']
        self.config.write_bytes(p.dump_toml(data))
        p.seed(self.home, 'personal', self.validate, self.reviewed)
        bar = self.data()['bar']['default']
        self.assertEqual(bar['center'], ['media', 'clock', 'clock_gap', 'weather', p.WORLD + ':bar', p.PLUGIN + ':widget', 'volume'])
        self.assertEqual(bar['end'], ['tray', 'battery'])

    def test_vanilla_layout(self):
        p.seed(self.home, 'vanilla', self.validate, self.reviewed)
        after = self.data()
        self.assertEqual(after['plugins']['enabled'], [p.PLUGIN, p.WORLD, p.CHEATSHEET])
        self.assertEqual(after['bar']['default']['center'], ['clock', 'weather', p.WORLD + ':bar', p.PLUGIN + ':widget'])
        self.assertNotIn('end', after['bar']['default'])
        self.assertTrue(after['widget']['weather']['peek'])
        self.assertEqual(after['shell']['time_format'], '{:%I:%M %p}')
        self.assertNotIn(p.WORLD, after['plugin_settings'])
        self.assert_categories('vanilla', after)
        self.assertFalse((self.home / p.WORLD_ZONES).exists())

    def test_other_shell_settings_and_bar_clock_preserved(self):
        self.personal()
        data = self.data()
        data.setdefault('shell', {}).update({'time_format': '{:%H:%M}', 'language': 'en'})
        data['widget']['clock'] = {'format': '{:%H:%M}'}
        self.config.write_bytes(p.dump_toml(data))
        p.seed(self.home, 'personal', self.validate, self.reviewed)
        after = self.data()
        self.assertEqual(after['shell']['time_format'], '{:%I:%M %p}')
        self.assertEqual(after['shell']['language'], 'en')
        self.assertEqual(after['widget']['clock'], data['widget']['clock'])

    def test_saved_world_clock_zones_not_overwritten(self):
        self.personal()
        zones = self.home / p.WORLD_ZONES
        zones.parent.mkdir(parents=True)
        saved = b'[{"id":"Europe/London","label":"London","on_bar":false}]\n'
        zones.write_bytes(saved)
        p.seed(self.home, 'personal', self.validate, self.reviewed)
        self.assertEqual(zones.read_bytes(), saved)

    def test_world_clock_write_failure_restores_config(self):
        self.personal()
        old = self.config.read_bytes()
        zones = self.home / p.WORLD_ZONES
        atomic_file = p.atomic_file

        def fail_zones(path, entry):
            if path == zones:
                raise OSError('simulated zone write failure')
            return atomic_file(path, entry)

        with patch.object(p, 'atomic_file', side_effect=fail_zones):
            with self.assertRaises(OSError):
                p.seed(self.home, 'personal', self.validate, self.reviewed)
        self.assertEqual(self.config.read_bytes(), old)
        self.assertFalse(zones.exists())
        self.assertFalse((self.home / p.CATEGORY_FILE).exists())

    def test_existing_settings_not_overwritten(self):
        self.personal()
        p.seed(self.home, 'personal', self.validate, self.reviewed)
        old = self.config.read_bytes()
        with self.assertRaises(ValueError):
            p.seed(self.home, 'personal', self.validate, self.reviewed)
        self.assertEqual(self.config.read_bytes(), old)
        state = self.home / p.STATE
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text('[plugins]\nenabled = []\n')
        with self.assertRaises(ValueError):
            p.seed(self.home, 'personal', self.validate, self.reviewed)
        self.assertEqual(self.config.read_bytes(), old)

    def test_validation_failure_restores(self):
        self.personal()
        old = self.config.read_bytes()
        self.validate.side_effect = subprocess.CalledProcessError(1, 'noctalia')
        with self.assertRaises(subprocess.CalledProcessError):
            p.seed(self.home, 'personal', self.validate, self.reviewed)
        self.assertEqual(self.config.read_bytes(), old)
        self.assertFalse((self.home / p.WORLD_ZONES).exists())
        self.assertFalse((self.home / p.CATEGORY_FILE).exists())
        self.config.unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            p.seed(self.home, 'vanilla', self.validate, self.reviewed)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.home / p.CATEGORY_FILE).exists())

    def test_existing_category_file_not_overwritten(self):
        categories = self.home / p.CATEGORY_FILE
        categories.write_text('user metadata')
        with self.assertRaises(ValueError):
            p.seed(self.home, 'vanilla', self.validate, self.reviewed)
        self.assertEqual(categories.read_text(), 'user metadata')
        self.assertFalse(self.config.exists())

    def test_symlink_rejected(self):
        target = self.home / 'private'
        target.write_text('untouched')
        self.config.symlink_to(target)
        with self.assertRaises(ValueError):
            p.seed(self.home, 'vanilla', self.validate, self.reviewed)
        self.assertEqual(target.read_text(), 'untouched')

    def test_fallback_has_no_plugin_sources_or_settings(self):
        for profile in ('vanilla', 'personal'):
            if profile == 'personal':
                self.personal()
            p.seed(self.home, profile, self.validate)
            data = self.data()
            self.assertEqual(data['plugins']['enabled'], [])
            self.assertEqual(data['plugins']['auto_update'], 'none')
            self.assertTrue(all(not source['enabled'] for source in data['plugins']['source']))
            self.assertNotIn('plugin_settings', data)
            self.assertIn('weather', data['bar']['default']['center'])
            self.assertFalse(any('/' in widget for lane in data['bar']['default'].values()
                                 if isinstance(lane, list) for widget in lane))
            self.assertFalse((self.home / p.CATEGORY_FILE).exists())
            self.assertFalse((self.home / p.WORLD_ZONES).exists())
            self.config.unlink()

    def test_existing_local_plugins_rejected(self):
        local = self.home / '.local/share/noctalia/plugins/example'
        local.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'Existing local'):
            p.seed(self.home, 'vanilla', self.validate, self.reviewed)
        self.assertFalse(self.config.exists())
        self.assertTrue(local.exists())

    def test_timer(self):
        run = Mock()
        p.enable_timer(run)
        self.assertEqual([x.args[0] for x in run.call_args_list], [
            ['systemctl', '--user', 'daemon-reload'],
            ['systemctl', '--user', 'enable', '--now', p.TIMER]])


if __name__ == '__main__':
    unittest.main()
