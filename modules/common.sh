#!/usr/bin/env bash
# Shared output and private logging; no privilege elevation.
LOG_FILE=''
log() {
    local message="$*"
    printf '%s\n' "$message"
    if [[ -n $LOG_FILE ]]; then
        printf '%s %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$message" >> "$LOG_FILE"
    fi
}
# Preserve the command status while logging its output (callers use pipefail).
run_logged() {
    if [[ -n $LOG_FILE ]]; then "$@" 2>&1 | tee -a "$LOG_FILE"; else "$@"; fi
}
die() {
    log "ERROR: $*" >&2
    exit 1
}
init_log() {
    local state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop"
    [[ $state_dir == /* ]] || die 'XDG_STATE_HOME must be an absolute path.'
    mkdir -p -- "$state_dir"
    [[ -d $state_dir && ! -L $state_dir && -O $state_dir ]] || die 'Unsafe log directory.'
    chmod 700 -- "$state_dir"
    LOG_FILE=$(mktemp -- "$state_dir/check.XXXXXXXX.log")
    chmod 600 -- "$LOG_FILE"
}

# Arch minimal installations need not have /var/backups. Never follow an
# existing symlink or use a directory writable by unprivileged users.
create_system_backup() {
    local kind=$1 parent=/var/backups metadata owner mode
    case "$kind" in greeter) kind=greetd ;; firewall) ;; *) die 'Invalid backup type.' ;; esac
    if sudo -n test -L "$parent"; then die 'Unsafe backup directory (symlink).'; fi
    if sudo -n test ! -e "$parent"; then
        sudo -n mkdir -p -m 0755 -- "$parent" || die 'Cannot create system backup directory.'
    fi
    if ! sudo -n test -d "$parent" || sudo -n test -L "$parent"; then
        die 'Unsafe backup directory.'
    fi
    metadata=$(sudo -n stat -c '%u %a' -- "$parent") || die 'Cannot inspect backup directory.'
    read -r owner mode <<< "$metadata"
    [[ $owner == 0 && $mode =~ ^[0-7]{3,4}$ ]] || die 'Backup directory must be root-owned.'
    (( (8#$mode & 022) == 0 )) || die 'Backup directory must not be group/world writable.'
    sudo -n mktemp -d -- "$parent/arch-desktop-$kind.XXXXXXXX"
}
