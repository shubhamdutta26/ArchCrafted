#!/usr/bin/env bash
# Export tracked desktop configuration only. Never install or modify $HOME.
set -Eeuo pipefail
umask 077
[[ $# == 1 ]] || { echo 'Usage: bash export-stow-draft.sh NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
root=$(git rev-parse --show-toplevel)
[[ -f $root/scripts/stage-desktop-profile.sh && -d $root/profiles/personal ]] || { echo 'Run from ArchCrafted.' >&2; exit 2; }
out=$(realpath -m -- "$1")
[[ ! -e $out && ! -L $out ]] || { echo 'Output must not already exist.' >&2; exit 2; }
[[ -d $(dirname -- "$out") ]] || { echo 'Output parent must exist.' >&2; exit 2; }
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/source" "$work/build"
# Export the committed revision, not local overrides or working-tree changes.
commit=$(git -C "$root" rev-parse HEAD)
git -C "$root" archive "$commit" config profiles/personal scripts/stage-desktop-profile.sh | tar -xf - -C "$work/source"
# Confine the existing staging helper's temporary directory to our workspace.
mkdir "$work/staging"
stage=$(TMPDIR="$work/staging" bash "$work/source/scripts/stage-desktop-profile.sh")
[[ -d $stage && $stage == "$work/staging/"* ]] || { echo 'Unexpected staging output.' >&2; exit 1; }
copy() {
    local src=$1 dest=$2
    [[ -f $stage/$src && ! -L $stage/$src ]] || { printf 'Missing or unsafe staged file: %s\n' "$src" >&2; exit 1; }
    install -D -m 600 -- "$stage/$src" "$work/build/$dest"
}
copy hypr/hyprland.lua hypr/.config/hypr/hyprland.lua
shopt -s nullglob
modules=("$stage"/hypr/personal/*.lua)
((${#modules[@]})) || { echo 'No personal Hyprland modules.' >&2; exit 1; }
for path in "${modules[@]}"; do
    name=${path##*/}
    case $name in local.lua|noctalia.lua) continue ;; esac
    copy "hypr/personal/$name" "hypr/.config/hypr/personal/$name"
done
for name in integration applications services; do
    copy "hypr/arch-desktop/$name.lua" "hypr/.config/hypr/arch-desktop/$name.lua"
done
copy noctalia/config.toml noctalia/.config/noctalia/config.toml
copy noctalia/arch-desktop.toml noctalia/.config/noctalia/arch-desktop.toml
copy fontconfig/conf.d/60-arch-desktop-fonts.conf fontconfig/.config/fontconfig/conf.d/60-arch-desktop-fonts.conf
# These are merge/mutation targets today; preserve them for review, not Stow.
for file in kitty/kitty.conf xdg-terminals.list gtk-3.0/settings.ini gtk-4.0/settings.ini qt5ct/qt5ct.conf qt6ct/qt6ct.conf; do
    copy "$file" "review-only/$file"
done
printf '%s\n' "$commit" > "$work/build/SOURCE-COMMIT"
cat > "$work/build/README.md" <<'DOC'
# ArchCrafted Stow migration draft

This is a committed-profile export, not a complete installation or a drop-in
replacement. No live files were captured. Review all content before publishing.

- hypr: personal Lua entry point, portable modules and shared integration.
- noctalia: base TOML and shared integration; GUI state remains local.
- fontconfig: portable font configuration.
- review-only: Kitty, GTK/Qt and terminal defaults that currently require merge,
  generated colors or target-user paths. Do not stow this directory.

Do not deploy these packages alongside the existing profile writer. It may
reject or replace symlinks. Switch ownership only after the installer and
capture/rollback code have been migrated. Noctalia-generated files, user state,
local monitor overrides, private Compose, credentials and caches must stay local.
The existing portable Neovim and Bash packages remain in their separate dotfiles
repository; this export does not replace them or generate missing theme assets.

Future dry-run, after ownership migration and review of conflicts:

    stow --simulate --verbose --no-folding --dir . --target "$HOME" hypr noctalia fontconfig

Do not use --adopt to resolve conflicts. Use a fresh test user/VM and verify the
native configs and theme regeneration before deployment. Generated theme output
must remain writable and outside Stow ownership.
DOC
# Reserve an absent directory atomically; refuse to overwrite any existing data.
mkdir -m 700 -- "$out"
cp -a -- "$work/build/." "$out/"
printf 'Exported committed profile %s to %s\n' "$commit" "$out"
