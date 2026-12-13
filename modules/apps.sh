#!/usr/bin/env bash
apps_plan() {
    printf '\nApplications: Strata signed stable archive; reviewed Brave AUR and LazyVim starter; MIME, native file chooser and keybindings.\n'
    local name value
    for name in brave-bin lazyvim-starter; do
        if value=$(read_reviewed_commit "$ROOT/sources/$name.commit"); then
            printf '  %s: %s\n' "$name" "$value"
        else
            printf '  %s: REVIEW PIN REQUIRED\n' "$name"
        fi
    done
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
apps_guard() {
    local path config=$HOME/.config share=$HOME/.local/share service
    [[ $HOME =~ ^/[a-zA-Z0-9_./-]+$ ]] || die 'Unsupported HOME path.'
    [[ ${XDG_CONFIG_HOME:-$config} == "$config" && ${XDG_DATA_HOME:-$share} == "$share" && ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" && ${XDG_CACHE_HOME:-$HOME/.cache} == "$HOME/.cache" && -z ${NVIM_APPNAME:-} ]] || die 'Application installation requires standard XDG and Neovim paths.'
    for path in "$config/nvim" "$share/nvim" "$HOME/.local/state/nvim" "$HOME/.cache/nvim" "$config/Strata" "$config/strata" "$config/BraveSoftware" "$HOME/.local/bin/strata" "$share/applications/io.github.lgse.Strata.desktop" "$share/dbus-1/services/io.github.lgse.Strata.FileManager1.service"; do
        [[ ! -e $path && ! -L $path ]] || die "Existing application data: $path. Use a fresh VM or restore its snapshot."
    done
    for path in "$config" "$HOME/.local" "$share" "$HOME/.local/bin" "$share/applications" "$share/dbus-1" "$share/dbus-1/services" "$share/icons" "$share/icons/hicolor" "$share/icons/hicolor/scalable" "$share/icons/hicolor/scalable/apps"; do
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
    local brave_commit lazy_commit work tool keeper='' hypr=$HOME/.config/hypr/hyprland.lua
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local text console.'
    brave_commit=$(read_reviewed_commit "$ROOT/sources/brave-bin.commit") || die 'Reviewed Brave AUR pin required; see docs/APPLICATIONS.md.'
    lazy_commit=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit") || die 'Reviewed LazyVim starter pin required; see docs/APPLICATIONS.md.'
    apps_guard
    work=$(mktemp -d)
    trap 'if [[ -n $keeper ]]; then kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; fi; rm -rf -- "$work"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ ! -f $hypr || -L $hypr ]]; then die 'Install the graphical desktop first, before reboot.'; fi
    render_hyprland /usr/share/hypr/hyprland.lua "$ROOT/config/hypr/integration.lua" "$work/hyprland.lua" || die 'Upstream template changed.'
    cmp -s "$hypr" "$work/hyprland.lua" || die 'Generated desktop Hyprland config differs; refusing to modify.'
    brave_prepare "$work/brave" "$brave_commit"
    if [[ $mode != defer-lazyvim ]]; then lazyvim_prepare "$work/lazyvim" "$lazy_commit"; fi
    sudo -v
    (while sleep 30; do sudo -n -v || exit; done) &
    keeper=$!
    local package_mode=standalone
    if [[ $mode == defer-lazyvim ]]; then package_mode=prepared; fi
    required_package_stage "$package_mode" "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt" "$ROOT/packages/apps.txt" 2>&1 | tee -a "$LOG_FILE"
    # Fail before downloading/building third-party applications if a tool is absent.
    for tool in xdg-mime update-desktop-database python3 openssl nvim; do
        command -v "$tool" >/dev/null || die "Missing application prerequisite: $tool"
    done
    strata_prepare "$work/strata"
    brave_install "$work/brave" 2>&1 | tee -a "$LOG_FILE"
    # End timestamp maintenance before running upstream user applications.
    kill "$keeper" 2>/dev/null || true
    wait "$keeper" 2>/dev/null || true
    keeper=''
    if [[ $mode != defer-lazyvim ]]; then sudo -k; fi
    strata_install "$work/strata/files"
    python3 "$ROOT/scripts/setup-user-path.py"
    python3 "$ROOT/scripts/setup-strata-preferences.py"
    if [[ $mode != defer-lazyvim ]]; then
        strata_configure_portal
        lazyvim_install "$work/lazyvim"
    fi
    xdg-mime default io.github.lgse.Strata.desktop inode/directory
    # xdg-settings can invoke desktop-specific helpers; direct MIME registration works from TTY.
    xdg-mime default brave-browser.desktop x-scheme-handler/http x-scheme-handler/https text/html
    [[ $(xdg-mime query default inode/directory) == io.github.lgse.Strata.desktop ]] || die 'Strata MIME registration failed.'
    [[ $(xdg-mime query default x-scheme-handler/https) == brave-browser.desktop ]] || die 'Brave MIME registration failed.'
    cat "$ROOT/config/hypr/applications.lua" >> "$work/hyprland.lua"
    install -m 600 "$work/hyprland.lua" "$hypr"
    log 'Applications installed. See docs/APPLICATIONS.md for post-reboot checks.'
)
