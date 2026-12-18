#!/usr/bin/env bash
# Indirectly invoked mocks in subshells.
# shellcheck disable=SC2329,SC2031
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
personal=$(personal_package_dir)
validate_manifests "$ROOT/packages" "$personal"
bash "$ROOT/install.sh" --plan > "$TMP/vanilla"
bash "$ROOT/install.sh" --plan --profile personal > "$TMP/personal"
mapfile -t official < <(grep -vE '^(#|$)' "$personal/official.txt")
mapfile -t aur < <(grep -vE '^(#|$)' "$personal/aur.txt")
for name in "${official[@]}" "${aur[@]}"; do
    grep -Fxq "  $name" "$TMP/personal"
    if grep -Fxq "  $name" "$TMP/vanilla"; then exit 1; fi
done
grep -Fq 'personal AUR packages via Yay' "$TMP/personal"
grep -Fxq '  gnome-keyring' "$TMP/personal"
if grep -Eq '^  (btop|chipass|ttf-firacode-nerd)$' "$TMP/personal"; then exit 1; fi
for name in stow cmake gcc-fortran shellcheck zram-generator; do
    grep -Fxq "  $name" "$TMP/personal"
done
grep -Fxq '  localsend-bin' "$TMP/personal"
grep -Fxq '  r-air-bin' "$TMP/personal"
for name in texlive-xetex texlive-fontsrecommended texlive-latexrecommended texlive-latexextra texlive-plaingeneric texlive-luatex texlive-fontsextra; do
    grep -Fxq "  $name" "$TMP/personal"
done
mkdir "$TMP/manifests"
cp "$personal/"*.txt "$TMP/manifests/"
printf 'kitty\n' >> "$TMP/manifests/official.txt"
if (validate_manifests "$ROOT/packages" "$TMP/manifests") > "$TMP/failure" 2>&1; then exit 1; fi
grep -Fq 'Duplicate package: kitty' "$TMP/failure"
cp "$personal/official.txt" "$TMP/manifests/official.txt"
printf '%s\n' '--noconfirm' >> "$TMP/manifests/official.txt"
if (validate_manifests "$ROOT/packages" "$TMP/manifests") > "$TMP/failure" 2>&1; then exit 1; fi
grep -Fq 'Invalid package' "$TMP/failure"
cp "$personal/official.txt" "$TMP/manifests/official.txt"
printf 'unapproved-aur-package\n' >> "$TMP/manifests/aur.txt"
if (validate_manifests "$ROOT/packages" "$TMP/manifests") > "$TMP/failure" 2>&1; then exit 1; fi
grep -Fq 'Unsupported personal AUR target' "$TMP/failure"
(
    aur_ensure_helper() { :; }
    aur_install_target() { printf '%s\n' "$1" >> "$TMP/builds"; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() {
        printf '%s\n' "$*" >> "$TMP/calls"
        if [[ $3 == -S && $4 == --needed && ${!#} != git ]]; then printf '%s\n' "$@" > "$TMP/transaction"; fi
    }
    # shellcheck disable=SC2032
    pacman() { return 0; }
    personal_packages_install standalone
    personal_report
    [[ ${#PERSONAL_FAILURES[@]} == 0 ]]
    printf '%s\n' -n pacman -S --needed --noconfirm -- "${official[@]}" > "$TMP/expected"
    cmp -s "$TMP/transaction" "$TMP/expected"
    [[ $(sed -n '1p' "$TMP/calls") == '-n pacman -Syu --downloadonly --needed --noconfirm --' ]]
    [[ $(sed -n '2p' "$TMP/calls") == '-n pacman -Su --needed --noconfirm' ]]
    for name in "${aur[@]}"; do
        grep -Fxq "$name" "$TMP/builds"
    done
    [[ $(wc -l < "$TMP/builds") == "${#aur[@]}" ]]
    aur_install_target() { [[ $1 != "${aur[0]}" && $1 != "${aur[1]}" ]]; }
    personal_check_database() { :; }
    personal_packages_install standalone
    [[ ${#PERSONAL_FAILURES[@]} == 2 ]]
    personal_report "$TMP/report" > "$TMP/summary"
    grep -Fq "${aur[0]}: Yay installation or update failed" "$TMP/report"
    grep -Fq "${aur[1]}: Yay installation or update failed" "$TMP/report"
    grep -Fq 'Optional package failures' "$TMP/summary"
    # Missing packages with a recorded reason must not be reported twice.
    # shellcheck disable=SC2032
    pacman() { [[ ${3:-} != "${aur[0]}" && ${3:-} != "${aur[1]}" && ${3:-} != zotero ]]; }
    personal_report "$TMP/report" > "$TMP/summary"
    [[ $(wc -l < "$TMP/report") == 3 ]]
    grep -Fxq 'zotero: not installed' "$TMP/report"
    personal_report "$TMP/report" > "$TMP/summary"
    [[ $(wc -l < "$TMP/report") == 3 ]]
)
# Package iteration must not consume stdin: the AUR prompts need it.
(
    aur_ensure_helper() { :; }
    aur_install_target() {
        local answer
        IFS= read -r answer || return 1
        [[ $answer == "review:$1" ]] || return 1
        printf '%s\n' "$1" >> "$TMP/reviewed"
    }
    printf 'review:%s\n' "${aur[@]}" > "$TMP/answers"
    personal_aur_install < "$TMP/answers"
    [[ ${#PERSONAL_FAILURES[@]} == 0 ]]
    [[ $(cat "$TMP/reviewed") == "$(printf '%s\n' "${aur[@]}")" ]]
)
# Prepared mode never refreshes or upgrades again after the combined transaction.
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() { printf '%s\n' "$*" >> "$TMP/prepared"; }
    personal_official_install prepared
    [[ $(wc -l < "$TMP/prepared") == 2 ]]
    grep -Fq -- '-S --downloadonly' "$TMP/prepared"
    grep -Fq -- '-S --needed' "$TMP/prepared"
    if grep -Eq -- ' -Syu| -Su ' "$TMP/prepared"; then exit 1; fi
)
# A failed mutating optional transaction is fatal even when the database is consistent.
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() { [[ $3 != -S || $4 == --downloadonly ]]; }
    personal_check_database() { :; }
    if (personal_official_install prepared) > "$TMP/failure" 2>&1; then exit 1; fi
    grep -Fq 'Optional package transaction failed' "$TMP/failure"
)
# A database failure from the shared AUR handler must stop optional installs.
(
    aur_ensure_helper() { :; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    aur_yay_install() { return 1; }
    personal_check_database() { die 'Package database consistency check failed'; }
    if (personal_aur_install) > "$TMP/failure" 2>&1; then exit 1; fi
    grep -Fq 'Package database consistency check failed' "$TMP/failure"
)
# Failed optional batch downloads: retry, isolate a bad package, continue others.
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sleep() { :; }
    declare -A installed=()
    # shellcheck disable=SC2032
    pacman() { [[ $1 == -Dk || ${installed[${3:-none}]+yes} ]]; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() {
        local package=${!#}
        case "$3:$4" in
            -Syu:*|-Su:*) return 0 ;;
            -S:--downloadonly)
                if (( $# > 8 )); then printf 'batch\n' >> "$TMP/batch"; return 1; fi
                [[ $package != texlive-latexextra ]] ;;
            -S:--needed) installed[$package]=1; return 0 ;;
            *) return 1 ;;
        esac
    }
    personal_official_install
    [[ $(wc -l < "$TMP/batch") == 3 ]]
    [[ ${installed[texlive-xetex]+yes} && ${installed[texlive-fontsextra]+yes} && ${installed[npm]+yes} ]]
    [[ ! ${installed[texlive-latexextra]+yes} ]]
    [[ ${PERSONAL_FAILURES[0]} == 'texlive-latexextra: downloads or dependency resolution failed' ]]
)
# Required upgrade failure remains fatal; no optional installs are attempted.
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sleep() { :; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() { printf '%s\n' "$3" >> "$TMP/retries"; return 1; }
    if (personal_official_install) > "$TMP/failure" 2>&1; then exit 1; fi
    grep -Fq 'Required system upgrade downloads failed' "$TMP/failure"
    [[ $(cat "$TMP/retries") == $'-Syu\n-Syu\n-Syu' ]]
)
# A failed optional download must not hide a locked or inconsistent database.
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sleep() { :; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() { [[ $3 != -S ]]; }
    personal_check_database() { die 'Package database consistency check failed'; }
    if (personal_official_install) > "$TMP/failure" 2>&1; then exit 1; fi
    grep -Fq 'Package database consistency check failed' "$TMP/failure"
)
# A failed optional transaction with an inconsistent database remains fatal.
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    sudo() { [[ $3 != -S || $4 == --downloadonly ]]; }
    personal_check_database() { die 'Package database consistency check failed'; }
    if (personal_official_install) > "$TMP/failure" 2>&1; then exit 1; fi
    grep -Fq 'Package database consistency check failed' "$TMP/failure"
)
if bash "$ROOT/install.sh" --install-personal-packages --profile personal > "$TMP/failure" 2>&1; then exit 1; fi
printf '%s\n' 'PASS: personal packages tests'
