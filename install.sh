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
# shellcheck source=modules/update-state.sh
source "$ROOT/modules/update-state.sh"

usage() {
    printf 'ArchCrafted Installer (%s)\n' "$(cat "$ROOT/VERSION")"
    cat <<'HELP'
Usage: bash install.sh [--check | --doctor | --plan | --install | --retry-strata-download | --update | --install-desktop | --install-apps | --install-personal-packages | --install-integration | --install-security | --install-updater | --configure-updater-widget | --help | --version]
  --check    Validate manifests and local Arch prerequisites (default).
             Writes only a private user-state log; no sudo or network calls.
  --retry-strata-download  Retry only a verified incomplete original Strata download failure from the same local TTY.
  --doctor   Local, read-only health report (no log, sudo, network checks, or repair).
  --plan     Display planned components and validate manifests; no log.
             Add --profile personal to preview the personal desktop.
  --install-desktop  Install the graphical desktop only, on a fresh Arch system from a TTY.
  --install-apps     Install applications after the desktop, before reboot (Yay for Brave).
  --install-personal-packages  Install personal official and Yay-managed AUR applications (fresh or existing Arch).
  --install-integration  Configure hardware and services after applications, before reboot.
  --install-security  Configure security after hardware and services, before reboot.
  --update   Full Arch upgrade, managed AUR apps and reviewed custom greeter; installed systems only.
             Add --full to recheck all managed targets, --rebuild-greeter for a reviewed personal rebuild,
             or --rebuild-aur PACKAGE for a reviewed reinstall of one installed managed AUR target.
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

prepare_mutation() {
    prepare_action "$@"
    package_workflow_lock
}

main() {
    local action=${1:---check} profile=vanilla update_mode=routine rebuild_target=''
    if (( $# > 1 )); then
        if [[ $action == --update && $# == 2 && ( $2 == --full || $2 == --rebuild-greeter ) ]]; then
            update_mode=${2#--}
        elif [[ $action == --update && $# == 3 && $2 == --rebuild-aur && $3 =~ ^[a-z0-9][a-z0-9@._+-]*$ ]]; then
            update_mode=rebuild-aur
            rebuild_target=$3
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
            printf 'Fresh updater setup: Weather, World Clock and Arch Updater after the clock when reviewed plugins are available; otherwise built-in bar. Repository notification timer enabled.\n'
            printf 'Keybind cheatsheet: enabled only with a reviewed plugin source; Super+K opens the panel when available.\n'
            if [[ $profile == personal ]]; then
                printf 'Personal widgets: Tailscale opt-in after Tray; Home Assistant held pending credential-safe revision.\n'
                printf 'Personal fonts: noto-fonts, noto-fonts-emoji, noto-fonts-cjk; pinned Maple Mono NF.\n'
                printf 'Personal toolkit font settings: qt5ct, qt6ct; GTK 3/4.\n'
                printf 'Personal cursor: pinned Bibata Modern Classic v2.0.7 archive.\n'
                printf 'Personal greeter: reviewed patched package when compatible; otherwise retain official greeter with auto-sync off.\n'
                printf 'Personal app compatibility: XWayland for Brave, Zettlr, Positron and RStudio; proportional GTK fonts.\n'
                printf 'Personal dotfiles: scientific XCompose (Right Alt) and private backups; portable editor settings are separate.\n'
                printf 'Personal GTK theming: adw-gtk-theme, gtk4, gsettings-desktop-schemas.\n'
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
        --doctor)
            exec python3 -B "$ROOT/scripts/archcrafted-doctor.py"
            ;;
        --check)
            prepare_action check
            log 'PASS: All prerequisite checks passed. No packages, configuration, or services changed.'
            log "Log: $LOG_FILE"
            ;;
        --install-desktop)
            prepare_mutation
            log "Log: $LOG_FILE"
            security_package_policy
            desktop_install
            ;;
        --install-apps)
            prepare_mutation
            log "Log: $LOG_FILE"
            security_package_policy
            apps_install
            ;;
        --install-personal-packages)
            prepare_mutation personal
            log "Log: $LOG_FILE"
            personal_packages_standalone
            ;;
        --install-integration)
            prepare_mutation
            log "Log: $LOG_FILE"
            security_package_policy
            integration_install
            ;;
        --install-security)
            prepare_mutation
            log "Log: $LOG_FILE"
            security_install
            ;;
        --update)
            prepare_mutation
            workflow_update "$update_mode" "$rebuild_target"
            ;;
        --install-updater)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            python3 "$ROOT/scripts/install-updater.py"
            ;;
        --configure-updater-widget)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            python3 "$ROOT/scripts/configure-updater-widget.py" --apply
            ;;
        --retry-strata-download)
            prepare_mutation personal
            security_package_policy
            local previous
            previous=$(workflow_strata_retry_record "$(dirname "$LOG_FILE")") || exit 1
            profile=$(cat "$previous/desktop-profile")
            workflow_install "$profile" "$previous"
            ;;
        --install)
            prepare_mutation
            security_package_policy
            if [[ $profile == personal ]]; then
                validate_manifests "$ROOT/packages" "$(personal_package_dir)"
            fi
            workflow_install "$profile"
            ;;
        *) die 'Unknown argument. Use --help.' ;;
    esac
}
main "$@"
