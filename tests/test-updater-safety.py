"""Exercise real flock and interrupted download handling without touching Pacman."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INIT = 'set -euo pipefail; ROOT=$PWD; source modules/common.sh; init_log; package_lock; '


class Safety(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(os.environ, HOME=tmp.name, XDG_STATE_HOME=tmp.name)

    def shell(self, code):
        return subprocess.run(['bash', '-c', INIT + code], cwd=ROOT, env=self.env,
                              timeout=10, capture_output=True, text=True)

    def test_busy_and_recovery(self):
        with subprocess.Popen(['bash', '-c', INIT + 'echo ready; read -r _'],
                              cwd=ROOT, env=self.env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as holder:
            try:
                self.assertEqual(holder.stdout.readline().strip(), 'ready')
                second = self.shell('echo unauthorized')
                self.assertNotEqual(second.returncode, 0)
                self.assertIn('operation is running', second.stderr)
                self.assertNotIn('unauthorized', second.stdout)
            finally:
                holder.kill()
        marker = self.home / 'arch-desktop/upgrade-pending'
        self.assertEqual(self.shell('sudo() { :; }; package_pacman -Syu --downloadonly').returncode, 0)
        self.assertTrue(marker.is_dir())
        self.assertEqual(self.shell('sudo() { return 19; }; package_pacman -Syu').returncode, 19)
        self.assertTrue(marker.is_dir())
        result = self.shell('sudo() { :; }; package_pacman -Syu')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Previous full upgrade', result.stdout)
        self.assertFalse(marker.exists())

    def test_browser_command(self):
        target = self.home / '.local/share/archcrafted/package-browser.sh'
        link = self.home / '.local/bin/archcrafted-packages'

        def run(action):
            result = self.shell('source modules/apps.sh; ' + action)
            self.assertEqual(result.returncode, 0, result.stderr)

        install = 'apps_install_package_browser'
        update = 'apps_refresh_package_browser'
        run(install)
        self.assertTrue(link.is_symlink())
        self.assertEqual(link.resolve(), target)
        inode = link.lstat().st_ino
        run(install)
        run(update)
        self.assertEqual(link.lstat().st_ino, inode)
        link.unlink()
        run(update)
        self.assertTrue(link.is_symlink() and link.samefile(target))
        link.unlink()
        target.unlink()
        run(update)
        self.assertTrue(link.is_symlink() and link.samefile(target))
        self.assertEqual(target.read_bytes(), (ROOT / 'scripts/archcrafted-packages.sh').read_bytes())
        self.assertEqual(target.stat().st_mode & 0o777, 0o700)
        link.unlink()
        link.write_text('personal')
        run(install)
        run(update)
        self.assertEqual(link.read_text(), 'personal')
        link.unlink()
        link.symlink_to('missing')
        run(update)
        self.assertEqual(os.readlink(link), 'missing')
        link.unlink()
        link.parent.rmdir()
        link.parent.symlink_to(self.home)
        run(update)
        self.assertFalse(os.path.lexists(link))

    def test_preserve_custom_browser(self):
        target = self.home / '.local/share/archcrafted/package-browser.sh'
        target.parent.mkdir(parents=True)
        target.write_text('my own browser')
        result = self.shell('source modules/apps.sh; apps_refresh_package_browser')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Custom package browser preserved', result.stdout)
        self.assertEqual(target.read_text(), 'my own browser')
        self.assertFalse(os.path.lexists(self.home / '.local/bin/archcrafted-packages'))

    def test_isolated_imports(self):
        for script in ('setup-fingerprint', 'setup-greetd-keyring', 'install-personal-greeter'):
            subprocess.run(['python3', '-I', '-B', '-c',
                            'import runpy,sys; runpy.run_path(sys.argv[1])',
                            str(ROOT / 'scripts' / (script + '.py'))], check=True)


if __name__ == '__main__':
    unittest.main()
