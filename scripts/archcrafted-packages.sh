#!/usr/bin/env bash
# Interactive package browser; no database refresh, background work or unattended install.
set -euo pipefail
umask 077

package_fd=''
work=''
install_started=false
cleanup() {
    local status=$?
    if [[ $install_started == true ]]; then
        sudo -k || status=1
    fi
    if [[ -n ${package_fd:-} ]]; then exec {package_fd}<&-; fi
    if [[ -n $work ]] && ! rm -rf -- "$work"; then
        status=1
    fi
    # Revoke authorization and remove temporary files before holding an error
    # on screen. Esc and signals must not leave a confirmation prompt behind.
    if (( status != 0 && status != 130 && status != 143 )) && [[ -t 0 && -t 1 ]]; then
        read -r -p 'Press Enter to close. ' _ || true
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

fail() {
    printf '%s\n' "$1" >&2
    exit "${2:-1}"
}

if [[ ${1:-} == --help && $# == 1 ]]; then
    printf '%s\n' 'Usage: archcrafted-packages' 'Search official and AUR packages, preview details and select packages for interactive installation.'
    exit 0
fi
(( $# == 0 )) || fail 'Usage: archcrafted-packages'
[[ $EUID != 0 && -t 0 ]] || fail 'Run as your normal user in an interactive terminal.'
for tool in pacman yay fzf awk sudo; do
    command -v "$tool" >/dev/null || fail "Missing prerequisite: $tool. Use the normal ArchCrafted updater or repair Yay."
done

work=$(mktemp -d) || fail 'Cannot create private package-browser workspace.'

# Check both query statuses before offering any selection. No -Sy or -Syu here.
printf 'Loading package list...\n'
pacman -Qq > "$work/installed" || fail 'Cannot read installed packages.'
yay -Slq > "$work/available" || fail 'Cannot list available packages.'
# FILENAME (not NR==FNR) also handles an empty installed list correctly.
LC_ALL=C awk 'FILENAME == ARGV[1] {installed[$1]=1; next}
    NF == 1 && $1 ~ /^[a-z0-9][a-z0-9@._+-]*$/ && !seen[$1]++ {
        print $1 ($1 in installed ? "  [installed]" : "")
    }' "$work/installed" "$work/available" > "$work/packages"
[[ -s $work/packages ]] || fail 'No packages available.'

# A fixed result format prevents user fzf options from adding non-package rows.
if selection=$(FZF_DEFAULT_OPTS='' FZF_DEFAULT_OPTS_FILE='' fzf --color=16 --layout=reverse --multi \
        --nth=1 --header='Tab: Select | Enter: Install | Esc: Cancel' \
        --preview 'yay -Si -- {1}' --preview-window=right:55%:wrap < "$work/packages"); then
    [[ -n $selection ]] || exit 0
else
    status=$?
    case "$status" in
        1|130) exit 0 ;;
        *) fail "Package search failed (fzf exit $status)." ;;
    esac
fi

packages=()
while IFS= read -r line; do
    read -r package _ <<< "$line"
    [[ $package =~ ^[a-z0-9][a-z0-9@._+-]*$ ]] || fail 'Invalid package selection.'
    packages+=("$package")
done <<< "$selection"
(( ${#packages[@]} > 0 )) || exit 0

# The browser may select AUR packages: follow the installer's existing
# non-caching authorization and interactive recipe-review policy.
# Keep the user's Yay/makepkg configuration untouched.
# Share the updater lock only while installing. Browsing remains available.
state="${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop"
[[ $state == /* ]] || fail 'Expected an absolute state path.'
mkdir -p -- "$state" || fail 'Cannot create package state directory.'
[[ -d $state && ! -L $state && -O $state ]] || fail 'Unsafe package state directory.'
exec {package_fd}< "$state" || fail 'Cannot open package lock directory.'
flock -n "$package_fd" || fail 'Another ArchCrafted package operation is running or the lock is unavailable. Retry later.'
if [[ -e $state/upgrade-pending || -L $state/upgrade-pending ]]; then
    fail 'Previous upgrade incomplete. Review /var/log/pacman.log and finish archcrafted-update before installing packages.'
fi
install_started=true
sudo -k || fail 'Cannot clear cached sudo authorization.'
unset PACMAN_AUTH
mkdir -p "$work/config/pacman" "$work/build"
printf '%s\n' 'PACMAN_AUTH=(sudo -k)' > "$work/config/pacman/makepkg.conf"
printf '\nReview the transaction and any AUR recipes before confirming.\n'
XDG_CONFIG_HOME="$work/config" MAKEPKG_CONF=/etc/makepkg.conf \
    yay -S --needed --redownloadall --diffmenu --nosudoloop --confirm \
    --noremovemake --sudoflags=-k --builddir "$work/build" -- "${packages[@]}" \
    || fail 'Package installation failed or was declined. Review the output above.' "$?"
