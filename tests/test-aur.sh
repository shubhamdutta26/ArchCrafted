#!/usr/bin/env bash
# Offline fixtures; no package manager or network calls.
# Mock functions are invoked indirectly by sourced modules.
# shellcheck disable=SC2329,SC2032
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/aur.sh
source "$ROOT/modules/aur.sh"
# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
LOG_FILE=$TMP/log
for target in brave-bin quarto-cli-bin rstudio-desktop-bin positron-ide-bin localsend-bin r-air-bin; do aur_app_supported "$target"; done
if aur_app_supported noctalia-greeter || aur_app_supported --refresh || aur_app_supported yay-bin; then exit 1; fi
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    command() { return 1; }
    aur_helper_package() { return 1; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    aur_bootstrap() { printf '%s\n' "$*" >> "$TMP/bootstrap"; }
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    personal_check_database() { :; }
    aur_ensure_helper
    grep -Fxq yay-bin "$TMP/bootstrap"
    aur_helper_package() { printf '%s\n' yay; }
    aur_helper_usable() { return 0; }
    aur_ensure_helper
    [[ $(wc -l < "$TMP/bootstrap") == 1 ]]
    aur_helper_usable() { return 1; }
    aur_ensure_helper
    [[ $(tail -1 "$TMP/bootstrap") == 'yay repair' ]]
)
(
    aur_ensure_helper() { :; }
    aur_helper_package() { printf '%s\n' yay-bin; }
    aur_helper_usable() { :; }
    aur_install_target() { printf '%s\n' "$1" >> "$TMP/helper-update"; }
    aur_update_helper
    grep -Fxq yay-bin "$TMP/helper-update"
)
(
    # shellcheck disable=SC2317 # Mock invoked indirectly by the sourced module.
    aur_yay_install() { printf '%s\n' "$1" >> "$TMP/targets"; [[ $1 != localsend-bin ]]; }
    personal_check_database() { printf 'checked\n' >> "$TMP/db"; }
    aur_install_target brave-bin
    if aur_install_target localsend-bin; then exit 1; fi
    aur_install_target r-air-bin
    [[ $(cat "$TMP/targets") == $'brave-bin\nlocalsend-bin\nr-air-bin' ]]
    [[ $(cat "$TMP/db") == checked ]]
)
# Exercise the real wrapper when running as a normal user, with only fake executables.
if (( EUID != 0 )); then
    (
        sudo() { [[ $* == -k ]]; }
        aur_require_terminal() { :; }
        aur_review_recipe() { :; }
        git() {
            if [[ $1 == clone ]]; then
                [[ "${*: -2:1}" == https://aur.archlinux.org/yay-bin.git ]] || return 1
                mkdir -p "${!#}"
            elif [[ $* == 'rev-parse HEAD' ]]; then printf '%040d\n' 1
            else return 1; fi
        }
        makepkg() {
            printf '%s\n' "$@" > "$TMP/makepkg-args"
            printf '%s\n' "$XDG_CONFIG_HOME" > "$TMP/makepkg-config"
            [[ $MAKEPKG_CONF == /etc/makepkg.conf ]] || return 1
            [[ $(cat "$XDG_CONFIG_HOME/pacman/makepkg.conf") == 'PACMAN_AUTH=(sudo -k)' ]] || return 1
            return "${mock_makepkg_status:-0}"
        }
        pacman() { [[ $* == '-Q -- yay-bin' ]]; }
        aur_helper_usable() { :; }
        aur_bootstrap yay-bin
        [[ $(cat "$TMP/makepkg-args") == $'--syncdeps\n--install\n--needed' ]]
        [[ ! -e $(cat "$TMP/makepkg-config") ]]
        mock_makepkg_status=14
        if (aur_bootstrap yay-bin); then exit 1; fi
        [[ ! -e $(cat "$TMP/makepkg-config") ]]
        if (aur_bootstrap arbitrary); then exit 1; fi
    )
    (
        sudo() { [[ $* == -k ]]; }
        aur_require_terminal() { :; }
        yay() {
            [[ $MAKEPKG_CONF == /etc/makepkg.conf && $(cat "$XDG_CONFIG_HOME/pacman/makepkg.conf") == 'PACMAN_AUTH=(sudo -k)' ]] || return 1
            printf '%s\n' "$@" > "$TMP/yay-args"; printf '%s\n' "$XDG_CONFIG_HOME" > "$TMP/yay-config"; }
        pacman() { [[ $* == '-Q -- brave-bin' ]]; }
        aur_yay_install brave-bin
        grep -Fxq -- -S "$TMP/yay-args"
        grep -Fxq -- --aur "$TMP/yay-args"
        grep -Fxq -- --needed "$TMP/yay-args"
        grep -Fxq -- --confirm "$TMP/yay-args"
        grep -Fxq -- --diffmenu "$TMP/yay-args"
        if grep -Fxq -- --nosudoloop "$TMP/yay-args"; then exit 1; fi
        grep -Fxq -- --sudoflags=-k "$TMP/yay-args"
        if grep -Eq -- '^--(noconfirm|answerdiff|sudoflags=-n)$' "$TMP/yay-args"; then exit 1; fi
        [[ $(tail -1 "$TMP/yay-args") == brave-bin ]]
        [[ ! -e $(cat "$TMP/yay-config") ]]
        if grep -Eq -- '^(-y|-Syu|--refresh|--skipchecksums|--skippgpcheck)$' "$TMP/yay-args"; then exit 1; fi
        if (aur_yay_install noctalia-greeter); then exit 1; fi
        if aur_yay_install localsend-bin; then exit 1; fi # success without installed package is failure
    )
fi
printf '%s\n' 'PASS: Yay fixtures'
