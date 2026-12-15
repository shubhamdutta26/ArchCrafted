#!/usr/bin/env bash
# Personal packages: trusted official repositories and current AUR recipes via Yay.
personal_package_dir() { printf '%s\n' "$ROOT/profiles/personal/packages"; }
personal_package_plan() {
    local directory file label
    directory=$(personal_package_dir)
    for file in official aur; do
        if [[ $file == official ]]; then label='personal official packages'; else label='personal AUR packages via Yay'; fi
        printf '\n[%s]\n' "$label"
        package_targets "$directory/$file.txt" | sed 's/^/  /'
    done
}
# Optional failures are kept in the calling shell until final reporting.
PERSONAL_FAILURES=()
personal_reset_failures() { PERSONAL_FAILURES=(); }
personal_failure() {
    PERSONAL_FAILURES+=("$1: $2")
    log "WARNING: $1: $2"
}
personal_failure_recorded() {
    local entry
    for entry in "${PERSONAL_FAILURES[@]}"; do
        [[ $entry == "$1: "* ]] && return 0
    done
    return 1
}
personal_check_database() {
    [[ ! -e /var/lib/pacman/db.lck ]] || die 'Pacman database is locked; stop and inspect.'
    pacman -Dk || die 'Package database consistency check failed; stop and inspect.'
}
personal_report() {
    local file package directory
    directory=$(personal_package_dir)
    for file in official aur; do
        while IFS= read -r package || [[ -n $package ]]; do
            [[ -z $package || $package == \#* ]] && continue
            if ! pacman -Q -- "$package" >/dev/null 2>&1 && ! personal_failure_recorded "$package"; then
                personal_failure "$package" 'not installed'
            fi
        done < "$directory/$file.txt"
    done
    if (( ${#PERSONAL_FAILURES[@]} )); then
        log 'Optional package failures (desktop setup can still complete):'
        for package in "${PERSONAL_FAILURES[@]}"; do log "  $package"; done
        if [[ -n ${1:-} ]]; then printf '%s\n' "${PERSONAL_FAILURES[@]}" > "$1"; fi
        log 'Retry optional packages later with --install-personal-packages after resolving the errors.'
    else
        log 'All requested personal packages are installed.'
    fi
}
personal_aur_install() {
    local package
    aur_ensure_helper
    while IFS= read -r package || [[ -n $package ]]; do
        [[ -z $package || $package == \#* ]] && continue
        aur_app_supported "$package" && [[ $package != brave-bin ]] || die "Unsupported personal AUR target: $package"
        if ! aur_install_target "$package"; then
            personal_failure "$package" 'Yay installation or update failed; inspect log'
        fi
    done < "$(personal_package_dir)/aur.txt"
}
# Preserve failure status while recording package-manager diagnostics in the private log.
personal_pacman() {
    if [[ -n $LOG_FILE ]]; then
        sudo -n pacman "$@" 2>&1 | tee -a "$LOG_FILE"
    else
        sudo -n pacman "$@"
    fi
}
# Retry download-only operations, without disabling signature checks.
personal_official_download() {
    local action=$1 attempt
    shift
    for attempt in 1 2 3; do
        if personal_pacman "$action" --downloadonly --needed --noconfirm -- "$@"; then return 0; fi
        if (( attempt < 3 )); then
            log "Download preparation failed (attempt $attempt/3); retrying with the existing pacman cache."
            sleep "$(( attempt * 5 ))"
        fi
    done
    return 1
}
personal_optional_one() {
    local package=$1
    if pacman -Q -- "$package" >/dev/null 2>&1; then return 0; fi
    if [[ $package == proton-vpn-gtk-app ]] && ! pacman -Q -- gnome-keyring >/dev/null 2>&1; then
        personal_failure "$package" 'GNOME Keyring unavailable; avoiding ChiPass fallback'; return 0
    fi
    if ! personal_official_download -S "$package"; then
        personal_check_database
        personal_failure "$package" 'downloads or dependency resolution failed'; return 0
    fi
    if ! personal_pacman -S --needed --noconfirm -- "$package"; then
        personal_check_database
        die "Optional package transaction failed: $package; stop and inspect."
    fi
}
# Yay resolves recipe dependencies; keep the bootstrap tools available for standalone use.
personal_official_targets() {
    package_targets "$(personal_package_dir)/official.txt"
}
personal_official_install() {
    local mode=${1:-standalone} entries package
    local -a unique=()
    entries=$(personal_official_targets) || die 'Cannot collect optional package targets.'
    if [[ -n $entries ]]; then mapfile -t unique <<< "$entries"; fi
    case "$mode" in
        prepared) ;; # Full combined transaction has already succeeded.
        standalone|update)
            personal_official_download -Syu || die 'Required system upgrade downloads failed; cannot safely continue.'
            personal_pacman -Su --needed --noconfirm || die 'Required system upgrade failed; cannot safely continue.' ;;
        *) die 'Invalid personal package mode.' ;;
    esac
    (( ${#unique[@]} )) || return 0
    if personal_official_download -S "${unique[@]}"; then
        if ! personal_pacman -S --needed --noconfirm -- "${unique[@]}"; then
            personal_check_database
            die 'Optional package transaction failed; stop and inspect pacman output.'
        fi
    else
        personal_check_database
        log 'Optional batch downloads failed; isolating individual packages.'
        for package in "${unique[@]}"; do personal_optional_one "$package"; done
    fi
}
personal_packages_install() {
    validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    personal_reset_failures
    personal_official_install "${1:-standalone}"
    # Standalone personal installs also work on a base Arch system without build tools.
    if [[ ${1:-standalone} != prepared ]]; then
        personal_pacman -S --needed --noconfirm -- base-devel git || die 'Cannot install Yay build prerequisites.'
    fi
    personal_aur_install
}
personal_packages_standalone() (
    local keeper=''
    security_package_policy
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    trap 'kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; sudo -k >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    personal_packages_install
    personal_report "${LOG_FILE}.optional-failures.txt"
    if (( ${#PERSONAL_FAILURES[@]} )); then exit 2; fi
)
