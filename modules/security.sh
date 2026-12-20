#!/usr/bin/env bash
# Validate effective pacman configuration, including per-repository overrides.
security_signature_ok() {
    local levels=" $1 "
    levels=${levels//$'\n'/ }
    [[ $levels == *' PackageRequired '* && $levels == *' PackageTrustedOnly '* &&
       $levels != *' PackageOptional '* && $levels != *' PackageNever '* &&
       $levels != *' PackageTrustAll '* ]]
}
security_package_policy() {
    local global repos repo levels
    global=$(pacman-conf SigLevel) || die 'Cannot read pacman signature policy.'
    security_signature_ok "$global" || die 'Require trusted signatures for repository packages.'
    repos=$(pacman-conf --repo-list) || die 'Cannot enumerate pacman repositories.'
    [[ -n $repos ]] || die 'No pacman repositories enabled.'
    while IFS= read -r repo; do
        case "$repo" in core|extra|multilib) ;; *) die "Unreviewed enabled package repository: $repo" ;; esac
        levels=$(pacman-conf --repo "$repo" SigLevel) || die "Cannot read signature policy: $repo"
        security_signature_ok "${levels:-$global}" || die "Weak package signature policy: $repo"
    done <<< "$repos"
}
security_rules_file() {
    case ${1:-vanilla} in
        vanilla) printf '%s\n' "$ROOT/config/security/nftables.conf" ;;
        personal) printf '%s\n' "$ROOT/config/security/nftables-personal.conf" ;;
        *) die 'Invalid firewall profile.' ;;
    esac
}
security_plan() {
    printf '\nSecurity: trusted official repository signatures; nftables IPv4/IPv6 host firewall; conservative sysctl hardening; service audit.\n'
    printf '  Firewall: deny unsolicited inbound and forwarding; allow outbound, DHCP, ICMP and established traffic.\n'
    if [[ ${1:-vanilla} == personal ]]; then
        printf '  LocalSend: TCP/UDP 53317 from private/link-local IPv4 peers on Ethernet/Wi-Fi; no trusted-network detection.\n'
    fi
    printf '  Fingerprint: fprintd, Noctalia lock, sudo and Polkit with password fallback; login and LUKS unchanged.\n'
    printf '  Administrative biometric authentication carries fingerprint-hijacking risk. Enrollment is manual and root-only.\n'
    printf '  No sudoers, bootloader, disk encryption or Secure Boot changes.\n'
}
security_guard_config() {
    local file=$1 expected=$2
    if [[ -e $file || -L $file ]]; then
        [[ -f $file && ! -L $file ]] || die "Unsafe security configuration path: $file"
        cmp -s "$file" "$expected" || die "Existing unmanaged security configuration: $file"
    fi
}
security_guard_firewall() {
    local unit expected
    expected=$(security_rules_file "${1:-vanilla}") || die 'Invalid firewall profile.'
    for unit in nftables.service firewalld.service ufw.service iptables.service ip6tables.service docker.service docker.socket libvirtd.service libvirtd.socket; do
        if service_conflict "$unit"; then
            # Allow the installer-managed, enabled but inactive nftables unit on a pre-reboot retry.
            if [[ $unit == nftables.service ]] && ! systemctl is-active --quiet "$unit" &&
                cmp -s /etc/nftables.conf "$expected"; then continue; fi
            die "Existing firewall or networking service: $unit; use a clean VM."
        fi
    done
}
security_guard_nft_file() {
    local file=/etc/nftables.conf expected
    expected=$(security_rules_file "${1:-vanilla}") || die 'Invalid firewall profile.'
    if [[ -e $file || -L $file ]]; then
        [[ -f $file && ! -L $file ]] || die 'Unsafe nftables configuration path.'
        if ! cmp -s "$file" "$expected"; then
            # Only replace a verified, unmodified package-owned default.
            local info
            info=$(LC_ALL=C pacman -Qii nftables) || die 'Cannot verify nftables package default.'
            grep -Eq '^[[:space:]]*(Backup Files[[:space:]]*:[[:space:]]*)?[[:space:]]*(UNMODIFIED[[:space:]]+/etc/nftables\.conf|/etc/nftables\.conf[[:space:]]+\[unmodified\])[[:space:]]*$' <<< "$info" || die 'Existing modified nftables config; refusing to overwrite.'
        fi
    fi
}
# A successful oneshot loader can be inactive: check kernel hooks instead.
security_verify_live_firewall() {
    local chain policy rules
    for chain in input forward output; do
        policy=drop
        [[ $chain != output ]] || policy=accept
        rules=$(sudo -n nft list chain inet arch_desktop "$chain") || die "Missing live firewall chain: $chain"
        grep -Eq "type filter hook $chain priority (filter|0); policy $policy;" <<< "$rules" || die "Unexpected live firewall policy: $chain"
    done
}
security_activate_firewall() {
    local dir=/etc/systemd/system/NetworkManager.service.d
    local expected="$ROOT/config/security/10-arch-desktop-firewall.conf"
    local target="$dir/10-arch-desktop-firewall.conf"
    [[ ! -L $dir && ( ! -e $dir || -d $dir ) ]] || die 'Unsafe NetworkManager drop-in directory.'
    security_guard_config "$target" "$expected"
    sudo -n nft -c -f /etc/nftables.conf || die 'Firewall configuration validation failed.'
    # The managed file replaces only our table atomically, leaving foreign rules intact.
    sudo -n nft -f /etc/nftables.conf || die 'Firewall activation failed.'
    security_verify_live_firewall
    sudo -n install -d -m 755 -- "$dir" || die 'Cannot create NetworkManager drop-in directory.'
    sudo -n install -o root -g root -m 644 -- "$expected" "$target" || die 'Cannot install firewall boot dependency.'
    sudo -n systemctl daemon-reload || die 'Cannot reload systemd units.'
    sudo -n systemctl enable --now nftables.service || die 'Cannot enable firewall loader.'
    systemctl is-enabled --quiet nftables.service || die 'Firewall not enabled.'
    security_verify_live_firewall
    log 'Firewall loaded and verified in the kernel; NetworkManager requires the firewall loader at startup.'
}
security_configure_fingerprint() {
    sudo -n /usr/bin/python3 -B "$ROOT/scripts/setup-fingerprint.py" || die 'Fingerprint PAM setup failed; inspect the error before retrying.'
}
security_install() (
    local keeper='' backup rules units expected
    expected=$(security_rules_file "${1:-vanilla}") || die 'Invalid firewall profile.'
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && -z ${SSH_CONNECTION:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Run on a fresh Arch VM from a local TTY, before reboot.'
    security_package_policy
    security_guard_firewall "${1:-vanilla}"
    security_guard_nft_file "${1:-vanilla}"
    security_guard_config /etc/sysctl.d/90-arch-desktop.conf "$ROOT/config/security/90-arch-desktop.conf"
    [[ -d /etc/sysctl.d && ! -L /etc/sysctl.d ]] || die 'Unsafe sysctl directory.'
    systemctl is-enabled --quiet greetd.service || die 'Install desktop foundation first.'
    systemctl is-enabled --quiet NetworkManager.service || die 'Install system integration first.'
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    trap 'kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    # Check live nft rules before and after package installation; never flush them.
    if command -v nft >/dev/null 2>&1; then
        rules=$(sudo -n nft list ruleset) || die 'Cannot inspect firewall.'
        [[ -z $rules ]] || die 'Existing live nftables rules; refusing to modify.'
    fi
    required_package_stage "${2:-standalone}" "$ROOT/packages/security.txt" 2>&1 | tee -a "$LOG_FILE"
    security_guard_firewall "${1:-vanilla}"
    security_guard_nft_file "${1:-vanilla}"
    security_guard_config /etc/sysctl.d/90-arch-desktop.conf "$ROOT/config/security/90-arch-desktop.conf"
    rules=$(sudo -n nft list ruleset) || die 'Cannot inspect firewall.'
    [[ -z $rules ]] || die 'Existing live nftables rules; refusing to modify.'
    sudo -n nft -c -f "$expected" || die 'Firewall validation failed; no configuration installed.'
    if ! cmp -s /etc/nftables.conf "$expected"; then
        backup=$(create_system_backup firewall) || die 'Cannot create firewall backup.'
        if [[ -f /etc/nftables.conf ]]; then sudo -n cp -a -- /etc/nftables.conf "$backup/nftables.conf"; fi
        log "Firewall backup: $backup"
        sudo -n install -o root -g root -m 644 -- "$expected" /etc/nftables.conf
    fi
    sudo -n install -o root -g root -m 644 -- "$ROOT/config/security/90-arch-desktop.conf" /etc/sysctl.d/90-arch-desktop.conf
    security_activate_firewall
    units=$(systemctl list-unit-files --type=service --state=enabled --no-legend --plain) || die 'Cannot audit enabled system services.'
    log 'Enabled system services (review; no unrelated services changed):'
    log "$units"
    if [[ ${2:-standalone} != prepared ]]; then security_configure_fingerprint; fi
    log 'Security configured; firewall active now, sysctl settings deferred until reboot. Verify after reboot.'
)
