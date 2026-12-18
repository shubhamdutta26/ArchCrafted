#!/usr/bin/env bash
lazyvim_lock_path() { printf '%s\n' "$ROOT/sources/lazyvim-lock.json"; }
lazyvim_lock_validate() {
    python3 -I "$ROOT/scripts/lazyvim-lock.py" validate "$(lazyvim_lock_path)"
}
lazyvim_lock_guard() {
    local lockfile
    lockfile=$(lazyvim_lock_path)
    [[ -f $lockfile && ! -L $lockfile && -s $lockfile ]] || die 'Reviewed LazyVim lock required for fresh installations; see docs/LAZYVIM.md.'
    # Python is already a required application package, but may be absent
    # on the initial minimal Arch system. Validate again after its installation.
    if command -v python3 >/dev/null; then
        lazyvim_lock_validate || die 'Invalid reviewed LazyVim lock.'
    else
        log 'Python not installed yet; validating the lock immediately after required packages.'
    fi
}
lazyvim_prepare() {
    local work=$1 commit=$2
    checkout_reviewed https://github.com/LazyVim/starter.git main "$commit" "$work" || die 'Cannot check out reviewed LazyVim starter.'
    rm -rf -- "$work/.git"
    log "Using reviewed LazyVim starter commit $commit"
}
lazyvim_pin_core() {
    local plugin_root=$1 lock=$2 name url pin branch commit
    for name in lazy.nvim LazyVim; do
        case "$name" in
            lazy.nvim) url=https://github.com/folke/lazy.nvim.git ;;
            LazyVim) url=https://github.com/LazyVim/LazyVim.git ;;
        esac
        pin=$(python3 -I "$ROOT/scripts/lazyvim-lock.py" pin "$lock" "$name") || return 1
        read -r branch commit <<< "$pin"
        checkout_reviewed "$url" "$branch" "$commit" "$plugin_root/$name" || return 1
        log "Pre-fetched reviewed $name commit $commit"
    done
}
lazyvim_install() (
    local work=$1 profile=${2:-vanilla} config=$HOME/.config/nvim
    local data=$HOME/.local/share/nvim lazy lockfile snapshot
    lazy=$data/lazy
    lockfile=$(lazyvim_lock_path)
    case "$profile" in
        vanilla|personal) ;;
        *) die 'Invalid LazyVim profile.' ;;
    esac
    [[ -z ${LAZY:-} && -z ${NVIM_APPNAME:-} ]] || die 'Unset custom LazyVim bootstrap paths before installation.'
    [[ ! -e $config && ! -L $config && ! -e $data && ! -L $data ]] || die 'Existing Neovim configuration or data; refusing to overwrite.'
    # Validate and retain the expected lock separately from the writable live lock.
    lazyvim_lock_validate || die 'Invalid reviewed LazyVim lock.'
    snapshot=$(mktemp -d) || die 'Cannot create temporary LazyVim review directory.'
    trap 'rm -rf -- "$snapshot"' EXIT
    install -m 600 -- "$lockfile" "$snapshot/lazy-lock.json" || die 'Cannot copy reviewed LazyVim lock.'
    # Clone the pinned manager and the specification provider before startup;
    # the starter must never bootstrap lazy.nvim from a moving stable branch.
    mkdir -p "$lazy" "$HOME/.config" || die 'Cannot prepare LazyVim directories.'
    lazyvim_pin_core "$lazy" "$snapshot/lazy-lock.json" || die 'Cannot fetch pinned LazyVim core plugins.'
    cp -a -- "$work" "$config" || die 'Cannot install LazyVim starter.'
    install -m 600 -- "$snapshot/lazy-lock.json" "$config/lazy-lock.json" || die 'Cannot install reviewed LazyVim lock.'
    run_logged timeout 900 nvim --headless -u "$config/init.lua" '+Lazy! restore' '+qa' </dev/null || die 'LazyVim restore failed.'
    python3 -I "$ROOT/scripts/lazyvim-lock.py" verify "$snapshot/lazy-lock.json" "$config/lazy-lock.json" "$lazy" || die 'LazyVim plugin restore did not match the reviewed lock.'
    log 'LazyVim restored the reviewed plugin commits; native runtime health test still required.'
)
