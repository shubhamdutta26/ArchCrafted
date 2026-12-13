#!/usr/bin/env python3
"""Offline dotfile transaction and native Compose fixtures."""
import ctypes as C
import ctypes.util
import importlib.util
import os
from pathlib import Path
import re
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('dotfiles', ROOT / 'scripts/personal-dotfiles.py')
dot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dot)


class DotfilesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.entries = dot.desired()

    def apply(self):
        with dot.lock(self.home) as state:
            dot.transact(self.home, state, dot.plan(self.home, self.entries))
        return next(dot.state_dir(self.home).glob('backup-*'))

    def test_fresh_idempotent_and_rollback(self):
        self.assertEqual(len(dot.plan(self.home, self.entries)), 8)
        self.assertFalse(dot.state_dir(self.home).exists())
        backup = self.apply()
        self.assertFalse(dot.plan(self.home, self.entries))
        self.assertEqual(backup.stat().st_mode & 0o777, 0o700)
        self.assertEqual((backup / 'manifest.json').stat().st_mode & 0o777, 0o600)
        with dot.lock(self.home) as state:
            dot.transact(self.home, state, dot.rollback_changes(self.home, backup.name))
        self.assertTrue(all(not (self.home / name).exists() for name in self.entries))

    def test_existing_preservation_and_explicit_replacement(self):
        p = self.home / '.XCompose'
        p.write_bytes(b'private old content')
        with patch.object(dot, 'environment', return_value=self.home), patch.object(sys, 'argv', ['dotfiles', '--apply']):
            self.assertEqual(dot.main(), 1)
        self.assertEqual(p.read_bytes(), b'private old content')
        self.assertFalse((self.home / '.config').exists())
        backup = self.apply()
        with dot.lock(self.home) as state:
            dot.transact(self.home, state, dot.rollback_changes(self.home, backup.name))
        self.assertEqual(p.read_bytes(), b'private old content')

    def test_rollback_refuses_later_edits(self):
        backup = self.apply()
        (self.home / '.XCompose').write_text('later edit')
        with self.assertRaisesRegex(ValueError, 'changed since backup'):
            dot.rollback_changes(self.home, backup.name)

    def test_failure_restores_originals(self):
        old = self.home / '.XCompose'
        old.write_text('old')
        real = dot.atomic_file
        target = self.home / '.config/nvim/lua/config/keymaps.lua'
        def fail_once(path, entry):
            if path == target and entry is not None:
                raise OSError('simulated write failure')
            real(path, entry)
        with dot.lock(self.home) as state, patch.object(dot, 'atomic_file', side_effect=fail_once):
            with self.assertRaisesRegex(OSError, 'simulated'):
                dot.transact(self.home, state, dot.plan(self.home, self.entries))
        self.assertEqual(old.read_text(), 'old')
        self.assertFalse((self.home / '.config/nvim/lua/config/autocmds.lua').exists())

    def test_symlink_and_traversal_rejected(self):
        (self.home / '.config').symlink_to(self.home / 'elsewhere')
        with self.assertRaisesRegex(ValueError, 'Symlinked'):
            dot.plan(self.home, self.entries)
        with self.assertRaisesRegex(ValueError, 'Invalid backup ID'):
            dot.rollback_changes(self.home, '../invalid')

    def test_capture_private_and_allowlisted(self):
        self.apply()
        extra = self.home / '.config/nvim/lazy-lock.json'
        extra.write_text('{}')
        (extra.parent / 'secret.txt').write_text('secret')
        with dot.lock(self.home) as state:
            dot.capture(self.home, state)
        candidate = next(dot.state_dir(self.home).glob('capture-*'))
        self.assertEqual((candidate / '.config/nvim/lazy-lock.json').read_text(), '{}')
        self.assertFalse((candidate / '.config/nvim/secret.txt').exists())
        self.assertEqual(candidate.stat().st_mode & 0o777, 0o700)
        self.assertEqual(dot.desired(), self.entries)

    def test_unmanaged_nvim_files_untouched(self):
        local = self.home / '.config/nvim/lua/config/remote_clipboard.lua'
        local.parent.mkdir(parents=True)
        local.write_text('-- local module')
        self.apply()
        self.assertEqual(local.read_text(), '-- local module')

    def test_nvim_only_preview_apply_and_rollback(self):
        # An invalid private Compose file would fail a combined apply. Editor-only
        # operations must neither read it nor modify any Compose or shell files.
        untouched = {'.XCompose': b'current compose', '.XCompose.local': b'include invalid',
                     '.bashrc': b'custom shell', dot.COMMAND: b'old refresh command',
                     '.config/nvim/lazy-lock.json': b'{}', '.config/nvim/lua/plugins/custom.lua': b'custom'}
        for name, data in untouched.items():
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        target = self.home / '.config/nvim/lua/config/options.lua'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'previous options')
        def run(*args):
            with patch.object(dot, 'environment', return_value=self.home), patch.object(sys, 'argv', ['dotfiles', *args]):
                return dot.main()
        self.assertEqual(run('--nvim-only'), 0)
        self.assertFalse(dot.state_dir(self.home).exists())
        self.assertEqual(run('--nvim-only', '--apply'), 1)
        self.assertEqual(target.read_bytes(), b'previous options')
        self.assertEqual(run('--nvim-only', '--apply', '--replace'), 0)
        backup, = dot.state_dir(self.home).glob('backup-*')
        self.assertFalse(dot.plan(self.home, dot.nvim_entries()))
        self.assertEqual(run('--nvim-only', '--apply', '--replace'), 0)
        self.assertEqual(run('--rollback', backup.name), 0)
        self.assertEqual(target.read_bytes(), b'previous options')
        for name, data in untouched.items():
            self.assertEqual((self.home / name).read_bytes(), data)

    def test_nvim_only_rejects_other_actions(self):
        for action in ('--capture', '--refresh-compose', '--install-compose-refresh', '--list-backups'):
            with patch.object(sys, 'argv', ['dotfiles', '--nvim-only', action]), self.assertRaises(SystemExit) as exc:
                dot.main()
            self.assertEqual(exc.exception.code, 2)

    def test_optional_local_compose(self):
        local = self.home / '.XCompose.local'
        local.write_text('<Multi_key> <z> <n> : "private content"\n')
        local.chmod(0o600)
        entries = dot.desired(self.home)
        self.assertNotIn(b'include "%H/.XCompose.local"', entries['.XCompose'][0])
        self.assertIn(b'private content', entries['.XCompose'][0])
        with dot.lock(self.home) as state:
            dot.transact(self.home, state, dot.plan(self.home, entries))
            dot.capture(self.home, state)
        self.assertIn('private content', local.read_text())
        self.assertEqual((self.home / '.XCompose').stat().st_mode & 0o777, 0o600)
        candidate = next(dot.state_dir(self.home).glob('capture-*'))
        self.assertFalse((candidate / '.XCompose').exists())
        self.assertFalse(any(b'private content' in p.read_bytes() for p in candidate.rglob('*') if p.is_file()))
        self.assertFalse(next(dot.state_dir(self.home).glob('capture-*')).joinpath('.XCompose.local').exists())
        local.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'mode 0600'):
            dot.desired(self.home)

    def test_compose_only_install_and_refresh(self):
        local = self.home / '.XCompose.local'
        local.write_text('<Multi_key> <z> <n> : "First"\n')
        local.chmod(0o600)
        with patch.object(dot, 'environment', return_value=self.home), patch.object(sys, 'argv', ['dotfiles', '--install-compose-refresh', '--replace']):
            self.assertEqual(dot.main(), 0)
        self.assertFalse((self.home / '.config').exists())
        self.assertEqual((self.home / dot.COMMAND).stat().st_mode & 0o777, 0o700)
        local.write_text('<Multi_key> <z> <n> : "Second"\n')
        if os.getuid() != 0:
            result = subprocess.run([str(self.home / dot.COMMAND)], env={**os.environ, 'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.home / '.config'), 'XDG_STATE_HOME': str(self.home / '.local/state'), 'XCOMPOSEFILE': str(self.home / '.XCompose'), 'NVIM_APPNAME': 'nvim'}, cwd='/tmp', capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            with patch.object(dot, 'environment', return_value=self.home), patch.object(sys, 'argv', ['dotfiles', '--refresh-compose']):
                self.assertEqual(dot.main(), 0)
        self.assertIn(b'Second', (self.home / '.XCompose').read_bytes())
        self.assertNotIn(b'First', (self.home / '.XCompose').read_bytes())
        self.assertFalse((self.home / '.config').exists())
        self.assertNotIn(b'Second', (self.home / dot.BUNDLE / 'profiles/personal/XCompose').read_bytes())
        local.unlink()
        with patch.object(dot, 'environment', return_value=self.home), patch.object(sys, 'argv', ['dotfiles', '--refresh-compose']):
            self.assertEqual(dot.main(), 0)
        self.assertEqual((self.home / '.XCompose').read_bytes(), dot.compose_entry()[0])

    def test_space_template_and_reminders_preserve_private_rules(self):
        template = (dot.PROFILE / 'XCompose.local.example').read_bytes()
        self.assertTrue(template.startswith(dot.PRIVATE_HEADER))
        self.assertIn(b'# <Multi_key> <space> <n> : "Your Name"', template)
        self.assertNotIn(b'<Multi_key> <z>', template)
        local = self.home / '.XCompose.local'
        original = b'<Multi_key> <space> <n> : "Private example"\n'
        local.write_bytes(original)
        local.chmod(0o600)
        entries = dot.compose_install_entries(self.home)
        self.assertEqual(entries['.XCompose.local'][0], dot.PRIVATE_HEADER + b'\n' + original)
        with dot.lock(self.home) as state:
            dot.transact(self.home, state, dot.plan(self.home, entries))
        self.assertTrue(local.read_bytes().endswith(original))
        self.assertEqual(local.stat().st_mode & 0o777, 0o600)
        generated = (self.home / '.XCompose').read_bytes()
        self.assertTrue(generated.startswith(dot.GENERATED_HEADER))
        self.assertIn(original, generated)
        self.assertFalse(dot.plan(self.home, dot.compose_install_entries(self.home)))
        self.assertEqual(generated, dot.compose_entry(self.home)[0])
        public = (self.home / dot.BUNDLE / 'profiles/personal/XCompose').read_bytes()
        self.assertNotIn(b'Private example', public)
        self.assertNotIn(dot.GENERATED_HEADER, public)
        backup = next(dot.state_dir(self.home).glob('backup-*'))
        with dot.lock(self.home) as state:
            dot.transact(self.home, state, dot.rollback_changes(self.home, backup.name))
        self.assertEqual(local.read_bytes(), original)

    def test_private_conflicts_and_includes_rejected(self):
        local = self.home / '.XCompose.local'
        local.write_text('<Multi_key> <z> <t> : "collision"\n')
        local.chmod(0o600)
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            dot.compose_entry(self.home)
        local.write_text('include "%L"\n')
        with self.assertRaisesRegex(ValueError, 'direct rules'):
            dot.compose_entry(self.home)

    def test_compose_permissions_repaired(self):
        path = self.home / '.XCompose'
        path.write_bytes(dot.compose_entry()[0])
        path.chmod(0o644)
        self.assertIn('.XCompose', dot.plan(self.home, {'.XCompose': dot.compose_entry()}))

    def test_compose_rules_unique_and_portable(self):
        content = self.entries['.XCompose'][0].decode()
        self.assertIn('include "%L"', content)
        self.assertNotIn('omarchy', content.lower())
        self.assertNotIn('<space>', content)
        keys = re.findall(r'^(<Multi_key>.*?)\s*:', content, re.M)
        self.assertEqual(len(keys), len(set(keys)))
        self.assertGreaterEqual(len(keys), 100)
        self.assertIn('compose:ralt', (dot.PROFILE / 'hyprland/personal/input.lua').read_text())

    def test_native_compose_sequences(self):
        name = ctypes.util.find_library('xkbcommon')
        if not name:
            self.skipTest('libxkbcommon unavailable')
        lib = C.CDLL(name)
        def fn(name, restype, *args):
            f = getattr(lib, name); f.restype = restype; f.argtypes = list(args); return f
        P, U, I, S = C.c_void_p, C.c_uint, C.c_int, C.c_char_p
        ctx = fn('xkb_context_new', P, I)(0)
        self.assertTrue(ctx)
        self.addCleanup(fn('xkb_context_unref', None, P), ctx)
        local = self.home / '.XCompose.local'
        local.write_text('<Multi_key> <space> <n> : \"Private example\"\n')
        local.chmod(0o600)
        content = dot.compose_entry(self.home)[0]
        table = fn('xkb_compose_table_new_from_buffer', P, P, S, C.c_size_t, S, I, I)(ctx, content, len(content), b'en_US.UTF-8', 1, 0)
        self.assertTrue(table)
        self.addCleanup(fn('xkb_compose_table_unref', None, P), table)
        state = fn('xkb_compose_state_new', P, P, I)(table, 0)
        self.assertTrue(state)
        self.addCleanup(fn('xkb_compose_state_unref', None, P), state)
        reset = fn('xkb_compose_state_reset', None, P)
        feed = fn('xkb_compose_state_feed', I, P, U)
        get = fn('xkb_keysym_from_name', U, S, I)
        status = fn('xkb_compose_state_get_status', I, P)
        utf8 = fn('xkb_compose_state_get_utf8', I, P, P, C.c_size_t)
        for keys, expected in re.findall(r'^(<Multi_key>.*?)\s*:\s*"([^"]+)"', content.decode(), re.M) + [('<Multi_key> <apostrophe> <e>', 'é')]:
            with self.subTest(keys=keys):
                reset(state)
                for key in re.findall(r'<([^>]+)>', keys):
                    sym = get(key.encode(), 0)
                    self.assertNotEqual(sym, 0)
                    feed(state, sym)
                self.assertEqual(status(state), 2)
                buf = C.create_string_buffer(32)
                utf8(state, buf, len(buf))
                self.assertEqual(buf.value.decode(), expected)


if __name__ == '__main__':
    unittest.main()
