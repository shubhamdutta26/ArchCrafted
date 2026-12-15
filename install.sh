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

usage() {
    printf 'ArchCrafted Installer (%s)\n' "$(cat "$ROOT/VERSION")"
    cat <<'HELP'
Usage: bash install.sh [--check | --plan | --install | --update | --install-desktop | --install-apps | --install-personal-packages | --install-integration | --install-security | --help | --version]
  --check    Validate manifests and local Arch prerequisites (default).
             Writes only a private user-state log; no sudo or network calls.
  --plan     Display planned components and validate manifests; no log.
             Add --profile personal to preview the personal desktop.
  --install-desktop  Install the graphical desktop only, on a fresh Arch system from a TTY.
  --install-apps     Install applications after the desktop, before reboot (Yay for Brave).
  --install-personal-packages  Install personal official and Yay-managed AUR applications (fresh or existing Arch).
  --install-integration  Configure hardware and services after applications, before reboot.
  --install-security  Configure security after hardware and services, before reboot.
  --update   Full Arch upgrade, managed AUR apps and reviewed custom greeter; installed systems only.
  --help     Show this help.
  --version  Show installer version.
  --install  Run all components on a fresh Arch system from a local TTY.
             Add --profile personal to restore the tracked desktop before first boot.
             Use a disposable test system or take a verified backup first.
HELP
}

main() {
    local action=${1:---check} profile=vanilla
    if (( $# > 1 )); then
        if (( $# != 3 )) || [[ $action != --install && $action != --plan ]] || [[ $2 != --profile || $3 != personal ]]; then
            die 'Use --profile personal only after --install or --plan.'
        fi
        profile=personal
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
            if [[ $profile == personal ]]; then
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
        --check)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            log 'ArchCrafted Installer — checking local prerequisites.'
            validate_manifests "$ROOT/packages" "$(personal_package_dir)"
            preflight
            log 'PASS: All prerequisite checks passed. No packages, configuration, or services changed.'
            log "Log: $LOG_FILE"
            ;;
        --install-desktop)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages"
            preflight
            log "Log: $LOG_FILE"
            security_package_policy
            desktop_install
            ;;
        --install-apps)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages"
            preflight
            log "Log: $LOG_FILE"
            security_package_policy
            apps_install
            ;;
        --install-personal-packages)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages" "$(personal_package_dir)"
            preflight
            log "Log: $LOG_FILE"
            personal_packages_standalone
            ;;
        --install-integration)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages"
            preflight
            log "Log: $LOG_FILE"
            security_package_policy
            integration_install
            ;;
        --install-security)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages"
            preflight
            log "Log: $LOG_FILE"
            security_install
            ;;
        --update)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages"
            preflight
            workflow_update
            ;;
        --install)
            (( EUID != 0 )) || die 'Run as your normal user, not root or sudo.'
            init_log
            validate_manifests "$ROOT/packages"
            preflight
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
