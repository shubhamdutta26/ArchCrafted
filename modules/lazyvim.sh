#!/usr/bin/env bash
lazyvim_prepare() {
    local work=$1 commit=$2
    checkout_reviewed https://github.com/LazyVim/starter.git main "$commit" "$work"
    rm -rf -- "$work/.git"
    log "Using reviewed LazyVim starter commit $commit"
}
lazyvim_install() {
    local work=$1 profile=${2:-vanilla} config=$HOME/.config/nvim lockfile=$ROOT/sources/lazyvim-lock.json name
    case "$profile" in
        vanilla) ;;
        personal)
            for name in autocmds.lua keymaps.lua options.lua; do
                install -m 600 -- "$ROOT/profiles/personal/nvim/lua/config/$name" "$work/lua/config/$name"
            done
            if [[ -s $ROOT/profiles/personal/nvim/lazy-lock.json ]]; then
                lockfile=$ROOT/profiles/personal/nvim/lazy-lock.json
            fi
            ;;
        *) die 'Invalid LazyVim profile.' ;;
    esac
    mkdir -p "$HOME/.config"
    [[ ! -e $config && ! -L $config ]] || die 'Existing Neovim config; refusing to overwrite.'
    cp -a -- "$work" "$config"
    # Default LazyVim bootstrap runs as the ordinary user, never root.
    if [[ -s $lockfile ]]; then
        install -m 600 -- "$lockfile" "$config/lazy-lock.json"
        timeout 900 nvim --headless '+Lazy! restore' '+qa' </dev/null 2>&1 | tee -a "$LOG_FILE"
        cmp -s "$lockfile" "$config/lazy-lock.json" || die 'LazyVim lock changed during restore.'
    else
        log 'Development bootstrap: plugin revisions are not yet reviewed or locked.'
        timeout 900 nvim --headless '+Lazy! sync' '+qa' </dev/null 2>&1 | tee -a "$LOG_FILE"
    fi
    [[ -s $config/lazy-lock.json && -d $HOME/.local/share/nvim/lazy/LazyVim ]] || die 'LazyVim bootstrap incomplete.'
    log 'LazyVim bootstrap produced a plugin lockfile; runtime health test still required.'
}
