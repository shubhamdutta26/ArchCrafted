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
    case "$kind" in greeter) kind=greetd ;; firewall|brave-policy) ;; *) die 'Invalid backup type.' ;; esac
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

# One advisory lock for all ArchCrafted package-writing entry points in this
# user's private state directory. Keep the inode: closing the descriptor,
# including inherited descriptors in children, releases the kernel lock.
package_workflow_lock() {
    local lockfile
    [[ -n $LOG_FILE ]] || die 'Initialize the private log before acquiring the package workflow lock.'
    lockfile="$(dirname "$LOG_FILE")/package-workflow.lock"
    [[ ! -L $lockfile && ( ! -e $lockfile || ( -f $lockfile && -O $lockfile ) ) ]] || die 'Unsafe package workflow lock path.'
    command -v flock >/dev/null || die 'flock (util-linux) is required for package workflow locking.'
    exec {PACKAGE_WORKFLOW_FD}>> "$lockfile" || die 'Cannot open package workflow lock.'
    flock -n "$PACKAGE_WORKFLOW_FD" || die 'Another ArchCrafted package workflow is active (or locking failed). Do not remove the lock file.'
    chmod 600 -- "$lockfile" || die 'Cannot protect package workflow lock.'
}

# The background sudo refresh process is not a package writer. Do not let its
# sleep child retain the workflow lock after the main workflow is finished.
# Stop refreshing if the parent disappears unexpectedly.
# shellcheck disable=SC2329 # Invoked asynchronously by the installer stages.
sudo_keepalive() {
    local owner=$1
    if [[ -n ${PACKAGE_WORKFLOW_FD:-} ]]; then exec {PACKAGE_WORKFLOW_FD}>&-; fi
    while sleep 30; do
        kill -0 "$owner" 2>/dev/null || return 0
        sudo -n -v || return 0
    done
}
