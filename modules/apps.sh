#!/usr/bin/env bash
apps_plan() {
    printf '\nApplications: Strata reviewed signed stable archive; Brave via Yay and reviewed LazyVim starter; MIME, native file chooser and keybindings.\n'
    local value lockfile
    printf '  AUR: automatic Yay bootstrap (yay-bin if absent); interactive review of downloaded recipes, no per-app pins.\n'
    if value=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit"); then
        printf '  lazyvim-starter: %s\n' "$value"
    else
        printf '  lazyvim-starter: REVIEW PIN REQUIRED\n'
    fi
    lockfile=$(strata_lock_path)
    if [[ -f $lockfile && ! -L $lockfile && -s $lockfile ]]; then
        printf '  Strata release lock: present (verify signature, manifest and exact archive).\n'
    else
        printf '  Strata release lock: REVIEW LOCK REQUIRED before a fresh install.\n'
    fi
    lockfile=$(lazyvim_lock_path)
    if [[ -f $lockfile && ! -L $lockfile && -s $lockfile ]]; then
        printf '  LazyVim plugin lock: present (restore and verify on fresh installs).\n'
    else
        printf '  LazyVim plugin lock: REVIEW LOCK REQUIRED before a fresh install.\n'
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
apps_guard() {
    local path config=$HOME/.config share=$HOME/.local/share service
    [[ $HOME =~ ^/[a-zA-Z0-9_./-]+$ ]] || die 'Unsupported HOME path.'
    [[ ${XDG_CONFIG_HOME:-$config} == "$config" && ${XDG_DATA_HOME:-$share} == "$share" && ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" && ${XDG_CACHE_HOME:-$HOME/.cache} == "$HOME/.cache" && -z ${NVIM_APPNAME:-} && -z ${LAZY:-} ]] || die 'Application installation requires standard XDG and Neovim paths.'
    for path in "$config/nvim" "$share/nvim" "$HOME/.local/state/nvim" "$HOME/.cache/nvim" "$config/Strata" "$config/strata" "$config/BraveSoftware" "$HOME/.local/bin/strata" "$share/applications/io.github.lgse.Strata.desktop" "$share/icons/hicolor/scalable/apps/io.github.lgse.Strata.svg" "$share/dbus-1/services/io.github.lgse.Strata.FileManager1.service"; do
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
    local mode=${1:-standalone} staged=${2:-}
    local lazy_commit work tool keeper='' hypr=$HOME/.config/hypr/hyprland.lua
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local text console.'
    lazy_commit=$(read_reviewed_commit "$ROOT/sources/lazyvim-starter.commit") || die 'Reviewed LazyVim starter pin required; see docs/APPLICATIONS.md.'
    lazyvim_lock_guard
    strata_lock_guard
    apps_guard
    work=$(mktemp -d)
    trap 'if [[ -n $keeper ]]; then kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; fi; rm -rf -- "$work"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ ! -f $hypr || -L $hypr ]]; then die 'Install the graphical desktop first, before reboot.'; fi
    render_hyprland /usr/share/hypr/hyprland.lua "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/integration.lua" "$work/hyprland.lua" || die 'Upstream template changed.'
    cmp -s "$hypr" "$work/hyprland.lua" || die 'Generated desktop Hyprland config differs; refusing to modify.'
    if [[ $mode != defer-lazyvim ]]; then lazyvim_prepare "$work/lazyvim" "$lazy_commit"; fi
    sudo -v
    local keeper_owner=$BASHPID
    sudo_keepalive "$keeper_owner" &
    keeper=$!
    local package_mode=standalone
    if [[ $mode == defer-lazyvim ]]; then package_mode=prepared; fi
    required_package_stage "$package_mode" "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt" "$ROOT/packages/apps.txt" 2>&1 | tee -a "$LOG_FILE"
    lazyvim_lock_validate || die 'Invalid reviewed LazyVim lock.'
    # Fail before downloading/building third-party applications if a tool is absent.
    for tool in xdg-mime update-desktop-database python3 openssl nvim; do
        command -v "$tool" >/dev/null || die "Missing application prerequisite: $tool"
    done
    if [[ $mode == defer-lazyvim ]]; then
        [[ -n $staged && -d $staged/files && ! -L $staged/files ]] || die 'Missing verified Strata preflight stage.'
    else
        strata_prepare "$work/strata"
        staged="$work/strata"
    fi
    brave_install
    # End timestamp maintenance before running upstream user applications.
    kill "$keeper" 2>/dev/null || true
    wait "$keeper" 2>/dev/null || true
    keeper=''
    if [[ $mode != defer-lazyvim ]]; then sudo -k; fi
    strata_install "$staged/files"
    python3 "$ROOT/scripts/setup-user-path.py"
    python3 "$ROOT/scripts/setup-strata-preferences.py"
    if [[ $mode != defer-lazyvim ]]; then
        strata_configure_portal
        lazyvim_install "$work/lazyvim"
    fi
    python3 "$ROOT/scripts/setup-default-apps.py" --fresh || die 'Default application registration failed.'
    cat "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/applications.lua" >> "$work/hyprland.lua"
    install -m 600 "$work/hyprland.lua" "$hypr"
    log 'Applications installed. See docs/APPLICATIONS.md for post-reboot checks.'
)
