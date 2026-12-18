#!/usr/bin/env python3
"""Offline fixture tests; never contact a plugin source or start Noctalia."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import noctalia_plugin_lock as lock


class PluginLockTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.repos = {}
        for name, url in lock.SOURCES.items():
            repo = self.home / lock.STATE / 'sources' / name
            repo.mkdir(parents=True)
            self.git(repo, 'init', '-q')
            self.git(repo, 'config', 'user.name', 'Fixture')
            self.git(repo, 'config', 'user.email', 'fixture@example.invalid')
            self.git(repo, 'remote', 'add', 'origin', url)
            self.repos[name] = repo
        for plugin, (source, slug) in lock.ALLOWED.items():
            root = self.repos[source] / slug
            root.mkdir()
            (root / 'plugin.toml').write_text(
                f'id = "{plugin}"\nname = "{slug}"\nversion = "1.2.3"\nplugin_api = '
                + ('47\n[[setting]]\nkey = "ha_token"\ntype = "string"\nsecret = true\ndefault = ""\n'
                   if plugin == 'pozzoo/hassio' else '12\n'))
            (root / 'main.luau').write_text('return {}\n')
            (root / 'translations').mkdir()
            (root / 'translations/en.json').write_text('{}\n')
            materialized = self.home / lock.STATE / 'materialized' / source / slug
            shutil.copytree(root, materialized)
        self.original = {}
        for name, repo in self.repos.items():
            self.git(repo, 'add', '.')
            self.git(repo, 'commit', '-qm', 'Known-good fixture')
            self.original[name] = self.git(repo, 'rev-parse', 'HEAD').strip()
        # Current checkout moved, but runtime code is still from old commit.
        repo = self.repos['community']
        (repo / 'arch-updater/main.luau').write_text('return { changed = true }\n')
        self.git(repo, 'commit', '-qam', 'Unreviewed newer code')

    @staticmethod
    def git(repo, *args):
        return subprocess.check_output(['git', '-C', str(repo), *args], text=True)

    def capture(self, integrations=False):
        with patch.object(lock, 'shell_version', return_value='5.1.0-1'):
            return lock.capture(self.home, integrations)

    def test_capture_exact_materialized_versions(self):
        data = self.capture(True)
        self.assertEqual(set(data['plugins']), set(lock.ALLOWED))
        for plugin, (source, slug) in lock.ALLOWED.items():
            entry = data['plugins'][plugin]
            if plugin == lock.CORE[0]:
                self.assertEqual(entry['revision'], self.original[source])
            tree = lock.archive_tree(self.repos[source], entry['revision'], slug)
            self.assertEqual(entry['sha256'], lock.fingerprint(tree))
        self.assertEqual(set(self.capture()['plugins']), set(lock.CORE))

    def test_capture_rejects_modified_or_symlinked_runtime(self):
        path = self.home / lock.STATE / 'materialized/community/arch-updater/main.luau'
        path.write_text('untracked content')
        with self.assertRaisesRegex(ValueError, 'No matching'):
            self.capture()
        path.unlink()
        path.symlink_to(self.repos['community'] / 'arch-updater/main.luau')
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            self.capture()

    def test_manifest_and_lock_fail_closed(self):
        data = self.capture()
        for field, invalid in [('revision', 'HEAD'), ('sha256', 'f' * 63), ('plugin_api', True)]:
            broken = copy.deepcopy(data)
            broken['plugins'][lock.CORE[0]][field] = invalid
            with self.assertRaises(ValueError):
                lock.validate_lock(broken)
        broken = copy.deepcopy(data)
        broken['plugins']['other/unknown'] = broken['plugins'][lock.CORE[0]]
        with self.assertRaises(ValueError):
            lock.validate_lock(broken)
        path = self.home / 'lock.json'
        path.write_text(json.dumps(data))
        self.assertEqual(lock.load_lock(path), data)
        path.write_text('{"format": 1, "format": 1}')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            lock.load_lock(path)

    def test_cache_origin_mismatch_and_archive_symlink(self):
        repo = self.repos['community']
        self.git(repo, 'remote', 'set-url', 'origin', 'https://example.invalid/untrusted')
        with self.assertRaisesRegex(ValueError, 'expected origin'):
            self.capture()
        (repo / 'arch-updater/link').symlink_to('main.luau')
        self.git(repo, 'add', '.')
        self.git(repo, 'commit', '-qm', 'Symlink')
        head = self.git(repo, 'rev-parse', 'HEAD').strip()
        with self.assertRaisesRegex(ValueError, 'nonregular'):
            lock.archive_tree(repo, head, 'arch-updater')

    def test_reviewed_lock_and_credential_gate(self):
        release = lock.load_lock(ROOT / 'sources/noctalia-plugin-lock.json')
        self.assertEqual(set(release['plugins']), set(lock.CORE) | {'davemhammer/tailscale'})
        plugin = 'pozzoo/hassio'
        source, slug = lock.ALLOWED[plugin]
        data = self.capture(True)
        files = lock.archive_tree(self.repos[source], data['plugins'][plugin]['revision'], slug)
        meta = lock.manifest(files, plugin)
        lock.check_credential_policy(meta, plugin)
        for bad in (dict(meta, plugin_api=9), dict(meta, setting=[]),
                    dict(meta, setting=[dict(meta['setting'][0], secret=False)]),
                    dict(meta, setting=[dict(meta['setting'][0], default='not-empty')])):
            with self.assertRaisesRegex(ValueError, 'secret-marked'):
                lock.check_credential_policy(bad, plugin)

    def test_prepare_real_archives_offline(self):
        data = self.capture(True)
        native_git = lock.git

        def local_fetch(*args, cwd=None, **kwargs):
            if args[0] == 'fetch':
                name = next(name for name, url in lock.SOURCES.items() if url == args[-2])
                # This fixture substitutes the remote transport only.
                return subprocess.check_output(
                    ['git', '-C', str(cwd), 'fetch', '-q', '--no-tags',
                     str(self.repos[name]), args[-1]])
            return native_git(*args, cwd=cwd, **kwargs)

        with patch.object(lock, 'git', side_effect=local_fetch), patch.object(
                lock, 'cache_repo', side_effect=ValueError('Fixture: cache unavailable')):
            path, selected = lock.prepare(self.home, data, 'vanilla', installed_version='5.1.0-1')
            self.assertEqual(selected, lock.CORE)
            catalog = tomllib.loads((path / 'catalog.toml').read_text())
            self.assertEqual({entry['id'] for entry in catalog['plugin']}, set(lock.CORE))
            self.assertEqual((path.stat().st_mode & 0o777), 0o700)
            self.assertFalse((path / 'tailscale').exists())
            personal, selected = lock.prepare(self.home, data, 'personal', installed_version='5.1.0-1')
            self.assertEqual(set(selected), set(lock.ALLOWED))
            self.assertTrue((personal / 'tailscale/plugin.toml').is_file())
            self.assertTrue((personal / 'hassio/plugin.toml').is_file())
            bad = copy.deepcopy(data)
            bad['plugins'][lock.CORE[0]]['sha256'] = 'a' * 64
            with self.assertRaisesRegex(ValueError, 'content mismatch'):
                lock.prepare(self.home, bad, 'personal', installed_version='5.1.0-1')
            self.assertEqual(set(path.parent.iterdir()), {path, personal})
        with patch.object(lock, 'git', side_effect=AssertionError('Unexpected network')):
            self.assertEqual(lock.prepare(self.home, data, 'vanilla', installed_version='5.1.0-1')[0], path)
            with self.assertRaisesRegex(ValueError, 'package version differs'):
                lock.prepare(self.home, data, 'vanilla', installed_version='5.2.0-1')
            (path / 'arch-updater/main.luau').write_text('modified')
            with self.assertRaisesRegex(ValueError, 'content mismatch'):
                lock.prepare(self.home, data, 'vanilla', installed_version='5.1.0-1')

    def test_prepare_reuses_local_cache_without_fetch_or_runtime_copy(self):
        data = self.capture(True)
        native_git = lock.git
        # A modified worktree and materialized copy must not be used.
        (self.repos['community'] / 'arch-updater/main.luau').write_text('worktree drift')
        (self.home / lock.STATE / 'materialized/community/arch-updater/main.luau').write_text('runtime drift')

        def no_fetch(*args, **kwargs):
            if args[0] == 'fetch':
                raise AssertionError('Network fetch attempted')
            return native_git(*args, **kwargs)

        with patch.object(lock, 'git', side_effect=no_fetch):
            path, selected = lock.prepare(self.home, data, 'personal',
                                          installed_version='5.1.0-1', offline=True)
            self.assertEqual(set(selected), set(lock.ALLOWED))
            self.assertEqual((path / 'arch-updater/main.luau').read_text(), 'return {}\n')
            self.assertEqual((self.repos['community'] / 'arch-updater/main.luau').read_text(),
                             'worktree drift')
            bad = copy.deepcopy(data)
            bad['plugins'][lock.CORE[0]]['sha256'] = 'a' * 64
            with self.assertRaisesRegex(ValueError, 'content mismatch'):
                lock.prepare(self.home, bad, 'personal', installed_version='5.1.0-1', offline=True)
            missing = copy.deepcopy(data)
            missing['plugins'][lock.CORE[0]]['revision'] = 'f' * 40
            with self.assertRaisesRegex(ValueError, 'Offline: exact revision unavailable'):
                lock.prepare(self.home, missing, 'personal', installed_version='5.1.0-1', offline=True)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_offline_rejects_foreign_origin(self):
        data = self.capture()
        self.git(self.repos['community'], 'remote', 'set-url', 'origin', 'https://example.invalid/other')
        with self.assertRaisesRegex(ValueError, 'Offline: exact revision unavailable'):
            lock.prepare(self.home, data, 'vanilla', installed_version='5.1.0-1', offline=True)
        self.assertFalse(list((self.home / lock.DEST).iterdir()))

    def test_explicit_review_zip_is_offline_and_excludes_held_plugin(self):
        data = self.capture(True)
        archived = {}
        for plugin, entry in data['plugins'].items():
            source, slug = lock.ALLOWED[plugin]
            files = lock.archive_tree(self.repos[source], entry['revision'], slug)
            for name, (content, _) in files.items():
                archived[f'{source}/{slug}/{name}'] = content
        del data['plugins']['pozzoo/hassio']
        archive = self.home / 'review.zip'

        def write_zip(files):
            with zipfile.ZipFile(archive, 'w') as z:
                for name, content in files.items():
                    z.writestr(name, content)

        write_zip(archived)
        with patch.object(lock, 'git', side_effect=AssertionError('Git must not run')):
            target, selected = lock.prepare(self.home, data, 'personal',
                                            installed_version='5.1.0-1', archive_path=archive)
            self.assertEqual(set(selected), set(data['plugins']))
            self.assertFalse((target / 'hassio').exists())
            self.assertEqual((target / 'arch-updater/main.luau').read_text(), 'return {}\n')
            changed = dict(archived, **{'community/arch-updater/main.luau': b'unreviewed'})
            write_zip(changed)
            with self.assertRaisesRegex(ValueError, 'content mismatch'):
                lock.prepare(self.home, data, 'vanilla', installed_version='5.1.0-1', archive_path=archive)
            write_zip(dict(archived, **{'community/arch-updater/../bad': b'bad'}))
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                lock.prepare(self.home, data, 'vanilla', installed_version='5.1.0-1', archive_path=archive)
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_source_config_disables_moving_sources(self):
        self.assertTrue(all(not source['enabled'] for source in lock.source_config()))
        records = lock.source_config(self.home)
        self.assertEqual(records[-1], {'name': 'archcrafted-reviewed', 'kind': 'path',
                                        'location': str(self.home), 'enabled': True})


if __name__ == '__main__':
    unittest.main()
