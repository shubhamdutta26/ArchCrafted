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
    aur_bootstrap() { printf '%s\n' "$1" >> "$TMP/bootstrap"; }
    aur_ensure_helper
    grep -Fxq yay-bin "$TMP/bootstrap"
    aur_helper_package() { printf '%s\n' yay; }
    aur_helper_usable() { return 0; }
    aur_ensure_helper
    [[ $(wc -l < "$TMP/bootstrap") == 1 ]]
    aur_helper_usable() { return 1; }
    aur_ensure_helper
    [[ $(tail -1 "$TMP/bootstrap") == yay ]]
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
        git() {
            if [[ $1 == clone ]]; then
                [[ "${*: -2:1}" == https://aur.archlinux.org/yay-bin.git ]] || return 1
                mkdir -p "${!#}"
            elif [[ $* == 'rev-parse HEAD' ]]; then printf '%040d\n' 1
            elif [[ $* == 'hash-object -t tree /dev/null' ]]; then printf '%040d\n' 2
            elif [[ $1 == --no-pager && $2 == diff ]]; then printf '%s\n' 'recipe contents'; return "${mock_diff_status:-0}"
            elif [[ $* == 'status --porcelain --untracked-files=all' ]]; then
                printf '%s' "${mock_changes:-}"
                return "${mock_status_failure:-0}"
            else return 1; fi
        }
        makepkg() {
            printf '%s\n' "$@" > "$TMP/makepkg-args"
            printf '%s\n' "$XDG_CONFIG_HOME" > "$TMP/makepkg-config"
            [[ $MAKEPKG_CONF == /etc/makepkg.conf ]] || return 1
            [[ $(cat "$XDG_CONFIG_HOME/pacman/makepkg.conf") == 'PACMAN_AUTH=(sudo -n)' ]] || return 1
            return "${mock_makepkg_status:-0}"
        }
        pacman() { [[ $* == '-Q -- yay-bin' ]]; }
        aur_helper_usable() { :; }
        # No terminal means no download/build, even with a piped affirmative answer.
        if (aur_bootstrap yay-bin) <<< yes; then exit 1; fi
        [[ ! -e $TMP/makepkg-args ]]
        aur_review_terminal() { :; } # Fixture only: simulate terminal input via here-string.
        for answer in '' no y; do
            if (aur_bootstrap yay-bin) <<< "$answer"; then exit 1; fi
            [[ ! -e $TMP/makepkg-args ]]
        done
        if (aur_bootstrap yay-bin) </dev/null; then exit 1; fi
        if (mock_diff_status=1 aur_bootstrap yay-bin) <<< yes; then exit 1; fi
        if (mock_changes=' M PKGBUILD' aur_bootstrap yay-bin) <<< yes; then exit 1; fi
        if (mock_status_failure=1 aur_bootstrap yay-bin) <<< yes; then exit 1; fi
        [[ ! -e $TMP/makepkg-args ]]
        run_logged aur_bootstrap yay-bin <<< yes
        grep -Fq 'Yay bootstrap recipe approved:' "$LOG_FILE"
        grep -Fq 'Yay bootstrap completed:' "$LOG_FILE"
        grep -Fq 'recipe contents' "$LOG_FILE"
        [[ $(cat "$TMP/makepkg-args") == $'--syncdeps\n--install\n--needed' ]]
        [[ ! -e $(cat "$TMP/makepkg-config") ]]
        mock_makepkg_status=14
        if (aur_bootstrap yay-bin) <<< yes; then exit 1; fi
        [[ ! -e $(cat "$TMP/makepkg-config") ]]
        if (aur_bootstrap arbitrary); then exit 1; fi
    )
    (
        yay() {
            printf '%s\n' "$@" > "$TMP/yay-args"
            printf '%s\n' "$XDG_CONFIG_HOME" > "$TMP/yay-config"
            mkdir -p "$XDG_CONFIG_HOME/build/brave-bin/.git" "$XDG_CONFIG_HOME/build/dependency/.git"
            return "${mock_yay_status:-0}"
        }
        git() { [[ $1 == -C && $3 == rev-parse && $4 == --verify && $5 == HEAD ]] && printf '%040d\n' 3; }
        pacman() { [[ $* == '-Q -- brave-bin' ]]; }
        if aur_yay_install brave-bin </dev/null; then exit 1; fi
        [[ ! -e $TMP/yay-args ]]
        aur_review_terminal() { :; }
        run_logged aur_yay_install brave-bin
        grep -Fq 'Yay recipe observed: brave-bin ' "$LOG_FILE"
        grep -Fq 'Yay recipe observed: dependency ' "$LOG_FILE"
        grep -Fq 'Yay transaction completed: brave-bin' "$LOG_FILE"
        grep -Fxq -- -S "$TMP/yay-args"
        grep -Fxq -- --aur "$TMP/yay-args"
        grep -Fxq -- --needed "$TMP/yay-args"
        grep -Fxq -- --diffmenu "$TMP/yay-args"
        [[ $(grep -A1 -Fx -- --answerdiff "$TMP/yay-args" | tail -1) == All ]]
        if grep -Fxq -- --noconfirm "$TMP/yay-args"; then exit 1; fi
        if mock_yay_status=1 aur_yay_install brave-bin; then exit 1; fi
        grep -Fq 'Yay transaction failed or was declined: brave-bin' "$LOG_FILE"
        [[ $(tail -1 "$TMP/yay-args") == brave-bin ]]
        [[ ! -e $(cat "$TMP/yay-config") ]]
        if grep -Eq -- '^(-y|-Syu|--refresh|--skipchecksums|--skippgpcheck)$' "$TMP/yay-args"; then exit 1; fi
        aur_yay_install brave-bin rebuild
        grep -Fxq -- --rebuild "$TMP/yay-args"
        grep -Fxq -- --diffmenu "$TMP/yay-args"
        [[ $(grep -A1 -Fx -- --answerdiff "$TMP/yay-args" | tail -1) == All ]]
        if grep -Eq -- '^(--needed|--noconfirm|--rebuildall|--rebuildtree)$' "$TMP/yay-args"; then exit 1; fi
        if (aur_yay_install noctalia-greeter rebuild); then exit 1; fi
        if (aur_yay_install noctalia-greeter); then exit 1; fi
        if aur_yay_install localsend-bin; then exit 1; fi # success without installed package is failure
    )
fi
(
    mkdir "$TMP/recipe"
    cd "$TMP/recipe"
    git init -q
    printf '%s\n' 'pkgname=yay-bin' > PKGBUILD
    git add PKGBUILD
    git -c user.name=Fixture -c user.email=fixture@example.invalid -c commit.gpgsign=false commit -qm first
    printf '%s\n' '# install script' > yay.install
    git add yay.install
    git -c user.name=Fixture -c user.email=fixture@example.invalid -c commit.gpgsign=false commit -qm second
    git clone --quiet --depth 1 "file://$TMP/recipe" "$TMP/shallow"
    cd "$TMP/shallow"
    aur_review_bootstrap "$(git rev-parse HEAD)" <<< yes > "$TMP/full-diff"
    grep -Fq '+pkgname=yay-bin' "$TMP/full-diff"
    grep -Fq '+# install script' "$TMP/full-diff"
)
printf '%s\n' 'PASS: Yay fixtures, review gate, revisions and cancellation'
