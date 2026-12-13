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
from personal_shell import BEGIN, BLOCK, END, LEGACY_BLOCK, NAVIGATION_BLOCK, LONG_LISTING_BLOCK, CAT_BLOCK, personal_entry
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

    def test_upgrade_previous_block(self):
        for previous in (LEGACY_BLOCK, NAVIGATION_BLOCK, LONG_LISTING_BLOCK, CAT_BLOCK):
            old = (b'# before\n' + previous + b'# after\n', 0o644)
            new = personal_entry(old)
            self.assertEqual(new, (b'# before\n' + BLOCK + b'# after\n', 0o644))
            self.assertEqual(personal_entry(new), new)
        with self.assertRaises(ValueError):
            personal_entry((LEGACY_BLOCK.replace(b'alias ll=', b'alias zz='), 0o600))

    def test_interactive_and_noninteractive(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            binpath = home / 'bin'
            binpath.mkdir()
            commands = {'nvim': '', 'eza': "printf 'eza %s\\n' \"$*\"", 'bat': "printf 'bat %s\\n' \"$*\"", 'fastfetch': '',
                        'fzf': "printf '%s\\n' '__fzf_history__() { :; }' 'echo fzf-init'",
                        'zoxide': "test \"$*\" = 'init bash --cmd cd' || exit 1; "
                                  "printf '%s\\n' 'cd() { builtin cd \"$@\"; }' 'cdi() { :; }' 'echo zoxide-init'"}
            for name, body in commands.items():
                path = binpath / name
                path.write_text('#!/bin/sh\n' + body + '\n')
                path.chmod(0o700)
            rc = home / '.bashrc'
            rc.write_bytes(personal_entry((b"alias cat='custom'\nalias bcat='custom'\nalias ls='ls --color=auto'\nalias ll='custom'\nalias other='custom'\nexport EDITOR=vim\n", 0o600))[0])
            env = dict(os.environ, HOME=tmp, PATH=str(binpath) + ':/usr/bin:/bin', TERM='xterm')
            cmd = 'source "$HOME/.bashrc"\nsource "$HOME/.bashrc"\nalias ls ll la lt cat bcat ff z zi other\ntype cd cdi\nls\nls -l\nll\nls -la\nla\nls -l "$HOME"\nls -la "$HOME"\ncat sample.txt\nbcat sample.txt\nz "$HOME"\npwd\necho "$EDITOR"'
            result = subprocess.run(['bash', '--noprofile', '--norc', '-ic', cmd], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.count('fzf-init'), 1)
            self.assertEqual(result.stdout.count('zoxide-init'), 1)
            self.assertIn("alias ls='_arch_desktop_ls'", result.stdout)
            self.assertIn("alias ll='ls'", result.stdout)
            self.assertIn("alias la='ls -a'", result.stdout)
            self.assertIn("alias other='custom'", result.stdout)
            self.assertIn("alias z='cd'", result.stdout)
            self.assertIn("alias zi='cdi'", result.stdout)
            self.assertEqual(result.stdout.count('eza --icons=auto --group-directories-first -l\n'), 3)
            self.assertEqual(result.stdout.count('eza --icons=auto --group-directories-first -l -a\n'), 2)
            self.assertIn(f'eza --icons=auto --group-directories-first -l {tmp}\n', result.stdout)
            self.assertIn(f'eza --icons=auto --group-directories-first -l -a {tmp}\n', result.stdout)
            self.assertIn("alias cat='bat'", result.stdout)
            self.assertIn("alias bcat='bat'", result.stdout)
            self.assertEqual(result.stdout.count('bat sample.txt\n'), 2)
            self.assertIn('cd is a function', result.stdout)
            self.assertIn('cdi is a function', result.stdout)
            self.assertIn(tmp + '\n', result.stdout)
            self.assertTrue(result.stdout.endswith('vim\n'))
            result = subprocess.run(['bash', '--noprofile', '--norc', '-c', 'source "$HOME/.bashrc"; declare -F z || true'], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, '')


    def test_nvim_format_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            executable = home / 'nvim'
            executable.write_text('#!/bin/bash\nprintf "type=%s\\n" "${QUARTO_TYPE-unset}"\nprintf "arg=<%s>\\n" "$@"\n')
            executable.chmod(0o700)
            (home / '.bashrc').write_bytes(BLOCK)
            env = dict(os.environ, HOME=tmp, PATH=tmp + ':/usr/bin:/bin', TERM='xterm')
            env.pop('QUARTO_TYPE', None)
            cmd = '\n'.join([
                'source "$HOME/.bashrc"', 'source "$HOME/.bashrc"',
                'nvim test-document.qmd', 'nvim test-document.qmd --typst',
                'nvim "my slides.qmd" --revealjs', 'nvim --revealjs slides.qmd',
                'nvim -n note.md', 'nvim -- --typst',
                'QUARTO_TYPE=revealjs nvim manual.qmd',
                'printf "parent=%s\\n" "${QUARTO_TYPE-unset}"',
                'if type qvim >/dev/null 2>&1; then echo unexpected-qvim; fi',
            ])
            result = subprocess.run(['bash', '--noprofile', '--norc', '-ic', cmd], env=env, capture_output=True, text=True, check=True)
            for expected in (
                'type=unset\narg=<test-document.qmd>', 'type=typst\narg=<test-document.qmd>',
                'type=revealjs\narg=<my slides.qmd>', 'type=revealjs\narg=<slides.qmd>',
                'type=unset\narg=<-n>\narg=<note.md>', 'type=unset\narg=<-->\narg=<--typst>',
                'type=revealjs\narg=<manual.qmd>', 'parent=unset',
            ):
                self.assertIn(expected, result.stdout)
            self.assertNotIn('unexpected-qvim', result.stdout)
            result = subprocess.run(['bash', '--noprofile', '--norc', '-ic',
                'nvim() { echo custom-nvim; }; qvim() { echo custom-qvim; }; source "$HOME/.bashrc"; nvim; qvim'],
                env=env, capture_output=True, text=True, check=True)
            self.assertIn('custom-nvim\ncustom-qvim', result.stdout)
            result = subprocess.run(['bash', '--noprofile', '--norc', '-c',
                'source "$HOME/.bashrc"; declare -F nvim qvim || true'], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main(verbosity=2)
