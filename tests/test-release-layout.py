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
        cls.env = dict(os.environ, GNUPGHOME=str(cls.work / 'gnupg'))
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
        (cls.repo / 'install.sh').write_text(
            '#!/bin/bash\nset -eu\n[[ $1 == --install ]] || exit 3\n'
            'root=$(cd -- "$(dirname -- "$0")" && pwd -P)\n'
            'python3 "$root/scripts/install-updater.py"\n'
            'printf "fixture installer invoked\\n"\n')
        # Exercise the actual launcher setup from a signed archive; the
        # fixture installer never installs packages or touches the live home.
        for directory in ('scripts', 'systemd/user'):
            (cls.repo / directory).mkdir(parents=True)
        for name in ('install-updater.py', 'desktop_prompt.py', 'archcrafted-update.sh',
                     'archcrafted-checkupdates.sh', 'archcrafted-checkrepo.sh', 'repository_updates.py',
                     'archcrafted-doctor.py'):
            shutil.copy2(ROOT / 'scripts' / name, cls.repo / 'scripts' / name)
        for name in ('archcrafted-repository-check.service', 'archcrafted-repository-check.timer'):
            shutil.copy2(ROOT / 'systemd/user' / name, cls.repo / 'systemd/user' / name)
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
            for part in ('scripts', 'systemd'):
                tar.add(cls.repo / part, arcname=f'{root}/{part}')
        cls.run_cmd('gpg', '--batch', '--local-user', cls.key, '--detach-sign',
                    '--output', str(path) + '.sig', str(path))

    def run_bootstrap(self, home, downloads, *extra):
        if os.geteuid() == 0:
            self.skipTest('bootstrap correctly requires normal user')
        env = dict(self.env, HOME=str(home), XDG_DATA_HOME=str(home / '.local/share'),
                   XDG_CONFIG_HOME=str(home / '.config'), XDG_STATE_HOME=str(home / '.local/state'),
                   TMPDIR=str(downloads))
        result = subprocess.run(['bash', str(ROOT / 'scripts/bootstrap.sh'),
                                 'Fixture/ArchCrafted', self.TAG, str(self.keyring), *extra],
                                env=env, capture_output=True, text=True, timeout=30)
        self.assertFalse(list(downloads.iterdir()), result.stderr)
        parent = home / '.local/share/archcrafted/releases'
        if parent.is_dir():
            self.assertFalse(list(parent.glob('.stage.*')), result.stderr)
        return result

    def assert_launchers_survive(self, home):
        release = home / '.local/share/archcrafted/releases' / self.TAG
        self.assertEqual((release / '.archcrafted-release').read_text(),
                         f'Fixture/ArchCrafted\n{self.TAG}\n')
        self.assertEqual(release.stat().st_mode & 0o777, 0o700)
        self.assertFalse((release / '.git').exists())
        self.assertEqual((release / 'scripts/archcrafted-doctor.py').read_bytes(),
                         (ROOT / 'scripts/archcrafted-doctor.py').read_bytes())
        for name in ('archcrafted-update', 'archcrafted-checkupdates', 'archcrafted-checkrepo'):
            link = home / '.local/bin' / name
            self.assertEqual(link.resolve(strict=True), release / 'scripts' / (name + '.sh'))
            help_result = subprocess.run([str(link), '--help'], capture_output=True,
                                         text=True, check=True, timeout=10)
            self.assertIn(f'usage: {name}', help_result.stdout.lower())
        for name in ('archcrafted-repository-check.service', 'archcrafted-repository-check.timer'):
            self.assertEqual((home / '.config/systemd/user' / name).read_bytes(),
                             (release / 'systemd/user' / name).read_bytes())

    def fixture_home(self):
        # A unique fake home for every invocation, even within a test.
        tmp = tempfile.TemporaryDirectory(dir=self.work)
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name) / 'home'
        home.mkdir()
        downloads = Path(tmp.name) / 'downloads'
        downloads.mkdir()
        return home, downloads

    def bootstrap(self, *extra, check=False):
        home, downloads = self.fixture_home()
        result = self.run_bootstrap(home, downloads, *extra)
        if result.returncode == 0:
            self.assert_launchers_survive(home)
        else:
            self.assertFalse((home / '.local/bin').exists())
            self.assertFalse((home / '.local/share/archcrafted/releases' / self.TAG).exists())
        if check:
            result.check_returncode()
        return result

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
