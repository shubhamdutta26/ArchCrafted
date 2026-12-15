#!/usr/bin/env bash
# Build a private, disposable profile tree; never deploy to the live desktop.
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
PROFILE=$ROOT/profiles/personal
if (( $# != 0 )); then
    printf 'Usage: bash scripts/stage-desktop-profile.sh\n' >&2
    exit 2
fi
stage=$(mktemp -d "${TMPDIR:-/tmp}/arch-desktop-profile.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/hypr/arch-desktop" "$stage/hypr/personal" "$stage/noctalia"
hypr=$ROOT/dotfiles/hypr/.config/hypr
# Stage only the known static files, never generated palettes or local overrides.
for file in hyprland.lua personal/{animations,appearance,environment,input,keybindings,layout,monitors,rules}.lua arch-desktop/{integration,applications,services}.lua; do
    install -m 600 -- "$hypr/$file" "$stage/hypr/$file"
done
install -m 600 -- "$PROFILE/noctalia/config.toml" "$stage/noctalia/config.toml"
install -m 600 -- "$ROOT/config/noctalia/arch-desktop.toml" "$stage/noctalia/arch-desktop.toml"
mkdir -p "$stage/fontconfig/conf.d"
install -m 600 -- "$PROFILE/fontconfig/conf.d/60-arch-desktop-fonts.conf" "$stage/fontconfig/conf.d/60-arch-desktop-fonts.conf"
mkdir -p "$stage/kitty"
install -m 600 -- "$PROFILE/kitty/kitty.conf" "$stage/kitty/kitty.conf"
install -m 600 -- "$ROOT/config/xdg-terminals.list" "$stage/xdg-terminals.list"
for file in gtk-3.0/settings.ini gtk-4.0/settings.ini qt5ct/qt5ct.conf qt6ct/qt6ct.conf; do
    mkdir -p "$stage/${file%/*}"
    install -m 600 -- "$PROFILE/$file" "$stage/$file"
done
trap - EXIT
printf '%s\n' "$stage"
