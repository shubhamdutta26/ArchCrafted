#!/usr/bin/env bash
# Offline fixtures: no real package manager, sudo, network, or recipes.
# shellcheck disable=SC2032,SC2034,SC2317,SC2329
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/aur.sh
source "$ROOT/modules/aur.sh"
# shellcheck source=modules/update-check.sh
source "$ROOT/modules/update-check.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
LOG_FILE="$TMP/log"
(
    aur_managed_targets() { printf '%s\n' brave-bin yay-bin localsend-bin; }
    aur_prepare_update_snapshot() {
        AUR_UPDATE_VERSIONS=([brave-bin]=1 [yay-bin]=2 [localsend-bin]=3)
        if [[ ${metadata:-complete} == incomplete ]]; then unset 'AUR_UPDATE_VERSIONS[localsend-bin]'; fi
        [[ ${metadata:-complete} != offline ]]
    }
    pacman() {
        case "$*" in
            -Q) printf '%s\n' 'brave-bin 1' 'yay-bin 1' 'example-local 5' ;;
            '-Qkk -- brave-bin')
                case "${file_result:-clean}" in
                    clean) printf '%s\n' 'brave-bin: 50 total files, 0 altered files' ;;
                    altered) printf '%s\n' 'warning: brave-bin: /opt/example (Size mismatch)' 'brave-bin: 50 total files, 1 altered file'; return 1 ;;
                    mtree) printf '%s\n' 'warning: no mtree data'; return 0 ;;
                    warning) printf '%s\n' 'warning: cannot access file' 'brave-bin: 50 total files, 0 altered files' ;;
                esac ;;
            '-Qkk -- yay-bin') printf '%s\n' 'yay-bin: 1 total file, 0 altered files' ;;
            -Qm)
                case "${foreign:-normal}" in
                    normal) printf '%s\n' 'brave-bin 1' 'yay-bin 1' 'example-local 5' ;;
                    empty) return 1 ;;
                    only-managed) printf '%s\n' 'brave-bin 1' ;;
                    error) printf '%s\n' 'error: unavailable database' >&2; return 1 ;;
                    invalid) printf '%s\n' 'unexpected line with fields' ;;
                esac ;;
            *) printf 'Unexpected pacman operation: %s\n' "$*" >&2; return 99 ;;
        esac
    }
    vercmp() { if [[ $1 == "$2" ]]; then echo 0; elif (( $1 < $2 )); then echo -1; else echo 1; fi; }
    updater_audit personal > "$TMP/audit-good"
    grep -Fq 'brave-bin (installed: 1; AUR metadata: 1)' "$TMP/audit-good"
    grep -Fq 'Version: match only' "$TMP/audit-good"
    grep -Fq 'Version: newer AUR version reported' "$TMP/audit-good"
    grep -Fq 'localsend-bin (installed: not-installed; AUR metadata: 3)' "$TMP/audit-good"
    grep -Fq 'Files: no discrepancies reported' "$TMP/audit-good"
    grep -Fxq '  example-local 5' "$TMP/audit-good"
    if grep -Fxq '  brave-bin 1' "$TMP/audit-good"; then exit 1; fi
    for metadata in incomplete offline; do
        if updater_audit personal > "$TMP/audit-bad"; then exit 1; fi
        grep -Fq 'not verified current' "$TMP/audit-bad"
        grep -Fq 'Files: no discrepancies reported' "$TMP/audit-bad"
        grep -Fxq '  example-local 5' "$TMP/audit-bad"
    done
    metadata=complete
    for file_result in altered mtree warning; do
        if updater_audit personal > "$TMP/audit-bad"; then exit 1; fi
        grep -Fq 'Files: review needed or check incomplete' "$TMP/audit-bad"
    done
    file_result=clean
    for foreign in empty only-managed; do
        updater_audit personal > "$TMP/audit-good"
        grep -Fq 'None found.' "$TMP/audit-good"
    done
    for foreign in error invalid; do
        if updater_audit personal > "$TMP/audit-bad"; then exit 1; fi
        grep -Fq 'Foreign package inventory' "$TMP/audit-bad"
    done
)
(
    aur_managed_targets() { printf '%s\n' brave-bin yay-bin; }
    aur_yay_install() { printf '%s\n' "$*" >> "$TMP/transactions"; }
    personal_check_database() { :; }
    pacman() {
        case "$*" in
            '-Q -- brave-bin') printf 'brave-bin %s\n' "${local_brave:-1}" ;;
            '-Q -- yay-bin') printf 'yay-bin 2\n' ;;
            *) return 1 ;;
        esac
    }
    vercmp() { if [[ $1 == "$2" ]]; then echo 0; elif (( $1 < $2 )); then echo -1; else echo 1; fi; }
    AUR_UPDATE_VERSIONS=([brave-bin]=1 [yay-bin]=2)
    aur_validate_rebuild_target vanilla brave-bin
    if aur_validate_rebuild_target vanilla unknown; then exit 1; fi
    if aur_validate_rebuild_target vanilla --rebuildtree; then exit 1; fi
    aur_install_target brave-bin
    [[ ! -e $TMP/transactions ]]
    AUR_REBUILD_TARGET=brave-bin
    aur_install_target yay-bin
    [[ ! -e $TMP/transactions ]]
    aur_install_target brave-bin
    grep -Fxq 'brave-bin rebuild' "$TMP/transactions"
    local_brave=3
    if aur_install_target brave-bin; then exit 1; fi
    local_brave=1
    unset 'AUR_UPDATE_VERSIONS[brave-bin]'
    if aur_install_target brave-bin; then exit 1; fi
    [[ $(wc -l < "$TMP/transactions") == 1 ]]
    grep -Fq 'newer than AUR metadata' "$LOG_FILE"
    grep -Fq 'managed AUR metadata unavailable' "$LOG_FILE"
)
printf '%s\n' 'PASS: opt-in managed AUR audit, unknown metadata, foreign inventory and targeted rebuild guards'
