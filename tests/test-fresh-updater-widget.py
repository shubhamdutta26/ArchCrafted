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
helper_spec = importlib.util.spec_from_file_location(
    'cheatsheet_first_login', ROOT / 'scripts/cheatsheet-first-login.py')
helper = importlib.util.module_from_spec(helper_spec)
helper_spec.loader.exec_module(helper)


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

    def assert_categories(self, profile, data):
        categories = self.home / p.CATEGORY_FILE
        self.assertEqual(data['plugin_settings'][p.CHEATSHEET], {
            'hyprland_parser': 'lua',
            'hyprland_lua_config': '~/' + p.CATEGORY_FILE,
        })
        self.assertEqual(categories.read_bytes(), p.category_index(profile))
        self.assertEqual(categories.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.home / p.CHEATSHEET_PENDING).read_bytes(), categories.read_bytes())
        self.assertEqual((self.home / p.CHEATSHEET_HELPER).read_bytes(),
                         (ROOT / 'scripts/cheatsheet-first-login.py').read_bytes())
        self.assertEqual(p.CHEATSHEET_PENDING, helper.PENDING)
        self.assertEqual(p.CHEATSHEET_HELPER, helper.HELPER)
        self.assertEqual(p.CATEGORY_FILE, helper.CATEGORY)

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
        p.seed(self.home, 'personal', self.validate)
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
        p.seed(self.home, 'personal', self.validate)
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
                p.seed(self.home, 'personal', self.validate)
        self.assertEqual(self.config.read_bytes(), old)
        self.assertFalse(zones.exists())
        self.assertFalse((self.home / p.CATEGORY_FILE).exists())
        self.assertFalse((self.home / p.CHEATSHEET_HELPER).exists())
        self.assertFalse((self.home / p.CHEATSHEET_PENDING).exists())

    def test_existing_settings_not_overwritten(self):
        self.personal()
        p.seed(self.home, 'personal', self.validate)
        old = self.config.read_bytes()
        with self.assertRaises(ValueError):
            p.seed(self.home, 'personal', self.validate)
        self.assertEqual(self.config.read_bytes(), old)
        state = self.home / p.STATE
        state.parent.mkdir(parents=True, exist_ok=True)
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
        self.assertFalse((self.home / p.WORLD_ZONES).exists())
        self.assertFalse((self.home / p.CATEGORY_FILE).exists())
        self.assertFalse((self.home / p.CHEATSHEET_HELPER).exists())
        self.assertFalse((self.home / p.CHEATSHEET_PENDING).exists())
        self.config.unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            p.seed(self.home, 'vanilla', self.validate)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.home / p.CATEGORY_FILE).exists())
        self.assertFalse((self.home / p.CHEATSHEET_HELPER).exists())
        self.assertFalse((self.home / p.CHEATSHEET_PENDING).exists())

    def test_existing_category_file_not_overwritten(self):
        categories = self.home / p.CATEGORY_FILE
        categories.write_text('user metadata')
        with self.assertRaises(ValueError):
            p.seed(self.home, 'vanilla', self.validate)
        self.assertEqual(categories.read_text(), 'user metadata')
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


class CheatsheetFirstLoginTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.config = self.home / helper.CONFIG
        self.config.parent.mkdir(parents=True)
        self.config.write_text('[plugins]\nenabled = ["kenn/keybind-cheatsheet"]\n')
        self.pending = self.home / helper.PENDING
        self.pending.parent.mkdir(parents=True)
        self.pending.write_bytes(b'-- generated categories\n')
        self.categories = self.home / helper.CATEGORY
        self.sleep = Mock()

    def test_wait_then_activate_and_restore_missing_categories(self):
        ipc = Mock(side_effect=[None, Mock(returncode=0), Mock(returncode=0)])
        self.assertTrue(helper.reconcile(self.home, ipc, self.sleep, attempts=3))
        self.assertEqual([call.args for call in ipc.call_args_list], [
            ('status',), ('status',), ('plugins', 'enable', helper.PLUGIN)])
        self.assertEqual(self.categories.read_bytes(), b'-- generated categories\n')
        self.assertEqual(self.categories.stat().st_mode & 0o777, 0o600)
        self.assertFalse(self.pending.exists())
        ipc.reset_mock()
        self.assertTrue(helper.reconcile(self.home, ipc, self.sleep))
        ipc.assert_not_called()

    def test_failure_can_retry_at_next_login(self):
        ipc = Mock(return_value=Mock(returncode=1))
        self.assertFalse(helper.reconcile(self.home, ipc, self.sleep, attempts=2))
        self.assertTrue(self.pending.exists())

    def test_failed_enable_can_retry(self):
        ipc = Mock(side_effect=[Mock(returncode=0), Mock(returncode=1)])
        self.assertFalse(helper.reconcile(self.home, ipc, self.sleep, attempts=1))
        self.assertTrue(self.pending.exists())

    def test_preserve_existing_categories(self):
        self.categories.write_bytes(b'user categories')
        ipc = Mock(return_value=Mock(returncode=0))
        self.assertTrue(helper.reconcile(self.home, ipc, self.sleep))
        self.assertEqual(self.categories.read_bytes(), b'user categories')

    def test_respect_removed_plugin(self):
        self.config.write_text('[plugins]\nenabled = []\n')
        ipc = Mock()
        self.assertTrue(helper.reconcile(self.home, ipc, self.sleep))
        ipc.assert_not_called()
        self.assertFalse(self.pending.exists())
        self.assertFalse(self.categories.exists())


if __name__ == '__main__':
    unittest.main()
