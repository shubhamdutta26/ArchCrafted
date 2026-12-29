#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
readonly ROOT
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/manifests.sh
source "$ROOT/modules/manifests.sh"
# shellcheck source=modules/preflight.sh
source "$ROOT/modules/preflight.sh"
# shellcheck source=modules/hyprland.sh
source "$ROOT/modules/hyprland.sh"
# shellcheck source=modules/desktop.sh
source "$ROOT/modules/desktop.sh"

# shellcheck source=modules/sources.sh
source "$ROOT/modules/sources.sh"
# shellcheck source=modules/strata.sh
source "$ROOT/modules/strata.sh"
# shellcheck source=modules/aur.sh
source "$ROOT/modules/aur.sh"
# shellcheck source=modules/brave.sh
source "$ROOT/modules/brave.sh"
# shellcheck source=modules/lazyvim.sh
source "$ROOT/modules/lazyvim.sh"
# shellcheck source=modules/apps.sh
source "$ROOT/modules/apps.sh"

# shellcheck source=modules/personal-packages.sh
source "$ROOT/modules/personal-packages.sh"

# shellcheck source=modules/hardware.sh
source "$ROOT/modules/hardware.sh"
# shellcheck source=modules/services.sh
source "$ROOT/modules/services.sh"
# shellcheck source=modules/integration.sh
source "$ROOT/modules/integration.sh"

# shellcheck source=modules/security.sh
source "$ROOT/modules/security.sh"
# shellcheck source=modules/greeter.sh
source "$ROOT/modules/greeter.sh"
# shellcheck source=modules/workflow.sh
source "$ROOT/modules/workflow.sh"
# shellcheck source=modules/migrations.sh
source "$ROOT/modules/migrations.sh"

usage() {
    printf 'ArchCrafted Installer (%s)\n' "$(cat "$ROOT/VERSION")"
    cat <<'HELP'
Usage: bash install.sh [--check | --plan | --install | --update | --install-desktop | --install-apps | --install-personal-packages | --install-integration | --install-security | --install-updater | --configure-updater-widget | --help | --version]
  --check    Validate manifests and local Arch prerequisites (default).
             Writes only a private user-state log; no sudo or network calls.
  --plan     Display planned components and validate manifests; no log.
             Add --profile personal to preview the personal desktop.
  --install-desktop  Install the graphical desktop only, on a fresh Arch system from a TTY.
  --install-apps     Install applications after the desktop, before reboot (Yay for Brave).
  --install-personal-packages  Install personal official and Yay-managed AUR applications (fresh or existing Arch).
  --install-integration  Configure hardware and services after applications, before reboot.
  --install-security  Configure security after hardware and services, before reboot.
  --update   Full Arch upgrade, managed and interactive additional AUR updates, reviewed custom greeter; installed systems only.
             Add --full to recheck all managed targets, or --rebuild-greeter to force a reviewed personal rebuild.
             Validates Noctalia configuration and updates official plugins in a running session.
             Add --community-plugins instead of other update options to include community plugins.
             Holds a temporary systemd idle/sleep inhibitor during the update.
  --quiet-boot-plan   Check optional quiet boot prerequisites with sudo. No boot changes.
  --quiet-boot        Enable or verify quiet boot after a new or existing installation.
  --quiet-boot-rollback  Restore pre-migration settings and rebuild the original preset.
  --install-updater  Link updater commands and install inactive repository notification units (no sudo).
  --configure-updater-widget  Opt in to Noctalia Arch Updater integration (graphical terminal, no sudo).
  --help     Show this help.
  --version  Show installer version.
  --install  Run all components on a fresh Arch system from a local TTY.
             Add --profile personal to restore the tracked desktop before first boot.
             Use a disposable test system or take a verified backup first.
HELP
}

prepare_action() {
    (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
    init_log
    if [[ ${1:-base} != check ]]; then package_lock; fi
    if [[ ${1:-base} == check ]]; then
        log 'ArchCrafted Installer — checking local prerequisites.'
    fi
    case ${1:-base} in
        check|personal) validate_manifests "$ROOT/packages" "$(personal_package_dir)" ;;
        base) validate_manifests "$ROOT/packages" ;;
        *) die 'Invalid prerequisite scope.' ;;
    esac
    preflight
}

main() {
    local action=${1:---check} profile=vanilla update_mode=routine
    if (( $# > 1 )); then
        if [[ $action == --update && $# == 2 && ( $2 == --full || $2 == --rebuild-greeter || $2 == --community-plugins ) ]]; then
            update_mode=${2#--}
        else
            if (( $# != 3 )) || [[ $action != --install && $action != --plan ]] || [[ $2 != --profile || $3 != personal ]]; then
                die 'Invalid argument combination; see --help.'
            fi
            profile=personal
        fi
    fi
    case "$action" in
        --help|-h) usage ;;
        --version) cat "$ROOT/VERSION" ;;
        --plan)
            if [[ $profile == personal ]]; then
                validate_manifests "$ROOT/packages" "$(personal_package_dir)"
            else
                validate_manifests "$ROOT/packages"
            fi
            show_plan "$ROOT/packages"
            desktop_plan; apps_plan; hardware_plan; security_plan "$profile"
            printf '\nInstallation workflow: one required full upgrade, then configuration and optional packages; inventory and recovery record.\n'
            printf 'Desktop profile: %s\n' "$profile"
            printf 'User setup: Screenshots folder, Starship Bash prompt and Git defaults.\n'
            printf 'Fresh updater setup: Weather, World Clock and Arch Updater after the clock; repository notification timer enabled.\n'
            printf 'Press Super+K to search keyboard shortcuts in Noctalia.\n'
            printf 'Shared app theming: Noctalia GTK 3/4 and btop templates.\n'
            if [[ $profile == personal ]]; then
                printf 'Personal widgets: Tailscale and Home Assistant after Tray (local credentials/setup required).\n'
                printf 'Personal fonts: noto-fonts, noto-fonts-emoji, noto-fonts-cjk; pinned Maple Mono NF.\n'
                printf 'Personal toolkit font settings: qt5ct, qt6ct; GTK 3/4.\n'
                printf 'Personal cursor: pinned Bibata Modern Classic v2.0.7 archive.\n'
                printf 'Personal greeter: reviewed patched package when compatible; otherwise retain official greeter with auto-sync off.\n'
                printf 'Personal app compatibility: XWayland for Brave, Zettlr, Positron and RStudio; proportional GTK fonts.\n'
                printf 'Personal dotfiles: scientific XCompose (Right Alt) and private backups; portable editor settings are separate.\n'
                printf '\n[personal required desktop packages]\n'
                package_targets "$(personal_package_dir)/desktop-required.txt" | sed 's/^/  /'
                printf '\n[optional greeter build packages (reviewed versions only)]\n'
                package_targets "$(personal_package_dir)/greeter-build.txt" | sed 's/^/  /'
                personal_package_plan
                printf '\n[optional official targets]\n'
                personal_official_targets | sed 's/^/  /'
                printf 'Restore and validate the tracked desktop profile before first login; save private backups.\n'
            fi
            ;;
        --check)
            prepare_action check
            log 'PASS: All prerequisite checks passed. No packages, configuration, or services changed.'
            log "Log: $LOG_FILE"
            ;;
        --install-desktop)
            prepare_action
            log "Log: $LOG_FILE"
            security_package_policy
            desktop_install
            ;;
        --install-apps)
            prepare_action
            log "Log: $LOG_FILE"
            security_package_policy
            apps_install
            ;;
        --install-personal-packages)
            prepare_action personal
            log "Log: $LOG_FILE"
            personal_packages_standalone
            ;;
        --install-integration)
            prepare_action
            log "Log: $LOG_FILE"
            security_package_policy
            integration_install
            ;;
        --install-security)
            prepare_action
            log "Log: $LOG_FILE"
            security_install
            ;;
        --update)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            [[ -t 0 ]] || die 'Run updates in an interactive terminal.'
            command -v systemd-inhibit >/dev/null 2>&1 || die 'systemd-inhibit is required for safe updates.'
            # Both the native launcher (including the widget) and direct
            # install.sh --update use this one lock. Fail closed if logind
            # refuses it; do not start the update without protection.
            # shellcheck disable=SC2016
            exec systemd-inhibit --what=idle:sleep --mode=block \
                --who=ArchCrafted --why='ArchCrafted update' \
                bash -c 'source "$1"
                    update_display=true
                    prepare_action
                    log "ArchCrafted update | System checks passed"
                    apps_refresh_package_browser || log "WARNING: Package browser guard refresh failed."
                    workflow_update "$2"' \
                archcrafted-update "$ROOT/install.sh" "$update_mode"
            ;;
        --quiet-boot-plan|--quiet-boot|--quiet-boot-rollback)
            (( EUID != 0 )) || die 'Run as your normal user.'
            case "$action" in
                --quiet-boot-plan) action=plan ;;
                --quiet-boot) action=enable ;;
                --quiet-boot-rollback) action=rollback ;;
            esac
            if [[ $action != plan ]]; then
                init_log
                package_lock
                [[ ! -e $package_pending ]] || die 'Complete the pending upgrade first.'
            fi
            sudo /usr/bin/python3 -I -B "$ROOT/scripts/quiet_boot.py" "$action"
            ;;
        --install-updater)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            python3 "$ROOT/scripts/install-updater.py"
            ;;
        --configure-updater-widget)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            python3 "$ROOT/scripts/configure-updater-widget.py" --apply
            ;;
        --install)
            prepare_action
            security_package_policy
            if [[ $profile == personal ]]; then
                validate_manifests "$ROOT/packages" "$(personal_package_dir)"
            fi
            workflow_install "$profile"
            ;;
        *) die 'Unknown argument. Use --help.' ;;
    esac
}
# The inhibited child sources this file to reuse setup and workflow functions
# without running main again or taking a second inhibitor.
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    main "$@"
fi
