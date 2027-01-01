import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('user_path', SCRIPTS / 'setup-user-path.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class UserPathTests(unittest.TestCase):
    def test_preserve_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            rc = home / '.bashrc'
            rc.write_bytes(b'# original')
            rc.chmod(0o640)
            backup = m.setup(home)
            self.assertEqual((backup / 'bashrc').read_bytes(), b'# original')
            self.assertTrue(rc.read_bytes().startswith(b'# original\n'))
            self.assertEqual(rc.stat().st_mode & 0o777, 0o640)
            self.assertEqual((home / '.config/environment.d/90-arch-desktop-path.conf').read_bytes(), m.ENV)
            self.assertIsNone(m.setup(home))
            result = subprocess.check_output(['bash', '-c', 'source "$HOME/.bashrc"; source "$HOME/.bashrc"; printf "%s" "$PATH"'], env={'HOME': tmp, 'PATH': '/usr/bin'})
            self.assertEqual(result.decode(), f'/usr/bin:{tmp}/.local/bin')

    def test_conflict_before_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            env = home / '.config/environment.d/90-arch-desktop-path.conf'
            env.parent.mkdir(parents=True)
            env.write_text('PATH=/custom\n')
            with self.assertRaises(ValueError):
                m.setup(home)
            self.assertFalse((home / '.bashrc').exists())
            self.assertEqual(env.read_text(), 'PATH=/custom\n')

    def test_linked_rc_keeps_env_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            rc = home / '.bashrc'
            target = home / 'user-rc'
            target.write_text('# original')
            rc.symlink_to(target)
            m.setup(home)
            self.assertIsNone(m.setup(home))
            self.assertTrue(rc.is_symlink())
            self.assertEqual(target.read_text(), '# original')
            self.assertEqual((home / '.config/environment.d/90-arch-desktop-path.conf').read_bytes(), m.ENV)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / '.bashrc').symlink_to(home / 'missing')
            with self.assertRaises(ValueError):
                m.setup(home)

    def test_modified_block_rejected(self):
        with self.assertRaises(ValueError):
            m.bash_entry((m.BEGIN + b'\n' + m.END, 0o600))


if __name__ == '__main__':
    unittest.main()
