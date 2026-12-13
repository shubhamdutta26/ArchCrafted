#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
# shellcheck source=modules/lazyvim.sh
source "$ROOT/modules/lazyvim.sh"
log() { printf '%s\n' "$*"; }
die() { printf '%s\n' "$*" >&2; exit 1; }
# A mocked timeout command stands in for the upstream plugin bootstrap.
timeout() {
    [[ $* == *nvim* ]]
    for file in autocmds.lua keymaps.lua options.lua; do
        if [[ $PROFILE == personal ]]; then
            cmp "$HOME/.config/nvim/lua/config/$file" "$ROOT/profiles/personal/nvim/lua/config/$file"
        else
            grep -Fxq 'starter' "$HOME/.config/nvim/lua/config/$file"
        fi
    done
    mkdir -p "$HOME/.local/share/nvim/lazy/LazyVim"
    if [[ ! -s $HOME/.config/nvim/lazy-lock.json ]]; then
        printf '{}\n' > "$HOME/.config/nvim/lazy-lock.json"
    fi
}
for PROFILE in vanilla personal; do
    export HOME="$TMP/$PROFILE/home"
    work="$TMP/$PROFILE/starter"
    mkdir -p "$HOME" "$work/lua/config"
    for file in autocmds.lua keymaps.lua options.lua; do
        printf 'starter\n' > "$work/lua/config/$file"
    done
    LOG_FILE="$TMP/$PROFILE/log"
    lazyvim_install "$work" "$PROFILE"
    [[ -s $HOME/.config/nvim/lazy-lock.json ]]
done
printf '%s\n' 'PASS: personal editor overlays precede plugin bootstrap; vanilla unchanged'
