#!/usr/bin/env python3
"""Test managed Bash settings without using the live home directory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from personal_shell import BEGIN, BLOCK, END, personal_entry
from desktop_prompt import verify_bash


class PersonalShellTests(unittest.TestCase):
    def test_preservation_and_idempotence(self):
        old = (b'# existing\nexport EDITOR=vim\n', 0o644)
        new = personal_entry(old)
        self.assertTrue(new[0].startswith(old[0]))
        self.assertEqual(new[1], old[1])
        self.assertEqual(personal_entry(new), new)
        verify_bash(new)
        for raw in (BEGIN, END, BLOCK + BLOCK, BLOCK.replace(b'alias ll=', b'alias zz=')):
            with self.assertRaises(ValueError):
                personal_entry((raw, 0o600))

    def test_interactive_and_noninteractive(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            binpath = home / 'bin'
            binpath.mkdir()
            commands = {'nvim': '', 'eza': '', 'bat': '', 'fastfetch': '',
                        'fzf': "printf '%s\\n' '__fzf_history__() { :; }' 'echo fzf-init'",
                        'zoxide': "printf '%s\\n' 'z() { :; }' 'echo zoxide-init'"}
            for name, body in commands.items():
                path = binpath / name
                path.write_text('#!/bin/sh\n' + body + '\n')
                path.chmod(0o700)
            rc = home / '.bashrc'
            rc.write_bytes(personal_entry((b"alias ll='custom'\nexport EDITOR=vim\n", 0o600))[0])
            env = dict(os.environ, HOME=tmp, PATH=str(binpath) + ':/usr/bin:/bin', TERM='xterm')
            cmd = 'source "$HOME/.bashrc"; source "$HOME/.bashrc"; alias ll la lt bcat ff; type z; echo "$EDITOR"'
            result = subprocess.run(['bash', '--noprofile', '--norc', '-ic', cmd], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.count('fzf-init'), 1)
            self.assertEqual(result.stdout.count('zoxide-init'), 1)
            self.assertIn("alias ll='custom'", result.stdout)
            self.assertIn("alias bcat='bat'", result.stdout)
            self.assertIn('z is a function', result.stdout)
            self.assertTrue(result.stdout.endswith('vim\n'))
            result = subprocess.run(['bash', '--noprofile', '--norc', '-c', 'source "$HOME/.bashrc"; declare -F z || true'], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main(verbosity=2)
