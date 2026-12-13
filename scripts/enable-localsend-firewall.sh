#!/usr/bin/env bash
# Migrate only the existing installer-managed firewall; activate it immediately.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
old="$ROOT/config/security/nftables.conf"
new="$ROOT/config/security/nftables-personal.conf"
target=/etc/nftables.conf
(( $# == 0 && EUID != 0 )) || { echo 'Run as the normal desktop user, with no arguments.' >&2; exit 1; }
systemctl is-enabled --quiet nftables.service || { echo 'Expected managed nftables service is not enabled.' >&2; exit 1; }
sudo -v
[[ -f $target && ! -L $target && $(stat -c '%u:%a' -- "$target") == 0:644 ]] || { echo 'Unexpected firewall file ownership or path.' >&2; exit 1; }
if ! cmp -s "$target" "$new"; then
    cmp -s "$target" "$old" || { echo 'Unmanaged firewall; refusing to overwrite.' >&2; exit 1; }
    sudo nft -c -f "$new"
    backup=$(sudo mktemp -d /var/backups/arch-desktop-localsend.XXXXXXXX)
    sudo cp -a -- "$target" "$backup/nftables.conf"
    sudo install -o root -g root -m 644 -- "$new" "$target"
    printf 'Personal firewall configuration backed up: %s\n' "$backup"
fi
LOG_FILE=''
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/security.sh
source "$ROOT/modules/security.sh"
security_activate_firewall
