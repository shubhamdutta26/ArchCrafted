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
        log_detail 'All requested personal packages are installed.'
    fi
}
personal_aur_install() {
    local package
    local -a targets=()
    aur_ensure_helper
    # Keep stdin connected to the user's terminal for Yay review and sudo.
    mapfile -t targets < "$(personal_package_dir)/aur.txt" || die 'Cannot read personal AUR manifest.'
    for package in "${targets[@]}"; do
        [[ -z $package || $package == \#* ]] && continue
        if ! aur_app_supported "$package" || [[ $package == brave-bin ]]; then
            die "Unsupported personal AUR target: $package"
        fi
        if ! aur_install_target "$package"; then
            personal_failure "$package" 'Yay installation or update failed; inspect terminal output'
        fi
    done
}
# Use the shared terminal-preserving transaction runner.
personal_pacman() { package_pacman "$@"; }
# Retry download-only operations, without disabling signature checks.
personal_official_download() { package_download_retry personal_pacman "$@"; }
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
# After a successful full upgrade, only skip targets whose installed version
# exactly matches the first enabled repository entry. Missing or ambiguous
# packages still use the existing download/transaction/failure handling.
personal_pending_official() {
    local installed synced name version repo rest package
    local -A local_versions=() repo_versions=()
    installed=$(LC_ALL=C pacman -Q) || return 1
    synced=$(LC_ALL=C pacman -Sl) || return 1
    [[ -n $installed && -n $synced ]] || return 1
    while read -r name version rest; do
        [[ -n $name && -n $version && -z $rest ]] || return 1
        local_versions[$name]=$version
    done <<< "$installed"
    while read -r repo name version rest; do
        [[ -n $repo && -n $name && -n $version ]] || return 1
        # pacman -Sl enumerates repos in configuration order.
        if [[ ! ${repo_versions[$name]+present} ]]; then repo_versions[$name]=$version; fi
    done <<< "$synced"
    for package in "$@"; do
        if [[ -z ${local_versions[$package]:-} || ${local_versions[$package]} != "${repo_versions[$package]:-}" ]]; then
            printf '%s\n' "$package"
        fi
    done
    return 0
}
personal_official_install() {
    local mode=${1:-standalone} entries package pending
    if (( $# )); then shift; fi
    local -a upgrade_targets=("$@")
    local -a upgrade_confirmation=(--noconfirm)
    local -a unique=()
    entries=$(personal_official_targets) || die 'Cannot collect optional package targets.'
    if [[ -n $entries ]]; then mapfile -t unique <<< "$entries"; fi
    case "$mode" in
        prepared) ;; # Full combined transaction has already succeeded.
        standalone|update|full)
            # Keep download preparation retryable and noninteractive. Only
            # interactive update modes ask before the actual full upgrade.
            if [[ $mode != standalone ]]; then upgrade_confirmation=(); fi
            personal_official_download -Syu "${upgrade_targets[@]}" || die 'Required system upgrade downloads failed; cannot safely continue.'
            if (( ${#upgrade_targets[@]} )); then
                personal_pacman -Su --needed "${upgrade_confirmation[@]}" -- "${upgrade_targets[@]}" || die 'Required system upgrade failed; cannot safely continue.'
            else
                personal_pacman -Su --needed "${upgrade_confirmation[@]}" || die 'Required system upgrade failed; cannot safely continue.'
            fi ;;
        *) die 'Invalid personal package mode.' ;;
    esac
    (( ${#unique[@]} )) || return 0
    if [[ $mode == update ]]; then
        if pending=$(personal_pending_official "${unique[@]}"); then
            unique=()
            if [[ -n $pending ]]; then mapfile -t unique <<< "$pending"; fi
            if (( ${#unique[@]} == 0 )); then
                log_detail 'Personal official packages are current; skipping optional package transactions.'
                return 0
            fi
            log "Personal official packages needing attention: ${#unique[@]}."
        else
            log 'Cannot compare official package inventories; checking all personal targets normally.'
        fi
    fi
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
    local auth_slot=$2
    validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    personal_reset_failures
    personal_official_install "${1:-standalone}"
    # Standalone personal installs also work on a base Arch system without build tools.
    if [[ ${1:-standalone} != prepared ]]; then
        personal_pacman -S --needed --noconfirm -- base-devel git || die 'Cannot install Yay build prerequisites.'
    fi
    sudo_keepalive_stop "$auth_slot"
    sudo_forget
    personal_aur_install
}
personal_packages_standalone() (
    # shellcheck disable=SC2034 # Keeper is read and written via the shared nameref.
    local keeper=''
    [[ -t 0 ]] || die 'Run personal package installation in an interactive terminal.'
    security_package_policy
    sudo_keepalive_start keeper
    trap 'sudo_keepalive_stop keeper; sudo -k >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    personal_packages_install standalone keeper
    personal_report "${LOG_FILE}.optional-failures.txt"
    if (( ${#PERSONAL_FAILURES[@]} )); then exit 2; fi
)
