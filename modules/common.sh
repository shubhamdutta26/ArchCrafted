#!/usr/bin/env bash
# Shared output, private logging and trusted-phase sudo authorization.
LOG_FILE=''
update_display=false
package_pending=''
log_record() {
    if [[ -n $LOG_FILE ]]; then
        printf '%s %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$*" >> "$LOG_FILE"
    fi
}
log() {
    local message="$*"
    printf '%s\n' "$message"
    log_record "$message"
}
# Keep routine detail available for diagnosis without hiding native package output.
log_detail() {
    if [[ $update_display == true ]]; then
        log_record "$@"
    else
        log "$@"
    fi
}
# Leave Pacman's stdin, stdout and stderr attached to the terminal. A pipe
# disables its native progress bars. Pacman records transactions in its own
# configured log (normally /var/log/pacman.log); record our command/result
# separately, without capturing terminal prompts or progress redraws.
package_pacman() {
    local status=0
    # Persist before refreshing the live database, including download-only retries.
    if [[ -n ${package_pending:-} && $1 == -Syu ]]; then
        mkdir -p -- "$package_pending" || die 'Cannot record pending upgrade.'
        [[ -d $package_pending && ! -L $package_pending && -O $package_pending ]] || die 'Unsafe upgrade marker.'
    fi
    log_record "Pacman command: pacman $*" || printf '%s\n' 'WARNING: Could not record Pacman command in installer log.' >&2
    sudo -n pacman "$@" || status=$?
    log_record "Pacman exit status: $status" || printf '%s\n' 'WARNING: Could not record Pacman result in installer log.' >&2
    if [[ -n ${package_pending:-} && ( $1 == -Su || $1 == -Syu ) ]]; then
        if (( status != 0 )); then
            log 'Full upgrade incomplete. Inspect /var/log/pacman.log and complete the upgrade before installing other packages.' >&2
        elif [[ " $* " != *' --downloadonly '* ]]; then
            rmdir -- "$package_pending" || die 'Upgrade succeeded but cannot clear pending marker.'
        fi
    fi
    return "$status"
}
# Preserve the command status while logging its output (callers use pipefail).
run_logged() {
    if [[ -n $LOG_FILE ]]; then "$@" 2>&1 | tee -a "$LOG_FILE"; else "$@"; fi
}
die() {
    log "ERROR: $*" >&2
    exit 1
}
# Refresh authorization only during trusted repository/package setup. Use a
# private pipe and a timed Bash read instead of a sleep child and signal: a
# stop message stays queued even if the worker has not started waiting yet.
sudo_keepalive_wait() { IFS= read -r -t 30 -u "$1"; }
sudo_keepalive_start() {
    local -n auth_state=$1
    local channel stop_fd read_fd owner=$BASHPID
    [[ -z $auth_state ]] || die 'Sudo keepalive already running.'
    channel=$(mktemp -d) || die 'Cannot create sudo keepalive channel.'
    if ! mkfifo -- "$channel/stop" || ! exec {stop_fd}<>"$channel/stop"; then
        rm -rf -- "$channel"
        die 'Cannot open sudo keepalive channel.'
    fi
    # The owner keeps a read/write FD so writing one stop message is safe even
    # if the worker has already exited. The worker gets a read-only FD.
    if ! exec {read_fd}<"$channel/stop"; then
        exec {stop_fd}>&-
        rm -rf -- "$channel"
        die 'Cannot open sudo keepalive reader.'
    fi
    # No persistent FIFO is needed once both ends are open.
    if ! rm -rf -- "$channel"; then
        exec {read_fd}<&-
        exec {stop_fd}>&-
        die 'Cannot remove sudo keepalive channel path.'
    fi
    if ! sudo -v; then
        exec {read_fd}<&-
        exec {stop_fd}>&-
        die 'Cannot authorize trusted system setup.'
    fi
    (
        exec {stop_fd}>&-
        while :; do
            status=0
            sudo_keepalive_wait "$read_fd" || status=$?
            # A message, EOF or read error ends the worker. Only a timeout
            # allows a refresh, and only while the owning shell is alive.
            (( status > 128 )) || break
            kill -0 "$owner" 2>/dev/null || break
            sudo -n -v || break
        done
    ) &
    auth_state="$!:$stop_fd"
    exec {read_fd}<&-
}
sudo_keepalive_stop() {
    local -n auth_state=$1
    if [[ -n $auth_state ]]; then
        local pid=${auth_state%%:*} fd=${auth_state#*:}
        printf 'stop\n' >&"$fd" || die 'Cannot stop sudo authorization refresh.'
        exec {fd}>&-
        # Reap the worker, including any in-flight sudo refresh, before the
        # caller invalidates the timestamp. No process can refresh it later.
        wait "$pid" 2>/dev/null || true
        auth_state=''
    fi
}
sudo_forget() {
    sudo -k || die 'Cannot invalidate cached sudo authorization.'
}

# Lock the private state directory itself. No PID file to remove after a crash.
# The standalone package browser uses the same directory and marker.
package_lock() {
    local state=${LOG_FILE%/*}
    exec {package_fd}< "$state" || die 'Cannot open package lock directory.'
    flock -n "$package_fd" || die 'Another ArchCrafted package operation is running or the lock is unavailable. Retry later.'
    package_pending=$state/upgrade-pending
    if [[ -e $package_pending || -L $package_pending ]]; then
        log 'Previous full upgrade was not confirmed. Review the Pacman log before proceeding. Complete a full upgrade before installing individual packages.'
    fi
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
    case "$kind" in greeter) kind=greetd ;; firewall|localsend) ;; *) die 'Invalid backup type.' ;; esac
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
