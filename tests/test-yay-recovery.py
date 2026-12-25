#!/usr/bin/env python3
"""Exercise actual recovery/bootstrap routing without running a real build."""
import os
from pathlib import Path
import pty
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r'''
set -Eeuo pipefail
ROOT=$1 TMP=$2 SCENARIO=$3
source "$ROOT/modules/common.sh"
source "$ROOT/modules/aur.sh"
source "$ROOT/modules/personal-packages.sh"
LOG_FILE=$TMP/log
trace() { printf '%s\n' "$*" >> "$TMP/trace"; }
sudo() { [[ $* == -k ]] && rm -f "$TMP/authorized"; }
state() { cat "$TMP/state"; }
health() { cat "$TMP/health"; }
pacman() {
    case "$*" in
        '-Q -- yay-bin') [[ $(state) == yay-bin || $(state) == both ]] ;;
        '-Q -- yay') [[ $(state) == yay || $(state) == both ]] ;;
        *) printf 'Unexpected pacman call: %s\n' "$*" >&2; return 99 ;;
    esac
}
command() {
    if [[ $* == '-v yay' ]]; then
        [[ $(state) != absent || $SCENARIO == unmanaged ]]
    else
        builtin command "$@"
    fi
}
yay() { [[ $* == --version && $(health) == good ]]; }
# The real helper recovery invokes this guard before and after repair.
personal_check_database() {
    trace db
    [[ $SCENARIO != bad-db-before ]] || die 'Mock package database inconsistent.'
    if [[ $SCENARIO == bad-db-after && $(state) == yay ]]; then
        die 'Mock package database inconsistent after repair.'
    fi
}
git() {
    case "$*" in
        'clone --depth 1 -- https://aur.archlinux.org/yay.git '*)
            trace clone-source; mkdir -p "${!#}"; printf '%s\n' "${!#}" > "$TMP/clone" ;;
        'clone --depth 1 -- https://aur.archlinux.org/yay-bin.git '*)
            trace clone-binary; mkdir -p "${!#}"; printf '%s\n' "${!#}" > "$TMP/clone" ;;
        'rev-parse HEAD') printf '%040d\n' 1 ;;
        'ls-tree -r --name-only HEAD') printf '%s\n' .SRCINFO PKGBUILD ;;
        'show HEAD:PKGBUILD') trace review; printf 'pkgname=yay\nmock recipe for review\n' ;;
        *) return 99 ;;
    esac
}
makepkg() {
    [[ ! -e $TMP/authorized && -z ${PACMAN_AUTH:-} ]] || return 90
    trace "makepkg:$*"
    printf '%s\n' "$XDG_CONFIG_HOME" > "$TMP/config"
    [[ $MAKEPKG_CONF == /etc/makepkg.conf ]] || return 90
    [[ $(cat "$XDG_CONFIG_HOME/pacman/makepkg.conf") == 'PACMAN_AUTH=(sudo -k)' ]] || return 90
    case "$*" in
        '--syncdeps --install --needed')
            printf yay-bin > "$TMP/state" ;;
        '--syncdeps --install --force')
            if [[ $SCENARIO == build-fail ]]; then return 14; fi
            if [[ $SCENARIO == both-packages ]]; then printf both > "$TMP/state";
            else printf yay > "$TMP/state"; fi ;;
        *) return 91 ;;
    esac
    if [[ $SCENARIO == unusable-after ]]; then printf bad > "$TMP/health";
    else printf good > "$TMP/health"; fi
}
aur_install_target() {
    trace "self-update:$1"
    if [[ $SCENARIO == self-update-fail ]]; then return 1; fi
    if [[ $SCENARIO == self-update-breaks ]]; then printf bad > "$TMP/health"; fi
}
export PACMAN_AUTH="sudo -n"
aur_update_helper
trace continue
'''

# name, starting package, healthy, answer, expected result, expected trace
REPAIR = ["db", "clone-source", "review", "makepkg:--syncdeps --install --force", "db"]
CASES = [
    ("healthy-binary", "yay-bin", True, "", 0, ["self-update:yay-bin", "continue"]),
    ("healthy-source", "yay", True, "", 0, ["self-update:yay", "continue"]),
    ("fresh", "absent", False, "y", 0, ["clone-binary", "review", "makepkg:--syncdeps --install --needed", "continue"]),
    ("fresh-declined", "absent", False, "n", 1, ["clone-binary", "review"]),
    ("unmanaged", "absent", False, "", 1, []),
    ("broken-binary", "yay-bin", False, "y", 0, REPAIR + ["continue"]),
    ("broken-source", "yay", False, "y", 0, REPAIR + ["continue"]),
    ("declined", "yay-bin", False, "n", 1, ["db", "clone-source", "review", "db"]),
    ("build-fail", "yay-bin", False, "y", 1, REPAIR),
    ("unusable-after", "yay-bin", False, "y", 1, REPAIR),
    ("both-packages", "yay-bin", False, "y", 1, REPAIR),
    ("bad-db-before", "yay-bin", False, "y", 1, ["db"]),
    ("bad-db-after", "yay-bin", False, "y", 1, REPAIR),
    ("self-update-breaks", "yay-bin", True, "y", 0, ["self-update:yay-bin"] + REPAIR + ["continue"]),
    ("self-update-fail", "yay-bin", True, "", 1, ["self-update:yay-bin"]),
    ("noninteractive", "yay-bin", False, "", 1, ["db", "db"]),
]

for name, package, healthy, answer, code, expected in CASES:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "authorized").touch()
        (path / "state").write_text(package)
        (path / "health").write_text("good" if healthy else "bad")
        args = ["bash", "-c", FIXTURE, "fixture", str(ROOT), tmp, name]
        if name == "noninteractive":
            result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, timeout=10)
        else:
            master, slave = pty.openpty()
            try:
                if answer:
                    os.write(master, (answer + "\n").encode())
                result = subprocess.run(args, stdin=slave, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, timeout=10)
            finally:
                os.close(slave)
                os.close(master)
        trace = (path / "trace").read_text().splitlines() if (path / "trace").exists() else []
        detail = (name, result.returncode, trace, result.stdout)
        assert (result.returncode, trace) == (code, expected), detail
        if "clone-source" in trace:
            assert "mock recipe for review" in result.stdout, detail
            assert "[y/N]" in result.stdout, detail
        if code == 0 and "clone-source" in trace:
            assert (path / "state").read_text() == "yay", detail
            assert (path / "health").read_text() == "good", detail
        if name in ("declined", "build-fail", "noninteractive", "bad-db-before"):
            assert (path / "state").read_text() == package, detail
        if (path / "clone").exists():
            assert not (path / "authorized").exists(), detail
            assert not Path((path / "clone").read_text().strip()).parent.exists(), detail
        if (path / "config").exists():
            assert not Path((path / "config").read_text().strip()).exists(), detail
print(f"PASS: Yay source recovery, review, forced reinstall, verification and fail-closed behavior ({len(CASES)} fixtures)")
