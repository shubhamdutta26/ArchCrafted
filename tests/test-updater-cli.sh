#!/usr/bin/env bash
# Offline fixtures: no live Pacman database, sudo or network calls.
# shellcheck disable=SC2317,SC2329
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
# shellcheck source=modules/update-check.sh
source "$ROOT/modules/update-check.sh"
# shellcheck source=modules/aur.sh
source "$ROOT/modules/aur.sh"
# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
for name in archcrafted-update archcrafted-checkupdates; do
    help_output=$(bash "$ROOT/scripts/$name.sh" --help)
    grep -Fq "Usage: $name" <<< "$help_output"
    if bash "$ROOT/scripts/$name.sh" --invalid > /dev/null 2>&1; then exit 1; fi
    if bash "$ROOT/scripts/$name.sh" --help --invalid > /dev/null 2>&1; then exit 1; fi
done
if bash "$ROOT/install.sh" --update --full --rebuild-greeter >/dev/null 2>&1; then exit 1; fi
if bash "$ROOT/install.sh" --update --full --community-plugins >/dev/null 2>&1; then exit 1; fi
if bash "$ROOT/scripts/archcrafted-update.sh" --full --community-plugins >/dev/null 2>&1; then exit 1; fi
grep -Fq -- '--community-plugins' <<< "$(bash "$ROOT/scripts/archcrafted-update.sh" --help)"
state=$TMP/state
mkdir -p "$state/install.lock" "$state/install.test"
printf '%s\n' "$state/install.test" > "$state/install.lock/run"
if (workflow_installed_profile "$state") >/dev/null 2>&1; then exit 1; fi
touch "$state/install.test/complete"
[[ $(workflow_installed_profile "$state") == vanilla ]]
printf '%s\n' personal > "$state/install.test/desktop-profile"
[[ $(workflow_installed_profile "$state") == personal ]]
printf '%s\n' unknown > "$state/install.test/desktop-profile"
if (workflow_installed_profile "$state") >/dev/null 2>&1; then exit 1; fi
# Checkupdates uses a private temporary database and distinguishes no updates from failure.
mkdir "$TMP/bin"
cat > "$TMP/bin/checkupdates" <<'STUB'
#!/usr/bin/env bash
[[ -n $CHECKUPDATES_DB && $CHECKUPDATES_DB != /var/lib/pacman* && -d ${CHECKUPDATES_DB%/*} ]] || exit 98
printf '%s\n' "$CHECKUPDATES_DB" > "$CHECK_FIXTURE/db"
case $CHECK_RESULT in
    updates) printf '%s\n' 'linux 1 -> 2' ;;
    empty) exit 2 ;;
    error) exit 1 ;;
esac
STUB
chmod +x "$TMP/bin/checkupdates"
export PATH="$TMP/bin:$PATH" CHECK_FIXTURE=$TMP CHECK_RESULT=updates
[[ $(updater_official_check) == 'linux 1 -> 2' ]]
[[ ! -e $(cat "$TMP/db") ]]
CHECK_RESULT=empty
[[ -z $(updater_official_check) ]]
CHECK_RESULT=error
if updater_official_check >/dev/null 2>&1; then exit 1; fi
# AUR metadata and package version results are read-only.
(
    aur_managed_targets() { printf '%s\n' brave-bin yay-bin localsend-bin; }
    aur_unmanaged_targets() { :; }
    aur_prepare_update_snapshot() {
        AUR_UPDATE_VERSIONS=([brave-bin]=2 [yay-bin]=1 [localsend-bin]=3)
    }
    # This fixture calls the read-only checker directly, without real sudo.
    # shellcheck disable=SC2032
    pacman() {
        case "$*" in
            '-Q') printf '%s\n' 'brave-bin 1' 'yay-bin 1' ;;
            *) return 1 ;;
        esac
    }
    [[ $(updater_aur_check personal) == $'brave-bin 1 -> 2\nlocalsend-bin not-installed -> 3' ]]
    updater_official_check() { printf '%s\n' 'linux 1 -> 2'; }
    [[ $(updater_check all personal) == $'linux 1 -> 2\nbrave-bin 1 -> 2\nlocalsend-bin not-installed -> 3' ]]
    [[ $(updater_check official personal) == 'linux 1 -> 2' ]]
    pacman() { printf '%s\n' 'yay-bin 1'; }
    [[ $(updater_check aur personal) == 'localsend-bin not-installed -> 3' ]]
    aur_prepare_update_snapshot() { return 1; }
    if updater_check all personal > "$TMP/partial" 2>/dev/null; then exit 1; fi
    [[ ! -s $TMP/partial ]]
    aur_prepare_update_snapshot() { AUR_UPDATE_VERSIONS=([brave-bin]=2); }
    if updater_check aur personal > "$TMP/partial" 2>/dev/null; then exit 1; fi
    [[ ! -s $TMP/partial ]]
    pacman() { return 1; }
    if updater_check aur personal > "$TMP/partial" 2>/dev/null; then exit 1; fi
    [[ ! -s $TMP/partial ]]
)
# Existing personal installs receive the new prerequisite in the full transaction.
(
    personal_official_targets() { printf '%s\n' zotero; }
    personal_pending_official() { :; }
    personal_pacman() { printf '%s\n' "$*" >> "$TMP/transactions"; }
    personal_official_install update pacman-contrib
    [[ $(cat "$TMP/transactions") == $'-Syu --downloadonly --needed --noconfirm -- pacman-contrib\n-Su --needed -- pacman-contrib' ]]
    : > "$TMP/transactions"
    personal_official_install full
    grep -Fxq -- '-S --needed --noconfirm -- zotero' "$TMP/transactions"
)
printf '%s\n' 'PASS: native CLI options, read-only update checks, failure handling and prerequisite migration'
