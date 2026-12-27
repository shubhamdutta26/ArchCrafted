"""Exercise the actual shared binding with a mock compositor and picker."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = shutil.which('lua') or shutil.which('texlua')


@unittest.skipUnless(LUA, 'Lua required for the Hyprland registration fixture')
class Picker(unittest.TestCase):
    def test_display_only(self):
        command = subprocess.check_output(
            [LUA, 'tests/test-keybind-cheatsheet.lua', 'dotfiles/hypr/.config/hypr', '--picker'],
            cwd=ROOT, text=True)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, script in {
                'hyprctl': 'test "$*" = "binds -j" && cat bindings',
                'noctalia': 'test "$*" = "dmenu -p Keyboard Shortcuts" || exit 2\n'
                            'cat > rows\necho "touch executed"\nexit "$STATUS"',
            }.items():
                path = folder / name
                path.write_text('#!/bin/sh\n' + script + '\n')
                path.chmod(0o700)
            for status in ('0', '1'):
                (folder / 'bindings').write_text(json.dumps([
                    dict(description='Move\nto scratchpad', modmask=72, key='S'),
                    dict(description='Custom ' + status, modmask=69, key='', keycode=55),
                    dict(description='', modmask=0, key='A', arg='secret'),
                ]))
                result = subprocess.run(['/bin/sh', '-c', command], cwd=tmp,
                    env=dict(os.environ, PATH=tmp + ':' + os.environ['PATH'], STATUS=status),
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, int(status), result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertFalse((folder / 'executed').exists())
                self.assertEqual((folder / 'rows').read_text(),
                    'Move to scratchpad\tSuper + Alt + S\n'
                    f'Custom {status}\tSuper + Ctrl + Shift + code:55\n')


if __name__ == '__main__':
    unittest.main()
