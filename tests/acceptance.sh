#!/usr/bin/env bash
# Read-only post-reboot smoke checks. Run as the desktop user in the test VM.
set -uo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P) || exit 1
usage() {
    printf '%s\n' 'Usage: bash tests/acceptance.sh [--help]' \
        'Run after a complete installation and graphical login on a disposable Arch VM.' \
        'Checks only; no sudo, configuration changes, network requests or software installs.' \
        'Manual acceptance and privileged firewall checks: docs/ACCEPTANCE.md.'
}
if (( $# )); then
    if (( $# == 1 )) && [[ $1 == --help ]]; then usage; exit 0; fi
    usage >&2; exit 2
fi
if (( EUID == 0 )) || [[ ${XDG_SESSION_TYPE:-} != wayland || -z ${WAYLAND_DISPLAY:-} || -z ${HYPRLAND_INSTANCE_SIGNATURE:-} ]]; then
    printf '%s\n' 'Run as the normal user in the installed Hyprland session.' >&2; exit 2
fi
if ! command -v pacman >/dev/null || ! command -v systemctl >/dev/null; then
    printf '%s\n' 'A booted Arch system is required.' >&2; exit 2
fi
passed=0 failed=0 skipped=0
check() {
    local label=$1; shift
    if "$@" >/dev/null 2>&1; then
        printf 'PASS: %s\n' "$label"; passed=$((passed + 1))
    else
        printf 'FAIL: %s\n' "$label"; failed=$((failed + 1))
    fi
}
skip() { printf 'SKIP: %s\n' "$1"; skipped=$((skipped + 1)); }
record_ok() {
    local state=$HOME/.local/state/arch-desktop run
    [[ -f $state/install.lock/run && ! -L $state/install.lock/run ]] || return 1
    IFS= read -r run < "$state/install.lock/run" || return 1
    [[ $run == "$state/install."* && $run != *'/../'* && ! -L $run ]] || return 1
    [[ -f $run/complete && -s $run/before.packages.txt && -s $run/after.packages.txt && -s $run/lazy-lock.json && -s $run/installer-version ]]
}
manifest_installed() {
    local name file=$1
    while IFS= read -r name || [[ -n $name ]]; do
        [[ -z $name || $name == \#* ]] && continue
        pacman -Q -- "$name" >/dev/null || return 1
    done < "$file"
}
excluded_absent() {
    local name
    for name in brave-debloater brave-origin-bin brave-origin hyprpolkitagent polkit-gnome polkit-kde-agent lxqt-policykit greetd-tuigreet tuigreet sddm gdm lightdm hyprlock swaylock waybar rofi wofi fuzzel mako swaync hyprpaper swww wlogout network-manager-applet blueman; do
        if pacman -Q -- "$name" >/dev/null 2>&1; then return 1; fi
    done
}
value_is() { [[ $("$@") == "$expected" ]]; }
root_file_matches() {
    local target=$1 source=$2
    [[ -f $target && ! -L $target && $(stat -c '%u:%a' -- "$target") == 0:644 ]] && cmp -s -- "$target" "$source"
}
check 'complete installer record and inventories' record_ok
for file in base desktop apps aur security; do
    check "$file manifest packages installed" manifest_installed "$ROOT/packages/$file.txt"
done
check 'no excluded desktop packages' excluded_absent
check 'Hyprland responds to IPC' hyprctl version
check 'Noctalia running as current user' pgrep -u "$EUID" -x noctalia
check 'Noctalia configuration validates' noctalia config validate
for unit in greetd NetworkManager; do
    check "$unit service enabled" systemctl is-enabled --quiet "$unit.service"
    check "$unit service active" systemctl is-active --quiet "$unit.service"
done
# nftables loads kernel rules and may exit immediately (Type=oneshot).
# Verify that it actually ran successfully, not that it stays active.
nftables_load_ok() {
    local started
    started=$(systemctl show --property=ExecMainStartTimestampMonotonic --value nftables.service) || return 1
    [[ $started =~ ^[1-9][0-9]*$ ]] || return 1
    [[ $(systemctl show --property=Result --value nftables.service) == success ]] || return 1
    [[ $(systemctl show --property=ExecMainCode --value nftables.service) == 1 ]] || return 1
    [[ $(systemctl show --property=ExecMainStatus --value nftables.service) == 0 ]]
}
check 'nftables service enabled' systemctl is-enabled --quiet nftables.service
check 'nftables rules loader completed successfully' nftables_load_ok
check 'Bluetooth service enabled' systemctl is-enabled --quiet bluetooth.service
if compgen -G '/sys/class/bluetooth/hci*' >/dev/null; then
    check 'Bluetooth service active' systemctl is-active --quiet bluetooth.service
else
    skip 'Bluetooth controller unavailable; test on physical hardware'
fi
for unit in pipewire.socket pipewire-pulse.socket wireplumber.service; do
    check "$unit enabled" systemctl --user is-enabled --quiet "$unit"
    check "$unit active" systemctl --user is-active --quiet "$unit"
done
check 'Polkit daemon active' systemctl is-active --quiet polkit.service
check 'Strata installed and executable' test -x "$HOME/.local/bin/strata"
expected="$HOME/.local/bin/strata"
check 'Strata command resolves in current PATH' value_is command -v strata
check 'LazyVim plugin checkout exists' test -d "$HOME/.local/share/nvim/lazy/LazyVim"
check 'LazyVim lockfile exists' test -s "$HOME/.config/nvim/lazy-lock.json"
expected=io.github.lgse.Strata.desktop
check 'default file manager is Strata' value_is xdg-mime query default inode/directory
check 'Strata preferred for Hyprland file chooser' grep -Eq '^org\.freedesktop\.impl\.portal\.FileChooser=strata(;|$)' "$HOME/.config/xdg-desktop-portal/hyprland-portals.conf"
check 'Strata portal metadata installed' test -s "$HOME/.local/share/xdg-desktop-portal/portals/strata.portal"
check 'Strata portal D-Bus service installed' test -s "$HOME/.local/share/dbus-1/services/org.freedesktop.impl.portal.desktop.strata.service"
realtimekit_available() { busctl --system list --no-pager --no-legend | grep -E '^org\.freedesktop\.RealtimeKit1[[:space:]]' >/dev/null; }
check 'RealtimeKit D-Bus service available' realtimekit_available

expected=brave-browser.desktop
for mime in x-scheme-handler/http x-scheme-handler/https text/html; do
    check "Brave default for $mime" value_is xdg-mime query default "$mime"
done
expected=org.gnome.gthumb.desktop
for mime in image/jpeg image/png image/apng image/webp image/gif image/tiff image/svg+xml image/heic image/heif image/avif image/jxl; do
    check "gThumb default for $mime" value_is xdg-mime query default "$mime"
done
expected=io.github.celluloid_player.Celluloid.desktop
for mime in video/mp4 video/x-matroska video/webm video/quicktime video/mpeg video/x-msvideo audio/mpeg audio/flac audio/ogg audio/x-wav; do
    check "Celluloid default for $mime" value_is xdg-mime query default "$mime"
done
check 'root-owned Brave managed policies match' root_file_matches /etc/brave/policies/managed/arch-desktop.json "$ROOT/config/brave/desktop.json"
installed_profile() {
    local run
    record_ok || return 1
    IFS= read -r run < "$HOME/.local/state/arch-desktop/install.lock/run" || return 1
    cat -- "$run/desktop-profile"
}
if [[ $(installed_profile) == personal ]]; then
    check 'root-owned personal firewall configuration matches' root_file_matches /etc/nftables.conf "$ROOT/config/security/nftables-personal.conf"
else
    check 'root-owned firewall configuration matches' root_file_matches /etc/nftables.conf "$ROOT/config/security/nftables.conf"
fi
check 'root-owned sysctl configuration matches' root_file_matches /etc/sysctl.d/90-arch-desktop.conf "$ROOT/config/security/90-arch-desktop.conf"
expected=1
for key in kernel.dmesg_restrict fs.protected_hardlinks fs.protected_symlinks; do
    check "effective $key = 1" value_is sysctl -n "$key"
done
expected=2
check 'effective kernel.kptr_restrict = 2' value_is sysctl -n kernel.kptr_restrict
check 'Yay helper responds' yay --version
greeter_build_account_absent() { ! getent passwd | grep -E '^adgreeter-' >/dev/null; }
check 'no temporary greeter build account remains' greeter_build_account_absent
if [[ $(installed_profile) == personal ]]; then
    check 'Offline Nord fallback installed' test -s "$HOME/.config/nvim/colors/archcrafted_nord.lua"
    check 'LazyVim fallback selector installed' test -s "$HOME/.config/nvim/lua/plugins/zz_archcrafted_theme.lua"
    check 'Noctalia LazyVim colorscheme generated' test -s "$HOME/.config/nvim/colors/noctalia.lua"
    check 'Noctalia LazyVim plugin spec generated' test -s "$HOME/.config/nvim/lua/plugins/noctalia.lua"
    check 'personal official applications installed' manifest_installed "$ROOT/profiles/personal/packages/official.txt"
    check 'personal Yay-managed AUR applications installed' manifest_installed "$ROOT/profiles/personal/packages/aur.txt"
    check 'Air CLI responds' /usr/bin/r-air --version
    check 'Quarto CLI responds' quarto --version
    check 'Positron CLI responds' positron --version
    check 'LocalSend executable installed' test -x /usr/bin/localsend
    check 'LocalSend desktop launcher installed' test -f /usr/share/applications/localsend.desktop
    expected='0:0:4755'
    check 'Positron sandbox root ownership and mode' value_is stat -c '%u:%g:%a' /usr/share/positron/chrome-sandbox
    check 'Typst CLI responds' typst --version
    check 'R responds' R --version
    # shellcheck source=modules/greeter.sh
    source "$ROOT/modules/greeter.sh"
    repo=$(greeter_repository_version) || repo=''
    # Derive the expected custom version from current synchronized metadata.
    # If unavailable or unreviewed, keep the checked-in baseline check.
    custom=$(greeter_custom_version "$repo") || custom=$GREETER_CUSTOM_VERSION
    expected="noctalia-greeter $custom"
    if value_is pacman -Q noctalia-greeter; then
        check 'reviewed custom greeter version installed' value_is pacman -Q noctalia-greeter
        check 'greeter session handoff helper installed' test -x /usr/bin/arch-desktop-greeter-apply-theme
    else
        expected="noctalia-greeter $repo"
        if [[ -n $repo && $repo != *$'\n'* ]] && value_is pacman -Q noctalia-greeter; then
            check 'official fallback greeter version installed' value_is pacman -Q noctalia-greeter
            skip 'custom greeter appearance and session handoff (official package; review installer/updater warnings)'
        else
            expected="noctalia-greeter $custom"
            check 'reviewed custom greeter version installed' value_is pacman -Q noctalia-greeter
        fi
    fi
fi
printf '\n%d passed; %d failed; %d skipped.\n' "$passed" "$failed" "$skipped"
printf '%s\n' 'Manual GUI, live firewall, sandbox, update, recovery and hardware tests remain mandatory.'
(( failed == 0 ))
