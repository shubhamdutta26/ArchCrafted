#!/usr/bin/env python3
"""Offline bootstrap lifecycle. Verification is a mock; real gpgv is tested separately."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TAG = 'v0.0.1-rc.1'
REPO = 'Fixture/ArchCrafted'
COMMANDS = ('archcrafted-update', 'archcrafted-checkupdates', 'archcrafted-checkrepo')


@unittest.skipIf(os.geteuid() == 0, 'bootstrap requires a normal user')
class BootstrapLifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='archcrafted-lifecycle-')
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.home = self.work / 'home'
        self.downloads = self.work / 'downloads'
        self.assets = self.work / 'assets'
        self.bin = self.work / 'bin'
        for path in (self.home, self.downloads, self.assets, self.bin):
            path.mkdir()
        self.parent = self.home / '.local/share/archcrafted/releases'
        self.release = self.parent / TAG
        self.keyring = self.work / 'fixture-keyring.gpg'
        self.keyring.touch()
        self.env = dict(os.environ, HOME=str(self.home), TMPDIR=str(self.downloads),
                        XDG_DATA_HOME=str(self.home / '.local/share'),
                        XDG_CONFIG_HOME=str(self.home / '.config'),
                        XDG_STATE_HOME=str(self.home / '.local/state'),
                        PATH=f'{self.bin}:{os.environ["PATH"]}',
                        FIXTURE_ASSETS=str(self.assets), FIXTURE_KEYRING=str(self.keyring))
        self.executable('curl', '''#!/usr/bin/env bash
set -eu
[[ ${@: -2:1} == -o ]]
url=${@: -3:1}
[[ $url == https://github.com/Fixture/ArchCrafted/releases/download/* ]]
cp -- "$FIXTURE_ASSETS/${url##*/}" "${@: -1}"
''')
        self.executable('gpgv', '''#!/usr/bin/env bash
# Test-only digest match to simulate a verifier accepting/rejecting inputs.
set -eu
[[ $# == 4 && $1 == --keyring && $2 == "$FIXTURE_KEYRING" ]]
digest=$(sha256sum -- "$4")
[[ ${digest%% *} == "$(cat "$3")" ]]
''')
        self.executable('mv', '#!/usr/bin/env bash\n'
                        'if [[ ${FIXTURE_MV_FAIL:-0} == 1 ]]; then exit 9; fi\n'
                        f'exec "{shutil.which("mv")}" "$@"\n')
        self.source = self.work / 'source'
        self.source.mkdir()
        (self.source / 'VERSION').write_text(TAG[1:] + '\n')
        (self.source / 'install.sh').write_text('''#!/usr/bin/env bash
set -eu
[[ $1 == --install ]]
root=$(cd -- "$(dirname -- "$0")" && pwd -P)
python3 "$root/scripts/install-updater.py"
printf 'fixture installer invoked\\n'
exit "${FIXTURE_INSTALL_EXIT:-0}"
''')
        (self.source / 'scripts').mkdir()
        for name in ('install-updater.py', 'desktop_prompt.py', 'repository_updates.py', 'archcrafted-doctor.py',
                     *(x + '.sh' for x in COMMANDS)):
            shutil.copy2(ROOT / 'scripts' / name, self.source / 'scripts' / name)
        shutil.copytree(ROOT / 'systemd', self.source / 'systemd')
        self.make_archive()

    def executable(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o700)

    def make_archive(self, layout='archcrafted', version=TAG[1:]):
        (self.source / 'VERSION').write_text(version + '\n')
        archive = self.assets / f'{layout}-{TAG}.tar.gz'
        with tarfile.open(archive, 'w:gz') as tar:
            tar.add(self.source, arcname=layout)
        Path(str(archive) + '.sig').write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + '\n')

    def bootstrap(self, *extra, **overrides):
        result = subprocess.run(['bash', str(ROOT / 'scripts/bootstrap.sh'), REPO, TAG,
                                 str(self.keyring), *extra],
                                env=dict(self.env, **overrides), capture_output=True,
                                text=True, timeout=30)
        self.assertFalse(list(self.downloads.iterdir()))
        if self.parent.is_dir():
            self.assertFalse(list(self.parent.glob('.stage.*')))
        return result

    def assert_launchers(self):
        self.assertEqual((self.release / '.archcrafted-release').read_text(), f'{REPO}\n{TAG}\n')
        self.assertEqual(self.release.stat().st_mode & 0o777, 0o700)
        self.assertFalse((self.release / '.git').exists())
        self.assertEqual((self.release / 'scripts/archcrafted-doctor.py').read_bytes(),
                         (ROOT / 'scripts/archcrafted-doctor.py').read_bytes())
        for name in COMMANDS:
            link = self.home / '.local/bin' / name
            self.assertEqual(link.resolve(strict=True), self.release / 'scripts' / (name + '.sh'))
            result = subprocess.run([str(link), '--help'], check=True, env=self.env,
                                    capture_output=True, text=True, timeout=10)
            self.assertIn(f'usage: {name}', result.stdout.lower())
        for source in (ROOT / 'systemd/user').iterdir():
            self.assertEqual((self.home / '.config/systemd/user' / source.name).read_bytes(),
                             source.read_bytes())

    def assert_no_install(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('fixture installer invoked', result.stdout)
        self.assertFalse((self.home / '.local/bin').exists())

    def test_launchers_survive_download_cleanup_and_reinstall_refused(self):
        result = self.bootstrap()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_launchers()
        sentinel = self.release / 'keep'
        sentinel.write_text('unchanged')
        result = self.bootstrap()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Release already exists', result.stderr)
        self.assertNotIn('fixture installer invoked', result.stdout)
        self.assertEqual(sentinel.read_text(), 'unchanged')
        self.assert_launchers()

    def test_legacy_layout(self):
        self.make_archive('arch-desktop')
        result = self.bootstrap('--legacy-layout')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_launchers()

    def test_failed_install_retains_source(self):
        result = self.bootstrap(FIXTURE_INSTALL_EXIT='2')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('source retained', result.stderr)
        self.assert_launchers()

    def test_failed_verification_leaves_no_store(self):
        (self.assets / f'archcrafted-{TAG}.tar.gz.sig').write_text('tampered')
        self.assert_no_install(self.bootstrap())
        self.assertFalse(self.parent.exists())

    def test_failed_promotion_and_wrong_version_leave_no_release(self):
        self.assert_no_install(self.bootstrap(FIXTURE_MV_FAIL='1'))
        self.assertFalse(self.release.exists())
        self.make_archive(version='0.0.2')
        self.assert_no_install(self.bootstrap())
        self.assertFalse(self.release.exists())

    def test_reject_symlinked_and_world_writable_store(self):
        store = self.parent.parent
        store.parent.mkdir(parents=True)
        outside = self.work / 'outside'
        outside.mkdir()
        store.symlink_to(outside)
        self.assert_no_install(self.bootstrap())
        self.assertFalse(list(outside.iterdir()))
        store.unlink()
        store.mkdir()
        store.chmod(0o777)
        self.assert_no_install(self.bootstrap())
        self.assertFalse(self.release.exists())

    def test_reject_dangling_release_destination(self):
        self.parent.mkdir(parents=True)
        self.release.symlink_to(self.work / 'missing')
        self.assert_no_install(self.bootstrap())
        self.assertTrue(self.release.is_symlink())

    def test_reserved_metadata_in_signed_tree_rejected(self):
        (self.source / '.archcrafted-release').write_text('anything\n')
        self.make_archive()
        self.assert_no_install(self.bootstrap())
        self.assertFalse(self.release.exists())


if __name__ == '__main__':
    unittest.main()
