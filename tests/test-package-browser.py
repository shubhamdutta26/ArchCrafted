#!/usr/bin/env python3
"""Exercise the real browser with mock package tools and a disposable PTY."""
import json
import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/archcrafted-packages.sh'
MOCK = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

name = Path(sys.argv[0]).name
args = sys.argv[1:]
record = {'tool': name, 'args': args}
status = 0
if name == 'pacman':
    assert args == ['-Qq']
    print(os.environ['INSTALLED'], end='')
    status = int(os.environ.get('PACMAN_STATUS', '0'))
elif name == 'yay':
    if args == ['-Slq']:
        print(os.environ['AVAILABLE'], end='')
        status = int(os.environ.get('LIST_STATUS', '0'))
    else:
        assert args[0] == '-S'
        record['auth'] = (Path(os.environ['XDG_CONFIG_HOME']) /
                          'pacman/makepkg.conf').read_text()
        assert os.environ['MAKEPKG_CONF'] == '/etc/makepkg.conf'
        assert 'PACMAN_AUTH' not in os.environ
        assert Path(args[args.index('--builddir') + 1]).is_dir()
        record['config'] = os.environ['XDG_CONFIG_HOME']
        status = int(os.environ.get('INSTALL_STATUS', '0'))
elif name == 'fzf':
    assert os.environ['FZF_DEFAULT_OPTS'] == ''
    assert os.environ['FZF_DEFAULT_OPTS_FILE'] == ''
    record['rows'] = sys.stdin.read().splitlines()
    status = int(os.environ.get('FZF_STATUS', '0'))
    if not status:
        print(os.environ.get('SELECTION', '\n'.join(record['rows'])))
elif name == 'sudo':
    assert args == ['-k']
else:
    raise AssertionError(name)
with open(os.environ['CALLS'], 'a') as log:
    log.write(json.dumps(record) + '\n')
sys.exit(status)
'''


@unittest.skipIf(os.getuid() == 0, 'browser intentionally refuses root')
class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        mock = self.bin / 'mock-tool'
        mock.write_text(MOCK)
        mock.chmod(0o700)
        for name in ('pacman', 'yay', 'fzf', 'sudo'):
            (self.bin / name).symlink_to(mock)
        self.log = self.root / 'calls'
        self.env = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}',
                        CALLS=str(self.log), INSTALLED='already\nlocal-aur\n',
                        AVAILABLE='already\nnew-aur\nlocal-aur\nalready\ninvalid name\n',
                        PACMAN_AUTH='unsafe override', FZF_DEFAULT_OPTS='--print-query',
                        FZF_DEFAULT_OPTS_FILE='/unused',
                        XDG_STATE_HOME=str(self.root / "state"), TMPDIR=str(self.root))

    def run_browser(self, **overrides):
        self.log.unlink(missing_ok=True)
        master, slave = pty.openpty()
        try:
            result = subprocess.run([str(SCRIPT)], stdin=slave, capture_output=True,
                                    text=True, env=dict(self.env, **overrides), timeout=15)
        finally:
            os.close(slave)
            os.close(master)
        records = [json.loads(line) for line in self.log.read_text().splitlines()]
        return result, records

    def test_reject_pending_or_busy_before_sudo(self):
        import fcntl
        state = self.root / 'state/arch-desktop'
        state.mkdir(parents=True)
        marker = state / 'upgrade-pending'
        marker.mkdir()
        result, calls = self.run_browser(SELECTION='new-aur')
        self.assertIn('upgrade incomplete', result.stderr)
        self.assertEqual([c['tool'] for c in calls], ['pacman', 'yay', 'fzf'])
        marker.rmdir()
        fd = os.open(state, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            result, calls = self.run_browser(SELECTION='new-aur')
            self.assertIn('operation is running', result.stderr)
            self.assertEqual([c['tool'] for c in calls], ['pacman', 'yay', 'fzf'])
        finally:
            os.close(fd)

    def test_mark_installed_deduplicate_preview_and_install(self):
        result, records = self.run_browser(SELECTION='already  [installed]\nnew-aur')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call['tool'] for call in records],
                         ['pacman', 'yay', 'fzf', 'sudo', 'yay', 'sudo'])
        self.assertEqual(records[2]['rows'], ['already  [installed]', 'new-aur', 'local-aur  [installed]'])
        self.assertIn('--multi', records[2]['args'])
        self.assertIn('--color=16', records[2]['args'])
        self.assertIn('yay -Si -- {1}', records[2]['args'])
        transaction = records[4]
        self.assertEqual(transaction['args'][transaction['args'].index('--') + 1:],
                         ['already', 'new-aur'])
        for flag in ('--needed', '--confirm', '--diffmenu', '--nosudoloop', '--sudoflags=-k'):
            self.assertIn(flag, transaction['args'])
        self.assertNotIn('--noconfirm', transaction['args'])
        self.assertNotIn('-y', transaction['args'])
        self.assertEqual(transaction['auth'], 'PACMAN_AUTH=(sudo -k)\n')
        self.assertFalse(Path(transaction['config']).exists())

    def test_cancel_no_match_or_empty_selection_never_installs(self):
        for options in ({'FZF_STATUS': '130'}, {'FZF_STATUS': '1'}, {'SELECTION': ''}):
            with self.subTest(options=options):
                result, records = self.run_browser(**options)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([call['tool'] for call in records], ['pacman', 'yay', 'fzf'])

    def test_empty_installed_list_does_not_hide_available_packages(self):
        result, records = self.run_browser(INSTALLED='', FZF_STATUS='130')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(records[2]['rows'], ['already', 'new-aur', 'local-aur'])

    def test_query_failure_or_invalid_selection_fails_closed(self):
        for options, expected in (
            ({'PACMAN_STATUS': '1'}, ['pacman']),
            ({'LIST_STATUS': '1'}, ['pacman', 'yay']),
            ({'AVAILABLE': ''}, ['pacman', 'yay']),
            ({'FZF_STATUS': '2'}, ['pacman', 'yay', 'fzf']),
            ({'SELECTION': '--noconfirm'}, ['pacman', 'yay', 'fzf']),
        ):
            with self.subTest(options=options):
                result, records = self.run_browser(**options)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual([call['tool'] for call in records], expected)

    def test_declined_or_failed_install_revokes_sudo(self):
        result, records = self.run_browser(INSTALL_STATUS='19')
        self.assertEqual(result.returncode, 19)
        self.assertEqual(records[-1], {'tool': 'sudo', 'args': ['-k']})
        self.assertFalse(Path(records[-2]['config']).exists())
        self.assertIn('installation failed or was declined', result.stderr)

    def test_help_and_noninteractive_guard(self):
        result = subprocess.run([str(SCRIPT), '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('Usage: archcrafted-packages', result.stdout)
        result = subprocess.run([str(SCRIPT)], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, env=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.log.exists())


if __name__ == '__main__':
    unittest.main()
