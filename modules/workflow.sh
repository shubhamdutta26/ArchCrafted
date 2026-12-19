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
    lazyvim_lock_guard
    strata_lock_guard
}
workflow_inventory() {
    local directory=$1 label=$2
    LC_ALL=C pacman -Q > "$directory/$label.packages.txt" || return 1
    LC_ALL=C pacman -Qqe > "$directory/$label.explicit.txt" || return 1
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
    lazyvim_lock_validate || die 'Invalid reviewed LazyVim lock.'
)
workflow_steps() {
    local profile=${1:-vanilla} staged=${2:-} repo installed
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
    apps_install defer-lazyvim "$staged"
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
# A narrow recovery for the old installer: only the exact pre-application
# Strata download failure, on the unchanged TTY and reviewed profile.
workflow_strata_retry_record() {
    local state=$1 lock="$1/install.lock" run oldlog profile
    [[ -d $lock && ! -L $lock && -O $lock && -f $lock/run && ! -L $lock/run ]] || die 'No safe incomplete installation record.'
    run=$(cat "$lock/run")
    [[ $run == "$state"/install.???????? && -d $run && ! -L $run && -O $run && ! -e $run/complete && ! -L $run/complete ]] ||
        die 'Not an eligible incomplete installation.'
    [[ -f $run/log-path && ! -L $run/log-path && -f $run/desktop-profile && ! -L $run/desktop-profile ]] ||
        die 'Incomplete recovery evidence.'
    oldlog=$(cat "$run/log-path")
    [[ $oldlog == "$state"/check.????????.log && -f $oldlog && ! -L $oldlog && -O $oldlog ]] || die 'Unsafe previous log.'
    grep -Fq 'Graphical desktop installed. No live session was started.' "$oldlog" || die 'Desktop stage did not finish.'
    grep -Fq 'Stage 3: applications and reviewed packages.' "$oldlog" || die 'Not a Strata preparation failure.'
    [[ $(tail -n 1 -- "$oldlog") == *'ERROR: Pinned Strata metadata download failed.' ||
       $(tail -n 1 -- "$oldlog") == *'ERROR: Pinned Strata archive download failed.' ]] ||
        die 'Previous failure was not the original Strata download error; no automatic retry.'
    if ! cmp -s "$run/installer-version" "$ROOT/VERSION" ||
        ! cmp -s "$run/strata-release.json" "$(strata_lock_path)" ||
        ! cmp -s "$run/lazyvim-starter.commit" "$ROOT/sources/lazyvim-starter.commit"; then
        die 'Previous installer version or reviewed pins differ.'
    fi
    profile=$(cat "$run/desktop-profile")
    case "$profile" in personal|vanilla) ;; *) die 'Invalid previous profile.' ;; esac
    printf '%s\n' "$run"
}

workflow_install() (
    local run='' keeper='' work='' lock lazy_commit profile=$1 previous=${2:-}
    local WORKFLOW_GREETER_MODE=official
    workflow_guard "$profile"
    lock="$(dirname "$LOG_FILE")/install.lock"
    if [[ -z $previous ]]; then
        [[ ! -e $lock && ! -L $lock ]] || die 'Previous installation detected; inspect the record and recovery guide.'
    else
        [[ $(workflow_strata_retry_record "$(dirname "$LOG_FILE")") == "$previous" ]] ||
            die 'Previous install record changed.'
    fi
    # Download and authenticate Strata before the persistent install marker,
    # sudo, package transactions, greeter or user-configuration writes.
    if ! command -v python3 >/dev/null || ! command -v openssl >/dev/null; then
        die 'Strata preflight needs python and openssl installed on minimal Arch.'
    fi
    work=$(mktemp -d)
    trap 'if [[ -n $keeper ]]; then kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; fi; if [[ -n $run ]]; then sudo -k >/dev/null 2>&1 || true; fi; rm -rf -- "$work"; if [[ -n $run && ! -f $run/complete ]]; then printf "Incomplete install: %s. Restore the pre-install snapshot or consult the recovery guide.\n" "$run" >&2; fi' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    log 'Preflight: authenticating the locked Strata archive before system changes.'
    if [[ -n $previous ]]; then
        render_hyprland /usr/share/hypr/hyprland.lua "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/integration.lua" "$work/expected-hyprland.lua" ||
            die 'Cannot validate previous desktop stage.'
        if ! cmp -s "$work/expected-hyprland.lua" "$HOME/.config/hypr/hyprland.lua" ||
            ! cmp -s "$ROOT/config/greetd/config.toml" /etc/greetd/config.toml; then
            die 'Previous desktop configuration changed; refusing automated recovery.'
        fi
    fi
    strata_prepare "$work/strata"
    if [[ -n $previous ]]; then
        # Preserve the original evidence. Desktop stage allows only the
        # reviewed managed files; applications must still be absent.
        [[ ! -e $previous/original-install.lock && ! -L $previous/original-install.lock ]] ||
            die 'Previous recovery marker already exists.'
        mv -T -- "$lock" "$previous/original-install.lock" || die 'Cannot preserve original install lock.'
    fi
    mkdir -- "$lock" || die 'Previous or concurrent installation detected.'
    run=$(mktemp -d -- "$(dirname "$LOG_FILE")/install.XXXXXXXX")
    printf '%s\n' "$run" > "$lock/run"
    printf '%s\n' "$LOG_FILE" > "$run/log-path"
    if [[ -n $previous ]]; then printf '%s\n' "$previous" > "$run/retry-of"; fi
    workflow_inventory "$run" before
    cp -- "$ROOT/VERSION" "$run/installer-version"
    printf '%s\n' "$profile" > "$run/desktop-profile"
    cp -- "$ROOT/sources/"*.commit "$run/"
    cp -- "$(strata_lock_path)" "$run/strata-release.json"
    log "Inventory and recovery record: $run"
    sudo -v
    local keeper_owner=$BASHPID
    sudo_keepalive "$keeper_owner" &
    keeper=$!
    workflow_steps "$profile" "$work/strata"
    # No sudo timestamp while executing the LazyVim bootstrap or its plugins.
    kill "$keeper" 2>/dev/null || true
    wait "$keeper" 2>/dev/null || true
    keeper=''
    sudo -k
    log 'Stage 5: unprivileged editor and desktop profile setup.'
    strata_configure_portal
    lazy_commit=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit") || die 'Missing LazyVim pin.'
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
workflow_update_terminal() { [[ -t 0 ]] || die 'Run updates in an interactive terminal.'; }
# shellcheck disable=SC2329 # Invoked indirectly by the EXIT trap.
workflow_update_exit() {
    local raw=$1 keeper_pid=$2 auth=$3 result=0
    # Best effort diagnostics, including after a failed write. Do not let a
    # diagnostic failure mask the original stage status.
    trap - EXIT
    trap '' INT TERM
    set +e
    if [[ -n $keeper_pid ]]; then
        kill "$keeper_pid" 2>/dev/null || true
        wait "$keeper_pid" 2>/dev/null || true
    fi
    if [[ $auth == yes ]]; then sudo -k >/dev/null 2>&1 || true; fi
    update_record_finish "$raw" || result=$?
    exit "$result"
}
workflow_update() (
    local keeper='' auth=no personal=false profile mode=${1:-routine} package_mode=update greeter_mode=''
    local recorded_mode=$mode
    # shellcheck disable=SC2034 # Dynamically scoped for aur_install_target.
    local AUR_REBUILD_TARGET=${2:-}
    local -a upgrade_targets=()
    profile=$(workflow_installed_profile "$(dirname "$LOG_FILE")") || exit 1
    workflow_update_terminal
    case "$mode" in
        routine) ;;
        full) package_mode=full ;;
        rebuild-greeter) [[ $profile == personal ]] || die 'Custom greeter rebuild requires the personal profile.'; greeter_mode=force ;;
        rebuild-aur)
            aur_validate_rebuild_target "$profile" "$AUR_REBUILD_TARGET" || die 'Rebuild requires one installed AUR package managed by this desktop profile.'
            recorded_mode="rebuild-aur:$AUR_REBUILD_TARGET" ;;
        *) die 'Invalid update mode.' ;;
    esac
    update_previous_guard "$(dirname "$LOG_FILE")"
    update_record_start "$profile" "$recorded_mode"
    trap 'workflow_update_exit "$?" "$keeper" "$auth"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    update_phase_begin before-inventory
    workflow_inventory "$UPDATE_RUN" before || die 'Cannot record package inventory before update.'
    update_phase_done
    update_phase_begin preflight
    pacman -Q brave-bin >/dev/null || die 'Expected Brave package missing.'
    security_package_policy
    if [[ $profile == personal ]]; then
        personal=true
        validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    fi
    # Migrate existing installs during the full transaction, never with a partial upgrade.
    if ! pacman -Q -- pacman-contrib >/dev/null 2>&1; then upgrade_targets+=(pacman-contrib); fi
    if [[ -e /var/lib/pacman/db.lck ]]; then die 'Pacman database is locked; do not remove it or run competing package managers.'; fi
    personal_reset_failures
    update_phase_done
    update_phase_begin sudo-authorization
    auth=yes
    sudo -v
    local keeper_owner=$BASHPID
    sudo_keepalive "$keeper_owner" &
    keeper=$!
    update_phase_done
    update_phase_begin official-download
    personal_upgrade_download "${upgrade_targets[@]}"
    update_phase_done
    update_phase_begin official-upgrade
    personal_upgrade_apply "${upgrade_targets[@]}"
    update_phase_done
    if [[ $personal == true ]]; then
        update_phase_begin optional-official
        personal_optional_official_install "$package_mode"
        update_phase_done
        update_phase_begin greeter
        greeter_install_custom update "$greeter_mode" 2>&1 | tee -a "$LOG_FILE"
        update_phase_done
    fi
    update_phase_begin aur-metadata
    if [[ $mode == full ]]; then
        # Read by aur_target_current in modules/aur.sh; full mode bypasses the snapshot.
        # shellcheck disable=SC2034
        AUR_UPDATE_VERSIONS=()
    elif ! aur_prepare_update_snapshot "$profile"; then
        log 'AUR metadata unavailable; checking managed targets individually with Yay.'
    fi
    if [[ $mode == rebuild-aur ]]; then
        aur_rebuild_allowed "$AUR_REBUILD_TARGET" || die 'Explicit AUR rebuild refused; inspect metadata before retrying.'
    fi
    update_phase_done
    update_phase_begin yay-helper
    aur_update_helper
    update_phase_done
    update_phase_begin brave
    brave_install update
    update_phase_done
    if [[ $personal == true ]]; then
        update_phase_begin optional-aur
        personal_aur_install
        update_phase_done
        update_phase_begin optional-report
        personal_report "$UPDATE_RUN/optional-failures.txt"
        update_phase_done
    fi
    if (( ${#PERSONAL_FAILURES[@]} )); then
        # shellcheck disable=SC2034 # Read by update_record_finish.
        UPDATE_OUTCOME=optional-failures
        log 'System update completed with personal package failures; see the optional failure report.'
        exit 2
    fi
    # shellcheck disable=SC2034 # Read by update_record_finish.
    UPDATE_OUTCOME=complete
    log 'System update package stages finished. Strata and LazyVim updates are separate; review diagnostics and reboot if needed.'
)
