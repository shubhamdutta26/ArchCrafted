#!/usr/bin/env bash
# Separate pure OS identification helper for fixture tests.
is_arch() {
    [[ -r $1 ]] && grep -Eq '^ID=(arch|"arch")$' -- "$1"
}
preflight() {
    local tool failed=0
    is_arch /etc/os-release || die 'A booted Arch Linux installation is required.'
    [[ $(uname -m) == x86_64 ]] || die 'Initial target is x86_64 only.'
    [[ ! -d /run/archiso/bootmnt ]] || die 'Boot the installed system, not the Arch ISO.'
    [[ $(cat /proc/1/comm) == systemd ]] || die 'systemd must be PID 1; exit the chroot/container.'
    [[ -d $HOME && -w $HOME ]] || die 'A writable user home is required.'
    log 'PASS: Arch Linux x86_64, booted systemd session, writable home.'
    for tool in pacman sudo systemctl git curl python3 openssl; do
        if command -v "$tool" >/dev/null 2>&1; then
            log "PASS: $tool available."
        else
            log "MISSING: $tool"
            failed=1
        fi
    done
    (( failed == 0 )) || die 'Install missing prerequisites before continuing.'
    log 'INFO: Sudo authorization, connectivity, free space, package availability, and hardware drivers are not verified by --check.'
}
