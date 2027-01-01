#!/usr/bin/env python3
"""Test managed Bash settings without using the live home directory."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from personal_shell import BEGIN, BLOCK, END, LEGACY_BLOCK, NAVIGATION_BLOCK, LONG_LISTING_BLOCK, CAT_BLOCK, FORMAT_BLOCK, PORTABLE_BLOCK, personal_entry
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
        for previous in (LEGACY_BLOCK, NAVIGATION_BLOCK, LONG_LISTING_BLOCK, CAT_BLOCK, FORMAT_BLOCK, PORTABLE_BLOCK):
            old = (b'# before\n' + previous + b'# after\n', 0o644)
            new = personal_entry(old)
            self.assertEqual(new, (b'# before\n' + BLOCK + b'# after\n', 0o644))
            self.assertEqual(personal_entry(new), new)
        with self.assertRaises(ValueError):
            personal_entry((LEGACY_BLOCK.replace(b'alias ll=', b'alias zz='), 0o600))

    def test_interactive_and_noninteractive(self):
        self.check_shell(False)

    def test_stowed_shell(self):
        self.check_shell(True)

    def check_shell(self, stowed):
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
            initial = b"alias cat='custom'\nalias bcat='custom'\nalias ls='ls --color=auto'\nalias ll='custom'\nalias other='custom'\nexport EDITOR=vim\n"
            if stowed:
                hook = home / '.config/bash/archcrafted-defaults.sh'
                hook.parent.mkdir(parents=True)
                hook.symlink_to(Path(__file__).resolve().parents[1] / 'dotfiles/bash' /
                                hook.relative_to(home))
                rc.write_bytes(initial + b'source "$HOME/.config/bash/archcrafted-defaults.sh"\n')
                starship = binpath / 'starship'
                starship.write_text('#!/bin/sh\necho "echo starship-init"\n')
                starship.chmod(0o700)
            else:
                rc.write_bytes(personal_entry((initial, 0o600))[0])
            env = dict(os.environ, HOME=tmp, PATH=str(binpath) + ':/usr/bin:/bin', TERM='xterm')
            cmd = 'source "$HOME/.bashrc"\nsource "$HOME/.bashrc"\nalias ls ll la lt cat bcat ff z zi other\ntype cd cdi\nls\nls -l\nll\nls -la\nla\nls -l "$HOME"\nls -la "$HOME"\ncat sample.txt\nbcat sample.txt\nz "$HOME"\npwd\necho "$EDITOR"'
            result = subprocess.run(['bash', '--noprofile', '--norc', '-ic', cmd], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.count('starship-init'), int(stowed))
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


    def test_linked_fastfetch(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/personal_shell.py'
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            source = home / 'dotfiles/bash/.bashrc'
            source.parent.mkdir(parents=True)
            original = b"alias ff='fastfetch'\nexport KEEP=yes\n"
            source.write_bytes(original)
            source.chmod(0o640)
            link = home / '.bashrc'
            link.symlink_to(source.relative_to(home))
            stub = home / 'fastfetch'
            stub.write_text('#!/bin/sh\necho "$@"\n')
            stub.chmod(0o700)
            config = home / '.config/fastfetch/archcrafted.jsonc'
            config.parent.mkdir(parents=True)
            config.touch()
            hook = home / '.config/bash/archcrafted.sh'
            hook.parent.mkdir(parents=True)
            hook.symlink_to(Path(__file__).resolve().parents[1] / 'dotfiles/fastfetch' /
                            hook.relative_to(home))
            env = dict(HOME=tmp, PATH=tmp + ':/usr/bin:/bin', TERM='xterm')
            cmd = [sys.executable, str(script)]
            self.assertEqual(subprocess.run(cmd, env=env, capture_output=True).returncode, 0)
            self.assertEqual(source.read_bytes(), original)
            cmd.append('--linked-fastfetch')
            for _ in range(2):
                subprocess.run(cmd, env=env, capture_output=True, check=True)
            self.assertEqual(link.readlink(), source.relative_to(home))
            self.assertEqual(source.stat().st_mode & 0o777, 0o640)
            self.assertTrue(source.read_bytes().startswith(original))
            self.assertEqual(source.read_bytes().count(b'source "$HOME/.config/bash/archcrafted.sh"'), 1)
            backups = list(home.glob('.local/state/arch-desktop/personal-shell-*/bashrc'))
            self.assertEqual([b.read_bytes() for b in backups], [original])

            def run():
                return subprocess.run(['bash', '--noprofile', '-ic', 'ff'], env=env,
                                      capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(run(), f'--config {config} --logo none --key-width 0')
            source.write_bytes(source.read_bytes().replace(original, b"alias ff='echo custom'\n"))
            self.assertEqual(run(), 'custom')

    def test_modified_inline_block_is_preserved(self):
        from personal_shell import fastfetch_entry
        with self.assertRaises(ValueError):
            fastfetch_entry((b'# >>> archcrafted fastfetch >>>\ncustom\n# <<< archcrafted fastfetch <<<\n', 0o600))

    def test_reject_external_link(self):
        from personal_shell import linked_bashrc
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / 'home'
            home.mkdir()
            outside = home.parent / 'outside'
            outside.touch()
            (home / '.bashrc').symlink_to(outside)
            with self.assertRaises(ValueError):
                linked_bashrc(home)

    def test_fastfetch_preset(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / '.bashrc').write_bytes(BLOCK)
            stub = home / 'fastfetch'
            stub.write_text('#!/bin/sh\necho "$@"\n')
            stub.chmod(0o700)
            def run(cmd):
                return subprocess.run(
                    ['bash', '--norc', '--noprofile', '-ic', 'source ~/.bashrc\n' + cmd],
                    env=dict(HOME=tmp, PATH=tmp + ':/usr/bin:/bin', TERM='xterm'),
                    capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(run('ff --version'), '--version')
            config = home / '.config/fastfetch/archcrafted.jsonc'
            config.parent.mkdir(parents=True)
            hook = home / '.config/bash/archcrafted.sh'
            hook.parent.mkdir(parents=True)
            hook.symlink_to(Path(__file__).resolve().parents[1] / 'dotfiles/fastfetch' /
                            hook.relative_to(home))
            config.symlink_to(Path(__file__).resolve().parents[1] / 'dotfiles/fastfetch' /
                              config.relative_to(home))
            self.assertEqual(run('ff --version'), f'--config {config} --logo none --key-width 0 --version')
            self.assertEqual(run('fastfetch'), '')  # Full preset not linked yet.
            full = config.with_name('archcrafted-full.jsonc')
            full.symlink_to(config.resolve().with_name(full.name))
            self.assertEqual(run('fastfetch'), f'--config {full} --logo none --key-width 0')
            self.assertEqual(run('command fastfetch'), '')
            self.assertEqual(run('fastfetch -c custom.jsonc'), '-c custom.jsonc')
            compact, detailed = [json.loads(p.read_text()) for p in (config, full)]
            for key in ('logo', 'display'):
                self.assertEqual(compact[key], detailed[key])
            for module in compact['modules']:
                self.assertIn(module, detailed['modules'])
            self.assertGreater(len(detailed['modules']), len(compact['modules']))
            self.assertEqual(run('fastfetch --version'), '--version')
            (home / '.bashrc').write_bytes(b"fastfetch() { echo custom; }\n" + BLOCK)
            self.assertEqual(run('fastfetch'), 'custom')
            (home / '.bashrc').write_bytes(b"alias fastfetch='echo custom'\n" + BLOCK)
            self.assertEqual(run('fastfetch'), 'custom')
            (home / '.bashrc').write_bytes(b"alias ff='echo custom'\n" + BLOCK)
            self.assertEqual(run('ff'), 'custom')

    def test_portable_and_local_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = home / '.config/bash'
            folder.mkdir(parents=True)
            (folder / 'personal.sh').write_text('nvim() { echo portable; }\n')
            (folder / 'local.sh').write_text('export TEST_LOCAL=local\n')
            (home / '.bashrc').write_bytes(BLOCK)
            env = dict(os.environ, HOME=tmp, PATH='/usr/bin:/bin', TERM='xterm')
            cmd = 'source "$HOME/.bashrc"; nvim; echo "$TEST_LOCAL"'
            result = subprocess.run(['bash', '--noprofile', '--norc', '-ic', cmd], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, 'portable\nlocal\n')
            result = subprocess.run(['bash', '--noprofile', '--norc', '-c', 'source "$HOME/.bashrc"; declare -F nvim || true'], env=env, capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main(verbosity=2)
