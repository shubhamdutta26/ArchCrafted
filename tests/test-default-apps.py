#!/usr/bin/env python3
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('default_apps', ROOT / 'scripts/setup-default-apps.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class DefaultAppsTests(unittest.TestCase):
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
            (config / 'mimeapps.list').write_text('[Default Applications]\napplication/pdf=custom.desktop;\n')
            share = home / '.local/share/applications'
            share.mkdir(parents=True)
            for desktop in ('brave-browser.desktop', 'io.github.lgse.Strata.desktop',
                            'org.pwmt.zathura-pdf-poppler.desktop'):
                (share / desktop).touch()
            with patch.object(app.shutil, 'which', return_value='/usr/bin/mock'), patch.dict(os.environ, {'XDG_DATA_DIRS': str(home / 'none')}):
                changes, selected = app.plan(home, 'apply')
                self.assertNotIn('application/pdf', selected)
                self.assertNotIn('text/markdown', selected)
                self.assertIn('text/plain', selected)
                merged = app.associations(changes[app.MIME][1][0])
                self.assertEqual(merged['application/pdf'], 'custom.desktop;')
                self.assertEqual(merged['text/plain'], 'archcrafted-lazyvim.desktop;')
                for name, (_, new) in changes.items():
                    app.atomic_file(home / name, new)
                changes, _ = app.plan(home, 'apply')
                self.assertEqual(changes, {})
                _, selected = app.plan(home, 'fresh')
                self.assertEqual(selected['application/pdf'], 'org.pwmt.zathura-pdf-poppler.desktop;')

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
