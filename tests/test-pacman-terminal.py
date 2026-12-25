#!/usr/bin/env python3
"""Regression coverage for native terminal output and transaction status logs."""
from pathlib import Path
import tempfile

from fixtures.pty_run import run_pty

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r'''
set -Eeuo pipefail
ROOT=$1 TMP=$2 CASE=$3
source "$ROOT/modules/common.sh"
source "$ROOT/modules/manifests.sh"
source "$ROOT/modules/personal-packages.sh"
source "$ROOT/modules/workflow.sh"
LOG_FILE=$TMP/log
command() {
    if [[ $* == '-v nft' ]]; then return 1; fi
    builtin command "$@"
}
hardware_packages() { printf '%s\n' mesa; }
pacman() { [[ $* == '-Q -- '* ]]; }
personal_official_targets() { printf '%s\n' kitty; }
personal_pending_official() { printf '%s\n' kitty; }
sudo() {
    [[ $1 == -n && $2 == pacman && -t 0 && -t 1 && -t 2 ]] || return 99
    printf '%s\n' "$3" >> "$TMP/calls"
    printf 'native progress on stdout\n'
    printf 'native warning on stderr\n' >&2
    if [[ $CASE == direct-failure || ($CASE == combined-write-fail && $3 == -Su) ]]; then
        return 19
    fi
    return 0
}
case "$CASE" in
    direct-success|direct-failure) package_pacman -S --needed -- kitty ;;
    without-log) LOG_FILE=''; package_pacman -S --needed -- kitty ;;
    log-failure) LOG_FILE=$TMP; package_pacman -S --needed -- kitty ;;
    combined|combined-write-fail) workflow_required_packages personal ;;
    standalone) required_package_stage standalone "$ROOT/packages/base.txt" ;;
    personal-optional) personal_official_install update ;;
esac
'''

CASES = {
    "direct-success": (0, ["-S"]),
    "direct-failure": (19, ["-S"]),
    "without-log": (0, ["-S"]),
    "log-failure": (0, ["-S"]),
    "combined": (0, ["-Syu", "-Su"]),
    "combined-write-fail": (1, ["-Syu", "-Su"]),
    "standalone": (0, ["-Syu"]),
    "personal-optional": (0, ["-Syu", "-Su", "-S", "-S"]),
}
for case, (expected_status, calls) in CASES.items():
    with tempfile.TemporaryDirectory() as tmp:
        result = run_pty(["bash", "-c", FIXTURE, "fixture", str(ROOT), tmp, case])
        path = Path(tmp)
        detail = (case, result.returncode, result.stdout)
        assert result.returncode == expected_status, detail
        assert (path / "calls").read_text().splitlines() == calls, detail
        assert result.stdout.count("native progress on stdout") == len(calls), detail
        assert result.stdout.count("native warning on stderr") == len(calls), detail
        if case in ("without-log", "log-failure"):
            assert not (path / "log").exists(), detail
            if case == "log-failure":
                assert "Could not record Pacman result" in result.stdout, detail
            continue
        log = (path / "log").read_text()
        assert log.count("Pacman command: pacman ") == len(calls), detail
        assert log.count("Pacman exit status: ") == len(calls), detail
        assert "native progress" not in log and "native warning" not in log, detail
        assert f"Pacman exit status: {19 if expected_status else 0}" in log, detail

print(f"PASS: Pacman terminal streams, transaction summaries, status and failure handling ({len(CASES)} fixtures)")
