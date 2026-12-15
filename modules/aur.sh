#!/usr/bin/env bash
# Current AUR recipes are a deliberate trust choice. Never run makepkg or Yay as root.
aur_app_supported() {
    case "$1" in brave-bin|quarto-cli-bin|rstudio-desktop-bin|positron-ide-bin|localsend-bin|r-air-bin) return 0 ;; *) return 1 ;; esac
}
aur_helper_package() {
    if pacman -Q -- yay-bin >/dev/null 2>&1; then printf '%s\n' yay-bin
    elif pacman -Q -- yay >/dev/null 2>&1; then printf '%s\n' yay
    else return 1; fi
}
aur_helper_usable() { command -v yay >/dev/null && yay --version >/dev/null 2>&1; }
aur_bootstrap() (
    local package=$1 work revision
    case "$package" in yay|yay-bin) ;; *) die 'Invalid Yay bootstrap target.' ;; esac
    [[ $EUID != 0 ]] || die 'Yay bootstrap requires a normal user.'
    work=$(mktemp -d) || die 'Cannot create Yay bootstrap directory.'
    trap 'rm -rf -- "$work"' EXIT
    log "Bootstrapping $package from the current AUR recipe (normal user build)."
    git clone --depth 1 -- "https://aur.archlinux.org/$package.git" "$work/recipe" || die 'Cannot download Yay recipe.'
    cd "$work/recipe" || die 'Cannot enter Yay recipe directory.'
    revision=$(git rev-parse HEAD) || die 'Cannot identify Yay bootstrap revision.'
    log "Yay bootstrap recipe: $revision"
    makepkg --syncdeps --install --needed --noconfirm || die 'Yay bootstrap failed; inspect the package manager output.'
    if ! pacman -Q -- "$package" >/dev/null || ! aur_helper_usable; then
        die 'Yay installation verification failed.'
    fi
)
aur_logged() {
    if [[ -n $LOG_FILE ]]; then "$@" 2>&1 | tee -a "$LOG_FILE"; else "$@"; fi
}
aur_ensure_helper() {
    local package
    if package=$(aur_helper_package); then
        if aur_helper_usable; then return 0; fi
        log 'Installed Yay is unusable; rebuilding its existing package after the official upgrade.'
    else
        if command -v yay >/dev/null; then die 'Unmanaged Yay executable; install yay or yay-bin first.'; fi
        package=yay-bin
    fi
    aur_logged aur_bootstrap "$package" || die 'Yay bootstrap failed; stop and inspect.'
}
aur_yay_install() (
    local package=$1 work
    case "$package" in yay|yay-bin) ;; *) aur_app_supported "$package" || die 'Unsupported AUR target.' ;; esac
    [[ $EUID != 0 ]] || die 'Yay requires a normal user.'
    work=$(mktemp -d) || die 'Cannot create private Yay configuration.'
    trap 'rm -rf -- "$work"' EXIT
    mkdir -p "$work/build" || die 'Cannot create Yay build directory.'
    # Do not read or overwrite a user's Yay config, including custom makepkg flags/hooks.
    # Keep build files separate from ordinary Yay usage; use current recipes, no DB refresh.
    XDG_CONFIG_HOME="$work" yay -S --aur --needed --noconfirm --redownloadall \
        --answerclean None --answerdiff None --answeredit None --noremovemake \
        --sudoflags=-n --builddir "$work/build" -- "$package" || return 1
    pacman -Q -- "$package" || return 1
)
aur_install_target() {
    local package=$1
    log "Installing/updating AUR target with Yay: $package"
    if aur_logged aur_yay_install "$package"; then return 0; fi
    # Yay may fail at download, build or transaction time. Never replay blindly.
    personal_check_database
    return 1
}
aur_update_helper() {
    local package
    aur_ensure_helper
    package=$(aur_helper_package) || die 'Cannot identify installed Yay package.'
    aur_install_target "$package" || die 'Yay update failed; inspect before continuing.'
    aur_helper_usable || die 'Updated Yay is unusable.'
}
