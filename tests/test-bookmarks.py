"""Exercise the picker without touching a real browser or Wayland session."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/archcrafted-bookmarks.py'


class Picker(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'test home'
        self.base = self.home / '.local/share/archcrafted-bookmarks'
        self.base.mkdir(parents=True)
        self.env = dict(HOME=str(self.home), PATH=str(self.home), LC_ALL='C.UTF-8')
        self.stub('xdg-settings', 'echo chromium.desktop')
        self.stub('hyprctl', "echo '[]'")
        self.stub('xdg-open', 'printf "%s" "$1" > "$HOME/opened"')
        self.stub('noctalia', 'IFS= read -r row && printf "%s\\n" "$row"')
        self.source = self.home / '.config/chromium/Default/Bookmarks'
        self.source.parent.mkdir(parents=True)
        self.url = 'https://example.org/?a=1&b=2'
        self.source.write_text(json.dumps({'roots': {'bookmark_bar': {'children': [
            {'name': 'Work', 'type': 'folder', 'children': [
                {'name': 'A & B', 'type': 'url', 'url': self.url},
                {'name': 'Skip', 'type': 'url', 'url': 'javascript:alert(1)'}]}]}}}))

    def stub(self, name, body):
        path = self.home / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o700)

    def run_picker(self, *args, success=True):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env,
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        return result

    def test_chromium(self):
        self.assertEqual(self.run_picker('--list').stdout, f'[ Work ] A & B │ {self.url}\n')
        self.assertEqual((self.base / 'bookmarks.html').stat().st_mode & 0o777, 0o600)
        self.run_picker()
        self.assertEqual((self.home / 'opened').read_text(), self.url)

    def test_menu_subtitles_and_duplicate_names(self):
        urls = ['https://www.example.org/path?a=1&b=2#part', 'https://example.org/other']
        children = [dict(name='Mail', type='url', url=url) for url in urls + urls[:1]]
        folder = dict(name='Personal', type='folder', children=children)
        self.source.write_text(json.dumps({'roots': {'bookmark_bar': {'children': [folder]}}}))
        self.stub('noctalia', 'IFS= read -r first; IFS= read -r second; '
                  'printf "%s\\n" "$first" "$second" > "$HOME/rows"; '
                  'printf "%s\\n" "$second"')
        self.run_picker()
        row = 'Mail\tPersonal · example.org'
        self.assertEqual((self.home / 'rows').read_text(), f'{row}\n{row} · 2\n')
        self.assertEqual((self.home / 'opened').read_text(), urls[1])
        self.stub('noctalia', 'IFS= read -r row && echo "$row"')
        self.run_picker()
        self.assertEqual((self.home / 'opened').read_text(), urls[0])

    def test_cancel_and_unknown_input(self):
        for body in ('exit 1', 'echo https://other.example'):
            self.stub('noctalia', body)
            self.run_picker()
            self.assertFalse((self.home / 'opened').exists())

    def test_failed_refresh_preserves_cache(self):
        self.run_picker('--sync')
        self.source.unlink()
        os.utime(self.base / 'sync.lock', (1, 1))
        self.run_picker('--sync', success=False)
        result = self.run_picker('--list')
        self.assertIn('Using cached bookmarks', result.stderr)
        self.assertIn(self.url, result.stdout)

    def test_firefox_override(self):
        db = self.home / 'places.sqlite'
        with sqlite3.connect(db) as conn:
            conn.executescript("""
                CREATE TABLE moz_bookmarks(id,parent,type,title,guid,fk,position);
                CREATE TABLE moz_places(id,url);
                INSERT INTO moz_places VALUES (1,'https://example.org/');
                INSERT INTO moz_bookmarks VALUES (1,0,2,'Menu','menu________',NULL,0),
                    (2,1,1,'Example','item',1,0);
            """)
        conn.close()
        (self.base / 'source.txt').write_text(str(db))
        self.stub('noctalia', 'IFS= read -r row; echo "$row" > "$HOME/row"; echo "$row"')
        self.run_picker()
        self.assertEqual((self.home / 'row').read_text(), 'Example\tUnfiled · example.org\n')
        self.assertIn('Example │ https://example.org/', self.run_picker('--list').stdout)


if __name__ == '__main__':
    unittest.main()
