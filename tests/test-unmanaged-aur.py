#!/usr/bin/env python3
"""Read-only AUR discovery, widget results and the extra interactive stage."""
import os
from pathlib import Path
import pty
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r'''
set -Eeuo pipefail
ROOT=$1 PROFILE=$2 MODE=$3 TMP=$4 SCENARIO=$5
source "$ROOT/modules/common.sh"
source "$ROOT/modules/manifests.sh"
source "$ROOT/modules/personal-packages.sh"
source "$ROOT/modules/aur.sh"
source "$ROOT/modules/workflow.sh"
migration_packages() { :; }
migration_timers() { :; }
migration_desktop() { :; }
source "$ROOT/modules/update-check.sh"
LOG_FILE=$TMP/log
trace() { printf '%s\n' "$*" >> "$TMP/trace"; }
workflow_installed_profile() { printf '%s\n' "$PROFILE"; }
security_package_policy() { :; }
validate_manifests() { :; }
workflow_verify_quiet_boot() { :; }
workflow_news_review() { trace news; }
personal_official_install() { trace official; }
greeter_update() { trace greeter; }
aur_prepare_update_snapshot() { AUR_UPDATE_VERSIONS=([brave-bin]=2 [yay-bin]=1); }
aur_update_helper() { [[ ! -e $TMP/authorized ]] || die "cached authorization before helper"; trace helper; }
brave_install() { [[ ! -e $TMP/authorized ]] || die "cached authorization before Brave"; trace brave; }
personal_aur_install() { [[ ! -e $TMP/authorized ]] || die "cached authorization before managed AUR"; trace managed; }
personal_report() { :; }
personal_check_database() { trace db-check; [[ $SCENARIO != bad-db ]] || die 'Database inconsistent'; }
sleep() { return 1; }
pacman() {
    case "$*" in
        '-Q brave-bin'|'-Q -- pacman-contrib') return 0 ;;
        '-Q -- yay-bin') printf 'yay-bin 1\n' ;;
        '-Q -- extra-app') printf 'extra-app 1\n' ;;
        '-Q -- newer-local') printf 'newer-local 3\n' ;;
        '-Q') printf '%s\n' 'brave-bin 1' 'yay-bin 1' 'extra-app 1' 'newer-local 3' 'local-only 1' ;;
        '-Qmq')
            case $SCENARIO in
                inventory-error) printf 'database unavailable\n' >&2; return 1 ;;
                empty) return 1 ;;
                managed-only) printf '%s\n' brave-bin yay-bin noctalia-greeter; return 0 ;;
            esac
            printf '%s\n' brave-bin yay-bin noctalia-greeter extra-app newer-local local-only
            if [[ $PROFILE == personal ]]; then printf '%s\n' localsend-bin; fi ;;
        '-Qq') printf '%s\n' brave-bin yay-bin ;;
        *) printf 'Unexpected pacman: %s\n' "$*" >&2; return 99 ;;
    esac
}
vercmp() { if (( $1 < $2 )); then echo -1; elif (( $1 > $2 )); then echo 1; else echo 0; fi; }
curl() {
    trace rpc
    printf '%s\n' "$@" > "$TMP/rpc-args"
    if [[ $SCENARIO == metadata-error ]]; then return 28; fi
    if [[ $SCENARIO == current ]]; then
        printf '%s\n' '{"version":5,"type":"multiinfo","resultcount":2,"results":[{"Name":"extra-app","Version":"1"},{"Name":"newer-local","Version":"2"}]}'
    else
        printf '%s\n' '{"version":5,"type":"multiinfo","resultcount":2,"results":[{"Name":"extra-app","Version":"2"},{"Name":"newer-local","Version":"2"}]}'
    fi
}
sudo() {
    case "$*" in
        '-v') trace auth; touch "$TMP/authorized" ;;
        '-k') trace invalidate; rm -f "$TMP/authorized" ;;
        '-n -v') [[ -e $TMP/authorized ]] ;;
        '-n pacman -Syu --needed --') trace official ;;
        '-k pacdiff -o --nocolor') [[ ! -e $TMP/authorized ]] || die 'Cached authorization before pacdiff'; trace pacdiff ;;
        *) printf 'Unexpected sudo: %s\n' "$*" >&2; return 99 ;;
    esac
}
yay() {
    trace yay
    [[ ! -e $TMP/authorized && -t 0 && -z ${PACMAN_AUTH:-} ]] || return 99
    [[ $1 == -Sua && $2 == --ignore && -d $XDG_CONFIG_HOME/build ]] || return 99
    printf '%s\n' "$@" > "$TMP/yay-args"
    printf '%s\n' "$XDG_CONFIG_HOME" > "$TMP/yay-config"
    [[ ,$3, == *,noctalia-greeter,* && ,$3, == *,yay,* && ,$3, == *,yay-bin,* && ,$3, == *,brave-bin,* ]] || return 99
    [[ ,$3, != *,extra-app,* ]] || return 99
    if [[ $PROFILE == personal ]]; then [[ ,$3, == *,localsend-bin,* ]] || return 99; fi
    [[ " $* " == *' --diffmenu '* && " $* " != *' --nosudoloop '* && " $* " == *' --confirm '* ]] || return 99
    [[ " $* " != *' --noconfirm '* && " $* " != *' --answerdiff '* && " $* " == *' --sudoflags=-k '* ]] || return 99
    [[ $MAKEPKG_CONF == /etc/makepkg.conf && $(cat "$XDG_CONFIG_HOME/pacman/makepkg.conf") == 'PACMAN_AUTH=(sudo -k)' ]] || return 99
    [[ $SCENARIO != declined && $SCENARIO != bad-db ]] || return 1
}
if [[ $MODE == checker ]]; then
    # Minimal managed fixture for the read-only checker; the actual foreign
    # filtering and RPC/version comparison functions still run.
    aur_managed_targets() { printf '%s\n' brave-bin yay-bin; }
    updater_check aur "$PROFILE"
else
    export PACMAN_AUTH='sudo -n'
    workflow_update "$MODE"
fi
'''


def run_case(profile, mode, scenario):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        master, slave = pty.openpty()
        try:
            result = subprocess.run(
                ["bash", "-c", FIXTURE, "fixture", str(ROOT), profile, mode, tmp, scenario],
                stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=10,
            )
        finally:
            os.close(slave)
            os.close(master)
        trace = (path / "trace").read_text().splitlines() if (path / "trace").exists() else []
        detail = (profile, mode, scenario, trace, result.stdout)
        if mode == "checker":
            assert result.returncode == (1 if scenario in ("metadata-error", "inventory-error") else 0), detail
            assert "auth" not in trace and "yay" not in trace, detail
            if scenario in ("metadata-error", "inventory-error"):
                assert "brave-bin 1 -> 2" not in result.stdout, detail
            if scenario == "updates":
                assert result.stdout.splitlines() == ["brave-bin 1 -> 2", "extra-app 1 -> 2"], detail
            if scenario in ("current", "empty", "managed-only"):
                assert result.stdout.splitlines() == ["brave-bin 1 -> 2"], detail
            return
        expected = 2 if scenario in ("declined", "inventory-error") else 1 if scenario == "bad-db" else 0
        assert result.returncode == expected, detail
        ran = scenario in ("updates", "metadata-error", "declined", "bad-db")
        assert ("yay" in trace) == ran, detail
        if ran:
            assert trace.index("invalidate") < trace.index("yay"), detail
            assert trace.index("brave") < trace.index("yay"), detail
            if profile == "personal":
                assert trace.index("greeter") < trace.index("managed") < trace.index("yay"), detail
            assert not Path((path / "yay-config").read_text().strip()).exists(), detail
            assert ("db-check" in trace) == (scenario in ("declined", "bad-db")), detail
            if scenario != "bad-db":
                assert trace.index("yay") < trace.index("pacdiff"), detail
        if scenario == "bad-db":
            assert "pacdiff" not in trace, detail
        else:
            assert "pacdiff" in trace, detail
        assert not (path / "authorized").exists(), detail
        if scenario in ("managed-only", "empty", "inventory-error"):
            assert "rpc" not in trace, detail
        if scenario == "updates":
            args = (path / "rpc-args").read_text().splitlines()
            assert [x for x in args if x.startswith("arg[]=")] == ["arg[]=extra-app", "arg[]=newer-local", "arg[]=local-only"], detail


for profile, modes in (("vanilla", ("routine", "full")),
                       ("personal", ("routine", "full", "rebuild-greeter"))):
    for mode in modes:
        for scenario in ("updates", "current", "managed-only", "empty", "metadata-error", "inventory-error", "declined", "bad-db"):
            run_case(profile, mode, scenario)
for scenario in ("updates", "current", "managed-only", "empty", "metadata-error", "inventory-error"):
    run_case("vanilla", "checker", scenario)
print("PASS: unmanaged AUR discovery, protected targets, interactive authorization, decline/failure and read-only checker (46 fixtures)")
