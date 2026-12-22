#!/usr/bin/env python3
"""Offline release fixtures: real signatures, local downloads, harmless installer."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(all(shutil.which(tool) for tool in ('git', 'gpg', 'gpgv')),
                     'Git and GnuPG required')
class ReleaseLayout(unittest.TestCase):
    TAG = 'v0.0.1-dev'
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='archcrafted-release-')
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.env = dict(os.environ, GNUPGHOME=str(cls.work / 'gnupg'),
                       XDG_DATA_HOME=str(cls.work / 'data'))
        Path(cls.env['GNUPGHOME']).mkdir(mode=0o700)
        cls.run_cmd('gpg', '--batch', '--passphrase', '', '--quick-generate-key',
                    'Release Fixture <fixture@example.invalid>', 'ed25519', 'sign', '0')
        if shutil.which('gpgconf'):
            cls.addClassCleanup(lambda: subprocess.run(
                ['gpgconf', '--kill', 'gpg-agent'], env=cls.env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        listing = cls.run_cmd('gpg', '--batch', '--with-colons', '--list-secret-keys').stdout
        cls.key = next(line.split(':')[9] for line in listing.splitlines() if line.startswith('fpr:'))
        cls.keyring = cls.work / 'trusted.gpg'
        cls.run_cmd('gpg', '--batch', '--output', str(cls.keyring), '--export', cls.key)
        cls.repo = cls.work / 'repo'
        cls.repo.mkdir()
        (cls.repo / 'VERSION').write_text(cls.TAG[1:] + '\n')
        (cls.repo / 'install.sh').write_text('#!/bin/bash\n[[ $1 == --install ]] || exit 3\nprintf "fixture installer invoked\\n"\n')
        cls.run_cmd('git', 'init', '-q', cwd=cls.repo)
        cls.run_cmd('git', 'add', '.', cwd=cls.repo)
        cls.run_cmd('git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                    '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture', cwd=cls.repo)
        cls.run_cmd('git', '-c', 'tag.gpgSign=false', 'tag', cls.TAG, cwd=cls.repo)
        cls.run_cmd('bash', str(ROOT / 'scripts/sign-release.sh'), cls.TAG, cls.key, cwd=cls.repo)
        cls.assets = cls.repo / 'build'
        cls.env['FIXTURE_ASSETS'] = str(cls.assets)
        cls.env['FIXTURE_TAG'] = cls.TAG
        bin_dir = cls.work / 'bin'
        bin_dir.mkdir()
        curl = bin_dir / 'curl'
        curl.write_text('''#!/usr/bin/env bash
set -eu
# The bootstrap passes the URL followed by -o and a local output path.
[[ ${@: -2:1} == -o ]]
url=${@: -3:1}
[[ $url == https://github.com/Fixture/ArchCrafted/releases/download/"$FIXTURE_TAG"/* ]]
cp -- "$FIXTURE_ASSETS/${url##*/}" "${@: -1}"
''')
        curl.chmod(0o700)
        cls.env['PATH'] = str(bin_dir) + ':' + cls.env['PATH']
        cls.make_archive('arch-desktop', 'arch-desktop', cls.TAG[1:])

    @classmethod
    def run_cmd(cls, *args, cwd=None, check=True):
        return subprocess.run(args, cwd=cwd, env=cls.env, check=check,
                              capture_output=True, text=True, timeout=30)

    @classmethod
    def make_archive(cls, filename_prefix, root, version):
        path = cls.assets / f'{filename_prefix}-{cls.TAG}.tar.gz'
        with tarfile.open(path, 'w:gz') as tar:
            for name, data in (('VERSION', version + '\n'),
                               ('install.sh', (cls.repo / 'install.sh').read_text())):
                raw = data.encode()
                info = tarfile.TarInfo(f'{root}/{name}')
                info.size = len(raw)
                tar.addfile(info, io.BytesIO(raw))
        cls.run_cmd('gpg', '--batch', '--local-user', cls.key, '--detach-sign',
                    '--output', str(path) + '.sig', str(path))

    def bootstrap(self, *extra, check=False):
        if os.geteuid() == 0:
            self.skipTest('bootstrap correctly requires normal user')
        return self.run_cmd('bash', str(ROOT / 'scripts/bootstrap.sh'),
                            'Fixture/ArchCrafted', self.TAG, str(self.keyring), *extra, check=check)

    def test_stable_and_invalid_candidate_signing_rejected(self):
        for tag, message in (('v0.0.1', 'Stable signing is disabled'),
                             ('v0.0.1-rc.0', 'Invalid tag'),
                             ('v0.0.1-rc.01', 'Invalid tag'),
                             ('v0.0.1-rc.foo', 'Invalid tag')):
            with self.subTest(tag=tag):
                result = self.run_cmd('bash', str(ROOT / 'scripts/sign-release.sh'),
                                      tag, self.key, cwd=self.repo, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse((self.assets / f'archcrafted-{tag}.tar.gz').exists())

    def test_signer_uses_new_names_and_root(self):
        path = self.assets / f'archcrafted-{self.TAG}.tar.gz'
        self.assertTrue(Path(str(path) + '.sig').is_file())
        with tarfile.open(path) as tar:
            self.assertIn('archcrafted/install.sh', tar.getnames())
            self.assertIn('archcrafted/VERSION', tar.getnames())
        self.run_cmd('gpgv', '--keyring', str(self.keyring), str(path) + '.sig', str(path))

    def test_default_and_explicit_legacy(self):
        for flags in ((), ('--legacy-layout',)):
            with self.subTest(flags=flags):
                result = self.bootstrap(*flags)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('fixture installer invoked', result.stdout)
                checkout = next(line.split(': ', 1)[1] for line in result.stdout.splitlines()
                                if line.startswith('Release checkout'))
                self.assertTrue(Path(checkout, 'install.sh').is_file(), 'checkout was removed')

    def test_no_fallback_if_new_asset_missing(self):
        path = self.assets / f'archcrafted-{self.TAG}.tar.gz'
        hidden = path.with_suffix('.hidden')
        path.rename(hidden)
        try:
            result = self.bootstrap()
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('fixture installer invoked', result.stdout)
        finally:
            hidden.rename(path)

    def test_tampered_signature_rejected(self):
        path = self.assets / f'archcrafted-{self.TAG}.tar.gz.sig'
        original = path.read_bytes()
        try:
            path.write_bytes(b'not a signature')
            result = self.bootstrap()
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('fixture installer invoked', result.stdout)
        finally:
            path.write_bytes(original)

    def test_signed_wrong_version_and_layout_rejected(self):
        path = self.assets / f'archcrafted-{self.TAG}.tar.gz'
        sig = Path(str(path) + '.sig')
        original, signature = path.read_bytes(), sig.read_bytes()
        try:
            for root, version in (('archcrafted', '9.9.9-dev'), ('arch-desktop', self.TAG[1:])):
                with self.subTest(root=root, version=version):
                    sig.unlink()
                    self.make_archive('archcrafted', root, version)
                    result = self.bootstrap()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn('fixture installer invoked', result.stdout)
        finally:
            path.write_bytes(original)
            sig.write_bytes(signature)


class CandidateReleaseLayout(ReleaseLayout):
    TAG = 'v0.0.1-rc.1'


if __name__ == '__main__':
    unittest.main()
