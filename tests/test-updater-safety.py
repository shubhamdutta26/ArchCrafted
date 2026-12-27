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

    def test_preserve_custom_browser(self):
        target = self.home / '.local/share/archcrafted/package-browser.sh'
        target.parent.mkdir(parents=True)
        target.write_text('my own browser')
        result = self.shell('source modules/apps.sh; apps_refresh_package_browser')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Custom package browser preserved', result.stdout)
        self.assertEqual(target.read_text(), 'my own browser')

    def test_isolated_imports(self):
        for script in ('setup-fingerprint', 'setup-greetd-keyring', 'install-personal-greeter'):
            subprocess.run(['python3', '-I', '-B', '-c',
                            'import runpy,sys; runpy.run_path(sys.argv[1])',
                            str(ROOT / 'scripts' / (script + '.py'))], check=True)


if __name__ == '__main__':
    unittest.main()
