#!/usr/bin/env bash
# Local fake repositories and a mocked Neovim; no network or live editor changes.
# shellcheck disable=SC2329,SC2032
set -Eeuo pipefail
REPO=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
TMP=$(mktemp -d)
trap 'rm -rf -- "$TMP"' EXIT
# shellcheck source=modules/common.sh
source "$REPO/modules/common.sh"
# shellcheck source=modules/sources.sh
source "$REPO/modules/sources.sh"
# shellcheck source=modules/lazyvim.sh
source "$REPO/modules/lazyvim.sh"
ROOT=$TMP/fixture
mkdir -p "$ROOT/sources" "$TMP/upstream"
ln -s "$REPO/scripts" "$ROOT/scripts"
for plugin in lazy.nvim LazyVim fixture.nvim; do
    directory=$TMP/upstream/$plugin
    git init -qb main "$directory"
    printf '%s\n' '-- reviewed fixture' > "$directory/plugin.lua"
    git -C "$directory" add .
    git -C "$directory" -c user.name=Fixture -c user.email=fixture@example.invalid -c commit.gpgsign=false commit -qm reviewed
done
python3 - "$TMP/upstream" "$ROOT/sources/lazyvim-lock.json" <<'PY'
import json, pathlib, subprocess, sys
root, lock = map(pathlib.Path, sys.argv[1:])
data = {p.name: {"branch": "main", "commit": subprocess.check_output(["git", "-C", str(p), "rev-parse", "HEAD"], text=True).strip()} for p in root.iterdir()}
lock.write_text(json.dumps(data, indent=2) + "\n")
PY
# Substitute only network URLs in the real checkout operation.
git() {
    if [[ $1 == clone ]]; then
        local target="${!#}"
        command git "${@:1:$#-2}" "$TMP/upstream/${target##*/}" "$target"
    else
        command git "$@"
    fi
}
timeout() {
    local file actual expected lazy=$HOME/.local/share/nvim/lazy
    [[ $* == "900 nvim --headless -u $HOME/.config/nvim/init.lua +Lazy! restore +qa" ]] || return 1
    for file in autocmds.lua keymaps.lua options.lua; do
        grep -Fxq 'starter' "$HOME/.config/nvim/lua/config/$file" || return 1
    done
    # Both core repos must be present at their exact pinned commits *before* nvim runs.
    for file in lazy.nvim LazyVim; do
        actual=$(git -C "$lazy/$file" rev-parse HEAD) || return 1
        expected=$(git -C "$TMP/upstream/$file" rev-parse HEAD) || return 1
        [[ $actual == "$expected" ]] || return 1
    done
    command git clone -q "$TMP/upstream/fixture.nvim" "$lazy/fixture.nvim" || return 1
    case ${MOCK_RESTORE:-success} in
        changed) printf '{}\n' > "$HOME/.config/nvim/lazy-lock.json" ;;
        missing) rm -rf "$lazy/fixture.nvim" ;;
        failed) return 15 ;;
    esac
}
work=$TMP/starter
mkdir -p "$work/lua/config"
printf '%s\n' 'starter' > "$work/init.lua"
for file in autocmds.lua keymaps.lua options.lua; do
    printf 'starter\n' > "$work/lua/config/$file"
done
for PROFILE in vanilla personal; do
    export HOME="$TMP/$PROFILE/home"
    mkdir -p "$HOME"
    LOG_FILE="$TMP/$PROFILE/log"
    lazyvim_install "$work" "$PROFILE"
    cmp -s "$ROOT/sources/lazyvim-lock.json" "$HOME/.config/nvim/lazy-lock.json"
    grep -Fq 'restored the reviewed plugin commits' "$LOG_FILE"
    # Existing editors cannot be overwritten.
    if (lazyvim_install "$work" "$PROFILE") >/dev/null 2>&1; then exit 1; fi
done
for mode in changed missing failed; do
    export HOME="$TMP/$mode/home"
    mkdir -p "$HOME"
    LOG_FILE="$TMP/$mode/log"
    if (MOCK_RESTORE=$mode lazyvim_install "$work") >/dev/null 2>&1; then exit 1; fi
    if grep -Fq 'restored the reviewed plugin commits' "$LOG_FILE"; then exit 1; fi
done
export HOME="$TMP/absent/home"
mkdir -p "$HOME"
LOG_FILE="$TMP/absent/log"
mv "$ROOT/sources/lazyvim-lock.json" "$ROOT/sources/fixture.json"
if (lazyvim_lock_guard) >/dev/null 2>&1; then exit 1; fi
if (lazyvim_install "$work") >/dev/null 2>&1; then exit 1; fi
[[ ! -e $HOME/.config/nvim && ! -e $HOME/.local/share/nvim ]]
printf '{}\n' > "$ROOT/sources/lazyvim-lock.json"
if (lazyvim_lock_guard) >/dev/null 2>&1; then exit 1; fi
printf '%s\n' 'PASS: base LazyVim profiles, pinned core, lock restore, drift and failure guards'
