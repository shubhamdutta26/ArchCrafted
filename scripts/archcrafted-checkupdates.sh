#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
case $# in
    0) mode=all ;;
    1) case $1 in
        --official) mode=official ;;
        --aur) mode=aur ;;
        --help|-h) printf '%s\n' 'Usage: archcrafted-checkupdates [--official | --aur]' 'Lists official and installed AUR version changes, including missing managed AUR packages, without installing anything.' 'Exit 0: successful check (including no updates); 1: incomplete or failed check.'; exit 0 ;;
        *) printf '%s\n' 'Invalid check option. Use --help.' >&2; exit 1 ;;
    esac ;;
    *) printf '%s\n' 'Only one check option is allowed.' >&2; exit 1 ;;
esac
(( EUID != 0 )) || { printf '%s\n' 'Run as your normal user.' >&2; exit 1; }
script=$(realpath -e -- "${BASH_SOURCE[0]}")
ROOT=$(cd -- "$(dirname -- "$script")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"
# shellcheck source=modules/aur.sh
source "$ROOT/modules/aur.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
# shellcheck source=modules/update-check.sh
source "$ROOT/modules/update-check.sh"
profile=$(workflow_installed_profile "${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop") || exit 1
updates=$(updater_check "$mode" "$profile") || exit 1
if [[ -n $updates ]]; then printf '%s\n' "$updates"; fi
