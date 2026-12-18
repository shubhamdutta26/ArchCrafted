#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/brave.sh
source "$ROOT/modules/brave.sh"

case $# in 0|1) ;; *) die 'Use --help for usage.' ;; esac
case ${1:---check} in
    --help|-h)
        printf '%s\n' 'Usage: bash scripts/brave-policy.sh [--check | --apply]' \
            '--check (default): read-only policy comparison; exit 1 if not matched.' \
            '--apply: preview and explicitly replace ONLY the ArchCrafted managed policy, with a backup if present.'
        exit 0 ;;
    --check|--apply) ;;
    *) die 'Use --help for usage.' ;;
esac
candidate=$ROOT/config/brave/desktop.json
policy=$(brave_policy_path)
brave_policy_validate "$candidate" || die 'Invalid reviewed Brave policy.'
status=$(brave_policy_status "$candidate")
printf 'Managed policy: %s\nStatus: %s\n' "$policy" "$status"
if [[ $status == matched ]]; then exit 0; fi
if [[ ${1:---check} == --check ]]; then exit 1; fi
(( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
[[ -t 0 && -t 1 ]] || die 'Use an interactive terminal to review policy changes.'
case $status in missing|different) ;; *) die 'Unsafe or unreadable policy; inspect its ownership and paths manually.' ;; esac
init_log
package_workflow_lock
work=$(mktemp -d)
auth=no
# shellcheck disable=SC2329 # Invoked by EXIT trap.
cleanup() {
    rm -rf -- "$work"
    if [[ $auth == yes ]]; then sudo -k || true; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# Freeze the proposal and original, so the bytes reviewed are the bytes
# installed. Refuse if the system file has changed in the meantime.
cp -- "$candidate" "$work/candidate.json"
brave_policy_validate "$work/candidate.json" || die 'Invalid reviewed Brave policy.'
if [[ $status == different ]]; then
    [[ $(brave_policy_status "$work/candidate.json") == different ]] || die 'Policy changed; rerun the check.'
    cp -- "$policy" "$work/previous.json"
else
    : > "$work/previous.json"
fi
brave_policy_original_matches "$status" "$work/previous.json" || die 'Policy changed; rerun the check.'
rc=0
diff -u --label installed --label reviewed -- "$work/previous.json" "$work/candidate.json" || rc=$?
(( rc == 1 )) || die 'No reviewable change (or diff failed).'
printf '\nThis replaces the ArchCrafted policy file, not other Brave policy files.\n'
printf 'Type apply to accept the displayed changes: '
read -r answer
[[ $answer == apply ]] || { printf 'Cancelled; no system policy changed.\n'; exit 1; }
auth=yes
sudo -v
brave_policy_replace "$work/candidate.json" "$status" "$work/previous.json"
