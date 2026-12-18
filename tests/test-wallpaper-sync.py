"""Exercise the embedded worker with mock IPC and real private-file flock."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

source = Path(sys.argv.pop(1)).read_text()
WORKER = re.search(r'local worker = \[\[(.*?)\]\]', source, re.S).group(1)
LAUNCHER = re.search(r'local launcher = \[\[(.*?)\]\]', source, re.S).group(1)


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.ns = {'__name__': 'fixture'}
        exec(compile(WORKER, 'wallpaper_worker', 'exec'), self.ns)
        self.calls = []
        self.names = ['HDMI-A-1', 'DP-1']
        self.wall = 'color:#123456'
        self.current = {name: self.wall for name in self.names}
        self.ns['query'] = self.query

    def query(self, *args):
        self.calls.append(args)
        if args == ('hyprctl', '-j', 'monitors'):
            return json.dumps([{'name': n, 'disabled': False, 'mirrorOf': 'none'} for n in self.names] +
                              [{'name': 'FALLBACK'}, {'name': 'HEADLESS-1'},
                               {'name': 'DP-3', 'disabled': True},
                               {'name': 'DP-4', 'mirrorOf': 'DP-1'}])
        if args == ('noctalia', 'msg', 'wallpaper-get'):
            return self.wall
        if args[:3] == ('noctalia', 'msg', 'wallpaper-get'):
            return self.current.get(args[3])
        if args[:3] == ('noctalia', 'msg', 'wallpaper-set'):
            return ''
        raise AssertionError(args)

    def writes(self):
        return [a for a in self.calls if a[:3] == ('noctalia', 'msg', 'wallpaper-set')]

    def test_matched_no_write_and_filter(self):
        self.assertEqual(self.ns['outputs'](), ('DP-1', 'HDMI-A-1'))
        self.assertTrue(self.ns['sync_once']())
        self.assertFalse(self.writes())

    def test_mismatch_and_valid_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "Sam's wallpaper.png"
            image.touch()
            self.wall = str(image)
            self.current['DP-1'] = 'color:#badbad'
            self.assertTrue(self.ns['sync_once']())
            self.assertEqual(self.writes(), [('noctalia', 'msg', 'wallpaper-set', str(image))])

    def test_unready_or_invalid_does_not_write(self):
        for value in (None, '', 'relative.png', 'color:#not-color', '/no/such/wallpaper'):
            self.wall = value
            self.assertFalse(self.ns['sync_once']())
        self.wall = 'color:#123456'
        self.current['DP-1'] = None
        self.assertFalse(self.ns['sync_once']())
        self.assertFalse(self.writes())
        self.ns['query'] = lambda *args: '{broken json'
        self.assertEqual(self.ns['outputs'](), ())

    def test_changed_wallpaper_or_topology_not_overwritten(self):
        self.current['DP-1'] = 'color:#badbad'
        for change in ('wallpaper', 'topology'):
            def changing(*args):
                result = self.query(*args)
                if args == ('noctalia', 'msg', 'wallpaper-get', 'HDMI-A-1'):
                    if change == 'wallpaper':
                        self.wall = 'color:#abcdef'
                    else:
                        self.names = ['DP-1', 'DP-2']
                return result
            self.names = ['DP-1', 'HDMI-A-1']
            self.wall = 'color:#123456'
            self.ns['query'] = changing
            self.assertFalse(self.ns['sync_once']())
        self.assertFalse(self.writes())

    def test_retry_bound(self):
        with patch.object(self.ns['time'], 'sleep') as sleep:
            with patch.dict(self.ns, {'sync_once': lambda: False}):
                self.assertFalse(self.ns['run']())
                self.assertEqual(sleep.call_count, 6)
            sleep.reset_mock()
            attempts = iter((False, True))
            with patch.dict(self.ns, {'sync_once': lambda: next(attempts)}):
                self.assertTrue(self.ns['run']())
                self.assertEqual(sleep.call_count, 2)

    def test_ipc_timeout(self):
        ns = {'__name__': 'fixture'}
        exec(compile(WORKER, 'wallpaper_worker', 'exec'), ns)
        with patch.object(ns['subprocess'], 'run', side_effect=subprocess.TimeoutExpired('noctalia', 2)):
            self.assertIsNone(ns['query']('noctalia', 'msg', 'wallpaper-get'))


class LockTests(unittest.TestCase):
    def test_one_active_and_one_waiting(self):
        # Invoke the actual shell launcher; substitute only a short worker
        # whose start/end sequence proves serialization without real IPC.
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            log = runtime / 'log'
            release = runtime / 'release'
            env = dict(os.environ, XDG_RUNTIME_DIR=tmp, HYPRLAND_INSTANCE_SIGNATURE='fixture',
                       WALL_TEST_LOG=str(log), WALL_TEST_RELEASE=str(release))
            code = '''import os, time
from pathlib import Path
log = Path(os.environ['WALL_TEST_LOG'])
release = Path(os.environ['WALL_TEST_RELEASE'])
with log.open('a') as f: f.write('start\\n')
for _ in range(100):
    if release.exists(): break
    time.sleep(.05)
with log.open('a') as f: f.write('end\\n')
'''
            processes = []
            def start():
                child = subprocess.Popen(['sh', '-c', LAUNCHER, 'sh', code], env=env,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                processes.append(child)
                return child

            def wait_until(predicate):
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    if predicate():
                        return
                    time.sleep(.02)
                self.fail('fixture timed out')

            def queued():
                path = runtime / 'archcrafted-wallpaper-fixture.queue'
                if not path.exists():
                    return False
                with path.open('rb') as stream:
                    try:
                        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        return True
                    fcntl.flock(stream, fcntl.LOCK_UN)
                    return False

            try:
                first = start()
                wait_until(lambda: log.exists() and log.read_text() == 'start\n')
                second = start()
                wait_until(queued)
                burst = [start() for _ in range(8)]
                for child in burst:
                    self.assertEqual(child.wait(timeout=4), 0)
                self.assertEqual(log.read_text(), 'start\n')  # no parallel writes
                release.touch()
                self.assertEqual(first.wait(timeout=4), 0)
                self.assertEqual(second.wait(timeout=4), 0)
                self.assertEqual(log.read_text().splitlines(), ['start','end','start','end'])
                start().wait(timeout=4)  # locks released, later requests still work
                self.assertEqual(log.read_text().splitlines(), ['start','end'] * 3)
            finally:
                release.touch()
                for child in processes:
                    if child.poll() is None:
                        child.kill()
                    child.communicate(timeout=5)

    def test_unsafe_session_or_lock_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            for session in ('', '../other', 'valid'):
                if session == 'valid':
                    (runtime / 'archcrafted-wallpaper-valid.worker').symlink_to(runtime / 'nonexistent')
                result = subprocess.run(['sh','-c',LAUNCHER,'sh','raise SystemExit(42)'],
                                        env=dict(os.environ, XDG_RUNTIME_DIR=tmp,
                                                 HYPRLAND_INSTANCE_SIGNATURE=session), timeout=4)
                self.assertEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
