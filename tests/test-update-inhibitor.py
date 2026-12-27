#!/usr/bin/env python3
"""Offline CLI routing fixtures: no logind, sudo, Pacman or real package writes."""
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.geteuid() == 0, 'The updater requires an ordinary user')
class UpdateInhibitor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='archcrafted-inhibitor-')
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.repo = self.work / 'checkout with spaces'
        self.repo.mkdir()
        self.bin = self.work / 'bin'
        self.bin.mkdir()
        self.trace = self.work / 'trace'
        self.lock = self.work / 'lock'
        self.env = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}',
                        FIXTURE_TRACE=str(self.trace), FIXTURE_LOCK=str(self.lock),
                        FIXTURE_RESULT='0', FIXTURE_DENY='0')
        for name in ('install.sh', 'VERSION'):
            shutil.copy2(ROOT / name, self.repo / name)
        (self.repo / 'scripts').mkdir()
        shutil.copy2(ROOT / 'scripts/archcrafted-update.sh',
                     self.repo / 'scripts/archcrafted-update.sh')
        self.launcher = self.work / 'archcrafted-update'
        self.launcher.symlink_to(self.repo / 'scripts/archcrafted-update.sh')
        (self.repo / 'modules').mkdir()
        # Exercise the real argument parser and entry points with all package
        # operations replaced by harmless fixtures.
        for module in (ROOT / 'modules').glob('*.sh'):
            (self.repo / 'modules' / module.name).touch()
        (self.repo / 'modules/common.sh').write_text('''
die() { printf '%s\\n' "$*" >&2; exit 1; }
log() { printf '%s\\n' "$*"; }
init_log() { LOG_FILE=/dev/null; }
package_lock() { :; }
apps_refresh_package_browser() { :; }
''')
        (self.repo / 'modules/manifests.sh').write_text('''
validate_manifests() { :; }
personal_package_dir() { printf '%s\\n' /unused; }
''')
        (self.repo / 'modules/preflight.sh').write_text('''
preflight() { printf 'preflight\\n' >> "$FIXTURE_TRACE"; }
''')
        (self.repo / 'modules/workflow.sh').write_text('''
workflow_update() {
    [[ -f $FIXTURE_LOCK && -t 0 ]] || return 91
    printf 'workflow:%s\\n' "$1" >> "$FIXTURE_TRACE"
    return "$FIXTURE_RESULT"
}
''')
        inhibitor = self.bin / 'systemd-inhibit'
        inhibitor.write_text('''#!/bin/bash
set -eu
[[ $1 == --what=idle:sleep && $2 == --mode=block &&
   $3 == --who=ArchCrafted && $4 == '--why=ArchCrafted update' ]] || exit 92
shift 4
printf 'request\\n' >> "$FIXTURE_TRACE"
if [[ $FIXTURE_DENY == 1 ]]; then
    printf 'Inhibitor denied (fixture)\\n' >&2
    exit 1
fi
[[ ! -e $FIXTURE_LOCK ]] || exit 93
: > "$FIXTURE_LOCK"
printf 'acquired\\n' >> "$FIXTURE_TRACE"
trap 'rm -f "$FIXTURE_LOCK"; printf "released\\n" >> "$FIXTURE_TRACE"' EXIT
"$@"
''')
        inhibitor.chmod(0o755)

    def run_cli(self, args, *, interactive=True, **env_overrides):
        env = dict(self.env, **env_overrides)
        if not interactive:
            return subprocess.run(args, cwd=self.work, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, timeout=10)
        master, slave = pty.openpty()
        try:
            return subprocess.run(args, cwd=self.work, env=env, stdin=slave,
                                  capture_output=True, text=True, timeout=10)
        finally:
            os.close(slave)
            os.close(master)

    def direct(self, *args):
        return ['bash', str(self.repo / 'install.sh'), *args]

    def events(self):
        return self.trace.read_text().splitlines() if self.trace.exists() else []

    def assert_protected(self, mode):
        self.assertEqual(self.events(),
                         ['request', 'acquired', 'preflight', f'workflow:{mode}', 'released'])
        self.assertFalse(self.lock.exists())

    def test_direct_and_symlinked_launcher_all_modes(self):
        for option, mode in (([], 'routine'), (['--full'], 'full'),
                             (['--rebuild-greeter'], 'rebuild-greeter'),
                             (['--community-plugins'], 'community-plugins')):
            for args in (self.direct('--update', *option), [str(self.launcher), *option]):
                with self.subTest(mode=mode, args=args):
                    self.trace.unlink(missing_ok=True)
                    result = self.run_cli(args)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assert_protected(mode)

    def test_workflow_failure_preserves_status_and_releases(self):
        for status in (1, 2, 130, 143):
            with self.subTest(status=status):
                self.trace.unlink(missing_ok=True)
                result = self.run_cli([str(self.launcher)], FIXTURE_RESULT=str(status))
                self.assertEqual(result.returncode, status, result.stderr)
                self.assert_protected('routine')

    def test_inhibitor_denial_never_runs_preflight_or_workflow(self):
        for args in (self.direct('--update'), [str(self.launcher)]):
            with self.subTest(args=args):
                self.trace.unlink(missing_ok=True)
                result = self.run_cli(args, FIXTURE_DENY='1')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn('Inhibitor denied', result.stderr)
                self.assertEqual(self.events(), ['request'])
                self.assertFalse(self.lock.exists())

    def test_missing_inhibitor_fails_closed(self):
        minimal = self.work / 'minimal-path'
        minimal.mkdir()
        for tool in ('bash', 'dirname', 'realpath'):
            (minimal / tool).symlink_to(shutil.which(tool))
        for args in (self.direct('--update'), [str(self.launcher)]):
            with self.subTest(args=args):
                result = self.run_cli(args, PATH=str(minimal))
                self.assertEqual(result.returncode, 1)
                self.assertIn('systemd-inhibit is required', result.stderr)
                self.assertEqual(self.events(), [])

    def test_noninteractive_update_rejected_without_lock(self):
        for args in (self.direct('--update'), [str(self.launcher)]):
            with self.subTest(args=args):
                result = self.run_cli(args, interactive=False)
                self.assertEqual(result.returncode, 1)
                self.assertIn('interactive terminal', result.stderr)
                self.assertEqual(self.events(), [])

    def test_help_invalid_and_check_do_not_inhibit(self):
        for args, status in ((self.direct('--help'), 0),
                             ([str(self.launcher), '--help'], 0),
                             (self.direct('--update', '--bad'), 1),
                             ([str(self.launcher), '--bad'], 1)):
            with self.subTest(args=args):
                result = self.run_cli(args, interactive=False)
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertEqual(self.events(), [])
        result = self.run_cli(self.direct('--check'), interactive=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.events(), ['preflight'])


if __name__ == '__main__':
    unittest.main()
