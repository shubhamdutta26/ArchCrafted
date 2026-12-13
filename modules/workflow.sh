#!/usr/bin/env bash
# Full install is a clean-VM operation, not a migration or transaction rollback.
workflow_guard() {
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && -z ${SSH_CONNECTION:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local TTY.'
    [[ ${XDG_CONFIG_HOME:-$HOME/.config} == "$HOME/.config" && ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" ]] || die 'Standard XDG paths required.'
    systemctl is-active --quiet NetworkManager.service || die 'NetworkManager must already be running.'
    systemctl --user show-environment >/dev/null || die 'Working systemd user session required.'
    pacman -Q linux >/dev/null || die 'Standard Arch linux kernel required.'
    desktop_guard_user "$HOME/.config" "$HOME/.local/state"
    desktop_guard_greeter
    apps_guard
    services_guard
    security_guard_firewall "${1:-vanilla}"
    security_guard_nft_file "${1:-vanilla}"
    security_guard_config /etc/sysctl.d/90-arch-desktop.conf "$ROOT/config/security/90-arch-desktop.conf"
    local pin
    pin=$(read_reviewed_commit "$ROOT/sources/brave-bin.commit") || die 'Reviewed Brave pin required.'
    read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit" >/dev/null || die 'Reviewed LazyVim pin required.'
    brave_pin_current "$pin" || die 'Brave pin is not current or cannot be verified; maintainer review required.'
}
workflow_inventory() {
    local directory=$1 label=$2
    pacman -Q > "$directory/$label.packages.txt"
    pacman -Qqe > "$directory/$label.explicit.txt"
}
workflow_steps() {
    desktop_install
    if [[ ${1:-vanilla} == personal ]]; then
        sudo -n pacman -Syu --needed --noconfirm noto-fonts noto-fonts-emoji noto-fonts-cjk qt5ct qt6ct adw-gtk-theme gtk4 gsettings-desktop-schemas
    fi
    apps_install defer-lazyvim
    if [[ ${1:-vanilla} == personal ]]; then
        personal_packages_install
    fi
    integration_install
    security_install "${1:-vanilla}"
    if [[ ${1:-vanilla} == personal ]]; then
        greeter_install_custom install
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
    if [[ $profile == personal ]]; then
        python3 "$ROOT/scripts/install-personal-fonts.py"
        python3 "$ROOT/scripts/install-personal-cursor.py"
        printf '%s\n' 'Applying personal desktop profile before first login.'
        bash "$ROOT/scripts/apply-desktop.sh" --apply
    fi
}
workflow_install() (
    local run keeper='' work='' lock lazy_commit profile=$1
    workflow_guard "$profile"
    lock="$(dirname "$LOG_FILE")/install.lock"
    # Persistent lock on failure: a partial package transaction is not safe to retry blindly.
    mkdir -- "$lock" || die 'Previous or concurrent installation detected; restore clean snapshot before retrying.'
    run=$(mktemp -d -- "$(dirname "$LOG_FILE")/install.XXXXXXXX")
    printf '%s\n' "$run" > "$lock/run"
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
    strata_configure_portal
    lazy_commit=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit") || die 'Missing LazyVim pin.'
    work=$(mktemp -d)
    lazyvim_prepare "$work/lazyvim" "$lazy_commit"
    lazyvim_install "$work/lazyvim"
    cp -- "$HOME/.config/nvim/lazy-lock.json" "$run/lazy-lock.json"
    verify_manifest_packages
    workflow_user_setup "$profile" 2>&1 | tee -a "$LOG_FILE"
    workflow_inventory "$run" after
    printf '%s\n' "$LOG_FILE" > "$run/log-path"
    if [[ $profile == personal ]]; then
        personal_report "$run/personal-package-failures.txt"
    fi
    touch "$run/complete"
    # Keep the lock as a completion marker: this is an installer, not an updater.
    log "Installation finished. Record: $run. Reboot manually and run acceptance tests."
)

workflow_update() (
    local keeper='' work='' pin
    [[ -f $(dirname "$LOG_FILE")/install.lock/run ]] || die 'Full installation record required.'
    local run
    run=$(cat "$(dirname "$LOG_FILE")/install.lock/run")
    [[ $run == "$(dirname "$LOG_FILE")/install."* && -f $run/complete ]] || die 'Complete installation record required.'
    [[ -t 0 ]] || die 'Run updates in an interactive terminal.'
    pacman -Q brave-bin >/dev/null || die 'Expected Brave package missing.'
    security_package_policy
    if [[ -f $run/desktop-profile && $(cat "$run/desktop-profile") == personal ]]; then
        validate_manifests "$ROOT/packages" "$(personal_package_dir)"
    fi
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    trap 'kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; if [[ -n $work ]]; then rm -rf -- "$work"; fi; sudo -k >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ -f $run/desktop-profile && $(cat "$run/desktop-profile") == personal ]]; then
        personal_reset_failures
        personal_official_install update
        greeter_install_custom update 2>&1 | tee -a "$LOG_FILE"
        personal_aur_install
    else
        sudo -n pacman -Syu --noconfirm 2>&1 | tee -a "$LOG_FILE"
    fi
    pin=$(read_reviewed_commit "$ROOT/sources/brave-bin.commit") || die 'Official updates applied; Brave pin missing. Review and update separately.'
    brave_pin_current "$pin" || die 'Official updates applied; Brave pin is stale or unavailable. Review and publish a new pin promptly.'
    work=$(mktemp -d)
    brave_prepare "$work/brave" "$pin"
    brave_install "$work/brave" 2>&1 | tee -a "$LOG_FILE"
    if [[ -f $run/desktop-profile && $(cat "$run/desktop-profile") == personal ]]; then
        personal_report "${LOG_FILE}.optional-failures.txt"
    fi
    log 'System update finished (see optional package report if present). Use Strata Settings > Updates for signed in-app updates; LazyVim updates are separate. See docs/INSTALLATION.md. Reboot if required.'
)
