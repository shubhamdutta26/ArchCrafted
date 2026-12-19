#!/usr/bin/env python3
"""No network, package installation or live configuration changes."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('personal_fonts', ROOT / 'scripts/install-personal-fonts.py')
fonts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fonts)
CONF = ROOT / 'profiles/personal/fontconfig/conf.d/60-arch-desktop-fonts.conf'


class FontTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.archive = self.home / 'fixture.zip'
        with zipfile.ZipFile(self.archive, 'w') as bundle:
            bundle.writestr('../../MapleMono-Regular.ttf', b'font fixture')
            bundle.writestr('OFL.txt', b'license fixture')
            bundle.writestr('ignored.sh', b'not installed')

    def test_checksum_failure(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            fonts.install(self.home, self.archive)
        self.assertFalse((self.home / fonts.DEST).exists())

    def test_verified_install_and_rerun(self):
        with patch.object(fonts, 'SHA256', fonts.digest(self.archive)), \
             patch.object(fonts.subprocess, 'check_output', return_value='Maple Mono NF'), \
             patch.object(fonts.subprocess, 'run'):
            fonts.install(self.home, self.archive)
            dest = self.home / fonts.DEST
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ['MapleMono-Regular.ttf', 'OFL.txt'])
            self.assertEqual((dest / 'MapleMono-Regular.ttf').read_bytes(), b'font fixture')
            self.assertFalse((self.home / 'MapleMono-Regular.ttf').exists())
            fonts.install(self.home, self.home / 'missing.zip')

    def test_unexpected_family_rejected(self):
        with patch.object(fonts, 'SHA256', fonts.digest(self.archive)), \
             patch.object(fonts.subprocess, 'check_output', return_value='Wrong Font'):
            with self.assertRaisesRegex(ValueError, 'Unexpected font family'):
                fonts.install(self.home, self.archive)
        self.assertFalse((self.home / fonts.DEST).exists())

    def test_symlink_rejected(self):
        (self.home / '.local').symlink_to(self.home, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'Symlinked destination'):
            fonts.install(self.home, self.archive)

    def test_xml_features_and_aliases(self):
        root = ET.parse(CONF).getroot()
        aliases = {a.findtext('family'): a.findtext('prefer/family') for a in root.findall('alias')}
        self.assertEqual(aliases['sans-serif'], 'Noto Sans')
        self.assertEqual(aliases['monospace'], fonts.FAMILY)
        self.assertEqual(aliases['system-ui'], 'Noto Sans')
        self.assertEqual(aliases['system'], 'Noto Sans')
        for alias in root.findall('alias'):
            if alias.findtext('family') in ('sans-serif', 'system-ui', 'system'):
                self.assertNotIn(fonts.FAMILY, [f.text for f in alias.findall('prefer/family')])
        self.assertEqual(aliases['serif'], 'Noto Serif')
        self.assertEqual(aliases['emoji'], 'Noto Color Emoji')
        self.assertEqual(root.findtext('match/test/string'), fonts.FAMILY)
        self.assertEqual([x.text for x in root.findall("match/edit[@name='fontfeatures']/string")], ['liga=1', 'calt=1'])

    @unittest.skipUnless(shutil.which('fc-pattern'), 'Fontconfig unavailable')
    def test_native_fontconfig_alias_parse(self):
        target = self.home / 'fontconfig/conf.d'
        target.mkdir(parents=True)
        shutil.copyfile(CONF, target / CONF.name)
        # Parse only the tracked rules, not the host's distribution/user
        # aliases. This tests substitution, not whether a font is installed.
        env = dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home),
                   XDG_CACHE_HOME=str(self.home / 'cache'),
                   FONTCONFIG_FILE=str(target / CONF.name), FONTCONFIG_PATH=str(target))
        env.pop('FONTCONFIG_SYSROOT', None)
        for generic, expected in [('sans-serif', 'Noto Sans'), ('monospace', fonts.FAMILY),
                                  ('system-ui', 'Noto Sans'), ('system', 'Noto Sans'), ('serif', 'Noto Serif'), ('emoji', 'Noto Color Emoji')]:
            # An explicit family field preserves hyphens in generic names.
            result = subprocess.run(['fc-pattern', '-c', '-f', '%{family}', f':family={generic}'],
                                    env=env, capture_output=True, text=True, check=True)
            self.assertFalse(result.stderr, result.stderr)
            self.assertEqual(result.stdout.split(',')[0], expected)


if __name__ == '__main__':
    unittest.main(verbosity=2)
