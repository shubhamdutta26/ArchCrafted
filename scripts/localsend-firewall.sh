#!/usr/bin/env bash
# Manage only the two exact ArchCrafted firewall templates. No service restart.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"

firewall_mode() {
    local target=$1 base=$2 lan=$3
    [[ -f $target && ! -L $target && $(stat -c '%u:%a' -- "$target") == 0:644 ]] || return 1
    if cmp -s -- "$target" "$base"; then
        printf '%s\n' closed
    elif cmp -s -- "$target" "$lan"; then
        printf '%s\n' enabled
    else
        return 1
    fi
}

# Compare the complete managed table, including rule order, with canonical
# nft output from a fresh temporary network namespace. Stateless listing
# ignores changing packet/byte counters. The host's other tables are untouched.
firewall_matches() {
    local expected live
    # shellcheck disable=SC2016 # The positional parameter belongs to the isolated shell.
    expected=$(sudo -n unshare --net -- sh -ec '
        nft -f "$1"
        exec nft --stateless --numeric list table inet arch_desktop
    ' sh "$1") || return 1
    live=$(sudo -n nft --stateless --numeric list table inet arch_desktop) || return 1
    [[ -n $expected && $live == "$expected" ]]
}

# The caller has verified the current file and live table, confirmed locally,
# and acquired the user workflow lock. A privileged concurrent admin is not
# coordinated by this lock. Refuse a changed destination rather than overwrite.
firewall_switch() (
    local target=$1 previous=$2 desired=$3
    local backup staged='' attempted=0 committed=0
    backup=$(create_system_backup firewall) || die 'Cannot create firewall backup.'
    sudo -n cp -a -- "$target" "$backup/nftables.conf" || die 'Cannot back up firewall.'
    cmp -s -- "$target" "$previous" || die 'Firewall file changed before staging.'

    # shellcheck disable=SC2317,SC2329 # Invoked via EXIT trap.
    cleanup() {
        local code=$?
        trap - EXIT INT TERM
        if (( attempted && ! committed )); then
            if cmp -s -- "$target" "$desired"; then
                # Atomic publication completed just before interruption.
                printf 'New configuration published; run --check. Backup: %s\n' "$backup" >&2
            elif cmp -s -- "$target" "$previous"; then
                if sudo -n nft -f "$backup/nftables.conf" && firewall_matches "$previous"; then
                    printf 'Previous live firewall restored. Backup: %s\n' "$backup" >&2
                else
                    printf 'ERROR: live firewall recovery incomplete; inspect from a local console. Backup: %s\n' "$backup" >&2
                    code=1
                fi
            else
                printf 'ERROR: firewall file changed concurrently; not overwriting it. Backup: %s\n' "$backup" >&2
                code=1
            fi
        fi
        if [[ -n $staged ]]; then sudo -n rm -f -- "$staged" || true; fi
        exit "$code"
    }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM

    # Stage in /etc for an atomic rename after live verification.
    staged=$(sudo -n mktemp -- /etc/.archcrafted-firewall.XXXXXXXX) || die 'Cannot stage firewall.'
    sudo -n install -o root -g root -m 644 -- "$desired" "$staged" || die 'Cannot write staged firewall.'
    sudo -n nft -c -f "$staged" || die 'Staged firewall did not validate.'
    if ! cmp -s -- "$target" "$previous" || ! firewall_matches "$previous"; then
        die 'Managed firewall changed; refusing.'
    fi
    attempted=1
    sudo -n nft -f "$staged" || die 'Firewall transaction failed.'
    firewall_matches "$desired" || die 'New live firewall did not match reviewed rules.'
    cmp -s -- "$target" "$previous" || die 'Firewall file changed during activation.'
    sudo -n mv -fT -- "$staged" "$target" || die 'Cannot publish boot firewall.'
    committed=1
    printf 'Firewall updated and verified. Backup: %s\n' "$backup"
)

usage() {
    printf '%s\n' 'Usage: bash scripts/localsend-firewall.sh [--status|--check|--enable|--disable]' \
        '  --status   Show saved mode (no sudo; does not verify live rules).' \
        '  --check    Read-only full managed-table comparison (sudo; isolated namespace).' \
        '  --enable   Persistently allow LocalSend on private/link-local IPv4 LANs.' \
        '  --disable  Persistently return to the closed default.' \
        'Changes affect only the ArchCrafted table, not VPN rules or services.'
}

main() {
    local action=${1:---status} target=/etc/nftables.conf mode previous desired reply
    local base="$ROOT/config/security/nftables.conf" lan="$ROOT/config/security/nftables-personal.conf"
    local dropin=/etc/systemd/system/NetworkManager.service.d/10-arch-desktop-firewall.conf
    (( $# <= 1 )) || { usage >&2; return 2; }
    case "$action" in
        --help|-h) usage; return 0 ;;
        --status|--check|--enable|--disable) ;;
        *) usage >&2; return 2 ;;
    esac
    (( EUID != 0 )) || die 'Run as your normal user, not as root.'
    mode=$(firewall_mode "$target" "$base" "$lan") || die 'Unknown/unmanaged firewall file; left untouched.'
    printf 'Saved LocalSend firewall mode: %s (persists across reboots).\n' "$mode"
    if [[ $action == --status ]]; then
        printf '%s\n' 'Live kernel rules not checked. Use --check to verify.'
        return
    fi
    [[ -t 0 && -z ${SSH_CONNECTION:-} && -z ${SSH_CLIENT:-} && -z ${SSH_TTY:-} ]] || die 'Use a local interactive terminal.'
    systemctl is-enabled --quiet nftables.service || die 'Expected enabled nftables service missing.'
    if [[ ! -f $dropin || -L $dropin || $(stat -c '%u:%a' -- "$dropin") != 0:644 ]] ||
        ! cmp -s -- "$dropin" "$ROOT/config/security/10-arch-desktop-firewall.conf"; then
        die 'Managed NetworkManager boot dependency missing or modified.'
    fi
    previous=$base
    [[ $mode != enabled ]] || previous=$lan
    sudo -v
    firewall_matches "$previous" || die 'Live ArchCrafted table does not match saved policy (or isolated namespace unavailable). No changes made.'
    printf '%s\n' 'PASS: complete managed live table matches saved policy; foreign tables not evaluated.'
    [[ $action != --check ]] || return 0
    desired=$base
    if [[ $action == --enable ]]; then
        desired=$lan
        printf '%s\n' 'WARNING: enables TCP/UDP 53317 on LAN-style interfaces, including public Wi-Fi with private addresses.' \
            'Enable only on a trusted LAN. Disable before changing to an untrusted network.'
    fi
    if [[ $previous == "$desired" ]]; then
        printf '%s\n' 'Already in requested mode; no changes.'
        return 0
    fi
    read -r -p 'Apply persistent firewall change? [y/N] ' reply
    [[ $reply == y || $reply == Y ]] || { printf '%s\n' 'No changes.'; return 0; }
    init_log
    package_workflow_lock
    # Recheck under the lock after confirmation.
    [[ $(firewall_mode "$target" "$base" "$lan") == "$mode" ]] || die 'Saved firewall changed; refusing.'
    firewall_matches "$previous" || die 'Live firewall changed; refusing.'
    firewall_switch "$target" "$previous" "$desired"
    printf 'Saved LocalSend firewall mode: %s\n' "$(firewall_mode "$target" "$base" "$lan")"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    main "$@"
fi
