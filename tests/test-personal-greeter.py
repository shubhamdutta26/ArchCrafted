#!/usr/bin/env python3
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('greeter_install', ROOT / 'scripts/install-personal-greeter.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


class GreeterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.desired = (ROOT / 'profiles/personal/greeter/greeter.toml').read_text()

    def test_defaults(self):
        data = tomllib.loads(self.desired)
        self.assertEqual(set(data), {'appearance', 'clock', 'cursor', 'output'})
        self.assertEqual(data['appearance']['font_family'], g.fonts.FAMILY)
        self.assertEqual(data['appearance']['scheme'], 'Synced')
        self.assertEqual(len(data['appearance']['palette']), 16)
        self.assertEqual(data['appearance']['wallpaper']['path'], str(g.WALL_DIR / 'default.png'))
        self.assertEqual(data['cursor'], {'theme': g.cursor.THEME, 'size': 24, 'path': str(g.CURSOR_DIR.parent)})
        self.assertEqual(data['output'], {'use_synced_settings': False, 'scale': 1.0})

    def test_seed_split_and_first_login(self):
        static, seed = g.split_seed(self.desired)
        config = tomllib.loads(static)
        initial = tomllib.loads(seed)
        self.assertEqual(config['appearance']['scheme'], 'Synced')
        self.assertEqual(config['appearance']['corner_radius_scale'], 0.0)
        self.assertEqual(initial['appearance']['corner_radius_scale'], 0.0)
        for key in ('theme_mode', 'palette', 'wallpaper'):
            self.assertNotIn(key, config['appearance'])
            self.assertEqual(initial['appearance'][key], tomllib.loads(self.desired)['appearance'][key])
        self.assertEqual(config['appearance']['scheme_wallpapers'], tomllib.loads(self.desired)['appearance']['scheme_wallpapers'])
        self.assertNotIn('scheme_wallpapers', initial['appearance'])
        self.assertEqual(config['cursor'], tomllib.loads(self.desired)['cursor'])
        self.assertEqual(config['clock'], tomllib.loads(self.desired)['clock'])
        self.assertEqual(config['output'], {'use_synced_settings': False, 'scale': 1.0})
        target = self.root / 'sync.toml'
        self.assertEqual(g.sync_seed(target, seed), seed)
        target.write_text('[session]\nlast = "local"\n')
        merged = g.sync_seed(target, seed)
        self.assertEqual(tomllib.loads(merged)['session'], {'last': 'local'})
        g.write_config(target, merged, os.getuid(), os.getgid())
        self.assertEqual(tomllib.loads(target.read_text())['appearance']['corner_radius_scale'], 0.0)
        self.assertIsNone(g.sync_seed(target, seed))
        self.assertEqual(target.read_text(), merged)
        existing = '[appearance]\ntheme_mode = "light"\ncorner_radius_scale = 0.5\n'
        target.write_text(existing)
        self.assertIsNone(g.sync_seed(target, seed))
        self.assertEqual(target.read_text(), existing)
        target.unlink()
        target.symlink_to(self.root / 'other')
        with self.assertRaises(ValueError):
            g.sync_seed(target, seed)

    def test_fresh_and_repeat_config(self):
        target = self.root / 'greeter.toml'
        target.write_text('# upstream empty config\n')
        g.publish_config(target, self.desired, os.getuid(), os.getgid())
        self.assertEqual(target.read_text(), self.desired)
        before = target.stat().st_ino
        g.publish_config(target, self.desired, os.getuid(), os.getgid())
        self.assertEqual(target.stat().st_ino, before)

    def test_existing_config_protected(self):
        target = self.root / 'greeter.toml'
        original = '[clock]\nenabled = false\n'
        target.write_text(original)
        with self.assertRaises(ValueError):
            g.publish_config(target, self.desired, os.getuid(), os.getgid())
        self.assertEqual(target.read_text(), original)

    def test_asset_tree(self):
        stage, dest = self.root / 'stage', self.root / 'assets' / 'cursor'
        stage.mkdir()
        (stage / 'arrow').write_bytes(b'Xcur')
        (stage / 'left_ptr').symlink_to('arrow')
        g.publish_tree(stage, dest)
        self.assertTrue((dest / 'left_ptr').is_symlink())
        self.assertEqual((dest / 'arrow').stat().st_mode & 0o777, 0o644)
        g.publish_tree(stage, dest)
        (dest / 'arrow').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            g.publish_tree(stage, dest)
        self.assertEqual((dest / 'arrow').read_bytes(), b'changed')

    def test_symlink_guard(self):
        (self.root / 'link').symlink_to(self.root)
        with self.assertRaises(ValueError):
            g.check_config(self.root / 'link' / 'greeter.toml', self.desired)

    def test_palette_capture(self):
        capture = g.load('capture-personal-greeter-palette')
        data = tomllib.loads(self.desired)
        source = {'appearance': {'palette': dict.fromkeys(data['appearance']['palette'], '#ABCDEF')}, 'user': {'default': 'private'}}
        result = tomllib.loads(capture.capture(self.desired, source))
        data['appearance']['palette'] = dict.fromkeys(data['appearance']['palette'], '#abcdef')
        self.assertEqual(result, data)
        source['appearance']['palette']['primary'] = 'invalid'
        with self.assertRaises(ValueError):
            capture.capture(self.desired, source)

    def test_scheme_wallpapers(self):
        images = g.scheme_wallpaper_sources(self.desired, ROOT / 'wallpapers')
        self.assertEqual(len(images), 3)
        self.assertIn(Path('gruvbox/gruvbox_astro.jpg'), images)
        self.assertIn(Path('catpuccin/space.png'), images)
        for favorite in tomllib.loads((ROOT / 'profiles/personal/noctalia/config.toml').read_text())['wallpaper']['favorite']:
            relative = favorite['path'].removeprefix('~/Pictures/Wallpapers/')
            self.assertTrue((ROOT / 'wallpapers' / relative).is_file(), relative)
        with self.assertRaises(ValueError):
            g.scheme_wallpaper_sources(self.desired, self.root)
        with self.assertRaises(ValueError):
            g.scheme_wallpaper_sources(self.desired.replace('/greeter/nord/', '/greeter/../nord/'), ROOT / 'wallpapers')

    def test_wallpaper(self):
        image = self.root / 'default.png'
        image.write_bytes(b'not png')
        with self.assertRaises(ValueError):
            g.validate_wallpaper(image)
        image.write_bytes(b'\x89PNG\r\n\x1a\n')
        g.validate_wallpaper(image)


if __name__ == '__main__':
    unittest.main()
