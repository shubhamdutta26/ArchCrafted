#!/usr/bin/env python3
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('widget', ROOT / 'scripts/configure-updater-widget.py')
widget = importlib.util.module_from_spec(spec)
spec.loader.exec_module(widget)


class WidgetTests(unittest.TestCase):
    def setUp(self):
        self.initial = dict(update_mode='background', flatpak_enabled=True,
                            rollback_auto_ignore=True, aur_check_cmd='', update_cmd='',
                            aur_helper='yay', auto_check_hours=0, notify_on_updates=False,
                            ignore_packages=[], terminal='kitty', config_review=True,
                            config_auto_remove_identical=True, hide_polkit_hint=False,
                            show_download_size=True)
        self.settings = self.initial.copy()
        self.writes = []
        self.fail_key = None
        self.fail_read = None
        self.missing = set()

    def ipc(self, action, path, *args):
        if path == 'plugins.enabled':
            return widget.literal([widget.PLUGIN])
        self.assertTrue(path.startswith(widget.PREFIX))
        key = path.removeprefix(widget.PREFIX)
        if action == 'config-get':
            if key in self.missing:
                raise widget.MissingSetting(key)
            if key == self.fail_read:
                raise ValueError('unknown key')
            return widget.literal(self.settings[key])
        self.assertEqual(action, 'config-set')
        self.writes.append(key)
        if key == self.fail_key:
            raise ValueError('rejected')
        self.missing.discard(key)
        self.settings[key] = widget.tomllib.loads('value = ' + args[0])['value']
        return 'ok'

    def apply(self, answer='y'):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return widget.configure(self.ipc, lambda _: answer)

    def test_apply_and_idempotence(self):
        self.assertTrue(self.apply())
        self.assertEqual(self.settings, self.initial | widget.SETTINGS)
        self.assertEqual(self.writes[0], 'update_mode')
        self.assertFalse(self.settings['config_review'])
        self.assertFalse(self.settings['config_auto_remove_identical'])
        self.assertFalse(self.settings['show_download_size'])
        self.assertTrue(self.settings['hide_polkit_hint'])
        self.assertLess(self.writes.index('update_cmd'), self.writes.index('aur_helper'))
        self.writes.clear()
        self.assertTrue(self.apply())
        self.assertFalse(self.writes)

    def test_decline_and_ignore_guards(self):
        self.assertFalse(self.apply('n'))
        self.assertFalse(self.writes)
        self.settings['ignore_packages'] = ['linux']
        with self.assertRaises(ValueError):
            self.apply()
        self.assertFalse(self.writes)

    def test_preflight_and_failure_recovery(self):
        self.fail_read = 'aur_check_cmd'
        with self.assertRaises(ValueError):
            self.apply()
        self.assertFalse(self.writes)
        self.fail_read = None
        self.fail_key = 'aur_helper'
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.settings, self.initial)

    def test_unset_defaults_and_ipc_error_strings(self):
        self.missing = {'aur_check_cmd', 'update_cmd', 'ignore_packages'}
        self.assertTrue(self.apply())
        self.assertEqual(self.settings['update_cmd'], widget.SETTINGS['update_cmd'])
        reply = subprocess.CompletedProcess([], 0, 'error: invalid path\n', '')
        with patch.object(widget.subprocess, 'run', return_value=reply):
            with self.assertRaises(ValueError):
                widget.ipc('config-set', widget.PREFIX + 'update_cmd', 'true')
        reply = subprocess.CompletedProcess([], 0, 'error: path not found: plugin_settings.yuuto/arch-updater.update_cmd\n', '')
        with patch.object(widget.subprocess, 'run', return_value=reply):
            with self.assertRaises(widget.MissingSetting):
                widget.ipc('config-get', widget.PREFIX + 'update_cmd')

    def test_plan_no_ipc(self):
        result = subprocess.run(['python3', str(ROOT / 'scripts/configure-updater-widget.py')],
                                check=True, capture_output=True, text=True)
        self.assertIn('archcrafted-checkupdates', result.stdout)
        self.assertIn('archcrafted-update', result.stdout)
        self.assertIn('terminal', result.stdout)

    def test_launcher_prerequisites(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with self.assertRaises(ValueError):
                widget.prerequisites(home, ROOT)
            bin_dir = home / '.local/bin'
            bin_dir.mkdir(parents=True)
            for name in ('archcrafted-update', 'archcrafted-checkupdates'):
                (bin_dir / name).symlink_to(ROOT / 'scripts' / (name + '.sh'))
            with patch.object(widget.shutil, 'which', return_value='/usr/bin/tool'):
                widget.prerequisites(home, ROOT)


if __name__ == '__main__':
    unittest.main()
