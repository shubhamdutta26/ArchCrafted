#!/usr/bin/env bash
# Offline update journal/concurrency tests; all package and service operations are mocked.
# shellcheck disable=SC2329,SC2317
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/update-state.sh
source "$ROOT/modules/update-state.sh"

# Check real flock exclusion, release on descriptor close, and refusal of symlinks.
mkdir "$TMP/locking"
LOG_FILE="$TMP/locking/check.log"
(
    package_workflow_lock
    # Independent open file description, independent of the inherited holder.
    if (exec {PACKAGE_WORKFLOW_FD}>&-; package_workflow_lock) > "$TMP/blocked" 2>&1; then exit 1; fi
    grep -Fq 'Another ArchCrafted package workflow is active' "$TMP/blocked"
)
[[ -f $TMP/locking/package-workflow.lock ]]
(package_workflow_lock)
mkdir "$TMP/unsafe"
LOG_FILE="$TMP/unsafe/check.log"
ln -s "$TMP/locking/package-workflow.lock" "$TMP/unsafe/package-workflow.lock"
if (package_workflow_lock) > "$TMP/rejected" 2>&1; then exit 1; fi
grep -Fq 'Unsafe package workflow lock path' "$TMP/rejected"

# --status is read-only even before the first update.
XDG_STATE_HOME="$TMP/empty" bash "$ROOT/scripts/archcrafted-update.sh" --status > "$TMP/empty-status"
grep -Fq 'No recorded ArchCrafted update yet' "$TMP/empty-status"
[[ ! -e $TMP/empty ]]
cat > "$TMP/fixture.sh" <<'FIXTURE'
set -Eeuo pipefail
umask 077
ROOT=$1
state=$2
scenario=$3
profile=$4
mkdir -p "$state/install.lock" "$state/install.test"
printf '%s\n' "$state/install.test" > "$state/install.lock/run"
printf '%s\n' "$profile" > "$state/install.test/desktop-profile"
touch "$state/install.test/complete"
source "$ROOT/modules/common.sh"
source "$ROOT/modules/workflow.sh"
source "$ROOT/modules/update-state.sh"
source "$ROOT/modules/personal-packages.sh"
LOG_FILE="$state/check.log"
package_workflow_lock
workflow_update_terminal() { :; }
sudo() { :; }
sudo_keepalive() { :; }
security_package_policy() { :; }
validate_manifests() { :; }
pacman() {
    case "$*" in
        -Q)
            if [[ -f $state/changed ]]; then printf 'linux 2-1\n'; else printf 'linux 1-1\n'; fi
            printf 'brave-bin 1-1\n' ;;
        -Dk) printf 'database consistent\n' ;;
        -Qqe) printf 'linux\nbrave-bin\n' ;;
        -Q\ *) return 0 ;;
        *) return 99 ;;
    esac
}
systemctl() { [[ $* == *--user* ]] && printf 'fixture.service loaded failed failed Fixture\n'; return 0; }
pacdiff() { [[ $* == -o ]] || return 99; printf '/etc/example.conf.pacnew\n'; }
# command -v pacdiff must see a shell function in this fixture.
personal_upgrade_download() {
    printf 'download\n' >> "$state/calls"
    [[ $scenario != download ]]
}
personal_upgrade_apply() {
    printf 'write\n' >> "$state/calls"
    if [[ $scenario == interrupt ]]; then kill -TERM "$BASHPID"; fi
    touch "$state/changed"
    [[ $scenario != write ]] || return 2
}
personal_optional_official_install() { printf 'optional-official\n' >> "$state/calls"; }
greeter_install_custom() {
    printf 'greeter\n' >> "$state/calls"
    if [[ $scenario == greeter ]]; then printf 'isolated-build\n' > "$UPDATE_RUN/greeter-stage.txt"; return 1; fi
    printf 'custom-unchanged\n' > "$UPDATE_RUN/greeter-stage.txt"
}
aur_prepare_update_snapshot() { printf 'metadata\n' >> "$state/calls"; }
aur_validate_rebuild_target() { [[ $1 == vanilla && $2 == brave-bin ]]; }
aur_rebuild_allowed() { [[ $1 == brave-bin && $scenario != rebuild-unknown ]]; }
aur_update_helper() { printf 'yay\n' >> "$state/calls"; [[ $scenario != yay ]]; }
brave_install() {
    [[ $1 == update ]] || return 1
    printf 'brave\n' >> "$state/calls"
    if [[ $scenario == rebuild ]]; then [[ ${AUR_REBUILD_TARGET:-} == brave-bin ]] || return 1; fi
    if [[ $scenario == drift ]]; then printf "different\n" > "$UPDATE_RUN/brave-policy.txt"; fi
    [[ $scenario != brave ]]
}
personal_aur_install() {
    printf 'optional-aur\n' >> "$state/calls"
    if [[ $scenario == optional ]]; then personal_failure localsend-bin 'fixture refusal'; fi
}
case "$scenario" in
    rebuild|rebuild-unknown) workflow_update rebuild-aur brave-bin ;;
    rebuild-rejected) workflow_update rebuild-aur unknown ;;
    *) workflow_update routine ;;
esac
FIXTURE
for scenario in success download write greeter yay brave optional drift interrupt; do
    state="$TMP/$scenario"
    profile=personal
    if [[ $scenario == success || $scenario == download || $scenario == write || $scenario == interrupt ]]; then profile=vanilla; fi
    code=0
    bash "$TMP/fixture.sh" "$ROOT" "$state" "$scenario" "$profile" > "$TMP/$scenario.out" 2>&1 || code=$?
    record=$(update_latest_run "$state")
    [[ -s $record/start.utc && -s $record/end.utc && -s $record/stages.tsv && -s $record/before.packages.txt && -s $record/after.packages.txt ]]
    [[ -s $record/exit-code && $(cat "$record/exit-code") == "$code" ]]
    [[ $(cat "$record/log-path") == "$state/check.log" ]]
    case "$scenario" in
        success)
            [[ $code == 0 && $(cat "$record/status") == complete ]]
            grep -Fq $'official-upgrade\tcomplete\t0' "$record/stages.tsv"
            grep -Fq $'brave\tcomplete\t0' "$record/stages.tsv"
            grep -Fq 'linux 1-1 -> 2-1' "$record/reboot-candidates.txt"
            grep -Fq '/etc/example.conf.pacnew' "$record/pacdiff.txt"
            grep -Fq 'fixture.service' "$record/failed-user-units.txt"
            [[ -s $record/package-changes.diff ]] ;;
        drift)
            [[ $code == 0 && $(cat "$record/status") == complete ]]
            grep -Fq $'brave\tcomplete\t0' "$record/stages.tsv"
            grep -Fq $'optional-aur\tcomplete\t0' "$record/stages.tsv"
            [[ $(cat "$record/brave-policy.txt") == different ]] ;;
        download)
            [[ $code == 1 && $(cat "$record/status") == failed ]]
            grep -Fq $'official-download\tfailed\t1' "$record/stages.tsv"
            [[ $(cat "$state/calls") == download && ! -s $record/package-changes.diff ]] ;;
        write)
            [[ $code == 1 && $(cat "$record/status") == failed ]]
            grep -Fq $'official-upgrade\tfailed\t2' "$record/stages.tsv"
            [[ $(cat "$state/calls") == $'download\nwrite' && -s $record/package-changes.diff ]]
            grep -Fq 'database consistent' "$record/database-check.txt" ;;
        greeter|yay|brave)
            [[ $code == 1 && $(cat "$record/status") == failed ]]
            phase=$scenario
            if [[ $phase == yay ]]; then phase=yay-helper; fi
            grep -Fq "$phase"$'\tfailed\t1' "$record/stages.tsv"
            grep -Fq $'official-upgrade\tcomplete\t0' "$record/stages.tsv"
            [[ $(tail -1 "$state/calls") == "$scenario" ]] ;;
        optional)
            [[ $code == 2 && $(cat "$record/status") == optional-failures ]]
            grep -Fq 'localsend-bin: fixture refusal' "$record/optional-failures.txt" ;;
        interrupt)
            [[ $code == 143 && $(cat "$record/status") == interrupted ]]
            grep -Fq $'official-upgrade\tinterrupted\t143' "$record/stages.tsv" ;;
    esac
    # Lock file survives but kernel lock is released after completion/failure.
    LOG_FILE="$state/check.log"
    (package_workflow_lock)
    update_status "$state" > "$TMP/status.out"
    grep -Fq "Latest update: $(cat "$record/status")" "$TMP/status.out"
    if [[ $scenario == greeter ]]; then
        grep -Fq 'Greeter checkpoint: isolated-build' "$TMP/status.out"
        grep -Fq 'Greeter not verified' "$TMP/status.out"
        grep -Fq 'Keep your current session open' "$state/check.log"
    fi
    if [[ $scenario == drift ]]; then grep -Fq 'Brave managed policy: different' "$TMP/status.out"; fi
done
# The explicitly selected target is journaled; unsupported target rejection
# occurs before an update record or package transaction is created.
for scenario in rebuild rebuild-unknown rebuild-rejected; do
    state="$TMP/$scenario"
    code=0
    bash "$TMP/fixture.sh" "$ROOT" "$state" "$scenario" vanilla > "$TMP/$scenario.out" 2>&1 || code=$?
    if [[ $scenario == rebuild-rejected ]]; then
        [[ $code == 1 && ! -e $state/update.latest && ! -e $state/calls ]]
        continue
    fi
    record=$(update_latest_run "$state")
    [[ $(cat "$record/mode") == rebuild-aur:brave-bin ]]
    if [[ $scenario == rebuild ]]; then
        [[ $code == 0 && $(cat "$record/status") == complete ]]
    else
        [[ $code == 1 && $(cat "$record/status") == failed ]]
        grep -Fq $'aur-metadata\tfailed\t1' "$record/stages.tsv"
        [[ $(tail -1 "$state/calls") == metadata ]]
    fi
done
# A failed/interrupted previous record requires explicit review confirmation.
state="$TMP/write"
before=$(update_latest_run "$state")
if bash "$TMP/fixture.sh" "$ROOT" "$state" success vanilla <<< no > "$TMP/retry-no" 2>&1; then exit 1; fi
[[ $(update_latest_run "$state") == "$before" ]]
grep -Fq 'Update retry not confirmed' "$TMP/retry-no"
bash "$TMP/fixture.sh" "$ROOT" "$state" success vanilla <<< retry > "$TMP/retry-yes" 2>&1
after=$(update_latest_run "$state")
[[ $after != "$before" && $(cat "$after/status") == complete && $(cat "$before/status") == failed ]]
# Simulate a process killed before its finalizer ran: status remains running.
printf 'running\n' > "$after/status"
if bash "$TMP/fixture.sh" "$ROOT" "$state" success vanilla </dev/null > "$TMP/retry-running" 2>&1; then exit 1; fi
[[ $(update_latest_run "$state") == "$after" ]]
printf '%s\n' 'PASS: workflow lock, update journal, postflight diagnostics, explicit recovery and interruption fixtures'
