#!/usr/bin/env bash
# Offline update fixtures: no real package-manager, sudo or network operations.
# shellcheck disable=SC2030,SC2031,SC2032,SC2317,SC2329
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/aur.sh
source "$ROOT/modules/aur.sh"
# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
LOG_FILE=$TMP/log
(
    personal_official_targets() { printf '%s\n' zotero typst r; }
    personal_pacman() { printf '%s\n' "$*" >> "$TMP/official-calls"; }
    pacman() {
        case "$*" in
            -Q) cat "$TMP/local" ;;
            -Sl) cat "$TMP/sync" ;;
            *) return 99 ;;
        esac
    }
    printf '%s\n' 'zotero 1-1' 'typst 2-1' 'r 3-1' > "$TMP/local"
    printf '%s\n' 'extra zotero 1-1 [installed]' 'extra typst 2-1 [installed]' 'extra r 3-1 [installed]' > "$TMP/sync"
    personal_official_install update
    [[ $(cat "$TMP/official-calls") == $'-Syu --downloadonly --needed --noconfirm --\n-Su --needed' ]]
    # A missing package and a version mismatch are never skipped; unchanged is.
    printf '%s\n' 'zotero 1-1' 'typst 1-1' > "$TMP/local"
    : > "$TMP/official-calls"
    personal_official_install update
    [[ $(cat "$TMP/official-calls") == $'-Syu --downloadonly --needed --noconfirm --\n-Su --needed\n-S --downloadonly --needed --noconfirm -- typst r\n-S --needed --noconfirm -- typst r' ]]
    # First repository takes precedence; absent repo entries remain pending.
    printf '%s\n' 'zotero 1-1' 'typst 2-1' 'r 3-1' > "$TMP/local"
    printf '%s\n' 'core zotero 1-1' 'extra zotero 9-1' 'extra typst 2-1' > "$TMP/sync"
    [[ $(personal_pending_official zotero typst r) == r ]]
    # Database inventory error falls back to the original full optional batch.
    rm "$TMP/sync"
    : > "$TMP/official-calls"
    personal_official_install update
    grep -Fxq -- '-S --needed --noconfirm -- zotero typst r' "$TMP/official-calls"
    # Full mode also prompts on the actual upgrade, even with migration targets.
    : > "$TMP/official-calls"
    personal_official_install full pacman-contrib
    [[ $(sed -n '1p' "$TMP/official-calls") == '-Syu --downloadonly --needed --noconfirm -- pacman-contrib' ]]
    [[ $(sed -n '2p' "$TMP/official-calls") == '-Su --needed -- pacman-contrib' ]]
    # A failed full upgrade must stop before the optional stage.
    personal_pacman() { printf '%s\n' "$*" >> "$TMP/failed-calls"; [[ $1 != -Su ]]; }
    if (personal_official_install update) > "$TMP/failure" 2>&1; then exit 1; fi
    [[ $(wc -l < "$TMP/failed-calls") == 2 ]]
    grep -Fq 'Required system upgrade failed' "$TMP/failure"
)
(
    aur_helper_package() { printf '%s\n' yay-bin; }
    aur_yay_install() { printf '%s\n' "$1" >> "$TMP/yay-calls"; [[ $1 != localsend-bin ]]; }
    personal_check_database() { printf 'checked\n' >> "$TMP/db-checks"; }
    curl() { printf '%s\n' "$@" > "$TMP/rpc-args"; cat "$TMP/rpc"; }
    pacman() {
        case "$*" in
            '-Q -- brave-bin') printf '%s\n' 'brave-bin 1:1.2-1' ;;
            '-Q -- yay-bin') printf '%s\n' 'yay-bin 2-1' ;;
            '-Q -- localsend-bin') printf '%s\n' 'localsend-bin 1-1' ;;
            *) return 1 ;;
        esac
    }
    printf '%s\n' '{"version":5,"type":"multiinfo","resultcount":4,"results":[{"Name":"brave-bin","Version":"1:1.2-1"},{"Name":"yay-bin","Version":"2-1"},{"Name":"localsend-bin","Version":"2-1"},{"Name":"quarto-cli-bin","Version":"3-1"}]}' > "$TMP/rpc"
    aur_prepare_update_snapshot personal
    [[ $(grep -c '^arg\[\]=' "$TMP/rpc-args") == 7 ]]
    grep -Fxq 'https://aur.archlinux.org/rpc/v5/info' "$TMP/rpc-args"
    aur_install_target brave-bin
    aur_install_target yay-bin
    [[ ! -e $TMP/yay-calls ]]
    if aur_install_target localsend-bin; then exit 1; fi
    aur_install_target quarto-cli-bin # missing locally despite RPC result
    aur_install_target r-air-bin # missing from RPC response
    [[ $(cat "$TMP/yay-calls") == $'localsend-bin\nquarto-cli-bin\nr-air-bin' ]]
    [[ $(cat "$TMP/db-checks") == checked ]]
    # Invalid or duplicate response must clear the whole snapshot.
    printf '%s\n' '{"version":5,"type":"multiinfo","resultcount":2,"results":[{"Name":"brave-bin","Version":"1:1.2-1"},{"Name":"brave-bin","Version":"1:1.2-1"}]}' > "$TMP/rpc"
    if aur_prepare_update_snapshot personal; then exit 1; fi
    aur_install_target brave-bin
    [[ $(tail -1 "$TMP/yay-calls") == brave-bin ]]
    printf '%s\n' 'not json' > "$TMP/rpc"
    if aur_prepare_update_snapshot personal; then exit 1; fi
    [[ ${#AUR_UPDATE_VERSIONS[@]} == 0 ]]
    printf '%s\n' '{"version":5,"type":"multiinfo","resultcount":1,"results":[{"Name":"brave-bin","Version":"1:1.2-1"}]}' > "$TMP/rpc"
    aur_prepare_update_snapshot vanilla
    [[ $(grep -c '^arg\[\]=' "$TMP/rpc-args") == 2 ]]
    curl() { return 28; }
    if aur_prepare_update_snapshot vanilla; then exit 1; fi
    aur_install_target brave-bin
    [[ $(grep -c '^brave-bin$' "$TMP/yay-calls") == 2 ]]
    # Never bypass helper recovery/verification even with a matching version.
    aur_ensure_helper() { printf 'ensure\n' >> "$TMP/helper-calls"; }
    aur_helper_usable() { printf 'verify\n' >> "$TMP/helper-calls"; }
    AUR_UPDATE_VERSIONS[yay-bin]=2-1
    aur_update_helper
    [[ $(cat "$TMP/helper-calls") == $'ensure\nverify' ]]
    if (aur_install_target arbitrary) >/dev/null 2>&1; then exit 1; fi
)
# Arbitrary additional targets are batched; a failed second batch must leave
# no usable partial metadata in the calling shell.
(
    candidates=()
    for ((i=1; i<=51; i++)); do candidates+=("extra-$i"); done
    curl() {
        local arg count=0 name=''
        for arg in "$@"; do
            if [[ $arg == arg\[\]=* ]]; then count=$((count+1)); name=${arg#*=}; fi
        done
        printf '%s\n' "$count" >> "$TMP/batches"
        if [[ $name == extra-51 && ${fail_last:-no} == yes ]]; then return 1; fi
        printf '{"version":5,"type":"multiinfo","resultcount":1,"results":[{"Name":"%s","Version":"2"}]}\n' "$name"
    }
    aur_fetch_versions "${candidates[@]}"
    [[ $(cat "$TMP/batches") == $'50\n1' ]]
    [[ ${AUR_UPDATE_VERSIONS[extra-50]} == 2 && ${AUR_UPDATE_VERSIONS[extra-51]} == 2 ]]
    fail_last=yes
    if aur_fetch_versions "${candidates[@]}"; then exit 1; fi
    [[ ${#AUR_UPDATE_VERSIONS[@]} == 0 ]]
)
printf '%s\n' 'PASS: update-only official filtering, full-upgrade guards, batched AUR metadata and safe fallback'
