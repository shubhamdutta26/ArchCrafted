#!/usr/bin/env python3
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
spec = importlib.util.spec_from_file_location('default_apps', ROOT / 'scripts/setup-default-apps.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class DefaultAppsTests(unittest.TestCase):
    def test_gthumb_shared_package_and_common_image_associations(self):
        manifest = (ROOT / 'packages/apps.txt').read_text().splitlines()
        self.assertEqual(manifest.count('gthumb'), 1)
        wanted = app.associations((app.DEFAULTS / 'mimeapps.list').read_bytes())
        image_mimes = {
            'image/jpeg', 'image/png', 'image/apng', 'image/webp', 'image/gif',
            'image/tiff', 'image/svg+xml', 'image/heic', 'image/heif',
            'image/avif', 'image/jxl',
        }
        self.assertEqual({key for key, value in wanted.items()
                          if value == 'org.gnome.gthumb.desktop;'}, image_mimes)

    def test_shared_app_packages_and_templates(self):
        manifest = (ROOT / 'packages/apps.txt').read_text().splitlines()
        for name in ('gthumb', 'celluloid', 'baobab', 'btop', 'gnome-calculator'):
            self.assertEqual(manifest.count(name), 1)
        for rel in ('config/noctalia/arch-desktop.toml', 'profiles/personal/noctalia/config.toml'):
            theme = tomllib.loads((ROOT / rel).read_text())['theme']
            self.assertTrue(theme['sync_color_scheme'])
            self.assertTrue(theme['templates']['enable_builtin_templates'])
            self.assertTrue({'gtk3', 'gtk4', 'btop'} <= set(theme['templates']['builtin_ids']))
        for name in ('adw-gtk-theme', 'gtk4', 'gsettings-desktop-schemas'):
            self.assertIn(name, (ROOT / 'packages/desktop.txt').read_text().splitlines())
            self.assertNotIn(name, (ROOT / 'profiles/personal/packages/desktop-required.txt').read_text().splitlines())
        wanted = app.associations((app.DEFAULTS / 'mimeapps.list').read_bytes())
        for mime in ('video/mp4', 'video/x-matroska', 'video/webm', 'audio/mpeg', 'audio/flac'):
            self.assertEqual(wanted[mime], 'io.github.celluloid_player.Celluloid.desktop;')

    def test_merge_preserves_existing_preferences_and_other_sections(self):
        old = (b'# user comment\n[Default Applications]\ntext/plain=other.desktop;\n'
               b'[Added Associations]\ntext/plain=other.desktop;\n')
        wanted = {'text/plain': 'editor.desktop;', 'application/pdf': 'pdf.desktop;'}
        new = app.merge(old, wanted)
        self.assertEqual(new, old.replace(b'[Added Associations]', b'application/pdf=pdf.desktop;\n[Added Associations]'))
        self.assertEqual(app.merge(new, wanted), new)

    def test_fresh_replaces_only_managed_keys(self):
        old = b'[Default Applications]\ntext/plain=old.desktop;\nimage/png=keep.desktop;\n'
        wanted = {'text/plain': 'new.desktop;', 'application/pdf': 'pdf.desktop;'}
        new = app.merge(old, wanted, replace=True)
        self.assertEqual(app.associations(new), {**wanted, 'image/png': 'keep.desktop;'})
        self.assertEqual(app.merge(new, wanted, replace=True), new)

    def test_missing_default_section(self):
        old = b'[Added Associations]\ntext/plain=other.desktop;'
        new = app.merge(old, {'text/plain': 'new.desktop;'})
        self.assertTrue(new.startswith(old))
        self.assertEqual(app.associations(new), {'text/plain': 'new.desktop;'})

    def test_plan_preserves_desktop_specific_and_existing_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = home / '.config'
            config.mkdir()
            (config / 'hyprland-mimeapps.list').write_text('[Default Applications]\ntext/markdown=custom.desktop;\n')
            (config / 'mimeapps.list').write_text('[Default Applications]\napplication/pdf=custom.desktop;\nimage/png=custom-viewer.desktop;\nvideo/mp4=custom-player.desktop;\n')
            share = home / '.local/share/applications'
            share.mkdir(parents=True)
            for desktop in ('brave-browser.desktop', 'io.github.lgse.Strata.desktop',
                            'org.pwmt.zathura-pdf-poppler.desktop', 'org.gnome.gthumb.desktop',
                            'io.github.celluloid_player.Celluloid.desktop'):
                (share / desktop).touch()
            with patch.object(app.shutil, 'which', return_value='/usr/bin/mock'), patch.dict(os.environ, {'XDG_DATA_DIRS': str(home / 'none')}):
                changes, selected = app.plan(home, 'apply')
                self.assertNotIn('application/pdf', selected)
                self.assertNotIn('text/markdown', selected)
                self.assertNotIn('image/png', selected)
                self.assertEqual(selected['image/jpeg'], 'org.gnome.gthumb.desktop;')
                self.assertNotIn('video/mp4', selected)
                self.assertEqual(selected['video/webm'], 'io.github.celluloid_player.Celluloid.desktop;')
                self.assertNotIn(app.BTOP, changes)
                self.assertIn('text/plain', selected)
                merged = app.associations(changes[app.MIME][1][0])
                self.assertEqual(merged['application/pdf'], 'custom.desktop;')
                self.assertEqual(merged['image/png'], 'custom-viewer.desktop;')
                self.assertEqual(merged['image/jpeg'], 'org.gnome.gthumb.desktop;')
                self.assertEqual(merged['text/plain'], 'archcrafted-lazyvim.desktop;')
                for name, (_, new) in changes.items():
                    app.atomic_file(home / name, new)
                changes, _ = app.plan(home, 'apply')
                self.assertEqual(changes, {})
                fresh_changes, selected = app.plan(home, 'fresh')
                self.assertEqual(fresh_changes[app.BTOP], (None, ((app.DEFAULTS / 'btop.conf').read_bytes(), 0o600)))
                self.assertIn(b'color_theme = "noctalia"', fresh_changes[app.BTOP][1][0])
                app.atomic_file(home / app.BTOP, (b'color_theme = "custom"\n', 0o600))
                fresh_changes, _ = app.plan(home, 'fresh')
                self.assertNotIn(app.BTOP, fresh_changes)
                self.assertEqual(selected['video/mp4'], 'io.github.celluloid_player.Celluloid.desktop;')
                self.assertEqual(selected['application/pdf'], 'org.pwmt.zathura-pdf-poppler.desktop;')
                self.assertEqual(selected['image/png'], 'org.gnome.gthumb.desktop;')
                (share / 'org.gnome.gthumb.desktop').unlink()
                with self.assertRaisesRegex(ValueError, 'Missing desktop entry: org.gnome.gthumb.desktop'):
                    app.plan(home, 'fresh')

    def test_apply_skips_missing_image_and_media_apps(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with patch.object(app.shutil, 'which', return_value='/usr/bin/mock'), patch.dict(os.environ, {'XDG_DATA_DIRS': tmp}):
                _, selected = app.plan(home, 'apply')
            self.assertFalse(any(key.startswith(('image/', 'audio/', 'video/')) for key in selected))

    def test_missing_desktop_entry_fails_fresh(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app.shutil, 'which', return_value='/usr/bin/mock'), patch.dict(os.environ, {'XDG_DATA_DIRS': tmp}):
            with self.assertRaisesRegex(ValueError, 'Missing desktop entry'):
                app.plan(Path(tmp), 'fresh')

    def test_symlinked_mime_file_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / '.config').mkdir()
            (home / 'source').touch()
            (home / app.MIME).symlink_to(home / 'source')
            with self.assertRaises(ValueError):
                app.plan(home, 'apply')


if __name__ == '__main__':
    unittest.main()
