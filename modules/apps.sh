#!/usr/bin/env bash
apps_plan() {
    printf '\nApplications: Strata signed stable archive; Brave via Yay and reviewed LazyVim starter; MIME, native file chooser and keybindings.\n'
    printf '  Package Manager: Super+Alt+P (Kitty, fzf and Yay; no extra dependencies).\n'
    local value
    printf '  AUR: automatic Yay bootstrap (yay-bin if absent); current recipes, no per-app pins.\n'
    if value=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit"); then
        printf '  lazyvim-starter: %s\n' "$value"
    else
        printf '  lazyvim-starter: REVIEW PIN REQUIRED\n'
    fi
}
install_new() {
    local source=$1 target=$2 mode=$3
    if [[ -e $target || -L $target ]]; then
        if [[ ! -f $target || -L $target ]] || ! cmp -s "$source" "$target"; then
            die "Existing unmanaged file: $target"
        fi
    else
        install -D -m "$mode" -- "$source" "$target"
    fi
}
apps_link_package_browser() {
    local browser=$1 bin=$HOME/.local/bin command_path=$HOME/.local/bin/archcrafted-packages
    if [[ -L $HOME/.local || -L $bin || -L $HOME/.local/share ||
          -L $HOME/.local/share/archcrafted || -L $browser ||
          ! -f $browser || ! -O $browser || ! -x $browser ]]; then
        log 'WARNING: Skipping package command because the browser or directory is unsafe.'
        return 0
    fi
    if [[ -L $command_path && $command_path -ef $browser ]]; then
        return 0
    fi
    if [[ -e $command_path || -L $command_path ]]; then
        log "WARNING: Preserving existing $command_path. Review it before enabling the managed command."
        return 0
    fi
    mkdir -p -- "$bin" || return 1
    ln -sT -- "$browser" "$command_path"
}
apps_install_package_browser() {
    local target="$HOME/.local/share/archcrafted/package-browser.sh"
    install_new "$ROOT/scripts/archcrafted-packages.sh" "$target" 700
    [[ -x $target ]] || die "Package browser is not executable: $target"
    apps_link_package_browser "$target"
}
# Refresh only the exact pre-lock browser shipped with the previous profile.
apps_refresh_package_browser() (
    local dir=$HOME/.local/share/archcrafted target source digest tmp
    target=$dir/package-browser.sh
    source=$ROOT/scripts/archcrafted-packages.sh
    if [[ ! -e $target && ! -L $target ]]; then
        # Older installations may predate the browser. Publish without replacing any file.
        if [[ -L $HOME/.local || -L $HOME/.local/share || -L $dir ]]; then
            log 'WARNING: Skipping browser installation under a linked directory.'
            return 0
        fi
        mkdir -p -- "$dir" || return 1
        tmp=$(mktemp "$dir/.browser.XXXXXXXX") || return 1
        trap 'rm -f -- "$tmp"' EXIT
        install -m 700 -- "$source" "$tmp" || return 1
        ln -T -- "$tmp" "$target" || return 1
    fi
    if [[ -f $target && ! -L $target && -O $target && ! -L $dir &&
          ! -L $HOME/.local/share && ! -L $HOME/.local ]]; then
        if cmp -s "$source" "$target"; then
            apps_link_package_browser "$target" || return 1
            return 0
        fi
        digest=$(sha256sum < "$target") || return 1
        if [[ ${digest%% *} == 148693e7e1f6b18ef94b091e2dd98752aa48e87c38352bf26f29c348ce68e694 ]]; then
            tmp=$(mktemp "$dir/.browser.XXXXXXXX") || return 1
            trap 'rm -f -- "$tmp"' EXIT
            install -m 700 -- "$source" "$tmp" || return 1
            [[ $(sha256sum < "$target") == "$digest" ]] || return 1
            mv -fT -- "$tmp" "$target" || return 1
            apps_link_package_browser "$target" || return 1
            log 'Package browser safety checks installed. Reopen any existing browser windows.'
            return 0
        fi
    fi
    log 'WARNING: Custom package browser preserved. Review scripts/archcrafted-packages.sh for the new upgrade guard.'
)
apps_guard() {
    local path config=$HOME/.config share=$HOME/.local/share service
    [[ $HOME =~ ^/[a-zA-Z0-9_./-]+$ ]] || die 'Unsupported HOME path.'
    [[ ${XDG_CONFIG_HOME:-$config} == "$config" && ${XDG_DATA_HOME:-$share} == "$share" && ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" && ${XDG_CACHE_HOME:-$HOME/.cache} == "$HOME/.cache" && -z ${NVIM_APPNAME:-} ]] || die 'Application installation requires standard XDG and Neovim paths.'
    for path in "$config/nvim" "$share/nvim" "$HOME/.local/state/nvim" "$HOME/.cache/nvim" "$config/Strata" "$config/strata" "$config/BraveSoftware" "$HOME/.local/bin/strata" "$share/applications/io.github.lgse.Strata.desktop" "$share/dbus-1/services/io.github.lgse.Strata.FileManager1.service"; do
        [[ ! -e $path && ! -L $path ]] || die "Existing application data: $path. Use a fresh VM or restore its snapshot."
    done
    for path in "$config" "$HOME/.local" "$share" "$share/archcrafted" "$HOME/.local/bin" "$share/applications" "$share/dbus-1" "$share/dbus-1/services" "$share/icons" "$share/icons/hicolor" "$share/icons/hicolor/scalable" "$share/icons/hicolor/scalable/apps"; do
        [[ ! -L $path ]] || die "Symlinked destination: $path"
    done
    for service in "$share"/dbus-1/services/*.service; do
        [[ -f $service ]] || continue
        if grep -Fxq 'Name=org.freedesktop.FileManager1' "$service"; then die 'Existing FileManager1 provider.'; fi
    done
    for path in brave-bin brave brave-origin-bin brave-debloater; do
        if pacman -Q "$path" >/dev/null 2>&1; then die "Existing browser package: $path"; fi
    done
    [[ ! -e /etc/brave/policies/managed/arch-desktop.json && ! -L /etc/brave/policies/managed/arch-desktop.json ]] || die 'Existing managed Brave policy.'
}
apps_install() (
    local mode=${1:-standalone}
    # shellcheck disable=SC2034 # Keeper is read and written via the shared nameref.
    local lazy_commit work tool keeper='' hypr=$HOME/.config/hypr/hyprland.lua
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local text console.'
    lazy_commit=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit") || die 'Reviewed LazyVim starter pin required; see docs/APPLICATIONS.md.'
    apps_guard
    work=$(mktemp -d)
    trap 'sudo_keepalive_stop keeper; rm -rf -- "$work"; sudo -k >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ ! -f $hypr || -L $hypr ]]; then die 'Install the graphical desktop first, before reboot.'; fi
    render_hyprland /usr/share/hypr/hyprland.lua "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/integration.lua" "$work/hyprland.lua" || die 'Upstream template changed.'
    cmp -s "$hypr" "$work/hyprland.lua" || die 'Generated desktop Hyprland config differs; refusing to modify.'
    if [[ $mode != defer-lazyvim ]]; then lazyvim_prepare "$work/lazyvim" "$lazy_commit"; fi
    local package_mode=standalone
    if [[ $mode == defer-lazyvim ]]; then
        package_mode=prepared
    else
        sudo_keepalive_start keeper
    fi
    required_package_stage "$package_mode" "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt" "$ROOT/packages/apps.txt"
    # Fail before downloading/building third-party applications if a tool is absent.
    for tool in xdg-mime update-desktop-database python3 openssl nvim; do
        command -v "$tool" >/dev/null || die "Missing application prerequisite: $tool"
    done
    strata_prepare "$work/strata"
    # Stop the trusted package phase before Brave can execute any AUR recipe.
    sudo_keepalive_stop keeper
    sudo_forget
    brave_install
    sudo_forget
    strata_install "$work/strata/files"
    python3 "$ROOT/scripts/setup-user-path.py"
    python3 "$ROOT/scripts/setup-strata-preferences.py"
    if [[ $mode != defer-lazyvim ]]; then
        strata_configure_portal
        lazyvim_install "$work/lazyvim"
    fi
    python3 "$ROOT/scripts/setup-default-apps.py" --fresh || die 'Default application registration failed.'
    apps_install_package_browser
    cat "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/applications.lua" >> "$work/hyprland.lua"
    install -m 600 "$work/hyprland.lua" "$hypr"
    log 'Applications installed. See docs/APPLICATIONS.md for post-reboot checks.'
)
