#!/usr/bin/env python3
"""Exercise both profiles' actual upgrade paths with a mock Pacman on a PTY."""
from pathlib import Path
import tempfile

from fixtures.pty_run import run_pty

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r'''
set -Eeuo pipefail
ROOT=$1 PROFILE=$2 MODE=$3 TMP=$4 MIGRATE=$5 BRAVE=${6:-present}
source "$ROOT/modules/common.sh"
source "$ROOT/modules/manifests.sh"
source "$ROOT/modules/personal-packages.sh"
source "$ROOT/modules/workflow.sh"
source "$ROOT/modules/migrations.sh"
MISSING=${7:-none}
migration_timers() { :; }
migration_desktop() { :; }
LOG_FILE=$TMP/log
trace() { printf '%s\n' "$*" >> "$TMP/trace"; }
workflow_installed_profile() { printf '%s\n' "$PROFILE"; }
security_package_policy() { :; }
validate_manifests() { :; }
workflow_verify_quiet_boot() { :; }
workflow_news_review() { trace news; }
personal_official_targets() { :; }
personal_report() { :; }
greeter_update() { trace greeter; }
aur_prepare_update_snapshot() { :; }
aur_unmanaged_targets() { :; }
aur_update_helper() { trace yay; }
brave_install() { trace brave; }
personal_aur_install() { trace personal-aur; }
workflow_pacdiff_report() { trace pacdiff; }
sleep() { return 1; }
pacman() {
    case "$*" in
        '-Q') printf 'linux 1\nkitty 1\n' ;;
        '-Qq')
            local -a files=("$ROOT"/packages/{base,apps,security,desktop}.txt)
            if [[ $PROFILE == personal ]]; then files+=("$ROOT/profiles/personal/packages/desktop-required.txt"); fi
            package_targets "${files[@]}" | grep -Fxv "$MISSING" ;;
        '-Q -- btop') [[ -f $TMP/upgraded ]] ;;
        '-Q brave-bin') [[ $BRAVE == present ]] ;;
        '-Q -- pacman-contrib') [[ $MIGRATE != yes || -f $TMP/upgraded ]] ;;
        *) return 99 ;;
    esac
}
sudo() {
    case "$*" in
        '-v'|'-k'|'-n -v') return 0 ;;
        '-n pacman -Syu --downloadonly --needed --noconfirm --'*)
            [[ -t 0 && -t 1 && -t 2 ]] || return 98
            trace "download:$*" ;;
        '-n pacman -Su --needed'*|'-n pacman -Syu --needed'*)
            # Native progress and confirmations need live terminal streams.
            [[ -t 0 && -t 1 && -t 2 && " $* " != *' --noconfirm '* ]] || return 99
            trace "upgrade:$*"
            local answer
            printf 'Remove conflicting package? [y/N] '
            IFS= read -r answer || return 1
            [[ $answer == y ]] || return 1
            touch "$TMP/upgraded" ;;
        *) printf 'Unexpected mock sudo call: %s\n' "$*" >&2; return 99 ;;
    esac
}
package_lock
workflow_update "$MODE"
'''

for profile, modes in (
    ("personal", ("routine", "full", "rebuild-greeter")),
    ("vanilla", ("routine", "full")),
):
    for mode in modes:
        for migrate in ("yes", "no"):
            for answer in ("y", "n"):
                with tempfile.TemporaryDirectory() as tmp:
                    result = run_pty(
                        ["bash", "-c", FIXTURE, "fixture", str(ROOT),
                         profile, mode, tmp, migrate],
                        (answer + "\n").encode(),
                    )
                    trace = (Path(tmp) / "trace").read_text().splitlines()
                    details = (profile, mode, migrate, answer, trace, result.stdout)
                    assert result.returncode == (0 if answer == "y" else 1), details
                    assert (Path(tmp) / "upgrade-pending").exists() == (answer == "n"), details
                    if answer == 'n':
                        assert 'Update stopped.' in result.stdout and 'systemctl reboot' not in result.stdout, details
                    else:
                        assert 'No installed package versions changed.' in result.stdout, details
                    assert 'Update log:' in result.stdout, details
                    expected = ["news"]
                    target = " -- pacman-contrib" if migrate == "yes" else ""
                    if profile == "personal":
                        expected.append("download:-n pacman -Syu --downloadonly --needed --noconfirm --" +
                                        (" pacman-contrib" if migrate == "yes" else ""))
                        expected.append("upgrade:-n pacman -Su --needed" + target)
                    else:
                        expected.append("upgrade:-n pacman -Syu --needed --" +
                                        (" pacman-contrib" if migrate == "yes" else ""))
                    if answer == "y":
                        if profile == "personal":
                            expected.append("greeter")
                        expected += ["yay", "brave"]
                        if profile == "personal":
                            expected.append("personal-aur")
                        expected.append("pacdiff")
                    else:
                        assert "Required system upgrade failed" in result.stdout, details
                    assert trace == expected, details
                    assert "Remove conflicting package? [y/N]" in result.stdout, details
                    log = (Path(tmp) / "log").read_text()
                    assert "Pacman command: pacman " in log, details
                    assert f"Pacman exit status: {0 if answer == 'y' else 1}" in log, details
                    assert "Remove conflicting package? [y/N]" not in log, details
for profile in ("vanilla", "personal"):
    with tempfile.TemporaryDirectory() as tmp:
        result = run_pty(["bash", "-c", FIXTURE, "fixture", str(ROOT), profile,
                          "routine", tmp, "no", "missing"], b"y\n")
        trace = (Path(tmp) / "trace").read_text().splitlines()
        assert result.returncode == 0 and 'brave' not in trace, (trace, result.stdout)
        assert 'pacdiff' in trace and 'Skipping Brave' in result.stdout, result.stdout
for profile in ("vanilla", "personal"):
    for decision in ("y", "n"):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_pty(["bash", "-c", FIXTURE, "fixture", str(ROOT), profile,
                              "routine", tmp, "no", "present", "btop"], (decision + "\ny\n").encode())
            trace = (Path(tmp) / "trace").read_text().splitlines()
            upgrades = [line for line in trace if line.startswith('upgrade:')]
            assert result.returncode == 0 and len(upgrades) == 1, (trace, result.stdout)
            assert ('btop' in upgrades[0].split()) == (decision == 'y'), trace
            assert 'Missing official packages' in result.stdout, result.stdout
print("PASS: upgrade prompts, missing packages and decline guards (26 PTY fixtures)")
