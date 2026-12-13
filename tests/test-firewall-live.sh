#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/security.sh
source "$ROOT/modules/security.sh"
die() { printf '%s\n' "$*" >&2; exit 1; }
mode=ok
sudo() {
    [[ $# == 7 && $1 == -n && $2 == nft && $3 == list && $4 == chain && $5 == inet && $6 == arch_desktop ]] || return 1
    local policy=drop
    [[ $7 != output ]] || policy=accept
    if [[ $mode == missing && $7 == input ]]; then return 1; fi
    if [[ $mode == wrong && $7 == input ]]; then policy=accept; fi
    printf 'type filter hook %s priority filter; policy %s;\n' "$7" "$policy"
}
security_verify_live_firewall
mode=missing
if (security_verify_live_firewall) >/dev/null 2>&1; then echo 'Missing chain was accepted' >&2; exit 1; fi
mode=wrong
if (security_verify_live_firewall) >/dev/null 2>&1; then echo 'Incorrect policy was accepted' >&2; exit 1; fi
grep -Fx 'Requires=nftables.service' "$ROOT/config/security/10-arch-desktop-firewall.conf" >/dev/null
grep -Fx 'After=nftables.service' "$ROOT/config/security/10-arch-desktop-firewall.conf" >/dev/null
printf 'PASS: live firewall policy verification and boot dependency fixtures\n'
