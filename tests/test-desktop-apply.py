#!/usr/bin/env python3
"""Disposable filesystem and mocked native validators; no live desktop writes."""
import datetime
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('desktop_apply', ROOT / 'scripts/apply-desktop.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class EnvironmentTests(unittest.TestCase):
    def test_desktop_paths(self):
        with tempfile.TemporaryDirectory() as tmp, patch('os.getuid', return_value=1000), \
                patch.dict(os.environ, {'HOME': tmp}, clear=True):
            home = Path(tmp)
            self.assertEqual(app.check_environment(), home)
            os.environ.update(XDG_CONFIG_HOME=str(home / '.config'),
                              XDG_STATE_HOME=str(home / '.local/state'), GIT_CONFIG_GLOBAL='custom')
            self.assertEqual(app.check_environment(), home)
            for key in ('XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'NOCTALIA_CONFIG_HOME', 'NOCTALIA_STATE_HOME'):
                with self.subTest(key=key), patch.dict(os.environ, {key: str(home / 'other')}):
                    with self.assertRaisesRegex(ValueError, 'XDG|Noctalia'):
                        app.check_environment()
            with patch('os.getuid', return_value=0), self.assertRaisesRegex(ValueError, 'normal user'):
                app.check_environment()
            (home / 'link').symlink_to(home)
            for name in ('link', 'missing'):
                with patch.dict(os.environ, HOME=str(home / name)), self.assertRaisesRegex(ValueError, 'regular home'):
                    app.check_environment()


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.put(app.HYPR + 'hyprland.lua', b'old entry\n')
        self.put(app.HYPR + 'local.lua', b'-- local monitor\n')
        self.put(app.HYPR + 'noctalia.lua', b'-- generated\n')
        self.put(app.NOCT + 'config.toml', b'[theme]\nmode = "light"\n[custom]\nvalue = "private"\n')
        self.put(app.OVERRIDE, b'[bar.default]\nshadow = false\n[theme]\nmode = "light"\n[lockscreen]\nenabled = false\n[shell.screenshot]\ndirectory = "/private/local"\n[widget.workspaces]\ncapsule_radius = 12.0\n[extra]\nvalue = [{id = 1}]\n')
        self.put('.bashrc', b'# original\n', 0o644)
        self.root = app.backup_root(self.home)

    def put(self, relative, value, mode=0o600):
        app.atomic_file(self.home / relative, (value, mode))

    def read(self, relative):
        return app.current(self.home, relative)

    def test_linked_shell_stays_out_of_plan(self):
        rc = self.home / '.bashrc'
        target = self.home / 'user-rc'
        rc.rename(target)
        rc.symlink_to(target)
        plan = app.build(self.home)
        self.assertNotIn('.bashrc', plan)
        self.assertTrue(rc.is_symlink())
        self.assertEqual(target.read_bytes(), b'# original\n')

    def test_shared_toml_writer_preserves_state(self):
        data = {'local': {'date': datetime.date(2026, 1, 1),
                          'empty': {}, 'nested': [{'values': [1, True]}],
                          'text': 'Unicode é and DEL \x7f'}}
        result = app.dump(data).decode()
        self.assertIn('\\u007f', result)
        self.assertEqual(tomllib.loads(result), data)

    def test_portable_writer_keeps_strict_types(self):
        from desktop_preferences import dump_toml
        data = {'wallpaper': {'favorite': [{'path': '~/Pictures/test.png'}]},
                'widget': {'workspaces': {'capsule_radius': 'auto'}}}
        result = dump_toml(data, portable=True).decode()
        self.assertTrue(result.startswith('# Portable Noctalia preferences;'))
        self.assertEqual(tomllib.loads(result), data)
        for value in ([{'number': 1}], [[1]], datetime.date(2026, 1, 1), float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                dump_toml({'value': value}, portable=True)

    def test_provisioned_widget_lanes_and_plugin_preferences_preserved(self):
        self.put(app.NOCT + 'config.toml', b'[bar.default]\ncenter = ["clock", "yuuto/arch-updater:widget"]\nend = ["tray"]\n[plugins]\nenabled = ["yuuto/arch-updater"]\n[plugin_settings."yuuto/arch-updater"]\nauto_check_hours = 8\n')
        self.put(app.OVERRIDE, b'[bar.default]\ncenter = ["clock", "weather"]\n[plugins]\nenabled = []\n')
        changes = app.build(self.home)
        data = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        self.assertEqual(data['bar']['default']['center'], ['clock', 'yuuto/arch-updater:widget'])
        self.assertEqual(data['bar']['default']['end'], ['tray'])
        self.assertEqual(data['plugin_settings']['yuuto/arch-updater']['auto_check_hours'], 8)
        # No write to app-owned overrides if they contain no profile-owned keys.
        override = changes.get(app.OVERRIDE, self.read(app.OVERRIDE))
        self.assertEqual(tomllib.loads(override[0].decode()), {'bar': {'default': {'center': ['clock', 'weather']}}, 'plugins': {'enabled': []}})

    def test_merge_and_restore(self):
        self.put(app.KITTY, b'# previous terminal settings\n')
        self.put(app.XDG_TERMINALS, b'# old preference\nother.desktop\n')
        before = {name: self.read(name) for name in app.ALLOWED}
        changes = app.build(self.home)
        merged = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        profile = tomllib.loads((app.PROFILE / 'noctalia/config.toml').read_text())
        self.assertEqual(merged['theme']['mode'], profile['theme']['mode'])
        self.assertIs(merged['bar']['default']['shadow'], True)
        self.assertEqual(merged['shell']['animation'], profile['shell']['animation'])
        self.assertTrue(merged['lockscreen']['enabled'])
        self.assertEqual(merged['custom']['value'], 'private')
        self.assertEqual(tomllib.loads(changes[app.OVERRIDE][0].decode()), {'extra': {'value': [{'id': 1}]}})
        self.assertEqual({n: self.read(n) for n in app.ALLOWED}, before)
        app.transact(self.home, self.root, changes)
        backups = list(self.root.glob('backup-*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].stat().st_mode & 0o777, 0o700)
        self.assertIn(b'starship init bash', self.read('.bashrc')[0])
        self.assertIn(b'arch-desktop personal shell', self.read('.bashrc')[0])
        self.assertIn(b'Maple Mono NF', self.read(app.FONTCONF)[0])
        self.assertIn(b'font_family Maple Mono NF', self.read(app.KITTY)[0])
        self.assertIn(b'disable_ligatures never', self.read(app.KITTY)[0])
        self.assertEqual(self.read(app.XDG_TERMINALS)[0], b'kitty.desktop\n')
        self.assertEqual(self.read(app.HYPR + 'local.lua')[0], b'-- local monitor\n')
        self.assertEqual(self.read(app.HYPR + 'noctalia.lua')[0], b'-- generated\n')
        app.transact(self.home, self.root, app.build(self.home))
        self.assertEqual(len(list(self.root.glob('backup-*'))), 1)
        app.transact(self.home, self.root, app.load_snapshot(self.root, backups[0].name))
        self.assertEqual({n: self.read(n) for n in app.ALLOWED}, before)
        self.assertEqual(len(list(self.root.glob('backup-*'))), 2)

    def test_package_browser_managed_copy_and_rollback(self):
        legacy = '.local/bin/archcrafted-packages'
        self.put(legacy, b'# local test launcher\n', 0o700)
        changes = app.build(self.home)
        expected = ((ROOT / 'scripts/archcrafted-packages.sh').read_bytes(), 0o700)
        self.assertEqual(changes[app.PACKAGE_BROWSER], expected)
        app.transact(self.home, self.root, changes)
        self.assertEqual(self.read(app.PACKAGE_BROWSER), expected)
        self.assertEqual(self.read(legacy), (b'# local test launcher\n', 0o700))
        app.transact(self.home, self.root, app.build(self.home))
        backup = next(self.root.glob('backup-*'))
        app.transact(self.home, self.root, app.load_snapshot(self.root, backup.name))
        self.assertIsNone(self.read(app.PACKAGE_BROWSER))
        self.assertEqual(self.read(legacy), (b'# local test launcher\n', 0o700))

    def test_nord_fallback_is_deployed_before_login_and_rollback_safe(self):
        self.assertFalse(set(app.NVIM_THEME) & app.build(self.home).keys())
        self.put('.config/nvim/lazyvim.json', b'{}')
        generated = '.config/nvim/colors/noctalia.lua'
        spec = '.config/nvim/lua/plugins/noctalia.lua'
        self.put(generated, b'-- generated palette')
        self.put(spec, b'-- generated spec')
        changes = app.build(self.home)
        self.assertTrue(set(app.NVIM_THEME) <= changes.keys())
        self.assertNotIn(generated, changes)
        self.assertNotIn(spec, changes)
        app.transact(self.home, self.root, changes)
        self.assertEqual(self.read(generated)[0], b'-- generated palette')
        self.assertEqual(self.read(spec)[0], b'-- generated spec')
        self.assertEqual(app.build(self.home)[app.NVIM_THEME[0]], self.read(app.NVIM_THEME[0]))
        snapshot = next(self.root.glob('backup-*'))
        app.transact(self.home, self.root, app.load_snapshot(self.root, snapshot.name))
        self.assertTrue(all(self.read(name) is None for name in app.NVIM_THEME))
        self.assertEqual(self.read(generated)[0], b'-- generated palette')
        self.put(app.NVIM_THEME[0], b'-- locally edited file')
        with self.assertRaisesRegex(ValueError, 'Existing personal theme file differs'):
            app.build(self.home)

    def test_required_fallback_without_starter_metadata(self):
        self.put('.config/nvim/init.lua', b'-- starter')
        self.put('.config/nvim/lazy-lock.json', b'{}')
        generated = '.config/nvim/colors/noctalia.lua'
        self.put(generated, b'-- generated palette')
        self.assertIsNone(self.read('.config/nvim/lazyvim.json'))
        self.assertFalse(set(app.NVIM_THEME) & app.build(self.home).keys())
        changes = app.build(self.home, require_lazyvim=True)
        self.assertTrue(set(app.NVIM_THEME) <= changes.keys())
        self.assertNotIn(generated, changes)
        app.transact(self.home, self.root, changes)
        for name in app.NVIM_THEME:
            self.assertEqual(self.read(name), changes[name])
        self.assertEqual(self.read(generated)[0], b'-- generated palette')
        self.put(app.NVIM_THEME[0], b'-- local edit')
        with self.assertRaisesRegex(ValueError, 'Existing personal theme file differs'):
            app.build(self.home, require_lazyvim=True)

    def test_required_fallback_rejects_incomplete_bootstrap(self):
        with self.assertRaisesRegex(ValueError, 'LazyVim bootstrap incomplete'):
            app.build(self.home, require_lazyvim=True)
        self.put('.config/nvim/init.lua', b'-- starter')
        with self.assertRaisesRegex(ValueError, 'lazy-lock.json'):
            app.build(self.home, require_lazyvim=True)
        self.assertTrue(all(self.read(name) is None for name in app.NVIM_THEME))

    def test_kitty_generated_theme_reapplication(self):
        previous = b'# previous config\ninclude themes/noctalia.conf\n'
        self.put(app.KITTY, previous)
        self.put(app.KITTY_THEME, b'background #123456\n')
        before_theme = self.read(app.KITTY_THEME)
        changes = app.build(self.home)
        self.assertNotIn(app.KITTY_THEME, changes)
        self.assertEqual(changes[app.KITTY][0].count(app.KITTY_THEME_INCLUDE), 1)
        self.assertIn(b'font_family Maple Mono NF', changes[app.KITTY][0])
        app.transact(self.home, self.root, changes)
        self.assertEqual(self.read(app.KITTY_THEME), before_theme)
        self.assertEqual(app.build(self.home)[app.KITTY], self.read(app.KITTY))
        snapshot = next(self.root.glob('backup-*'))
        app.transact(self.home, self.root, app.load_snapshot(self.root, snapshot.name))
        self.assertEqual(self.read(app.KITTY)[0], previous)
        self.assertEqual(self.read(app.KITTY_THEME), before_theme)

    def test_toolkit_settings_merge_and_rollback(self):
        gtk, gtk4, qt5, qt6 = app.TOOLKIT_FONTS
        self.put(gtk, b'[Settings]\ngtk-font-name=Old 12\ngtk-theme-name=Custom\n', 0o644)
        self.put(qt6, b'[Appearance]\ncolor_scheme_path=/custom/colors.conf\nicon_theme=Custom\n[Fonts]\ngeneral="Old,12"\nfixed="Old,12"\n')
        generated = '.config/qt6ct/colors/noctalia.conf'
        self.put(generated, b'generated palette\n')
        before = {name: self.read(name) for name in app.TOOLKIT_FONTS}
        changes = app.build(self.home)
        self.assertIn(b'gtk-theme-name=Custom', changes[gtk][0])
        self.assertIn(b'gtk-font-name=Noto Sans 10', changes[gtk][0])
        self.assertEqual(changes[gtk][1], 0o644)
        self.assertIn(b'icon_theme=Custom', changes[qt6][0])
        for name in (qt5, qt6):
            path = self.home / Path(name).parent / 'colors/noctalia.conf'
            self.assertIn(f'color_scheme_path={path}'.encode(), changes[name][0])
            self.assertIn(b'custom_palette=true', changes[name][0])
            self.assertIn(b'style=Fusion', changes[name][0])
            self.assertIn(b'general="Maple Mono NF,10"', changes[name][0])
            self.assertIn(b'fixed="Maple Mono NF,10"', changes[name][0])
        self.assertIn(b'gtk-font-name=Noto Sans 10', changes[gtk4][0])
        for name in (gtk, gtk4):
            self.assertIn(b'gtk-cursor-theme-name=Bibata-Modern-Classic', changes[name][0])
            self.assertIn(b'gtk-cursor-theme-size=24', changes[name][0])
        env = changes[app.HYPR + 'personal/environment.lua'][0]
        self.assertIn(b'hl.env("XCURSOR_THEME", "Bibata-Modern-Classic")', env)
        self.assertIn(b'enable_hyprcursor = false', env)
        self.assertIn(b'sync_gsettings_theme = true', env)
        self.assertIn(b'--systemd QT_QPA_PLATFORMTHEME XCURSOR_THEME XCURSOR_SIZE', env)
        app.transact(self.home, self.root, changes)
        self.assertEqual(self.read(generated)[0], b'generated palette\n')
        self.assertIsNone(self.read('.config/qt5ct/colors/noctalia.conf'))
        self.assertEqual({n: app.build(self.home)[n] for n in app.TOOLKIT_FONTS},
                         {n: self.read(n) for n in app.TOOLKIT_FONTS})
        backup = next(self.root.glob('backup-*'))
        app.transact(self.home, self.root, app.load_snapshot(self.root, backup.name))
        self.assertEqual({n: self.read(n) for n in app.TOOLKIT_FONTS}, before)
        self.assertEqual(self.read(generated)[0], b'generated palette\n')

    def test_toolkit_invalid_ini_rejected(self):
        self.put(app.TOOLKIT_FONTS[0], b'not an INI file\n')
        with self.assertRaises(ValueError):
            app.build(self.home)

    def test_strata_defaults_and_legacy_migration(self):
        self.put(app.NOCT + 'arch-desktop.toml', app.LEGACY_INTEGRATION)
        changes = app.build(self.home)
        merged = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        self.assertTrue(merged['shell']['greeter_sync']['auto_sync'])
        self.assertTrue(merged['shell']['polkit_agent'])
        self.assertEqual(merged['theme']['templates']['community_ids'], ['lazyvim', 'strata'])
        self.assertNotEqual(changes[app.NOCT + 'arch-desktop.toml'][0], app.LEGACY_INTEGRATION)
        self.put(app.NOCT + 'arch-desktop.toml', app.PRE_SYNC_INTEGRATION)
        self.assertEqual(app.build(self.home)[app.NOCT + 'arch-desktop.toml'],
                         changes[app.NOCT + 'arch-desktop.toml'])
        self.put(app.NOCT + 'arch-desktop.toml', app.PRE_APP_THEMES_INTEGRATION)
        migrated = app.build(self.home)
        self.assertEqual(migrated[app.NOCT + 'arch-desktop.toml'],
                         changes[app.NOCT + 'arch-desktop.toml'])
        self.assertIn('btop', tomllib.loads(migrated[app.NOCT + 'config.toml'][0].decode())['theme']['templates']['builtin_ids'])
        self.put(app.NOCT + 'arch-desktop.toml', app.LEGACY_INTEGRATION + b'# personal change\n')
        with self.assertRaises(ValueError):
            app.build(self.home)

    def test_official_greeter_fallback_disables_sync_and_prunes_override(self):
        self.put(app.OVERRIDE, b'[shell.greeter_sync]\nauto_sync = true\n[extra]\nvalue = 1\n')
        changes = app.build(self.home, greeter_sync=False)
        merged = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        self.assertIs(merged['shell']['greeter_sync']['auto_sync'], False)
        self.assertEqual(tomllib.loads(changes[app.OVERRIDE][0].decode()), {'extra': {'value': 1}})
        self.assertTrue(merged['shell']['polkit_agent'])

    def test_wallpaper_favorites_preserved(self):
        changes = app.build(self.home)
        merged = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        self.assertEqual(len(merged['wallpaper']['favorite']), 6)
        self.put(app.OVERRIDE, b'[wallpaper]\nfavorite = []\n')
        changes = app.build(self.home)
        self.assertNotIn(app.OVERRIDE, changes)
        self.put(app.NOCT + 'config.toml', b'[wallpaper]\nfavorite = [{path = "local.png"}]\n')
        merged = tomllib.loads(app.build(self.home)[app.NOCT + 'config.toml'][0].decode())
        self.assertEqual(merged['wallpaper']['favorite'], [{'path': 'local.png'}])

    def test_wallpaper_directory_and_preservation(self):
        self.put(app.OVERRIDE, b'[wallpaper]\ndirectory = "/local/private"\n[wallpaper.default]\npath = "/local/selected.jpg"\n')
        changes = app.build(self.home)
        merged = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        self.assertEqual(merged['wallpaper']['directory'], '~/Pictures/Wallpapers')
        self.assertEqual(merged['wallpaper']['default']['path'], '~/Pictures/Wallpapers/nord/astronaut.png')
        self.assertEqual(tomllib.loads(changes[app.OVERRIDE][0].decode()),
                         {'wallpaper': {'default': {'path': '/local/selected.jpg'}}})
        path = app.wallpaper_path(self.home)
        self.assertFalse(path.exists())
        app.ensure_wallpapers(self.home)
        image = path / 'existing.png'
        image.write_bytes(b'existing wallpaper')
        app.ensure_wallpapers(self.home)
        self.assertEqual(image.read_bytes(), b'existing wallpaper')
        self.assertEqual(path.stat().st_mode & 0o777, 0o700)

    def test_wallpaper_asset_installation(self):
        source = self.home / 'fixture-assets'
        source.mkdir()
        (source / 'nord').mkdir()
        (source / 'nord/astronaut.png').write_bytes(b'default fixture')
        (source / 'nord/sky.jpg').write_bytes(b'wallpaper fixture')
        (source / 'README.md').write_text('ignored')
        files = app.plan_wallpapers(self.home, source)
        self.assertEqual(len(files), 2)
        self.assertFalse(app.wallpaper_path(self.home).exists())
        app.install_wallpapers(self.home, files)
        dest = app.wallpaper_path(self.home)
        self.assertEqual((dest / 'nord/sky.jpg').read_bytes(), b'wallpaper fixture')
        self.assertFalse((dest / 'README.md').exists())
        (dest / 'nord/astronaut.png').write_bytes(b'local choice')
        self.assertEqual(app.plan_wallpapers(self.home, source), [])
        self.assertEqual((dest / 'nord/astronaut.png').read_bytes(), b'local choice')
        (source / 'bad.png').symlink_to(source / 'nord/astronaut.png')
        with self.assertRaises(ValueError):
            app.plan_wallpapers(self.home, source)
        (source / 'bad.png').unlink()
        (dest / 'nord/sky.jpg').unlink()
        (dest / 'nord/sky.jpg').symlink_to(source / 'nord/astronaut.png')
        with self.assertRaises(ValueError):
            app.plan_wallpapers(self.home, source)

    def test_wallpaper_config_default_preserved(self):
        self.put(app.NOCT + 'config.toml', b'[wallpaper.default]\npath = "/local/custom.png"\n')
        merged = tomllib.loads(app.build(self.home)[app.NOCT + 'config.toml'][0].decode())
        self.assertEqual(merged['wallpaper']['default']['path'], '/local/custom.png')

    def test_wallpaper_symlink_rejected(self):
        path = self.home / 'Pictures/Wallpapers'
        path.parent.mkdir()
        path.symlink_to(self.home, target_is_directory=True)
        with self.assertRaises(ValueError):
            app.ensure_wallpapers(self.home)

    def test_screenshot_defaults_and_directory(self):
        changes = app.build(self.home)
        merged = tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())
        self.assertEqual(merged['shell']['screenshot']['directory'], '~/Pictures/Screenshots')
        self.assertIn('capsule_radius', merged['widget']['workspaces'])
        path = app.screenshot_path(self.home)
        self.assertFalse(path.exists())
        app.ensure_screenshots(self.home)
        (path / 'keep.png').write_bytes(b'test')
        app.ensure_screenshots(self.home)
        self.assertEqual((path / 'keep.png').read_bytes(), b'test')
        self.assertEqual(path.stat().st_mode & 0o777, 0o700)

    def test_screenshot_symlink_rejected(self):
        (self.home / 'Pictures').symlink_to(self.home, target_is_directory=True)
        with self.assertRaises(ValueError):
            app.ensure_screenshots(self.home)

    def test_failure_recovers(self):
        changes = app.build(self.home)
        before = {n: self.read(n) for n in changes}
        original = app.atomic_file
        def fail(path, entry):
            if path == self.home / (app.HYPR + 'personal/appearance.lua') and entry is not None:
                raise OSError('simulated write failure')
            original(path, entry)
        with patch.object(app, 'atomic_file', side_effect=fail):
            with self.assertRaises(OSError):
                app.transact(self.home, self.root, changes)
        self.assertEqual({n: self.read(n) for n in changes}, before)
        self.assertEqual(len(list(self.root.glob('backup-*'))), 1)

    def test_concurrent_edit_after_snapshot_preserved(self):
        first = app.HYPR + 'personal/appearance.lua'
        second = app.HYPR + 'personal/layout.lua'
        changes = {first: (b'new first', 0o600), second: (b'new second', 0o600)}
        original = app.atomic_file

        def write(path, entry):
            original(path, entry)
            if path == self.home / first and entry is not None:
                original(self.home / second, (b'external edit', 0o600))

        with patch.object(app, 'atomic_file', side_effect=write):
            with self.assertRaisesRegex(ValueError, 'File changed during operation'):
                app.transact(self.home, self.root, changes)
        self.assertIsNone(self.read(first))
        self.assertEqual(self.read(second), (b'external edit', 0o600))
        self.assertEqual(len(list(self.root.glob('backup-*'))), 1)

    def test_shared_lock_conflict_and_special_file(self):
        with app.lock(self.home):
            with self.assertRaises(BlockingIOError):
                with app.lock(self.home):
                    self.fail('second lock was acquired')
        path = self.root / 'lock'
        path.unlink()
        os.mkfifo(path, 0o600)
        with self.assertRaisesRegex(ValueError, 'Invalid configuration lock'):
            with app.lock(self.home):
                self.fail('FIFO lock was accepted')
        path.unlink()
        with app.lock(self.home):
            pass

    def test_validation_failure(self):
        changes = app.build(self.home)
        before = self.read(app.HYPR + 'hyprland.lua')
        with patch.object(app.subprocess, 'run', return_value=app.subprocess.CompletedProcess([], 1, b'', b'')):
            with self.assertRaises(ValueError):
                app.validate(self.home, changes)
        self.assertEqual(self.read(app.HYPR + 'hyprland.lua'), before)
        self.assertFalse(list(self.root.glob('backup-*')))

    def test_first_login_without_generated_theme(self):
        # A fresh combined installation has only installer integration, not
        # Noctalia's generated palette, GUI overrides or personal Lua files.
        home = self.home / 'fresh'
        home.mkdir()
        integration = (app.ROOT / 'config/noctalia/arch-desktop.toml').read_bytes()
        app.atomic_file(home / (app.NOCT + 'arch-desktop.toml'), (integration, 0o600))
        changes = app.build(home)
        self.assertNotIn(app.OVERRIDE, changes)
        self.assertNotIn(app.HYPR + 'noctalia.lua', changes)
        self.assertNotIn(app.KITTY_THEME, changes)
        self.assertNotIn(app.KITTY_THEME_INCLUDE, changes[app.KITTY][0])
        self.assertIn('kitty', tomllib.loads(changes[app.NOCT + 'config.toml'][0].decode())['theme']['templates']['builtin_ids'])
        def native(args, **kwargs):
            if args[0] == 'noctalia':
                root = Path(kwargs['env']['NOCTALIA_CONFIG_HOME'])
                data = tomllib.loads((root / 'noctalia/config.toml').read_text())
                self.assertTrue(data['lockscreen']['enabled'])
                self.assertFalse(data['shell']['setup_wizard_enabled'])
                profile = app.with_defaults(tomllib.loads((app.PROFILE / 'noctalia/config.toml').read_text()))
                self.assertEqual(data['shell']['animation'], profile['shell']['animation'])
            elif args[0] == 'Hyprland':
                self.assertEqual(kwargs['env']['ARCH_DESKTOP_VERIFY_CONFIG'], '1')
                root = Path(args[-1]).parent
                self.assertFalse((root / 'noctalia.lua').exists())
                self.assertTrue((root / 'arch-desktop/integration.lua').is_file())
            return app.subprocess.CompletedProcess(args, 0, b'config ok', b'')
        with patch.object(app.subprocess, 'run', side_effect=native):
            app.validate(home, changes)
        app.transact(home, app.backup_root(home), changes)
        self.assertFalse((home / (app.HYPR + 'noctalia.lua')).exists())
        self.assertTrue((home / (app.HYPR + 'hyprland.lua')).is_file())

    def test_native_validation_staging(self):
        changes = app.build(self.home)
        def native(args, **kwargs):
            if args[0] == 'noctalia':
                root = Path(kwargs['env']['NOCTALIA_CONFIG_HOME'])
                state = Path(kwargs['env']['NOCTALIA_STATE_HOME'])
                self.assertTrue((root / 'noctalia/config.toml').is_file())
                self.assertTrue((root / 'noctalia/arch-desktop.toml').is_file())
                self.assertTrue((state / 'noctalia/settings.toml').is_file())
            elif args[0] == 'Hyprland':
                self.assertEqual(kwargs['env']['ARCH_DESKTOP_VERIFY_CONFIG'], '1')
                root = Path(args[-1]).parent
                self.assertTrue((root / 'local.lua').is_file())
                self.assertTrue((root / 'noctalia.lua').is_file())
            return app.subprocess.CompletedProcess(args, 0, b'config ok', b'')
        with patch.object(app.subprocess, 'run', side_effect=native):
            app.validate(self.home, changes)

    def test_symlink_and_additional_config_rejected(self):
        path = self.home / (app.HYPR + 'personal')
        path.symlink_to(self.home, target_is_directory=True)
        # build prepares content; transact's preflight rejects all destinations before backup.
        with self.assertRaises(ValueError):
            app.transact(self.home, self.root, app.build(self.home))
        path.unlink()
        self.put(app.NOCT + 'other.toml', b'')
        with self.assertRaises(ValueError):
            app.build(self.home)

    def test_prompt(self):
        initial = (b'export FOO=bar\n', 0o644)
        result = app.prompt_entry(initial)
        self.assertEqual(app.prompt_entry(result), result)
        self.assertEqual(result[1], initial[1])
        self.assertTrue(result[0].startswith(initial[0]))
        app.verify_bash(result)
        manual = (b'eval "$(starship init bash)"\n', 0o600)
        self.assertEqual(app.prompt_entry(manual), manual)
        with self.assertRaises(ValueError):
            app.prompt_entry((b'# >>> arch-desktop starship >>>\n', 0o600))

    def test_bad_backup(self):
        with self.assertRaises(ValueError):
            app.load_snapshot(self.root, '../bad')
        backup = app.snapshot(self.root, {'../../bad': None})
        with self.assertRaises(ValueError):
            app.load_snapshot(self.root, backup.name)


if __name__ == '__main__':
    unittest.main(verbosity=2)
