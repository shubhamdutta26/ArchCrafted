#!/usr/bin/env python3
"""Exercise real sudo lifecycle and installer phase boundaries using fake sudo."""
import os
from pathlib import Path
import pty
import signal
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r'''
set -Eeuo pipefail
ROOT=$1 TMP=$2 CASE=$3
source "$ROOT/modules/common.sh"
source "$ROOT/modules/apps.sh"
source "$ROOT/modules/aur.sh"
source "$ROOT/modules/personal-packages.sh"
source "$ROOT/modules/workflow.sh"
LOG_FILE=$TMP/log
HOME=$TMP/home
export HOME
unset DISPLAY WAYLAND_DISPLAY
export XDG_SESSION_TYPE=tty
trace() { printf '%s\n' "$*" >> "$TMP/trace"; }
authorized() { [[ -e $TMP/cached ]] || die 'Expected trusted authorization'; }
no_auth() { [[ ! -e $TMP/cached ]] || die 'Cached sudo authorization exposed to AUR'; }
sudo() {
    case "$*" in
        '-v') touch "$TMP/cached"; trace auth ;;
        '-k') trace invalidate; if [[ $CASE == revoke-fail ]]; then return 1; fi; rm -f "$TMP/cached" ;;
        '-n -v')
            # Exercise a refresh that is already running when the keeper is stopped.
            if [[ $CASE == race ]]; then
                # The refresh must be an external foreground process, like sudo.
                bash -c 'touch "$1/refreshing"; sleep 0.15; touch "$1/cached"; echo refresh >> "$1/trace"' _ "$TMP"
            fi ;;
        '-n /usr/bin/python3 -I -B '*|'-n /usr/bin/noctalia-greeter '*) authorized ;;
        *) die "Unexpected privileged command: $*" ;;
    esac
}
yay() {
    no_auth
    [[ -t 0 && -z ${PACMAN_AUTH:-} && $MAKEPKG_CONF == /etc/makepkg.conf ]] || return 81
    [[ $(cat "$XDG_CONFIG_HOME/pacman/makepkg.conf") == 'PACMAN_AUTH=(sudo -k)' ]] || return 82
    [[ " $* " == *' --sudoflags=-k '* && " $* " == *' --diffmenu '* &&
       " $* " == *' --nosudoloop '* && " $* " == *' --confirm '* ]] || return 83
    [[ " $* " != *' --noconfirm '* && " $* " != *' --answerdiff '* ]] || return 84
    trace yay
    # Fake a temporary credential appearing during the transaction; wrapper
    # must invalidate it even if the transaction fails.
    touch "$TMP/cached"
    [[ $CASE != yay-fail ]]
}
pacman() { if [[ $* == '-Q noctalia-greeter' ]]; then printf 'noctalia-greeter 1-1\n'; else return 0; fi; }
security_package_policy() { :; }
validate_manifests() { :; }
personal_official_install() { authorized; trace personal-official; }
personal_pacman() { authorized; trace prerequisites; }
# Use the real personal manifest loop, with one controlled target.
personal_package_dir() { printf '%s\n' "$TMP"; }
aur_ensure_helper() { no_auth; trace personal-aur; }
printf '%s\n' localsend-bin r-air-bin > "$TMP/aur.txt"
personal_report() { :; }
read_reviewed_commit() { printf '%040d\n' 1; }
apps_guard() { :; }
render_hyprland() { printf 'mock hypr\n' > "$3"; }
required_package_stage() {
    if [[ $1 == prepared ]]; then no_auth; else authorized; fi
    trace "packages:$1"
}
command() {
    if [[ $1 == -v ]]; then return 0; fi
    builtin command "$@"
}
strata_prepare() { :; }
strata_install() { no_auth; trace strata; }
strata_configure_portal() { no_auth; trace portal; }
lazyvim_prepare() { no_auth; }
lazyvim_install() { no_auth; trace lazyvim; }
python3() { no_auth; }
brave_install() { no_auth; trace brave; aur_yay_install brave-bin; no_auth; }
workflow_required_packages() { authorized; trace required; }
desktop_install() { authorized; trace desktop; }
greeter_checked_repository_version() { printf '1-1\n'; }
greeter_version_supported() { return 1; }
integration_install() { authorized; trace integration; }
security_install() { authorized; trace security; }
security_configure_fingerprint() { authorized; trace fingerprint; }
mkdir -p "$HOME/.config/hypr"
printf 'mock hypr\n' > "$HOME/.config/hypr/hyprland.lua"
export PACMAN_AUTH='sudo -n'
keeper=''
case "$CASE" in
    standalone-apps)
        apps_install
        no_auth ;;
    standalone-personal)
        personal_packages_standalone
        no_auth ;;
    vanilla|personal)
        sudo_keepalive_start keeper
        workflow_steps "$CASE" keeper
        sudo_keepalive_stop keeper
        sudo_forget
        no_auth ;;
    yay-fail|yay-success|revoke-fail)
        touch "$TMP/cached"
        if aur_yay_install brave-bin; then
            [[ $CASE == yay-success ]] || exit 74
        else
            [[ $CASE != yay-success ]] || exit 75
        fi
        if [[ $CASE != revoke-fail ]]; then no_auth; fi ;;
    startup-race)
        # Delay entry into the timed read. The stop must remain queued even
        # when requested before the worker starts waiting.
        sudo_keepalive_wait() {
            builtin command sleep 0.05
            IFS= read -r -t 30 -u "$1"
        }
        sudo_keepalive_start keeper
        sudo_keepalive_stop keeper
        sudo_forget
        no_auth
        [[ -z $keeper ]] ;;
    immediate-stop)
        # Repeatedly stop the worker immediately; no signal timing can lose
        # the request, and each iteration must release the previous channel.
        for ((i=0; i<50; i++)); do
            sudo_keepalive_start keeper
            sudo_keepalive_stop keeper
            sudo_forget
            no_auth
            [[ -z $keeper ]]
        done ;;
    worker-exited)
        sudo_keepalive_wait() { return 1; }
        sudo_keepalive_start keeper
        builtin command sleep 0.05
        sudo_keepalive_stop keeper
        sudo_forget
        no_auth
        [[ -z $keeper ]] ;;
    race)
        sudo_keepalive_wait() { IFS= read -r -t 0.01 -u "$1"; }
        sudo_keepalive_start keeper
        for ((i=0; i<100; i++)); do
            [[ ! -e $TMP/refreshing ]] || break
            builtin command sleep 0.01
        done
        [[ -e $TMP/refreshing ]] || exit 76
        sudo_keepalive_stop keeper
        sudo_forget
        builtin command sleep 0.2
        no_auth
        [[ -z $keeper ]] ;;
esac
'''

CASES = {
    "standalone-apps": ["packages:standalone", "brave", "yay", "strata", "portal", "lazyvim"],
    "standalone-personal": ["personal-official", "prerequisites", "personal-aur", "yay", "yay"],
    "vanilla": ["required", "desktop", "packages:prepared", "brave", "yay", "strata", "integration", "security", "fingerprint"],
    "personal": ["required", "desktop", "packages:prepared", "brave", "yay", "strata", "personal-official", "personal-aur", "yay", "yay", "integration", "security", "fingerprint"],
    "yay-fail": ["yay"],
    "yay-success": ["yay"],
    "revoke-fail": [],
    "race": ["refresh"],
    "startup-race": [],
    "immediate-stop": [],
    "worker-exited": [],
}

for case, expected in CASES.items():
    with tempfile.TemporaryDirectory() as tmp:
        master, slave = pty.openpty()
        try:
            # Isolate the fixture so a regression cannot leave a background
            # worker holding the output pipe open after a timeout.
            with subprocess.Popen(
                ["bash", "-c", FIXTURE, "fixture", str(ROOT), tmp, case],
                stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, start_new_session=True,
            ) as process:
                try:
                    output, _ = process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    output, _ = process.communicate()
                    raise AssertionError(f"{case}: timed out waiting for fixture: {output}") from None
                result = subprocess.CompletedProcess(process.args, process.returncode, output)
        finally:
            os.close(slave)
            os.close(master)
        trace = (Path(tmp) / "trace").read_text().splitlines()
        detail = (case, result.returncode, trace, result.stdout)
        assert result.returncode == 0, detail
        assert [e for e in trace if e not in ("auth", "invalidate")] == expected, detail
        if case != "revoke-fail":
            assert not (Path(tmp) / "cached").exists(), detail
        if case == "race":
            assert trace.index("refresh") < trace.index("invalidate"), detail
print(f"PASS: trusted-only keepalive, full/standalone install boundaries, AUR auth flags, cleanup and refresh race ({len(CASES)} fixtures)")
