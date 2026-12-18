#!/usr/bin/env bash
# Optional standalone helper for native R package compilation.
# The combined installer does not consume this manifest.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
manifest="$root/profiles/personal/packages/r-system-dependencies.txt"
usage() {
    printf '%s\n' 'Usage: bash scripts/r-system-dependencies.sh [--plan | --check | --install]' \
        'Default: --plan (no changes). --check uses the local Pacman database.' \
        '--install performs an interactive full Arch upgrade and installs the manifest.'
}
if (( $# > 1 )); then usage >&2; exit 2; fi
mode=${1:---plan}
case "$mode" in
    --help) usage; exit 0 ;;
    --plan|--check|--install) ;;
    *) usage >&2; exit 2 ;;
esac
[[ -f $manifest && -r $manifest ]] || { echo 'Cannot read R system dependency manifest.' >&2; exit 1; }
declare -a packages=()
declare -A seen=()
while IFS= read -r line || [[ -n $line ]]; do
    [[ -z $line || $line == \#* ]] && continue
    if [[ ! $line =~ ^[a-z0-9][a-z0-9@._+-]*$ || ${seen[$line]+present} ]]; then
        echo 'Invalid or duplicate package in R system dependency manifest.' >&2; exit 1
    fi
    packages+=("$line")
    seen[$line]=1
done < "$manifest"
(( ${#packages[@]} > 0 )) || { echo 'Empty R system dependency manifest.' >&2; exit 1; }
if [[ $mode == --plan ]]; then
    printf 'R system targets (%d):\n' "${#packages[@]}"
    printf '  %s\n' "${packages[@]}"
    echo 'Plan only. No packages changed.'
    exit 0
fi
command -v pacman >/dev/null || { echo 'Pacman not available.' >&2; exit 1; }
check_packages() {
    local package missing=0
    for package in "${packages[@]}"; do
        if pacman -Q -- "$package" >/dev/null 2>&1; then
            printf '[OK] %s\n' "$package"
        else
            printf '[MISSING] %s\n' "$package"
            missing=$((missing + 1))
        fi
    done
    printf '%d missing system targets.\n' "$missing"
    (( missing == 0 ))
}
if [[ $mode == --check ]]; then check_packages; exit $?; fi
if (( EUID == 0 )); then echo 'Run as your normal user, not root.' >&2; exit 1; fi
if ! grep -Eq '^ID=(arch|"arch")$' /etc/os-release; then
    echo 'This install command is for Arch Linux only.' >&2; exit 1
fi
# Never refresh the sync database without upgrading the system. Leave all
# confirmation prompts and configured signature checks enabled.
# shellcheck source=modules/common.sh
source "$root/modules/common.sh"
umask 077
init_log
package_workflow_lock
sudo pacman -Syu --needed -- "${packages[@]}" || { echo 'Pacman failed; inspect the output before retrying.' >&2; exit 1; }
check_packages
