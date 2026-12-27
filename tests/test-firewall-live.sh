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

# Exercise the manual migration in a disposable tree. Only the target path
# changes in the script. Simulate ownership, sudo and service operations.
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp"/{scripts,modules,bin}
cp "$ROOT/modules/common.sh" "$tmp/modules/"
ln -s "$ROOT/config" "$tmp/config"
# Expand ROOT only when the copied script runs.
# shellcheck disable=SC2016
sed 's|^target=/etc/nftables.conf$|target="$ROOT/rules"|' \
    "$ROOT/scripts/enable-localsend-firewall.sh" > "$tmp/scripts/migrate.sh"
cat > "$tmp/modules/security.sh" <<'MOCK'
security_activate_firewall() {
    echo activate >> "$ROOT/events"
    [[ $CASE != activation-failure ]]
}
MOCK
cat > "$tmp/bin/sudo" <<'MOCK'
#!/usr/bin/env bash
set -eu
echo "$*" >> "$FIXTURE/events"
case "$*" in
    -v) [[ $CASE != denied ]] ;;
    -k) [[ $CASE != cleanup-failure ]] ;;
    '-n nft -c -f '*) ;;
    '-n test -L /var/backups'|'-n test ! -e /var/backups') exit 1 ;;
    '-n test -d /var/backups') ;;
    '-n stat -c %u %a -- /var/backups')
        if [[ $CASE == unsafe ]]; then echo '0 777'; else echo '0 755'; fi ;;
    '-n mktemp -d -- /var/backups/arch-desktop-localsend.XXXXXXXX')
        mkdir -m 700 "$FIXTURE/backup"
        echo "$FIXTURE/backup" ;;
    '-n cp -a -- '*)
        [[ $CASE != copy-failure ]] || exit 2
        cp "$FIXTURE/rules" "$FIXTURE/backup/nftables.conf" ;;
    '-n install '*) cp "$FIXTURE/config/security/nftables-personal.conf" "$FIXTURE/rules" ;;
    *) exit 99 ;;
esac
MOCK
printf '#!/bin/sh\necho 0:644\n' > "$tmp/bin/stat"
printf '#!/bin/sh\nexit 0\n' > "$tmp/bin/systemctl"
chmod +x "$tmp"/bin/*
old="$ROOT/config/security/nftables.conf"
new="$ROOT/config/security/nftables-personal.conf"
for scenario in success current denied unsafe copy-failure activation-failure cleanup-failure; do
    rm -rf -- "$tmp/backup"
    : > "$tmp/events"
    cp "$old" "$tmp/rules"
    if [[ $scenario == current ]]; then cp "$new" "$tmp/rules"; fi
    status=0
    PATH="$tmp/bin:$PATH" FIXTURE="$tmp" CASE="$scenario" bash "$tmp/scripts/migrate.sh" \
        > "$tmp/output" 2>&1 || status=$?
    [[ $(head -n 1 "$tmp/events") == -v && $(tail -n 1 "$tmp/events") == -k ]]
    case "$scenario" in
        success|current) [[ $status == 0 ]] ;;
        *) [[ $status != 0 ]] ;;
    esac
    case "$scenario" in
        denied|unsafe|copy-failure)
            cmp "$old" "$tmp/rules"
            if grep -Eq '^(-n install |activate$)' "$tmp/events"; then exit 1; fi ;;
        current) [[ ! -e $tmp/backup ]]; grep -Fxq activate "$tmp/events" ;;
        *)
            cmp "$old" "$tmp/backup/nftables.conf"
            cmp "$new" "$tmp/rules"
            grep -Fxq activate "$tmp/events" ;;
    esac
done
printf 'PASS: LocalSend migration backup guards and sudo cleanup\n'
