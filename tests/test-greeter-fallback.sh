#!/usr/bin/env bash
# Drive the real update workflow on a pseudo-TTY; all privileged/package
# operations are fixtures, including the isolated custom build.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

if [[ ${1:-} != --fixture ]]; then
    python3 - "$0" <<'PY'
import pathlib
import sys
import tempfile

script = str(pathlib.Path(sys.argv[1]).resolve())
sys.path.insert(0, str(pathlib.Path(script).parent))
from fixtures.pty_run import run_pty
cases = {
    'build': (0, True, True),
    'download': (0, True, True),
    'artifact': (0, True, True),
    'wrong-artifact': (0, True, True),
    'already-official': (0, True, True),
    'success': (0, False, True),
    'unsupported': (0, False, True),
    'news-declined': (1, False, False),
    'pacdiff-fail': (0, True, True),
    'pacdiff-pending': (0, True, True),
    'optional-fail': (2, True, True),
    'vanilla': (0, False, True),
    'upgrade-fail': (1, False, False),
    'tools-write': (1, False, False),
    'custom-write': (1, False, False),
    'cleanup-fail': (1, False, False),
    'bad-db': (1, False, False),
    'unrelated-version': (1, False, False),
    'official-write': (1, True, False),
    'wrong-version': (1, True, False),
    'integrity': (1, True, False),
    'interrupted': (130, False, False),
}
for scenario, (status, fallback, continued) in cases.items():
    # Use every public update mode for successful fallback.
    modes = ('routine', 'full', 'rebuild-greeter') if scenario == 'build' else ('routine',)
    for mode in modes:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_pty(['bash', script, '--fixture', scenario, mode, tmp])
            trace = (pathlib.Path(tmp) / 'trace').read_text().splitlines()
            detail = (scenario, mode, result.returncode, trace, result.stdout)
            assert result.returncode == status, detail
            assert ('official-install' in trace) == fallback, detail
            assert ('personal-aur' in trace) == (continued and scenario != 'vanilla'), detail
            assert ('yay' in trace) == continued, detail
            assert ('brave' in trace) == continued, detail
            assert trace[0] == 'news', detail
            assert ('pacdiff' in trace) == continued, detail
            if scenario == 'news-declined':
                assert 'upgrade' not in trace and 'sudo-auth' not in trace, detail
            else:
                assert trace.index('news') < trace.index('sudo-auth') < trace.index('upgrade'), detail
            if continued:
                last_package_stage = 'brave' if scenario == 'vanilla' else 'personal-aur'
                assert trace.index(last_package_stage) < trace.index('pacdiff'), detail
            if scenario == 'pacdiff-fail':
                assert 'Could not check pending package configuration files' in result.stdout, detail
            if scenario == 'pacdiff-pending':
                assert '/etc/example.conf.pacnew' in result.stdout, detail
            if fallback:
                assert trace.index('upgrade') < trace.index('official-install'), detail
                assert trace.index('db-check') < trace.index('official-install'), detail
                assert not (pathlib.Path(tmp) / 'fingerprint').exists(), detail
                if 'build' in trace:
                    assert trace.index('cleanup') < trace.index('official-install'), detail
                if continued:
                    assert trace.index('official-install') < trace.index('yay'), detail
                    assert trace.count('db-check') == 2, detail
                    assert 'Official greeter 1.7.3-1 restored' in result.stdout, detail
            if scenario not in ('success', 'custom-write'):
                assert 'custom-install' not in trace, detail
print('PASS: failed greeter rebuild recovery, AUR continuation, all update modes and fatal guards')
PY
    exit 0
fi

SCENARIO=$2
UPDATE_MODE=$3
TMP=$4
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"
# shellcheck source=modules/greeter.sh
source "$ROOT/modules/greeter.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
LOG_FILE="$TMP/log"
GREETER_FINGERPRINT_FILE="$TMP/fingerprint"
touch "$LOG_FILE" "$GREETER_FINGERPRINT_FILE" "$TMP/trace"
printf '%s\n' "$GREETER_CUSTOM_VERSION" > "$TMP/installed"
if [[ $SCENARIO == already-official ]]; then printf '%s\n' "$GREETER_BASE_VERSION" > "$TMP/installed"; fi
if [[ $SCENARIO == unrelated-version ]]; then printf '%s\n' '1.7.3-1.1' > "$TMP/installed"; fi
event() { printf '%s\n' "$*" >> "$TMP/trace"; }

# shellcheck disable=SC2317,SC2329
workflow_installed_profile() {
    if [[ $SCENARIO == vanilla ]]; then printf '%s\n' vanilla; else printf '%s\n' personal; fi
}
security_package_policy() { :; }
validate_manifests() { :; }
personal_official_install() { event upgrade; [[ $SCENARIO != upgrade-fail ]]; }
personal_official_download() { event tools-download; [[ $SCENARIO != download ]]; }
personal_check_database() { event db-check; [[ $SCENARIO != bad-db ]] || die 'Database inconsistent'; }
aur_prepare_update_snapshot() { :; }
aur_unmanaged_targets() { :; }
aur_update_helper() { event yay; }
brave_install() { event brave; }
personal_aur_install() {
    event personal-aur
    if [[ $SCENARIO == optional-fail ]]; then personal_failure fixture 'mock failure'; fi
}
personal_report() { :; }
workflow_news_review() { event news; [[ $SCENARIO != news-declined ]]; }
sleep() { return 1; } # No real background sudo keepalive.
greeter_repository_version() {
    if [[ $SCENARIO == unsupported ]]; then printf '1.7.4-1\n'; else printf '%s\n' "$GREETER_BASE_VERSION"; fi
}
greeter_build_inputs() { return 1; } # Force the real rebuild decision.
vercmp() { printf '1\n'; }
# shellcheck disable=SC2032
pacman() {
    case "$*" in
        '-Q brave-bin'|'-Q -- pacman-contrib') return 0 ;;
        '-Q noctalia-greeter') printf 'noctalia-greeter %s\n' "$(cat "$TMP/installed")" ;;
        *) return 99 ;;
    esac
}
sudo() {
    # Real package writes must keep all terminal streams, unlike the isolated
    # build itself (which remains logged).
    if [[ $* == '-n pacman -S'* || $* == '-n pacman -U'* ]]; then
        [[ -t 0 && -t 1 && -t 2 ]] || die 'Pacman lost its terminal.'
    fi
    case "$*" in
        '-v') event sudo-auth ;;
        '-k'|'-n -v') return 0 ;;
        '-n pacman -Syu --needed --') event upgrade ;;
        '-k pacdiff -o --nocolor')
            event pacdiff
            case $SCENARIO in
                pacdiff-fail) return 1 ;;
                pacdiff-pending) printf '/etc/example.conf.pacnew\n' ;;
            esac ;;
        '-n rm -f -- '"$GREETER_FINGERPRINT_FILE") rm -f -- "$GREETER_FINGERPRINT_FILE" ;;
        '-n pacman -S --needed --noconfirm -- base-devel git '*) event tools-write; [[ $SCENARIO != tools-write ]] ;;
        '-n test ! -e /var/lib/adgreeter-'*|'-n test ! -L /var/lib/adgreeter-'*) return 0 ;;
        '-n test -f /var/lib/adgreeter-'*) [[ $SCENARIO != artifact ]] ;;
        '-n useradd --system '*|'-n install -d '*|'-n install -o root '*|'-n systemctl stop adgreeter-'*|'-n rm -rf -- /var/lib/adgreeter-'*) return 0 ;;
        '-n userdel adgreeter-'*) event cleanup; [[ $SCENARIO != cleanup-fail ]] ;;
        '-n systemd-run --unit=adgreeter-'*)
            event build
            case $SCENARIO in
                artifact|wrong-artifact|success|custom-write) return 0 ;;
                interrupted) return 130 ;;
                *) return 7 ;;
            esac ;;
        '-n pacman -Qp -- /var/lib/adgreeter-'*)
            if [[ $SCENARIO == wrong-artifact ]]; then printf 'unexpected 0-1\n'; else printf 'noctalia-greeter %s\n' "$GREETER_CUSTOM_VERSION"; fi ;;
        '-n pacman -U --noconfirm -- /var/lib/adgreeter-'*)
            event custom-install
            [[ $SCENARIO != custom-write ]] || return 1
            printf '%s\n' "$GREETER_CUSTOM_VERSION" > "$TMP/installed" ;;
        '-n pacman -S --noconfirm -- noctalia-greeter')
            event official-install
            [[ $SCENARIO != official-write ]] || return 1
            if [[ $SCENARIO != wrong-version ]]; then printf '%s\n' "$GREETER_BASE_VERSION" > "$TMP/installed"; fi ;;
        '-n env LC_ALL=C pacman -Qkk -- noctalia-greeter')
            if [[ $SCENARIO == integrity ]]; then
                printf 'noctalia-greeter: 33 total files, 1 altered files\n'
            else
                printf 'noctalia-greeter: 33 total files, 0 altered files\n'
            fi ;;
        *) printf 'Unexpected privileged call: %s\n' "$*" >&2; return 99 ;;
    esac
}
workflow_update "$UPDATE_MODE"
