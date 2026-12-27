#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
LOG_FILE="$TMP/log"
# Never call real nft, sudo, pacman or hardware detection in these fixtures.
command() { return 1; }
hardware_packages() { printf '%s\n' vulkan-intel intel-media-driver mesa; }
greeter_repository_version() { printf '%s\n' 1.7.3-1; }
greeter_version_supported() { [[ $1 == 1.7.3-1 ]]; }
sudo() {
    printf '%s\n' "$*" >> "$TMP/calls"
    if [[ $* == '-n pacman -Syu '* ]]; then printf '%s\n' "$@" > "$TMP/args"; fi
    return 0
}
# shellcheck disable=SC2032 # sudo is mocked in this test.
pacman() { [[ $1 == -Q && $2 == -- && ${3:-} != "${MISSING_PACKAGE:-}" ]]; }
for profile in vanilla personal; do
    : > "$TMP/calls"
    workflow_required_packages "$profile" >/dev/null
    [[ $(wc -l < "$TMP/calls") == 2 ]]
    grep -Fq -- '-Syu --downloadonly --needed' "$TMP/calls"
    grep -Fq -- '-Su --needed' "$TMP/calls"
    for manifest in base desktop apps security; do
        while IFS= read -r package; do grep -Fxq "$package" "$TMP/args"; done < <(package_targets "$ROOT/packages/$manifest.txt")
    done
    grep -Fxq vulkan-intel "$TMP/args"
    [[ $(grep -Fxc mesa "$TMP/args") == 1 ]]
    for manifest in desktop-required greeter-build; do
        while IFS= read -r package; do
            if [[ $profile == personal && $manifest == desktop-required ]]; then
                grep -Fxq "$package" "$TMP/args"
            elif grep -Fxq "$package" "$TMP/args"; then
                exit 1
            fi
        done < <(package_targets "$(personal_package_dir)/$manifest.txt")
    done
    if grep -Eq '^(brave-bin|zotero)$' "$TMP/args"; then exit 1; fi
done
: > "$TMP/calls"
required_package_stage standalone "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt"
[[ $(wc -l < "$TMP/calls") == 1 ]]
required_package_stage prepared "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt"
[[ $(wc -l < "$TMP/calls") == 1 ]]
if (MISSING_PACKAGE=kitty; required_package_stage prepared "$ROOT/packages/desktop.txt") > "$TMP/error" 2>&1; then exit 1; fi
grep -Fq 'Planned package missing: kitty' "$TMP/error"
[[ $(wc -l < "$TMP/calls") == 1 ]]
printf '%s\n' --noconfirm > "$TMP/bad.txt"
if (required_package_stage standalone "$TMP/bad.txt") > "$TMP/error" 2>&1; then exit 1; fi
grep -Fq 'Invalid package target' "$TMP/error"
[[ $(wc -l < "$TMP/calls") == 1 ]]
# Both required and optional paths share a download-only retry policy.
(
    sleep() { printf '%s\n' "$1" >> "$TMP/backoff"; }
    # shellcheck disable=SC2317,SC2329
    sudo() { printf '%s\n' "$*" >> "$TMP/download-args"; return 19; }
    if personal_official_download -S kitty; then exit 1; fi
    [[ $(cat "$TMP/backoff") == $'5\n10' ]]
    [[ $(wc -l < "$TMP/download-args") == 3 ]]
    [[ $(grep -Fxc -- '-n pacman -S --downloadonly --needed --noconfirm -- kitty' "$TMP/download-args") == 3 ]]
    if (package_download_retry package_pacman -Su kitty) > "$TMP/error" 2>&1; then exit 1; fi
    [[ $(wc -l < "$TMP/download-args") == 3 ]]
    grep -Fq 'Invalid package download action' "$TMP/error"
)
# Combined download retries do not replay a failed package write.
(
    sleep() { :; }
    sudo() {
        printf '%s\n' "$3" >> "$TMP/retry-calls"
        if [[ $3 == -Syu ]]; then
            [[ $(wc -l < "$TMP/retry-calls") -ge 3 ]]
        else
            return 0
        fi
    }
    required_package_stage combined "$ROOT/packages/base.txt" >/dev/null
    [[ $(cat "$TMP/retry-calls") == $'-Syu\n-Syu\n-Syu\n-Su' ]]
)
(
    sleep() { :; }
    sudo() { printf '%s\n' "$3" >> "$TMP/failed-downloads"; return 1; }
    if (required_package_stage combined "$ROOT/packages/base.txt") > "$TMP/error" 2>&1; then exit 1; fi
    [[ $(cat "$TMP/failed-downloads") == $'-Syu\n-Syu\n-Syu' ]]
    grep -Fq 'Required package downloads failed after three attempts' "$TMP/error"
)
(
    sudo() { printf '%s\n' "$3" >> "$TMP/failed-write"; [[ $3 == -Syu ]]; }
    if (required_package_stage combined "$ROOT/packages/base.txt") > "$TMP/error" 2>&1; then exit 1; fi
    [[ $(cat "$TMP/failed-write") == $'-Syu\n-Su' ]]
    grep -Fq 'Required official package transaction failed' "$TMP/error"
)
# A required package failure must prevent later configuration stages from running.
# Use a separate bash invocation to avoid conditional errexit suppression.
if bash -c 'set -Eeuo pipefail; ROOT=$1; LOG_FILE=$2; source "$ROOT/modules/common.sh"; LOG_FILE=$2; source "$ROOT/modules/manifests.sh"; source "$ROOT/modules/workflow.sh"; command(){ return 1; }; hardware_packages(){ echo mesa; }; sleep(){ :; }; sudo(){ return 19; }; desktop_install(){ echo SHOULD_NOT_REACH; }; workflow_steps vanilla' _ "$ROOT" "$LOG_FILE" > "$TMP/error" 2>&1; then exit 1; fi
if grep -Fq SHOULD_NOT_REACH "$TMP/error"; then exit 1; fi
printf '%s\n' 'PASS: package transaction fixtures'
cat > "$TMP/completion-fixture" <<'MOCK'
set -Eeuo pipefail
ROOT=$1
HOME=$2
LOG_FILE=$HOME/check.fixture.log
mkdir -p "$HOME"
source "$ROOT/modules/common.sh"
LOG_FILE=$HOME/check.fixture.log
source "$ROOT/modules/workflow.sh"
source "$ROOT/modules/personal-packages.sh"
workflow_guard() {
    [[ $FIXTURE != retry ]] || die 'Fresh-install guard ran before recovery'
}
workflow_inventory() { :; }
sudo() { :; }
if [[ $FIXTURE == interrupted ]]; then
    workflow_required_packages() { :; }
    desktop_install() { :; }
    apps_install() { kill -TERM "$BASHPID"; }
    workflow_install vanilla
    exit 99
fi
workflow_steps() {
    if [[ $FIXTURE == fatal ]]; then die 'mock required failure'; fi
    if [[ $FIXTURE == optional ]]; then personal_failure localsend-bin 'mock build failure'; fi
    if [[ $FIXTURE == fallback ]]; then WORKFLOW_GREETER_MODE=official-fallback; else WORKFLOW_GREETER_MODE=custom; fi
}
strata_configure_portal() { :; }
read_reviewed_commit() { printf '%040d\n' 1; }
lazyvim_prepare() { :; }
lazyvim_install() { mkdir -p "$HOME/.config/nvim"; printf '{}\n' > "$HOME/.config/nvim/lazy-lock.json"; }
verify_manifest_packages() { :; }
workflow_user_setup() { :; }
required_package_stage() {
    if [[ $FIXTURE == fallback && $* == *greeter-build.txt* ]]; then die 'unexpected required greeter build tools'; fi
}
pacman() { :; }
workflow_install personal
MOCK
for fixture in success fallback optional fatal interrupted; do
    status=0
    FIXTURE=$fixture bash "$TMP/completion-fixture" "$ROOT" "$TMP/$fixture" > "$TMP/result-$fixture" 2>&1 || status=$?
    run=$(cat "$TMP/$fixture/install.lock/run")
    [[ $(cat "$run/log-path") == "$TMP/$fixture/check.fixture.log" ]]
    case "$fixture" in
        success) [[ $status == 0 && -f $run/complete && ! -e $run/personal-package-failures.txt ]]; grep -Fxq custom "$run/greeter-mode" ;;
        fallback) [[ $status == 0 && -f $run/complete ]]; grep -Fxq official-fallback "$run/greeter-mode"; grep -Fq 'Personal greeter customizations skipped' "$TMP/result-$fixture" ;;
        optional) [[ $status == 2 && -f $run/complete ]]; grep -Fxq 'localsend-bin: mock build failure' "$run/personal-package-failures.txt" ;;
        fatal) [[ $status == 1 && ! -e $run/complete ]]; grep -Fq 'not recorded' "$TMP/result-$fixture" ;;
        interrupted)
            [[ $status == 143 && ! -e $run/complete ]]
            grep -Fxq 'Stage 3: applications and reviewed packages.' "$run/last-stage"
            grep -Fq "Diagnostic log: $TMP/$fixture/check.fixture.log" "$TMP/result-$fixture" ;;
    esac
    if [[ -f $run/complete ]]; then grep -q '^Stage 5:' "$run/last-stage"; fi
    status=0
    FIXTURE=retry bash "$TMP/completion-fixture" "$ROOT" "$TMP/$fixture" > "$TMP/retry" 2>&1 || status=$?
    [[ $status == 1 && $(cat "$TMP/$fixture/install.lock/run") == "$run" ]]
    case "$fixture" in
        success|fallback) grep -Fq 'Use archcrafted-update' "$TMP/retry" ;;
        optional) grep -Fq -- '--install-personal-packages' "$TMP/retry" ;;
        fatal) grep -Fq 'Do not delete install.lock' "$TMP/retry" ;;
        interrupted) grep -Fq 'Incomplete installation (vanilla). Last stage started: Stage 3' "$TMP/retry" ;;
    esac
done
mkdir -p "$TMP/invalid/install.lock"
ln -s "$TMP/success/install.lock/run" "$TMP/invalid/install.lock/run"
if FIXTURE=retry bash "$TMP/completion-fixture" "$ROOT" "$TMP/invalid" > "$TMP/retry" 2>&1; then exit 1; fi
grep -Fq 'Invalid installation record' "$TMP/retry"
printf '%s\n' 'PASS: completed, optional, interrupted, failed and invalid installation records'
