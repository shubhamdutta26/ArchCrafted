#!/usr/bin/env python3
"""Offline Git history, GitHub response, and notification delivery fixtures."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import repository_updates as updater


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.root / 'VERSION').write_text('0.8.0-rc.1\n')
        self.git('add', 'VERSION')
        self.git('commit', '-m', 'base')
        self.base = self.git('rev-parse', 'HEAD')
        self.git('commit', '--allow-empty', '-m', 'main update')
        self.main = self.git('rev-parse', 'HEAD')
        self.git('switch', '-c', 'feature', self.base)
        self.git('commit', '--allow-empty', '-m', 'feature change')
        self.feature = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def get(self, remote, releases=(), compare=None):
        def fetch(endpoint):
            if endpoint == '/git/ref/heads/main':
                return {'object': {'type': 'commit', 'sha': remote}}
            if endpoint == '/releases?per_page=100':
                return list(releases)
            if endpoint.startswith('/compare/') and compare is not None:
                if isinstance(compare, Exception):
                    raise compare
                return {'status': compare}
            raise AssertionError(endpoint)
        return fetch

    def test_archive_inside_unrelated_checkout(self):
        archive = self.root / 'archive'
        archive.mkdir()
        (archive / 'VERSION').write_text('0.8.0-rc.1')
        def fetch(endpoint):
            self.assertEqual(endpoint, '/releases?per_page=100')
            return [{'tag_name': 'v0.8.0', 'draft': False}]
        with patch.object(updater, 'git', side_effect=AssertionError):
            result = updater.check(archive, fetch)
        self.assertEqual(result['relation'], 'archive')
        self.assertIsNone(result['local_commit'])
        self.assertTrue(result['release_update'])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            updater.display(result)
        self.assertIn('Archive installation', out.getvalue())
        notices = []
        with patch.dict(os.environ, XDG_STATE_HOME=str(archive / 'state')):
            self.assertTrue(updater.notify(result, archive, notices.append))
            self.assertFalse(updater.notify(result, archive, notices.append))
        self.assertEqual(len(notices), 1)
        (archive / 'VERSION').write_text('0.8.0')
        self.assertFalse(updater.check(archive, fetch)['release_update'])

    def test_history_and_dirty(self):
        self.assertEqual(updater.check(self.root, self.get(self.main))['relation'], 'diverged')
        self.assertEqual(updater.check(self.root, self.get(self.base))['relation'], 'ahead')
        self.assertEqual(updater.check(self.root, self.get(self.feature))['relation'], 'current')
        self.git('switch', '--detach', self.base)
        (self.root / 'untracked').write_text('local only')
        result = updater.check(self.root, self.get(self.main))
        self.assertEqual(result['relation'], 'behind')
        self.assertTrue(result['dirty'])
        self.assertEqual(result['branch'], '(detached HEAD)')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertEqual(self.git('status', '--porcelain'), '?? untracked')

    def test_remote_history_metadata_and_errors(self):
        remote = 'a' * 40
        for api, expected in [('ahead', 'behind'), ('behind', 'ahead'), ('diverged', 'diverged')]:
            self.assertEqual(updater.check(self.root, self.get(remote, compare=api))['relation'], expected)
        error = HTTPError('https://api.github.com', 404, 'not found', None, None)
        self.assertEqual(updater.check(self.root, self.get(remote, compare=error))['relation'], 'unknown')
        with self.assertRaises(ValueError):
            updater.check(self.root, self.get(remote, compare='unexpected'))
        with self.assertRaises(ValueError):
            updater.check(self.root, self.get('bad hash'))
        with self.assertRaises(OSError):
            updater.check(self.root, lambda _: (_ for _ in ()).throw(OSError('offline')))

    def test_release_order(self):
        releases = [{'tag_name': tag, 'draft': draft} for tag, draft in [
            ('v0.8.0-rc.2', False), ('v0.8.0-rc.10', False), ('v0.8.0-dev', False),
            ('v0.8.0', False), ('v9.0.0', True), ('unrecognized', False)]]
        result = updater.check(self.root, self.get(self.main, releases))
        self.assertEqual(result['published_release'], 'v0.8.0')
        self.assertTrue(result['release_update'])
        self.assertEqual(updater.latest_release(releases[:3]), 'v0.8.0-rc.10')
        self.assertFalse(updater.check(self.root, self.get(self.main))['release_update'])
        with self.assertRaises(ValueError):
            updater.latest_release({'message': 'rate limited'})

    def test_notification_deduplication_and_failure(self):
        result = updater.check(self.root, self.get(self.main, [{'tag_name': 'v0.8.0', 'draft': False}]))
        home = self.root / 'home'
        home.mkdir()
        state = home / '.local/state/arch-desktop/repository-notifications/notified.json'
        sent = []
        with patch.dict(os.environ, {'XDG_STATE_HOME': str(home / '.local/state')}):
            with self.assertRaises(OSError):
                updater.notify(result, home, lambda _: (_ for _ in ()).throw(OSError('no desktop')))
            self.assertFalse(state.exists())
            self.assertTrue(updater.notify(result, home, sent.append))
            self.assertFalse(updater.notify(result, home, sent.append))
            self.assertEqual(len(sent), 1)
            self.assertEqual(state.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(state.read_text()), {'commit': self.main, 'release': 'v0.8.0'})
            changed = dict(result, remote_commit='b' * 40)
            self.assertTrue(updater.notify(changed, home, sent.append))
            self.assertEqual(len(sent), 2)
            state.unlink()
            state.symlink_to(self.root / 'VERSION')
            with self.assertRaises(ValueError):
                updater.notify(changed, home, sent.append)
            self.assertEqual((self.root / 'VERSION').read_text(), '0.8.0-rc.1\n')

    def test_cli_json_and_failures(self):
        result = updater.check(self.root, self.get(self.main))
        with patch.object(updater.os, 'getuid', return_value=1000), \
             patch.object(updater, 'check', return_value=result), \
             patch.object(sys, 'argv', ['archcrafted-checkrepo', '--json']), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(updater.main(), 0)
            self.assertEqual(json.loads(output.getvalue()), result)
        with patch.object(updater.os, 'getuid', return_value=1000), \
             patch.object(updater, 'check', side_effect=OSError('offline')), \
             patch.object(sys, 'argv', ['archcrafted-checkrepo', '--json']), \
             contextlib.redirect_stdout(io.StringIO()) as output, \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(updater.main(), 1)
            self.assertEqual(output.getvalue(), '')


if __name__ == '__main__':
    unittest.main()
