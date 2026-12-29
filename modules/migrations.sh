#!/usr/bin/env bash
# Additions only. Leave optional apps, hardware detection, custom greeter build
# dependencies and every AUR decision with their existing owners.
migration_missing() {
    local profile=$1 inventory entries name
    local -A installed=()
    local -a files=("$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt"
                    "$ROOT/packages/apps.txt" "$ROOT/packages/security.txt")
    case $profile in
        personal) files+=("$ROOT/profiles/personal/packages/desktop-required.txt") ;;
        vanilla) ;;
        *) die 'Unknown migration profile.' ;;
    esac
    inventory=$(pacman -Qq) || die 'Cannot read installed package names.'
    [[ -n $inventory ]] || die 'Empty installed package inventory.'
    while IFS= read -r name; do
        [[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9@._+-]*$ ]] || die 'Unexpected installed package name.'
        installed[$name]=1
    done <<< "$inventory"
    entries=$(package_targets "${files[@]}") || die 'Cannot collect required packages.'
    while IFS= read -r name; do
        [[ -n $name && $name != pacman-contrib ]] || continue
        if [[ ! ${installed[$name]+yes} ]]; then printf '%s\n' "$name"; fi
    done <<< "$entries"
}

migration_packages() {
    local profile=$1 mode=$2 missing answer
    local -n targets=$3
    local -a additions=()
    missing=$(migration_missing "$profile") || die 'Cannot plan required package changes.'
    [[ -n $missing ]] || return 0
    mapfile -t additions <<< "$missing"
    log "Missing official packages ($profile): ${additions[*]}"
    [[ $mode != plan ]] || return 0
    read -r -p 'Include these in the full upgrade? [y/N] ' answer || die 'Package review interrupted.'
    case $answer in
        y|Y|yes|YES) targets+=("${additions[@]}") ;;
        *) log 'Skipped missing packages. The normal system upgrade will continue.' ;;
    esac
}

# Only offer disabled stock timers once. Never unmask, or undo a later user change.
migration_timers() {
    local mode=$1 state=$2 unit status answer
    local -a pending=()
    local marker=$state/migrations/001-maintenance-timers
    [[ ! -L $state/migrations && ! -L $marker ]] || return 1
    [[ ! -d $marker ]] || return 0
    for unit in fstrim.timer paccache.timer; do
        status=$(systemctl is-enabled "$unit" 2>/dev/null) || :
        case $status in
            disabled) pending+=("$unit") ;;
            enabled|enabled-runtime|masked|masked-runtime) ;;
            *) log "Timer migration deferred. Cannot confirm $unit status."; return 0 ;;
        esac
    done
    if (( ${#pending[@]} )); then
        log "Disabled maintenance timers (SSD trim or package cache cleanup): ${pending[*]}"
        [[ $mode != plan ]] || return 0
        read -r -p 'Enable these timers? [y]es / [n]ever / Enter to defer: ' answer || return 1
        case $answer in
            y|Y|yes|YES)
                sudo -n systemctl enable --now "${pending[@]}" || return 1
                for unit in "${pending[@]}"; do
                    systemctl is-enabled --quiet "$unit" && systemctl is-active --quiet "$unit" || return 1
                done ;;
            n|N|never) log 'Keeping current timer settings.' ;;
            *) log 'Timer decision deferred.'; return 0 ;;
        esac
    fi
    if [[ $mode == apply ]]; then (umask 077 && mkdir -p -- "$marker") || return 1; fi
}

migration_desktop() {
    python3 -B "$ROOT/scripts/migrate-desktop.py" "$1" "$2"
}

migration_cli() {
    local mode=$1 profile state=${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop
    # shellcheck disable=SC2034 # Passed by reference for preview.
    local -a planned=()
    profile=$(workflow_installed_profile "$state") || exit 1
    if [[ $mode == --plan ]]; then
        log "ArchCrafted migration preview ($profile). Local checkout only."
        if ! pacman -Q -- pacman-contrib >/dev/null 2>&1; then log 'Updater prerequisite: pacman-contrib'; fi
        migration_packages "$profile" plan planned
        migration_timers plan "$state" || die 'Cannot inspect timer migration state.'
        if [[ -f /etc/archcrafted/quiet-boot.json ]]; then
            python3 -I -B "$ROOT/scripts/quiet_boot.py" status || log 'WARNING: See docs/QUIET-BOOT.md.'
        fi
        migration_desktop "$profile" plan
    else
        [[ $mode == --finish && -t 0 ]] || die 'Use an interactive local TTY.'
        init_log
        package_lock
        [[ ! -e $state/upgrade-pending && ! -L $state/upgrade-pending ]] || die 'Complete the official upgrade first.'
        migration_desktop "$profile" finish
    fi
}
