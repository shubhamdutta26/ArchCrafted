#!/usr/bin/env bash
# Mock functions are called indirectly by sourced modules.
# shellcheck disable=SC2329,SC2317,SC2032
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/brave.sh
source "$ROOT/modules/brave.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
candidate=$ROOT/config/brave/desktop.json
fixture_policy=$TMP/etc/brave/policies/managed/arch-desktop.json
fixture_backup=$TMP/backup
# Substitute only the system path and ownership metadata for this fixture;
# never perform a privileged action against /etc or /var/backups.
# Confirm that the actual permission predicate rejects a writable directory.
mkdir -m 0777 "$TMP/writable"
if brave_policy_root_safe "$TMP/writable"; then exit 1; fi
brave_policy_path() { printf '%s\n' "$fixture_policy"; }
brave_policy_root_safe() { [[ $1 != "${unsafe_path:-}" ]]; }
aur_ensure_helper() { :; }
aur_install_target() { [[ $1 == brave-bin ]] && printf 'package\n' >> "$TMP/calls" && [[ ${package_fails:-no} == no ]]; }
pacman() { [[ $* == '-Q brave-bin' ]]; }
sudo() {
    [[ $1 == -n ]] || return 99
    shift
    case $1 in
        install)
            [[ $* == 'install -o root -g root -m 0644 -- '* ]] || return 99
            install -m 0644 -- "${@: -2}" ;;
        mkdir|mktemp|rm|mv|cmp|cp) ;;
        *) return 99 ;;
    esac
    if [[ $1 != install ]]; then "$@"; fi
}
create_system_backup() { [[ $1 == brave-policy && ${backup_fails:-no} == no ]] && mkdir -p -- "$fixture_backup" && printf '%s\n' "$fixture_backup"; }
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
expect_failure() { if ( "$@" ) > "$TMP/error" 2>&1; then fail "unexpected success: $*"; fi; }
export UPDATE_RUN=$TMP/run
mkdir -p "$UPDATE_RUN"

# Update never provisions missing policy (even with missing parent dirs).
[[ $(brave_policy_status "$candidate") == missing ]]
brave_install update
[[ $(cat "$UPDATE_RUN/brave-policy.txt") == missing && ! -e $TMP/etc ]]
# Fresh install provisions the policy and verifies the bytes.
brave_install fresh
cmp -s -- "$fixture_policy" "$candidate"
[[ $(stat -c %a "$fixture_policy") == 644 ]]
brave_install update
[[ $(cat "$UPDATE_RUN/brave-policy.txt") == matched ]]
# Local customization stays byte-for-byte intact; fresh install refuses it.
printf '{"local":true}\n' > "$fixture_policy"
cp -- "$fixture_policy" "$TMP/previous"
brave_install update
[[ $(cat "$UPDATE_RUN/brave-policy.txt") == different ]]
cmp -s "$fixture_policy" "$TMP/previous"
expect_failure brave_install fresh
cmp -s "$fixture_policy" "$TMP/previous"
# Required package failure remains fatal, regardless of policy drift.
package_fails=yes
expect_failure brave_install update
package_fails=no
# A failed backup or stale preview must leave existing bytes untouched.
backup_fails=yes
expect_failure brave_policy_replace "$candidate" different "$TMP/previous"
cmp -s "$fixture_policy" "$TMP/previous"
backup_fails=no
printf '{"changed":true}\n' > "$fixture_policy"
expect_failure brave_policy_replace "$candidate" different "$TMP/previous"
grep -Fxq '{"changed":true}' "$fixture_policy"
cp -- "$TMP/previous" "$fixture_policy"
brave_policy_replace "$candidate" different "$TMP/previous"
cmp -s "$fixture_policy" "$candidate"
cmp -s "$fixture_backup/arch-desktop.json" "$TMP/previous"
# Reject symlinks (including dangling links), parent links, unsafe ownership.
rm -- "$fixture_policy"
ln -s "$TMP/dangling" "$fixture_policy"
brave_install update
[[ $(cat "$UPDATE_RUN/brave-policy.txt") == unsafe && -L $fixture_policy && ! -e $TMP/dangling ]]
expect_failure brave_policy_replace "$candidate" missing "$candidate"
rm -- "$fixture_policy"
mv -- "$(dirname "$fixture_policy")" "$TMP/real"
ln -s "$TMP/real" "$(dirname "$fixture_policy")"
brave_install update
[[ $(cat "$UPDATE_RUN/brave-policy.txt") == unsafe && ! -e $TMP/real/arch-desktop.json ]]
expect_failure brave_install fresh
rm -- "$(dirname "$fixture_policy")"
mv -- "$TMP/real" "$(dirname "$fixture_policy")"
unsafe_path=$(dirname "$fixture_policy")
[[ $(brave_policy_status "$candidate") == unsafe ]]
unset unsafe_path
printf '{"a":true,"a":false}\n' > "$TMP/invalid.json"
expect_failure brave_policy_validate "$TMP/invalid.json"
printf '{"a":NaN}\n' > "$TMP/invalid.json"
expect_failure brave_policy_validate "$TMP/invalid.json"
expect_failure brave_policy_replace "$TMP/invalid.json" missing "$candidate"
[[ ! -e $fixture_policy ]]
help_output=$(bash "$ROOT/scripts/brave-policy.sh" --help)
grep -Fq -- '--check' <<< "$help_output" 
expect_failure bash "$ROOT/scripts/brave-policy.sh" --bogus
printf 'PASS: Brave policy update, guarded provisioning, explicit backup and drift fixtures\n'
