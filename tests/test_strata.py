#!/usr/bin/env python3
"""Real Ed25519 fixture signatures and offline, pinned download-path tests."""
import copy
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'modules'))
import strata_verify as strata

TAG = 'v1.2.3'
COMMIT = 'a' * 40
NAME = 'strata-1.2.3-x86_64-unknown-linux-gnu.tar.gz'


class Verification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = pathlib.Path(tmp.name)
        self.private = self.work / 'private.pem'
        subprocess.run(['openssl', 'genpkey', '-algorithm', 'ED25519', '-out', str(self.private)], check=True)
        self.public = subprocess.check_output(
            ['openssl', 'pkey', '-in', str(self.private), '-pubout', '-outform', 'DER'])[-32:]
        self.archive = self.work / NAME

    def make_archive(self, fault=None):
        top = NAME.removesuffix('.tar.gz')
        with tarfile.open(self.archive, 'w:gz', format=tarfile.USTAR_FORMAT) as tf:
            directory = tarfile.TarInfo(top)
            directory.type = tarfile.DIRTYPE
            tf.addfile(directory)
            for filename in strata.FILES:
                if fault == 'missing' and filename == 'strata':
                    continue
                info = tarfile.TarInfo(top + '/' + filename)
                if fault == 'symlink' and filename == 'strata':
                    info.type = tarfile.SYMTYPE
                    info.linkname = '/etc/passwd'
                    tf.addfile(info)
                    continue
                data = ((('b' * 40 if fault == 'source' else COMMIT) + '\n').encode()
                        if filename == 'SOURCE_COMMIT' else b'abc')
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
                if fault == 'duplicate' and filename == 'strata':
                    tf.addfile(info, io.BytesIO(data))
            extra = tarfile.TarInfo(top + ('/../unsafe' if fault == 'traversal' else '/LICENSE'))
            extra.size = 3
            tf.addfile(extra, io.BytesIO(b'abc'))
        return {'name': NAME, 'target': strata.TARGET, 'size': self.archive.stat().st_size,
                'sha256': hashlib.sha256(self.archive.read_bytes()).hexdigest()}

    def manifest(self, entry):
        return {'schema': 1, 'repository': strata.REPOSITORY, 'tag': TAG, 'source_commit': COMMIT,
                'artifacts': [entry, {'name': 'strata-1.2.3-aarch64-unknown-linux-gnu.tar.gz',
                                      'target': 'aarch64-unknown-linux-gnu', 'size': 10, 'sha256': 'b' * 64}]}

    def sign(self, data, *, raw=None):
        manifest = json.dumps(data).encode() if raw is None else raw
        (self.work / 'manifest.json').write_bytes(manifest)
        (self.work / 'signme').write_bytes(b'strata-update-manifest-v1\0' + manifest)
        signature = subprocess.check_output(['openssl', 'pkeyutl', '-sign', '-rawin',
                                             '-inkey', str(self.private), '-in', str(self.work / 'signme')])
        envelope = {'schema': 1, 'signatures': [
            {'key_id': hashlib.sha256(self.public).hexdigest(), 'signature': signature.hex()}]}
        (self.work / 'signatures.json').write_text(json.dumps(envelope))
        return manifest

    def candidate(self, fault=None):
        entry = self.make_archive(fault)
        self.sign(self.manifest(entry))
        return strata.signed_release(self.work, TAG, self.public)

    def test_reviewed_upstream_release(self):
        # Exact original upstream bytes; never reserialize the signed manifest.
        # The source key list is corroboration, not a new trust anchor.
        evidence = self.work / 'reviewed-release'
        shutil.copytree(ROOT / 'sources/strata-release-evidence', evidence)
        lock = strata.load_lock()
        self.assertEqual(strata.require_release(evidence, lock), lock)
        keys = strata.unique_json((evidence / 'update-keys.json').read_bytes())
        self.assertIsInstance(keys, list)
        self.assertIn(strata.KEY.hex(), keys)

    def test_signature_and_exact_lock(self):
        lock = self.candidate()
        self.assertEqual(lock['tag'], TAG)
        self.assertEqual(lock['source_commit'], COMMIT)
        self.assertEqual(lock['key_id'], hashlib.sha256(self.public).hexdigest())
        self.assertEqual(strata.require_release(self.work, lock, self.public), lock)
        wrong = copy.deepcopy(lock)
        wrong['manifest_sha256'] = 'b' * 64
        with self.assertRaisesRegex(ValueError, 'differs'):
            strata.require_release(self.work, wrong, self.public)
        wrong = copy.deepcopy(lock)
        wrong['key_id'] = 'b' * 64
        with self.assertRaisesRegex(ValueError, 'trusted key'):
            strata.require_release(self.work, wrong, self.public)
        original = (self.work / 'manifest.json').read_bytes()
        (self.work / 'manifest.json').write_bytes(original + b' ')
        with self.assertRaises(subprocess.CalledProcessError):
            strata.require_release(self.work, lock, self.public)
        (self.work / 'manifest.json').write_bytes(original)
        # A legitimately re-signed manifest still cannot replace a reviewed lock.
        changed = self.manifest(lock['artifact'])
        changed['source_commit'] = 'c' * 40
        self.sign(changed)
        with self.assertRaisesRegex(ValueError, 'differs'):
            strata.require_release(self.work, lock, self.public)

    def test_wrong_schema_repository_tag_target_or_duplicate_key(self):
        data = self.manifest(self.make_archive())
        for field, value in [('schema', True), ('repository', 'someone/strata'),
                             ('tag', 'v1.2.4'), ('source_commit', 'not-a-commit')]:
            with self.subTest(field=field):
                invalid = dict(data, **{field: value})
                self.sign(invalid)
                with self.assertRaises(ValueError):
                    strata.signed_release(self.work, TAG, self.public)
        for bad in (dict(data['artifacts'][0], name='wrong.tar.gz'),
                    dict(data['artifacts'][0], target='unknown'),
                    dict(data['artifacts'][0], size=True)):
            invalid = dict(data, artifacts=[bad, data['artifacts'][1]])
            self.sign(invalid)
            with self.assertRaises(ValueError):
                strata.signed_release(self.work, TAG, self.public)
        self.sign(data, raw=b'{"schema":1,' + json.dumps(data).encode()[1:])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            strata.signed_release(self.work, TAG, self.public)

    def test_unknown_signature_and_duplicate_signatures(self):
        lock = self.candidate()
        with self.assertRaisesRegex(ValueError, 'pinned trusted key'):
            strata.signed_release(self.work, TAG, strata.KEY)
        path = self.work / 'signatures.json'
        envelope = json.loads(path.read_text())
        envelope['signatures'].append(envelope['signatures'][0])
        path.write_text(json.dumps(envelope))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            strata.require_release(self.work, lock, self.public)

    def test_exact_archive_and_no_partial_publish(self):
        lock = self.candidate()
        original = self.archive.read_bytes()
        self.archive.write_bytes(b'x' + original[1:])
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            strata.extract_verified(self.work, lock)
        self.assertFalse((self.work / 'files').exists())
        self.archive.write_bytes(original)
        strata.extract_verified(self.work, lock)
        self.assertEqual(set(p.name for p in (self.work / 'files').iterdir()), set(strata.FILES))
        self.assertEqual((self.work / 'files' / 'strata').read_bytes(), b'abc')
        self.assertEqual((self.work / 'files' / 'SOURCE_COMMIT').read_text().strip(), COMMIT)
        with self.assertRaisesRegex(ValueError, 'destination'):
            strata.extract_verified(self.work, lock)

    def test_unsafe_archive_and_wrong_source_commit(self):
        for fault in ('symlink', 'missing', 'duplicate', 'traversal', 'source'):
            with self.subTest(fault=fault):
                lock = self.candidate(fault)
                with self.assertRaises(ValueError):
                    strata.extract_verified(self.work, lock)
                self.assertFalse((self.work / 'files').exists())

    @unittest.skipIf(os.geteuid() == 0, 'review requires normal user')
    def test_capture_public_review_evidence_without_installing(self):
        lock = self.candidate()
        fixture = self.work / 'review-checkout'
        for directory in ('modules', 'scripts'):
            (fixture / directory).mkdir(parents=True)
        verifier = (ROOT / 'modules/strata_verify.py').read_text().replace(strata.KEY.hex(), self.public.hex())
        (fixture / 'modules/strata_verify.py').write_text(verifier)
        for name in ('common.sh', 'strata.sh'):
            shutil.copy2(ROOT / 'modules' / name, fixture / 'modules' / name)
        shutil.copy2(ROOT / 'scripts/strata-review.sh', fixture / 'scripts/strata-review.sh')
        (self.work / 'upstream-update-keys.json').write_text(json.dumps({'keys': [self.public.hex()]}))
        home = self.work / 'home'
        (home / '.local/bin').mkdir(parents=True)
        installed = home / '.local/bin/strata'
        installed.write_bytes(b'abc')  # deliberately not executable
        bin_dir = self.work / 'bin'
        bin_dir.mkdir()
        curl = bin_dir / 'curl'
        curl.write_text(r"""#!/usr/bin/env bash
set -Eeuo pipefail
url=${@: -3:1}
[[ ${@: -2:1} == -o ]]
case "$url" in
    https://github.com/lgse/strata/releases/download/v1.2.3/strata-update-manifest.json) cp "$FIXTURE/manifest.json" "${@: -1}" ;;
    https://github.com/lgse/strata/releases/download/v1.2.3/strata-update-manifest.signatures.json) cp "$FIXTURE/signatures.json" "${@: -1}" ;;
    https://github.com/lgse/strata/releases/download/v1.2.3/strata-1.2.3-x86_64-unknown-linux-gnu.tar.gz) cp "$FIXTURE/strata-1.2.3-x86_64-unknown-linux-gnu.tar.gz" "${@: -1}" ;;
    https://raw.githubusercontent.com/lgse/strata/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/data/update-keys.json) cp "$FIXTURE/upstream-update-keys.json" "${@: -1}" ;;
    *) exit 9 ;;
esac
""")
        curl.chmod(0o700)
        output = self.work / 'review.zip'
        env = dict(os.environ, HOME=str(home), FIXTURE=str(self.work),
                   PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])
        proc = subprocess.run(['bash', str(fixture / 'scripts/strata-review.sh'), TAG, str(output)],
                              env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(set(archive.namelist()), {'manifest.json', 'signatures.json',
                             'candidate-lock.json', 'upstream-update-keys.json', 'review.json'})
            self.assertEqual(json.loads(archive.read('candidate-lock.json')), lock)
            self.assertIs(json.loads(archive.read('review.json'))['installed_binary_matches'], True)
        self.assertEqual(installed.read_bytes(), b'abc')
        self.assertEqual({str(p.relative_to(home)) for p in home.rglob('*')},
                         {'.local', '.local/bin', '.local/bin/strata'})

    def test_actual_decompression_budget(self):
        lock = self.candidate()
        with patch.object(strata, 'MAX_EXPANDED', 512):
            with self.assertRaisesRegex(ValueError, 'expanded archive'):
                strata.extract_verified(self.work, lock)
        self.assertFalse((self.work / 'files').exists())

    def test_exact_tag_and_no_archive_download_on_mismatched_lock(self):
        lock = self.candidate()
        fixture = self.work / 'checkout'
        (fixture / 'modules').mkdir(parents=True)
        (fixture / 'sources').mkdir()
        verifier = (ROOT / 'modules/strata_verify.py').read_text().replace(strata.KEY.hex(), self.public.hex())
        (fixture / 'modules/strata_verify.py').write_text(verifier)
        for name in ('common.sh', 'strata.sh'):
            shutil.copy2(ROOT / 'modules' / name, fixture / 'modules' / name)
        pin = fixture / 'sources/strata-release.json'
        pin.write_text(json.dumps(lock))
        evidence = fixture / 'sources/strata-release-evidence'
        evidence.mkdir()
        for name in ('manifest.json', 'signatures.json'):
            shutil.copy2(self.work / name, evidence / name)
        command = r'''
set -Eeuo pipefail
ROOT=$1
FIXTURE=$2
source "$ROOT/modules/common.sh"
source "$ROOT/modules/strata.sh"
strata_fetch() {
    printf '%s %s\n' "$1" "$3" >> "$FIXTURE/requests"
    case "$3" in
        https://github.com/lgse/strata/releases/download/v1.2.3/strata-update-manifest.json) cp -- "$FIXTURE/manifest.json" "$4" ;;
        https://github.com/lgse/strata/releases/download/v1.2.3/strata-update-manifest.signatures.json) cp -- "$FIXTURE/signatures.json" "$4" ;;
        https://github.com/lgse/strata/releases/download/v1.2.3/strata-1.2.3-x86_64-unknown-linux-gnu.tar.gz) cp -- "$FIXTURE/strata-1.2.3-x86_64-unknown-linux-gnu.tar.gz" "$4" ;;
        *) return 1 ;;
    esac
}
strata_prepare "$3"
'''
        def run(folder):
            return subprocess.run(['bash', '-c', command, '_', str(fixture), str(self.work), str(folder)],
                                  capture_output=True, text=True, timeout=30)
        success = run(self.work / 'first')
        self.assertEqual(success.returncode, 0, success.stderr)
        requests = (self.work / 'requests').read_text().splitlines()
        self.assertEqual(len(requests), 1)
        self.assertTrue(requests[-1].startswith(str(lock['artifact']['size']) + ' '))
        self.assertTrue(all('/download/v1.2.3/' in req for req in requests))
        (self.work / 'requests').unlink()
        local_env = dict(os.environ, ARCHCRAFTED_STRATA_ARCHIVE=str(self.work / NAME))
        local = subprocess.run(['bash', '-c', command, '_', str(fixture), str(self.work),
                                str(self.work / 'local')], env=local_env,
                               capture_output=True, text=True, timeout=30)
        self.assertEqual(local.returncode, 0, local.stderr)
        self.assertFalse((self.work / 'requests').exists())
        bad = self.work / 'corrupt.tar.gz'
        original = (self.work / NAME).read_bytes()
        bad.write_bytes(b'x' + original[1:])
        local_env['ARCHCRAFTED_STRATA_ARCHIVE'] = str(bad)
        rejected = subprocess.run(['bash', '-c', command, '_', str(fixture), str(self.work),
                                   str(self.work / 'corrupt')], env=local_env,
                                  capture_output=True, text=True, timeout=30)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertFalse((self.work / 'requests').exists())
        self.assertFalse((self.work / 'corrupt/files').exists())
        lock['manifest_sha256'] = 'a' * 64
        pin.write_text(json.dumps(lock))
        failure = run(self.work / 'second')
        self.assertNotEqual(failure.returncode, 0)
        self.assertFalse((self.work / 'requests').exists())
        self.assertFalse((self.work / 'second' / NAME).exists())
        pin.unlink()
        failure = run(self.work / 'third')
        self.assertNotEqual(failure.returncode, 0)
        self.assertFalse((self.work / 'requests').exists())



if __name__ == '__main__':
    unittest.main()
