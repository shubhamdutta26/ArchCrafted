#!/usr/bin/env python3
"""Exercise the exact packaged login helper with a fake Noctalia IPC executable."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'packages/custom/noctalia-greeter/noctalia-greeter-session-theme.patch'
HELPER = 'scripts/arch-desktop-greeter-apply-theme'


@unittest.skipIf(os.geteuid() == 0, 'Run as a normal user, as the session helper requires')
class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(['git', 'apply', '--include=' + HELPER, str(PATCH)],
                       cwd=self.root, check=True)
        self.helper = self.root / HELPER
        self.runtime = self.root / 'runtime'
        self.runtime.mkdir()
        self.wallpaper = self.root / 'wallpaper with spaces.png'
        self.wallpaper.write_bytes(b'test')
        self.log = self.root / 'ipc.log'
        stub = self.root / 'noctalia'
        stub.write_text('#!/usr/bin/env bash\n'
                        'printf "%s\\n" "$*" >> "$IPC_LOG"\n'
                        'if [[ ${FAIL_COMMAND:-} == "$2" ]]; then exit 1; fi\n')
        stub.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.root) + ':' + os.environ['PATH'],
                        IPC_LOG=str(self.log), XDG_RUNTIME_DIR=str(self.runtime),
                        XDG_SESSION_ID='c1', ARCH_DESKTOP_LOGIN_SCHEME='Gruvbox',
                        ARCH_DESKTOP_LOGIN_WALLPAPER=str(self.wallpaper), FAIL_COMMAND='')

    def call(self, **overrides):
        return subprocess.run(['bash', str(self.helper)], env=dict(self.env, **overrides),
                              capture_output=True, text=True)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_mapped_theme_and_wallpaper(self):
        self.assertEqual(self.call().returncode, 0)
        self.assertEqual(self.calls(), ['msg color-scheme-set builtin Gruvbox',
                                       'msg theme-mode-set dark',
                                       f'msg wallpaper-set {self.wallpaper}'])
        self.assertEqual((self.runtime / 'arch-desktop-greeter-theme-c1').stat().st_mode & 0o777, 0o600)

    def test_synced_unknown_or_missing_scheme(self):
        for scheme in ('Synced', 'not-a-palette', ''):
            self.assertEqual(self.call(ARCH_DESKTOP_LOGIN_SCHEME=scheme).returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_missing_wallpaper(self):
        self.assertEqual(self.call(ARCH_DESKTOP_LOGIN_WALLPAPER='/nonexistent/unused.png').returncode, 0)
        self.assertEqual(self.calls(), ['msg color-scheme-set builtin Gruvbox', 'msg theme-mode-set dark'])

    def test_relative_wallpaper(self):
        self.assertEqual(self.call(ARCH_DESKTOP_LOGIN_WALLPAPER='relative.png').returncode, 0)
        self.assertEqual(len(self.calls()), 2)

    def test_shell_restart_and_new_session(self):
        self.assertEqual(self.call().returncode, 0)
        self.assertEqual(self.call(ARCH_DESKTOP_LOGIN_SCHEME='Nord').returncode, 0)
        self.assertEqual(len(self.calls()), 3)
        self.assertEqual(self.call(XDG_SESSION_ID='c2', ARCH_DESKTOP_LOGIN_SCHEME='Nord').returncode, 0)
        self.assertEqual(self.calls()[3], 'msg color-scheme-set builtin Nord')

    def test_invalid_session_identity(self):
        for session in ('', '../bad'):
            self.assertEqual(self.call(XDG_SESSION_ID=session).returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_failed_ipc_can_retry(self):
        self.assertNotEqual(self.call(FAIL_COMMAND='wallpaper-set').returncode, 0)
        self.assertFalse((self.runtime / 'arch-desktop-greeter-theme-c1').exists())
        self.assertEqual(self.call().returncode, 0)
        self.assertTrue((self.runtime / 'arch-desktop-greeter-theme-c1').is_file())


if __name__ == '__main__':
    unittest.main()
