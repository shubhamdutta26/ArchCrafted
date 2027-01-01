"""Offline migration tests. No host package manager, systemd or live display."""
import contextlib
import importlib.util
import io
import json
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
spec = importlib.util.spec_from_file_location('migration', ROOT / 'scripts/migrate-desktop.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Migrations(unittest.TestCase):
    def setUp(self):
        picker = patch.object(m, 'check_picker')
        self.picker = picker.start()
        self.addCleanup(picker.stop)
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name) / 'test home'
        self.home.mkdir()
        self.root = Path(work.name) / 'checkout'
        shutil.copytree(ROOT / 'dotfiles/hypr', self.root / 'dotfiles/hypr')
        shutil.copytree(ROOT / 'systemd/user', self.root / 'systemd/user')
        (self.root / 'scripts').mkdir()
        shutil.copyfile(ROOT / 'scripts/archcrafted-bookmarks.py', self.root / 'scripts/archcrafted-bookmarks.py')
        self.browser = self.root / 'scripts/archcrafted-packages.sh'
        shutil.copyfile(ROOT / 'scripts' / self.browser.name, self.browser)
        self.state = self.home / '.local/state/arch-desktop'
        self.env = dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.state.parent),
                        XDG_DATA_HOME=str(self.home / '.local/share'), XDG_CONFIG_HOME=str(self.home / '.config'))
        self.record = self.home / m.STATE

    def seed(self):
        for name, entry in m.candidates(self.home, 'personal', self.root).items():
            m.atomic_file(self.home / name, entry)
        m.reconcile(self.home, 'personal', 'apply', self.root)

    def shell(self, code, answers=''):
        return subprocess.run(['bash', '-c', 'set -euo pipefail; source install.sh; ' + code],
                              cwd=ROOT, input=answers, capture_output=True, text=True,
                              env=self.env, timeout=10)

    def test_bookmark_migration(self):
        name = m.desktop.BOOKMARKS
        self.assertNotIn(name, m.candidates(self.home, 'vanilla', self.root))
        self.assertIn(name, m.inspect_files(self.home, 'personal', self.root)[-2])
        self.seed()
        self.assertNotIn(name, m.inspect_files(self.home, 'personal', self.root)[-2])
        (self.home / name).write_text('# local edits')
        self.assertIn(name, m.inspect_files(self.home, 'personal', self.root)[-1])

    def test_packages(self):
        command = """pacman() { [[ $* == -Qq ]] || exit 15; printf '%s\\n' git btop; }
targets_for_test=(pacman-contrib)
migration_packages "$PROFILE" apply targets_for_test
printf '%s\\n' "${targets_for_test[@]}" > "$HOME/set" """
        for profile in ('vanilla', 'personal'):
            self.env['PROFILE'] = profile
            for answer in ('y', 'n'):
                result = self.shell(command, answer + '\n')
                self.assertEqual(result.returncode, 0, result.stderr)
                items = (self.home / 'set').read_text().splitlines()
                self.assertEqual(len(items), len(set(items)))
                if answer == 'n':
                    self.assertEqual(items, ['pacman-contrib'])
                else:
                    self.assertIn('kitty', items)
                    self.assertEqual('qt6ct' in items, profile == 'personal')
                    self.assertEqual('fcitx5' in items, profile == 'personal')
                    self.assertFalse({'git','btop','brave-bin','zotero','vulkan-nouveau'} & set(items))
        self.assertNotEqual(self.shell('pacman() { return 1; }; migration_missing vanilla').returncode, 0)

    def test_timer_retries_then_stops(self):
        cmd = """systemctl() {
    if [[ $* == 'is-enabled fstrim.timer' ]]; then echo disabled; return 1; fi
    if [[ $* == 'is-enabled paccache.timer' ]]; then echo masked; return 1; fi
    return 0
}
sudo() { echo "$*" >> "$HOME/calls"; return "$FAIL"; }
migration_timers apply "$HOME" """
        self.env['FAIL'] = '1'
        self.assertNotEqual(self.shell(cmd, 'y\n').returncode, 0)
        self.env['FAIL'] = '0'
        for answer in ('y\n', ''):
            self.assertEqual(self.shell(cmd, answer).returncode, 0)
        self.assertEqual((self.home / 'calls').read_text().splitlines(),
                         ['-n systemctl enable --now fstrim.timer'] * 2)

    def test_desktop_rollback_and_idempotence(self):
        self.seed()
        target = self.home / m.desktop.PACKAGE_BROWSER
        old = target.read_bytes()
        self.browser.write_bytes(old + b'\n# revision\n')
        with patch.object(m, 'ask', return_value=True) as consent:
            m.reconcile(self.home, 'personal', 'apply', self.root)
            m.reconcile(self.home, 'personal', 'apply', self.root)
            consent.assert_called_once()
        self.assertEqual(target.read_bytes(), self.browser.read_bytes())
        backups = self.home / m.desktop.BACKUPS
        backup, = backups.glob('backup-*')
        self.assertEqual(m.desktop.load_snapshot(backups, backup.name)[m.desktop.PACKAGE_BROWSER][0], old)
        self.assertFalse(json.loads(self.record.read_bytes())['pending'])

    def test_preserve_conflict_and_defer_active_session(self):
        self.seed()
        name = m.HYPR + 'personal/appearance.lua'
        old = (self.home / name).read_bytes()
        (self.root / 'dotfiles/hypr' / name).write_bytes(old + b'\n-- new')
        local = self.home / m.HYPR / 'local.lua'
        local.write_text('-- local')
        custom = self.home / m.desktop.PACKAGE_BROWSER
        custom.write_text('custom')
        with patch.object(m.desktop, 'require_offline', side_effect=ValueError):
            m.reconcile(self.home, 'personal', 'apply', self.root)
        self.assertEqual(set(json.loads(self.record.read_bytes())['pending']), {name, m.desktop.PACKAGE_BROWSER})
        self.assertEqual((self.home / name).read_bytes(), old)
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'review', return_value=False), \
                patch.object(m, 'ask', return_value=True), patch.object(m, 'validate', side_effect=ValueError):
            with self.assertRaises(ValueError):
                m.reconcile(self.home, 'personal', 'finish', self.root)
        self.assertEqual((self.home / name).read_bytes(), old)
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'review', return_value=False), \
                patch.object(m, 'ask', return_value=True), patch.object(m, 'validate'):
            m.reconcile(self.home, 'personal', 'finish', self.root)
        self.assertEqual((self.home / name).read_bytes(), old + b'\n-- new')
        self.assertEqual(custom.read_text(), 'custom')
        self.assertEqual(local.read_text(), '-- local')

    def previous_bar(self):
        bar = self.home / m.BAR_CONFIG
        data = (ROOT / 'profiles/personal/noctalia/config.toml').read_bytes()
        old = data.replace(b'"margin_edge" = 10', b'"margin_edge" = 8').replace(
            b'"background_opacity" = 0.94', b'"background_opacity" = 0.85')
        m.atomic_file(bar, (old, 0o600))
        return bar, old, data

    def test_finish_gives_context_specific_instructions(self):
        self.seed()
        with patch.object(m.desktop, 'require_offline', side_effect=ValueError('Desktop running')):
            with self.assertRaisesRegex(ValueError, 'Ctrl\\+Alt\\+F3'):
                m.reconcile(self.home, 'personal', 'finish', self.root)
        reconcile = m.reconcile
        with patch.object(m.desktop, 'require_offline'), \
             patch.object(m.desktop, 'check_environment', return_value=self.home), \
             patch.object(m, 'reconcile', side_effect=lambda home, profile, mode:
                          reconcile(home, profile, mode, self.root)), \
             patch.dict(os.environ, {'XDG_DATA_HOME': str(self.home / '.local/share')}), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            m.main('personal', 'finish')
        self.assertIn('Desktop review complete', out.getvalue())
        self.assertIn('Ctrl+Alt+F1', out.getvalue())
        self.assertNotIn('log out', out.getvalue())

    def test_bar_upgrade_only_after_logout(self):
        bar, old, expected = self.previous_bar()
        m.reconcile(self.home, 'personal', 'plan', self.root)
        self.assertFalse(self.record.exists())
        with patch.object(m.desktop, 'require_offline', side_effect=ValueError), patch.object(m, 'ask', return_value=False):
            m.reconcile(self.home, 'personal', 'apply', self.root)
        self.assertEqual(bar.read_bytes(), old)
        self.assertIn(m.BAR_CONFIG, json.loads(self.record.read_bytes())['pending'])
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'validate'), patch.object(m, 'ask', return_value=True):
            m.reconcile(self.home, 'personal', 'finish', self.root)
        self.assertEqual(bar.read_bytes(), expected)
        backups = self.home / m.desktop.BACKUPS
        backup, = backups.glob('backup-*')
        self.assertEqual(m.desktop.load_snapshot(backups, backup.name)[m.BAR_CONFIG], (old, 0o600))
        bar.write_bytes(old)
        self.assertNotIn(m.BAR_CONFIG, m.inspect_files(self.home, 'personal', self.root)[-2])

    def test_preserve_custom_bar(self):
        bar, old, _ = self.previous_bar()
        self.assertNotIn(m.BAR_CONFIG, m.inspect_files(self.home, 'vanilla', self.root)[-2])
        bar.write_bytes(old.replace(b'0.85', b'0.73'))
        self.assertIsNone(m.bar_update(self.home))
        bar.write_bytes(old)
        gui = self.home / m.desktop.OVERRIDE
        m.atomic_file(gui, (b'[bar.default]\nmargin_edge = 7\n', 0o600))
        self.assertIsNone(m.bar_update(self.home))
        gui.unlink()
        bar.write_bytes(old + b'\n[extra]\n"margin_edge" = 8\n')
        self.assertIsNone(m.bar_update(self.home))

    def test_bar_decline_preserves_settings(self):
        bar, old, _ = self.previous_bar()
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'ask', return_value=False):
            m.reconcile(self.home, 'personal', 'finish', self.root)
        self.assertEqual(bar.read_bytes(), old)
        self.assertNotIn(m.BAR_CONFIG, m.inspect_files(self.home, 'personal', self.root)[-2])

    def test_missing_launchers(self):
        with patch.object(m, 'ask', return_value=True) as answer:
            m.launchers_migration(self.home, 'plan')
            self.assertFalse((self.home / '.local').exists())
            m.launchers_migration(self.home, 'apply')
            m.launchers_migration(self.home, 'apply')
            answer.assert_called_once()
        self.assertEqual((self.home / '.local/bin/archcrafted-update').resolve(),
                         ROOT / 'scripts/archcrafted-update.sh')

    def test_wayland_migration_preview_and_one_time_apply(self):
        compat = m.load_script('app-compat')
        system = self.home / 'system-apps'
        system.mkdir()
        (system / 'zettlr.desktop').write_bytes(b'Exec=zettlr %U\n')
        real_plan = compat.plan
        private = self.home / '.XCompose'
        private.write_bytes(b'private fixture')
        with patch.object(m, 'load_script', return_value=compat), \
             patch.object(compat, 'plan', side_effect=lambda home: real_plan(home, system)), \
             patch.object(compat, 'fcitx_available', return_value=True), \
             patch.object(m, 'ask', return_value=True) as consent:
            m.wayland_migration(self.home, 'vanilla', 'apply')
            self.assertFalse((self.home / '.config').exists())
            m.wayland_migration(self.home, 'personal', 'plan')
            m.wayland_migration(self.home, 'personal', 'apply')
            consent.assert_not_called()
            self.assertFalse((self.home / '.config').exists())
            env = self.home / m.WAYLAND_ENV
            m.atomic_file(env, ((ROOT / 'dotfiles/hypr' / m.WAYLAND_ENV).read_bytes(), 0o600))
            m.wayland_migration(self.home, 'personal', 'finish')
            stamp = self.home / m.WAYLAND_STAMP
            self.assertTrue(stamp.exists())
            self.assertTrue((self.home / compat.UNIT).exists())
            self.assertEqual(private.read_bytes(), b'private fixture')
            flag = self.home / '.config/brave-flags.conf'
            flag.write_bytes(compat.LEGACY + b'\n')
            m.wayland_migration(self.home, 'personal', 'apply')
            self.assertEqual(flag.read_bytes(), compat.LEGACY + b'\n')
            consent.assert_called_once()

    def test_missing_defaults_preserve_user_choice(self):
        mime = self.home / '.config/mimeapps.list'
        mime.parent.mkdir()
        original = b'[Default Applications]\napplication/pdf=my.desktop;\n'
        mime.write_bytes(original)
        with patch('shutil.which', return_value='/bin/true'), patch('builtins.input', return_value='y') as answer:
            m.defaults_migration(self.home, 'plan')
            self.assertEqual(mime.read_bytes(), original)
            self.assertFalse(self.state.exists())
            m.defaults_migration(self.home, 'apply')
            m.defaults_migration(self.home, 'apply')
            answer.assert_called_once()
        self.assertIn(original, mime.read_bytes())
        self.assertIn(b'text/plain=archcrafted-lazyvim.desktop;', mime.read_bytes())

    def test_changed_during_review(self):
        self.seed()
        self.browser.write_bytes(b'echo modified')
        target = self.home / m.desktop.PACKAGE_BROWSER
        def alter(_):
            target.write_bytes(b'changed by user')
            return True
        with patch.object(m, 'ask', side_effect=alter), self.assertRaises(ValueError):
            m.reconcile(self.home, 'personal', 'apply', self.root)
        self.assertEqual(target.read_bytes(), b'changed by user')

    def test_symlinks_and_stow(self):
        for name in m.FILES:
            link = self.home / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(self.root / 'dotfiles/hypr' / name)
        self.assertFalse(set(m.candidates(self.home, 'personal', self.root)) & set(m.FILES))
        (self.home / m.MAIN).unlink()
        with self.assertRaises(ValueError):
            m.candidates(self.home, 'personal', self.root)

    def plugin_fixture(self):
        data = (b'# keep this comment\n["plugins"]\n"enabled" = ["other", "kenn/keybind-cheatsheet"]\n'
                b'["plugin_settings"."kenn/keybind-cheatsheet"]\n"hyprland_parser" = "lua"\n'
                b'["plugin_settings"."other"]\n"color" = "blue"\n')
        m.atomic_file(self.home / m.BAR_CONFIG, (data, 0o600))
        m.atomic_file(self.home / m.desktop.OVERRIDE,
                      (b"[plugins]\nenabled = [\n 'kenn/keybind-cheatsheet',\n 'custom',\n]\n", 0o600))
        directory = self.home / '.local/state/noctalia/plugins/materialized/community' / m.OLD_PLUGIN
        directory.mkdir(parents=True)
        (directory / 'plugin.toml').write_text('test')
        return directory

    def upgrade_picker(self, profile):
        directory = self.plugin_fixture()
        name = m.MAIN if profile == 'vanilla' else m.INTEGRATION
        old = b'-- template' + m.BOUNDARY + b'-- old binding'
        m.atomic_file(self.home / name, (old, 0o600))
        with patch.object(m.desktop, 'require_offline', side_effect=ValueError), patch.object(m, 'ask', return_value=True):
            m.reconcile(self.home, profile, 'apply', self.root)
        self.assertIn(m.PICKER_REVIEW, json.loads(self.record.read_text())['pending'])
        self.assertTrue(directory.exists())
        self.assertEqual((self.home / name).read_bytes(), old)
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'validate'), \
                patch.object(m, 'ask', return_value=True), patch.object(m, 'review', return_value=True):
            m.reconcile(self.home, profile, 'finish', self.root)
        self.assertIn(b'noctalia dmenu', (self.home / name).read_bytes())
        self.assertFalse(directory.exists())
        self.assertTrue(list((self.home / m.desktop.BACKUPS).rglob('plugin.toml')))
        self.assertFalse(json.loads(self.record.read_text())['pending'])
        self.assertIn('# keep this comment', (self.home / m.BAR_CONFIG).read_text())
        for key, keep in [(m.BAR_CONFIG, 'other'), (m.desktop.OVERRIDE, 'custom')]:
            data = m.desktop.toml_data(m.desktop.current(self.home, key))
            self.assertEqual(data['plugins']['enabled'], [keep])
            if keep == 'other':
                self.assertEqual(data['plugin_settings'], {'other': {'color': 'blue'}})
        self.plugin_fixture()
        with patch.object(m, 'ask', side_effect=AssertionError):
            m.reconcile(self.home, profile, 'apply', self.root)
        self.assertTrue(directory.exists())

    def test_personal_picker_upgrade(self):
        self.upgrade_picker('personal')

    def test_vanilla_picker_upgrade(self):
        self.upgrade_picker('vanilla')

    def test_keep_custom_binding_and_plugin(self):
        directory = self.plugin_fixture()
        m.atomic_file(self.home / m.INTEGRATION, (b'-- custom', 0o600))
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'validate'), \
                patch.object(m, 'ask', return_value=True), patch.object(m, 'review', return_value=False):
            m.reconcile(self.home, 'personal', 'finish', self.root)
        self.assertTrue(directory.exists())
        self.assertIn(m.OLD_PLUGIN, (self.home / m.BAR_CONFIG).read_text())
        self.assertIn(m.PICKER_REVIEW, json.loads(self.record.read_text())['pending'])

    def test_picker_unavailable_keeps_old_setup(self):
        directory = self.plugin_fixture()
        self.picker.side_effect = ValueError('Missing dmenu')
        with patch.object(m.desktop, 'require_offline'), patch.object(m, 'validate'), \
                patch.object(m, 'ask', return_value=True), self.assertRaisesRegex(ValueError, 'Missing dmenu'):
            m.reconcile(self.home, 'personal', 'finish', self.root)
        self.assertTrue(directory.exists())
        self.assertFalse((self.home / m.INTEGRATION).exists())

    def test_session_target_both_profiles(self):
        for profile in ('personal', 'vanilla'):
            data = m.candidates(self.home, profile, self.root)
            self.assertIn(b'Wants=xdg-desktop-autostart.target', data[m.desktop.AUTOSTART][0])
        m.atomic_file(self.home / m.desktop.AUTOSTART, (b'local', 0o600))
        self.assertIn(m.desktop.AUTOSTART, m.inspect_files(self.home, 'personal', self.root)[-1])

    def test_vanilla_prefix(self):
        path = self.home / m.MAIN
        path.parent.mkdir(parents=True)
        path.write_bytes(b'-- template' + m.BOUNDARY + b'-- old')
        data = m.candidates(self.home, 'vanilla', self.root)
        self.assertTrue(data[m.MAIN][0].startswith(b'-- template' + m.BOUNDARY))
        self.assertEqual(set(data) & set(m.FILES), {m.MAIN})

    def test_cli_plan_is_read_only(self):
        run = self.state / 'install.test'
        run.mkdir(parents=True)
        (run / 'complete').touch()
        (run / 'desktop-profile').write_text('personal')
        (self.state / 'install.lock').mkdir()
        (self.state / 'install.lock/run').write_text(str(run))
        tools = self.home / 'bin'
        tools.mkdir()
        for name, body in {'pacman': 'echo git', 'systemctl': 'echo disabled; exit 1',
                           'kitty': 'exit 1', 'nvim': 'exit 1', 'sudo': 'touch "$HOME/forbidden"; exit 1'}.items():
            (tools / name).write_text('#!/bin/bash\n' + body + '\n')
            (tools / name).chmod(0o700)
        self.env['PATH'] = str(tools) + ':' + self.env['PATH']
        self.env.pop('NOCTALIA_CONFIG_HOME', None)
        self.env.pop('NOCTALIA_STATE_HOME', None)
        def snapshot():
            return {p: p.read_bytes() if p.is_file() else None for p in self.home.rglob('*')}
        old = snapshot()
        result = subprocess.run([str(ROOT / 'scripts/archcrafted-update.sh'), '--plan'],
                                capture_output=True, text=True, env=self.env, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('qt6ct', result.stdout)
        self.assertIn('personal/appearance.lua', result.stdout)
        self.assertIn('fstrim.timer', result.stdout)
        self.assertEqual(old, snapshot())


if __name__ == '__main__':
    unittest.main()
