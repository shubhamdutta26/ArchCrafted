#!/usr/bin/env bash
# Full install is a clean-VM operation, not a migration or transaction rollback.
workflow_guard() {
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && -z ${SSH_CONNECTION:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local TTY.'
    [[ ${XDG_CONFIG_HOME:-$HOME/.config} == "$HOME/.config" && ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" ]] || die 'Standard XDG paths required.'
    systemctl is-active --quiet NetworkManager.service || die 'NetworkManager must already be running.'
    systemctl --user show-environment >/dev/null || die 'Working systemd user session required.'
    pacman -Q linux >/dev/null || die 'Standard Arch linux kernel required.'
    [[ -z ${NOCTALIA_CONFIG_HOME:-} && -z ${NOCTALIA_STATE_HOME:-} ]] || die 'Custom Noctalia paths are not supported by the desktop installer.'
    if [[ ${1:-vanilla} == personal ]]; then
        [[ ! -e $HOME/.XCompose && ! -L $HOME/.XCompose ]] || die 'Existing XCompose; use a fresh VM or review separately.'
        [[ -z ${XCOMPOSEFILE:-} || $XCOMPOSEFILE == "$HOME/.XCompose" ]] || die 'Custom XCompose path is not supported.'
    fi
    desktop_guard_user "$HOME/.config" "$HOME/.local/state"
    desktop_guard_greeter
    desktop_guard_packages
    integration_guard_packages
    apps_guard
    services_guard
    security_guard_firewall "${1:-vanilla}"
    security_guard_nft_file "${1:-vanilla}"
    security_guard_config /etc/sysctl.d/90-arch-desktop.conf "$ROOT/config/security/90-arch-desktop.conf"
    read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit" >/dev/null || die 'Reviewed LazyVim pin required.'
}
workflow_inventory() {
    local directory=$1 label=$2
    pacman -Q > "$directory/$label.packages.txt"
    pacman -Qqe > "$directory/$label.explicit.txt"
}
workflow_required_packages() (
    local profile=$1 work rules
    local -a files=("$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt" "$ROOT/packages/apps.txt" "$ROOT/packages/security.txt")
    # Check live rules before installing packages, not only at security setup.
    if command -v nft >/dev/null 2>&1; then
        rules=$(sudo -n nft list ruleset) || die 'Cannot inspect firewall.'
        [[ -z $rules ]] || die 'Existing live nftables rules; refusing to modify.'
    fi
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    hardware_packages /sys/bus/pci/devices > "$work/hardware.txt" || die 'Hardware inspection failed.'
    files+=("$work/hardware.txt")
    case "$profile" in
        vanilla) ;;
        personal) files+=("$(personal_package_dir)/desktop-required.txt") ;;
        *) die 'Invalid desktop profile.' ;;
    esac
    log 'Stage 1: full Arch upgrade and required package installation.'
    required_package_stage combined "${files[@]}" 2>&1 | tee -a "$LOG_FILE" || die 'Required package stage failed; restore the snapshot.'
    required_package_stage prepared "${files[@]}"
)
workflow_steps() {
    local profile=${1:-vanilla} repo installed
    WORKFLOW_GREETER_MODE=official
    workflow_required_packages "$profile"
    if [[ $profile == personal ]]; then
        repo=$(greeter_checked_repository_version) || exit 1
        installed=$(pacman -Q noctalia-greeter) || die 'Official greeter must be installed first.'
        [[ $installed == "noctalia-greeter $repo" ]] || die 'Installed greeter does not match the official repository version.'
        if greeter_version_supported "$repo" && greeter_prepare_build_dependencies; then
            WORKFLOW_GREETER_MODE=custom
        else
            WORKFLOW_GREETER_MODE=official-fallback
            log "WARNING: Official greeter $repo retained (unreviewed version or unavailable build dependencies); skipping personal greeter appearance and sync setup."
        fi
    fi
    log 'Stage 2: desktop configuration.'
    desktop_install prepared
    log 'Stage 3: applications and reviewed packages.'
    apps_install defer-lazyvim
    if [[ $profile == personal ]]; then
        personal_packages_install prepared
        if ! sudo -n /usr/bin/python3 -B "$ROOT/scripts/setup-greetd-keyring.py"; then
            log 'WARNING: Optional greetd keyring integration skipped; review before enabling automatic unlock.'
        fi
    fi
    log 'Stage 4: hardware, services and security.'
    integration_install prepared
    security_install "$profile" prepared
    if [[ $WORKFLOW_GREETER_MODE == custom ]]; then
        greeter_install_custom install prepared
        sudo -n /usr/bin/python3 -B "$ROOT/scripts/install-personal-greeter.py"
        # Official constrained appearance-sync authorization for this login user only.
        sudo -n /usr/bin/noctalia-greeter passwordless-sync enable "$(id -un)"
    fi
    # Last privileged setup: no authentication changes during package/greeter transactions.
    security_configure_fingerprint
}
workflow_user_setup() {
    local profile=$1
    case "$profile" in
        vanilla) ;;
        personal) ;;
        *) die 'Invalid desktop profile.' ;;
    esac
    python3 "$ROOT/scripts/desktop_preferences.py"
    python3 "$ROOT/scripts/desktop_prompt.py"
    bash "$ROOT/scripts/setup-git.sh" --apply
    python3 "$ROOT/scripts/install-updater.py"
    if [[ $profile == personal ]]; then
        python3 "$ROOT/scripts/install-personal-fonts.py"
        python3 "$ROOT/scripts/install-personal-cursor.py"
        printf '%s\n' 'Applying personal desktop profile before first login.'
        if [[ ${WORKFLOW_GREETER_MODE:-custom} == official-fallback ]]; then
            bash "$ROOT/scripts/apply-desktop.sh" --apply --no-greeter-sync --require-lazyvim
        else
            bash "$ROOT/scripts/apply-desktop.sh" --apply --require-lazyvim
        fi
        python3 "$ROOT/scripts/app-compat.py" --apply
        python3 "$ROOT/scripts/personal-dotfiles.py" --apply
    fi
    python3 "$ROOT/scripts/provision-updater-widget.py" "$profile"
}
workflow_install() (
    local run keeper='' work='' lock lazy_commit profile=$1
    local WORKFLOW_GREETER_MODE=official
    workflow_guard "$profile"
    lock="$(dirname "$LOG_FILE")/install.lock"
    # Persistent lock on failure: a partial package transaction is not safe to retry blindly.
    mkdir -- "$lock" || die 'Previous or concurrent installation detected; restore clean snapshot before retrying.'
    run=$(mktemp -d -- "$(dirname "$LOG_FILE")/install.XXXXXXXX")
    printf '%s\n' "$run" > "$lock/run"
    # Keep the diagnostic log discoverable even when installation fails.
    printf '%s\n' "$LOG_FILE" > "$run/log-path"
    trap 'if [[ -n $keeper ]]; then kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; fi; if [[ -n $work ]]; then rm -rf -- "$work"; fi; sudo -k >/dev/null 2>&1 || true; if [[ ! -f $run/complete ]]; then printf "Incomplete install: %s. Restore the pre-install snapshot.\n" "$run" >&2; fi' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    workflow_inventory "$run" before
    cp -- "$ROOT/VERSION" "$run/installer-version"
    printf '%s\n' "$profile" > "$run/desktop-profile"
    cp -- "$ROOT/sources/"*.commit "$run/"
    log "Inventory and recovery record: $run"
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    workflow_steps "$profile"
    # No sudo timestamp while executing the LazyVim bootstrap or its plugins.
    kill "$keeper" 2>/dev/null || true
    wait "$keeper" 2>/dev/null || true
    keeper=''
    sudo -k
    log 'Stage 5: unprivileged editor and desktop profile setup.'
    strata_configure_portal
    lazy_commit=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit") || die 'Missing LazyVim pin.'
    work=$(mktemp -d)
    lazyvim_prepare "$work/lazyvim" "$lazy_commit"
    lazyvim_install "$work/lazyvim" "$profile"
    cp -- "$HOME/.config/nvim/lazy-lock.json" "$run/lazy-lock.json"
    verify_manifest_packages
    workflow_user_setup "$profile" 2>&1 | tee -a "$LOG_FILE"
    if [[ $profile == personal ]]; then
        required_package_stage prepared "$(personal_package_dir)/desktop-required.txt"
        if [[ $WORKFLOW_GREETER_MODE == custom ]]; then
            required_package_stage prepared "$(personal_package_dir)/greeter-build.txt"
        fi
    fi
    workflow_inventory "$run" after
    printf '%s\n' "$WORKFLOW_GREETER_MODE" > "$run/greeter-mode"
    if [[ $profile == personal ]]; then
        personal_report "$run/personal-package-failures.txt"
    fi
    touch "$run/complete"
    if [[ $WORKFLOW_GREETER_MODE == official-fallback ]]; then
        log 'WARNING: Personal greeter customizations skipped; official greeter retained. Review the custom recipe before enabling those features.'
    fi
    # Keep the lock as a completion marker: this is an installer, not an updater.
    if [[ $profile == personal && ${#PERSONAL_FAILURES[@]} -gt 0 ]]; then
        log "Desktop installation complete; personal packages incomplete. Record: $run. See the failure report and retry separately."
        exit 2
    fi
    log "Installation finished. Record: $run. Reboot manually and run acceptance tests."
)

# Read the completed local installation record without creating a log or using sudo.
workflow_installed_profile() {
    local state=$1 run profile=vanilla
    [[ -f $state/install.lock/run ]] || die 'Full installation record required.'
    run=$(cat "$state/install.lock/run") || return 1
    [[ $run == "$state/install."* && -f $run/complete ]] || die 'Complete installation record required.'
    if [[ -f $run/desktop-profile ]]; then
        profile=$(cat "$run/desktop-profile") || return 1
    fi
    case $profile in personal|vanilla) printf '%s\n' "$profile" ;; *) die 'Invalid installed profile.' ;; esac
}
workflow_news_review() {
    # Keep the review before any package writes or sudo prompt. A declined
    # review stops the update; read-only CLI commands never call this helper.
    python3 "$ROOT/scripts/review-arch-news.py" "$(dirname "$LOG_FILE")" 2>&1 | tee -a "$LOG_FILE"
}

workflow_pacdiff_report() {
    local pending
    # The full upgrade installs pacman-contrib if necessary. Output-only mode
    # lists config files without launching an editor or modifying anything.
    if ! pending=$(sudo -n pacdiff -o --nocolor 2>&1); then
        log 'WARNING: Could not check pending package configuration files. Run sudo pacdiff -o manually.'
        [[ -z $pending ]] || log "$pending"
    elif [[ -n $pending ]]; then
        log 'WARNING: Package configuration files need review (no changes made):'
        log "$pending"
        log 'Compare and merge manually; see docs/MAINTENANCE.md.'
    else
        log 'No pending .pacnew, .pacsave or .pacorig files reported by pacdiff.'
    fi
}

workflow_update() (
    local keeper='' personal=false profile mode=${1:-routine} package_mode=update greeter_mode=''
    local -a upgrade_targets=()
    profile=$(workflow_installed_profile "$(dirname "$LOG_FILE")") || exit 1
    [[ -t 0 ]] || die 'Run updates in an interactive terminal.'
    case $mode in
        routine) ;;
        full) package_mode=full ;;
        rebuild-greeter) [[ $profile == personal ]] || die 'Custom greeter rebuild requires the personal profile.'; greeter_mode=force ;;
        *) die 'Invalid update mode.' ;;
    esac
    pacman -Q brave-bin >/dev/null || die 'Expected Brave package missing.'
    security_package_policy
    if [[ $profile == personal ]]; then
        personal=true
        validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    fi
    # Migrate existing installs during the full transaction, never with a partial upgrade.
    if ! pacman -Q -- pacman-contrib >/dev/null 2>&1; then upgrade_targets+=(pacman-contrib); fi
    workflow_news_review || die 'Arch news review incomplete; update stopped before package changes.'
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    trap 'kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; sudo -k >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ $personal == true ]]; then
        personal_reset_failures
        personal_official_install "$package_mode" "${upgrade_targets[@]}"
        greeter_update "$greeter_mode" 2>&1 | tee -a "$LOG_FILE"
    else
        sudo -n pacman -Syu --needed --noconfirm -- "${upgrade_targets[@]}" 2>&1 | tee -a "$LOG_FILE"
    fi
    if [[ $mode == full ]]; then
        # Read by aur_target_current in modules/aur.sh; full mode bypasses the snapshot.
        # shellcheck disable=SC2034
        AUR_UPDATE_VERSIONS=()
    elif ! aur_prepare_update_snapshot "$profile"; then
        log 'AUR metadata unavailable; checking managed targets individually with Yay.'
    fi
    aur_update_helper
    brave_install
    if [[ $personal == true ]]; then
        personal_aur_install
        personal_report "${LOG_FILE}.optional-failures.txt"
    fi
    workflow_pacdiff_report
    if (( ${#PERSONAL_FAILURES[@]} )); then
        log 'System update completed with personal package failures; see the optional failure report.'
        exit 2
    fi
    log 'System update finished. Use Strata Settings > Updates for signed in-app updates; LazyVim updates are separate. See docs/INSTALLATION.md. Reboot if required.'
)
