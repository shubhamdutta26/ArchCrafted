#!/usr/bin/env bash
# Offline fixtures: mock privilege elevation and kernel operations; no live changes.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=scripts/localsend-firewall.sh
source "$ROOT/scripts/localsend-firewall.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
base="$ROOT/config/security/nftables.conf"
lan="$ROOT/config/security/nftables-personal.conf"
target="$tmp/nftables.conf"
fixture_live="$tmp/live"
fault=''
fixture_owner=0:644
# shellcheck disable=SC2032,SC2317,SC2329 # Called through sourced helper.
stat() {
    [[ $1 == -c && $2 == '%u:%a' ]] || return 1
    printf '%s\n' "$fixture_owner"
}
# shellcheck disable=SC2317,SC2329 # Called through sourced helper.
create_system_backup() {
    [[ $1 == firewall ]] || return 1
    mktemp -d "$tmp/backup.XXXXXXXX"
}
# shellcheck disable=SC2317,SC2329 # Called through sourced helper.
sudo() {
    [[ $1 == -n ]] || return 1
    shift
    local last=${!#} previous_index=$(( $# - 1 ))
    local penultimate=${!previous_index}
    case $1 in
        unshare)
            [[ $# == 8 && $2 == --net && $3 == -- && $4 == sh && $5 == -ec && $7 == sh ]] || return 1
            [[ $fault != namespace ]] || return 1
            cat -- "$8" ;;
        nft)
            if [[ $2 == --stateless ]]; then
                [[ $# == 7 && $3 == --numeric && $4 == list && $5 == table && $6 == inet && $7 == arch_desktop ]] || return 1
                cat -- "$fixture_live"
            elif [[ $2 == -c ]]; then
                [[ $# == 4 && $3 == -f && $4 == "$tmp/staged."* && $fault != syntax ]]
            elif [[ $2 == -f && $# == 3 ]]; then
                if [[ $3 == "$tmp/staged."* ]]; then
                    [[ $fault != apply ]] || return 1
                    if [[ $fault == verify ]]; then printf 'unexpected live policy\n' > "$fixture_live"; return; fi
                else
                    [[ $3 == "$tmp/backup."*/nftables.conf ]] || return 1
                fi
                cp -- "$3" "$fixture_live"
            else
                return 1
            fi ;;
        cp)
            [[ $# == 5 && $4 == "$target" && $5 == "$tmp/backup."*/nftables.conf ]] || return 1
            command cp -a -- "$4" "$5" ;;
        mktemp)
            [[ $# == 3 && $2 == -- && $3 == /etc/.archcrafted-firewall.XXXXXXXX ]] || return 1
            mktemp "$tmp/staged.XXXXXXXX" ;;
        install)
            [[ $last == "$tmp/staged."* ]] || return 1
            command cp -- "$penultimate" "$last" ;;
        mv)
            [[ $fault != publish && $last == "$target" && $penultimate == "$tmp/staged."* ]] || return 1
            command mv -- "$penultimate" "$last" ;;
        rm)
            [[ $last == "$tmp/staged."* ]] || return 1
            command rm -f -- "$last" ;;
        *) return 1 ;;
    esac
}
reset() {
    cp -- "$base" "$target"
    cp -- "$base" "$fixture_live"
    fault=''
}

reset
[[ $(firewall_mode "$target" "$base" "$lan") == closed ]]
firewall_matches "$base"
if firewall_matches "$lan"; then echo 'Mismatched table accepted' >&2; exit 1; fi
fixture_owner=1000:644
if firewall_mode "$target" "$base" "$lan"; then echo 'Wrong owner accepted' >&2; exit 1; fi
fixture_owner=0:644
rm -- "$target"
ln -s "$base" "$target"
if firewall_mode "$target" "$base" "$lan"; then echo 'Symlink accepted' >&2; exit 1; fi
rm -- "$target"
reset
printf 'unmanaged\n' > "$target"
if firewall_mode "$target" "$base" "$lan"; then echo 'Unknown config accepted' >&2; exit 1; fi

reset
firewall_switch "$target" "$base" "$lan"
[[ $(firewall_mode "$target" "$base" "$lan") == enabled ]]
cmp -s "$fixture_live" "$lan"
firewall_switch "$target" "$lan" "$base"
[[ $(firewall_mode "$target" "$base" "$lan") == closed ]]
cmp -s "$fixture_live" "$base"
for failure in syntax apply verify publish namespace; do
    reset
    fault=$failure
    # Use a separate shell invocation with normal errexit semantics; an if
    # condition on the function itself suppresses errexit inside functions.
    set +e
    (set -e; firewall_switch "$target" "$base" "$lan") > "$tmp/error" 2>&1
    result=$?
    set -e
    [[ $result != 0 ]] || { echo "Unexpected success: $failure" >&2; exit 1; }
    cmp -s "$target" "$base"
    cmp -s "$fixture_live" "$base"
    [[ -z $(find "$tmp" -maxdepth 1 -name 'staged.*' -print) ]]
done
reset
printf 'unexpected runtime modification\n' > "$fixture_live"
set +e
(set -e; firewall_switch "$target" "$base" "$lan") > "$tmp/error" 2>&1
result=$?
set -e
[[ $result != 0 ]]
cmp -s "$target" "$base"
grep -Fxq 'unexpected runtime modification' "$fixture_live"
printf '%s\n' 'PASS: reversible firewall switching, canonical drift checks and simulated recovery'
