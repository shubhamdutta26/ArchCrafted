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
# Record the last stage entered, never a checkpoint for resuming package writes.
workflow_stage() {
    local record=$1 label=$2
    if [[ -n $record ]]; then
        printf '%s\n' "$label" > "$record/last-stage.tmp"
        mv -T -- "$record/last-stage.tmp" "$record/last-stage"
    fi
    log "$label"
}

# Only display recognized metadata. Never source a record or open a recorded log.
workflow_record_value() {
    local file=$1 pattern=$2 value=''
    if [[ -f $file && ! -L $file ]] && { IFS= read -r value < "$file" || [[ -n $value ]]; } &&
        [[ $value =~ $pattern ]]; then
        printf '%s' "$value"
    fi
}

workflow_recovery() {
    local state=$1 lock=$1/install.lock record profile stage logfile
    if [[ -d $lock && ! -L $lock ]]; then
        record=$(workflow_record_value "$lock/run" '^[[:print:]]+$')
    else
        record=''
    fi
    if [[ $record == "$lock" || ${record%/*} != "$state" || ! ${record##*/} =~ ^install\.[A-Za-z0-9_-]+$ ||
          ! -d $record || -L $record || -L $record/complete ||
          ( -e $record/complete && ! -f $record/complete ) ]]; then
        printf 'Invalid installation record at %s. Keep the lock and review docs/INSTALLATION.md.\n' "$lock"
        return
    fi
    printf 'Installation record: %s\n' "$record"
    if [[ -f $record/complete ]]; then
        printf 'Desktop installation complete. Use archcrafted-update for upgrades.\n'
        if [[ -f $record/personal-package-failures.txt && ! -L $record/personal-package-failures.txt ]]; then
            printf 'Optional failures at install time: %s/personal-package-failures.txt\n' "$record"
            printf 'If still needed, resolve the errors and run bash install.sh --install-personal-packages.\n'
        fi
        return
    fi
    profile=$(workflow_record_value "$record/desktop-profile" '^(personal|vanilla)$')
    stage=$(workflow_record_value "$record/last-stage" '^Stage [1-5]: [a-zA-Z ,.-]+$')
    logfile=$(workflow_record_value "$record/log-path" '^[[:print:]]+$')
    printf 'Incomplete installation (%s). Last stage started: %s\n' "${profile:-unknown profile}" "${stage:-not recorded}"
    if [[ ${logfile%/*} == "$state" && ${logfile##*/} =~ ^check\.[A-Za-z0-9_-]+\.log$ ]]; then
        printf 'Diagnostic log: %s\n' "$logfile"
    else
        printf 'Review check.*.log files in %s.\n' "$state"
    fi
    printf 'Do not delete install.lock or rerun the installer. Review the log and restore the pre-install snapshot or verified backup.\n'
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
    required_package_stage combined "${files[@]}" || die 'Required package stage failed; restore the snapshot.'
    required_package_stage prepared "${files[@]}"
)
workflow_steps() {
    local profile=${1:-vanilla} auth_slot=${2:-keeper} record=${3:-} repo installed
    WORKFLOW_GREETER_MODE=official
    workflow_stage "$record" 'Stage 1: full Arch upgrade and required package installation.'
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
    workflow_stage "$record" 'Stage 2: desktop configuration.'
    desktop_install prepared "$profile"
    # Neither the outer installer nor the applications stage may keep sudo
    # authorization alive across AUR recipes.
    sudo_keepalive_stop "$auth_slot"
    sudo_forget
    workflow_stage "$record" 'Stage 3: applications and reviewed packages.'
    apps_install defer-lazyvim
    if [[ $profile == personal ]]; then
        sudo_keepalive_start "$auth_slot"
        personal_packages_install prepared "$auth_slot"
        sudo_keepalive_start "$auth_slot"
        if ! sudo -n /usr/bin/python3 -I -B "$ROOT/scripts/setup-greetd-keyring.py"; then
            log 'WARNING: Optional greetd keyring integration skipped; review before enabling automatic unlock.'
        fi
    else
        sudo_keepalive_start "$auth_slot"
    fi
    workflow_stage "$record" 'Stage 4: hardware, services and security.'
    integration_install prepared
    security_install "$profile" prepared
    if [[ $WORKFLOW_GREETER_MODE == custom ]]; then
        greeter_install_custom install prepared "$repo"
        sudo -n /usr/bin/python3 -I -B "$ROOT/scripts/install-personal-greeter.py"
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
        python3 "$ROOT/scripts/personal-dotfiles.py" --apply
        python3 "$ROOT/scripts/app-compat.py" --apply
    fi
    python3 "$ROOT/scripts/provision-updater-widget.py" "$profile"
}
workflow_install() (
    # shellcheck disable=SC2034 # Keeper is read and written via the shared nameref.
    local run keeper='' work='' lock lazy_commit profile=$1
    local WORKFLOW_GREETER_MODE=official
    local state=${LOG_FILE%/*}
    lock=$state/install.lock
    if [[ -e $lock || -L $lock ]]; then
        workflow_recovery "$state" >&2
        exit 1
    fi
    workflow_guard "$profile"
    # Persistent lock on failure: a partial package transaction is not safe to retry blindly.
    mkdir -- "$lock" || die 'Cannot reserve installation lock. Check for a concurrent installation and inspect the state directory.'
    run=$(mktemp -d -- "$state/install.XXXXXXXX")
    printf '%s\n' "$run" > "$lock/run"
    # Keep the diagnostic log discoverable even when installation fails.
    trap 'sudo_keepalive_stop keeper; if [[ -n $work ]]; then rm -rf -- "$work"; fi; sudo -k >/dev/null 2>&1 || true; if [[ ! -f $run/complete ]]; then workflow_recovery "$state" >&2; fi' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    printf '%s\n' "$LOG_FILE" > "$run/log-path"
    printf '%s\n' "$profile" > "$run/desktop-profile"
    workflow_inventory "$run" before
    cp -- "$ROOT/VERSION" "$run/installer-version"
    cp -- "$ROOT/sources/"*.commit "$run/"
    log "Inventory and recovery record: $run"
    sudo_keepalive_start keeper
    workflow_steps "$profile" keeper "$run"
    # No sudo timestamp while executing the LazyVim bootstrap or its plugins.
    sudo_keepalive_stop keeper
    sudo_forget
    workflow_stage "$run" 'Stage 5: unprivileged editor and desktop profile setup.'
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
    # Keep sudo prompts and diagnostics on stderr/the live terminal; the
    # output-only scan is itself non-caching, even after all AUR work finishes.
    # The full upgrade installs pacman-contrib if necessary. Output-only mode
    # lists config files without launching an editor or modifying anything.
    if ! pending=$(sudo -k pacdiff -o --nocolor); then
        log 'WARNING: Could not check pending package configuration files. Run sudo pacdiff -o manually.'
        [[ -z $pending ]] || log "$pending"
    elif [[ -n $pending ]]; then
        config_status=pending
        log 'WARNING: Package configuration files need review (no changes made):'
        log "$pending"
        log 'Compare and merge manually; see docs/MAINTENANCE.md.'
    else
        config_status=clear
        log_detail 'No pending .pacnew, .pacsave or .pacorig files reported by pacdiff.'
    fi
}

# The shell belongs to the desktop user, not root. Validation also works in
# a TTY; plugin IPC requires the user's running graphical session.
workflow_noctalia_maintenance() {
    local community=${1:-false}
    if ! command -v noctalia >/dev/null 2>&1; then
        log 'WARNING: Noctalia command unavailable; skipping config and plugin maintenance.'
        return 0
    fi
    log 'Validating Noctalia configuration.'
    if ! run_logged timeout --kill-after=5s 60s noctalia config validate; then
        log 'WARNING: Noctalia configuration validation failed; review the output. Plugin updates skipped; package update result unchanged.'
        return 0
    fi
    shell_status=valid
    if [[ -z ${WAYLAND_DISPLAY:-} ]] ||
       ! timeout --kill-after=5s 10s noctalia msg status >/dev/null 2>&1; then
        log 'Noctalia graphical session unavailable; plugin updates skipped. Retry from the desktop or use Noctalia Settings.'
        return 0
    fi
    # All package operations (including pacdiff) have finished. Do not run
    # newly fetched plugin code with an updater-maintained sudo ticket.
    if ! sudo -k; then
        shell_status=plugins
        log 'WARNING: Could not invalidate sudo authorization; skipping Noctalia plugin updates.'
        return 0
    fi
    log 'Updating Noctalia official plugins.'
    if ! run_logged timeout --kill-after=5s 120s noctalia msg plugins update official; then
        shell_status=plugins
        log 'WARNING: Noctalia official plugin update failed or timed out; retry in Noctalia Settings.'
    fi
    if [[ $community == true ]]; then
        log 'Updating Noctalia community plugins (explicitly requested).'
        if ! run_logged timeout --kill-after=5s 120s noctalia msg plugins update community; then
            shell_status=plugins
            log 'WARNING: Noctalia community plugin update failed or timed out; retry in Noctalia Settings.'
        fi
    else
        log_detail 'Noctalia community plugins unchanged; use archcrafted-update --community-plugins or update manually.'
    fi
    return 0
}

workflow_verify_quiet_boot() {
    if [[ -f /etc/archcrafted/quiet-boot.json ]]; then
        sudo -n /usr/bin/python3 -I -B "$ROOT/scripts/quiet_boot.py" verify ||
            die 'Quiet Boot verification failed. Review docs/QUIET-BOOT.md before rebooting.'
    fi
}

workflow_update() (
    # shellcheck disable=SC2034 # Keeper is read and written via the shared nameref.
    local keeper='' personal=false profile mode=${1:-routine} package_mode=update greeter_mode='' community_plugins=false
    local unmanaged rows unmanaged_failed=false
    local before after config_status=unknown shell_status=unknown warnings='' result=0 status
    local -a candidates=()
    local -a upgrade_targets=()
    profile=$(workflow_installed_profile "$(dirname "$LOG_FILE")") || exit 1
    [[ -t 0 ]] || die 'Run updates in an interactive terminal.'
    case $mode in
        routine) ;;
        community-plugins) community_plugins=true ;;
        full) package_mode=full ;;
        rebuild-greeter) [[ $profile == personal ]] || die 'Custom greeter rebuild requires the personal profile.'; greeter_mode=force ;;
        *) die 'Invalid update mode.' ;;
    esac
    security_package_policy
    if [[ $profile == personal ]]; then
        personal=true
        validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    fi
    # Migrate existing installs during the full transaction, never with a partial upgrade.
    if ! pacman -Q -- pacman-contrib >/dev/null 2>&1; then upgrade_targets+=(pacman-contrib); fi
    workflow_news_review || die 'Arch news review incomplete; update stopped before package changes.'
    migration_packages "$profile" apply upgrade_targets
    # Never pipe a transaction. Only these two read-only queries are captured.
    before=$(LC_ALL=C pacman -Q) || before=''
    log 'Checking official packages...'
    sudo_keepalive_start keeper
    trap 'status=$?
        sudo_keepalive_stop keeper
        sudo -k >/dev/null 2>&1 || true
        if [[ $status != 0 && $result == 0 ]]; then
            printf "\nUpdate stopped. Some packages may already have changed.\n" >&2
            printf "Check the error above and /var/log/pacman.log before restarting.\nUpdate log: %s\n" "$LOG_FILE" >&2
        fi' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ $personal == true ]]; then
        personal_reset_failures
        personal_official_install "$package_mode" "${upgrade_targets[@]}"
        greeter_update "$greeter_mode"
    else
        package_pacman -Syu --needed -- "${upgrade_targets[@]}" || die 'Required system upgrade failed; cannot safely continue.'
    fi
    if (( ${#upgrade_targets[@]} )); then
        pacman -Q -- "${upgrade_targets[@]}" >/dev/null || die 'Requested packages missing after upgrade. Inspect the transaction.'
    fi
    workflow_verify_quiet_boot
    local migration_failed=false
    if ! migration_timers apply "${LOG_FILE%/*}"; then
        log 'WARNING: Timer migration incomplete. Check systemctl status and retry.'
        migration_failed=true
    fi
    # All AUR stages run without a background sudo refresh or a cached ticket.
    sudo_keepalive_stop keeper
    sudo_forget
    if [[ $mode == full ]]; then
        # Read by aur_target_current in modules/aur.sh; full mode bypasses the snapshot.
        # shellcheck disable=SC2034
        AUR_UPDATE_VERSIONS=()
    elif ! aur_prepare_update_snapshot "$profile"; then
        log 'AUR metadata unavailable; checking managed targets individually with Yay.'
    fi
    log 'Checking community packages (AUR)...'
    aur_update_helper
    if pacman -Q brave-bin >/dev/null 2>&1; then
        brave_install
    else
        log 'Brave not found. Skipping Brave maintenance and leaving it uninstalled.'
    fi
    if [[ $personal == true ]]; then
        personal_aur_install
    fi
    if ! unmanaged=$(aur_unmanaged_targets "$profile"); then
        log 'WARNING: Cannot read installed foreign package inventory; retry the updater.'
        unmanaged_failed=true
    elif [[ -z $unmanaged ]]; then
        log_detail 'No additional installed AUR candidates.'
    else
        mapfile -t candidates <<< "$unmanaged"
        if ! rows=$(aur_unmanaged_update_rows "${candidates[@]}"); then
            log 'Additional AUR metadata unavailable; checking interactively with Yay.'
            rows=unknown
        fi
        if [[ -n $rows ]]; then
            log 'Review additional AUR recipes and proposed changes; decline unexpected package removals or replacements.'
            [[ $rows == unknown ]] || log "$rows"
            if ! aur_upgrade_unmanaged "$profile"; then
                personal_check_database
                log 'WARNING: Interactive additional AUR upgrade was declined or failed; inspect terminal output and retry the updater.'
                unmanaged_failed=true
            fi
        else
            log_detail 'Additional installed AUR packages have no newer published versions.'
        fi
    fi
    if [[ $personal == true ]]; then
        personal_report "${LOG_FILE}.optional-failures.txt"
    fi
    workflow_pacdiff_report
    workflow_noctalia_maintenance "$community_plugins"
    if ! migration_desktop "$profile" apply; then
        warnings+=' desktop'
        log 'WARNING: Desktop migration incomplete. Check archcrafted-update --plan and retry.'
        migration_failed=true
    fi
    if [[ $migration_failed == true ]]; then
        warnings+=' migration'
        result=2
    fi
    if (( ${#PERSONAL_FAILURES[@]} )) || [[ $unmanaged_failed == true ]]; then
        warnings+=' packages'
        result=2
    fi
    if [[ $config_status != clear || $shell_status != valid ]]; then warnings+=' review'; fi
    after=$(LC_ALL=C pacman -Q) || after=''
    # Empty inventories are treated as unknown. Summary errors must not change package status.
    if ! printf '%s\n\n%s\n' "$before" "$after" |
        python3 -I -B "$ROOT/scripts/update_summary.py" "$LOG_FILE" "$profile" "$warnings" "$config_status" "$shell_status"; then
        printf 'Update summary unavailable. Review warnings and run archcrafted-doctor --system before restarting.\nUpdate log: %s\n' "$LOG_FILE" >&2
    fi
    exit "$result"
)
