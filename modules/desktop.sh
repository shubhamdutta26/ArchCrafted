#!/usr/bin/env bash
# Desktop installation deliberately supports clean TTY installations only.

desktop_plan() {
    printf '\nGraphical desktop: packages from the base and desktop manifests.\n'
    printf 'Use stock Umbriel and Noctalia with greetd on next boot.\n'
}

desktop_guard_user() {
    local config=$1 state=$2 file
    [[ $config == /* && $state == /* ]] || die 'XDG paths must be absolute.'
    [[ ! -L $config/noctalia ]] || die 'Refusing symlinked desktop directories.'
    # A managed rerun is permitted, but never overwrite a different existing file.
    if [[ -e $config/noctalia || -L $config/noctalia ]]; then
        file=$config/noctalia/arch-desktop.toml
        if [[ ! -f $file || -L $file ]] ||
            ! cmp -s "$file" "$ROOT/config/noctalia/arch-desktop.toml"; then
            die 'Existing unmanaged Noctalia config; use a fresh VM.'
        fi
        [[ -z $(find "$config/noctalia" -mindepth 1 -maxdepth 1 ! -name arch-desktop.toml -print -quit) ]] || die 'Additional Noctalia configuration found; refusing to modify.'
    elif [[ -e $state/noctalia || -L $state/noctalia ]]; then
        die 'Existing Noctalia state; use a fresh VM.'
    fi
}

desktop_guard_greeter() {
    local unit target
    for unit in greetd sddm gdm lightdm lxdm ly slim; do
        if systemctl is-active --quiet "$unit.service"; then die "Active display manager: $unit. Use a fresh VM TTY."; fi
        if [[ $unit != greetd ]] && systemctl is-enabled --quiet "$unit.service" 2>/dev/null; then die "Enabled display manager: $unit."; fi
    done
    target=$(systemctl show -p Id --value display-manager.service 2>/dev/null || true)
    [[ -z $target || $target == display-manager.service || $target == greetd.service ]] || die "Another display manager owns the alias: $target."
    if [[ -e /etc/greetd/config.toml || -L /etc/greetd/config.toml ]]; then
        [[ -f /etc/greetd/config.toml && ! -L /etc/greetd/config.toml ]] || die 'Unsafe greetd configuration path.'
        if ! cmp -s /etc/greetd/config.toml "$ROOT/config/greetd/config.toml"; then
            LC_ALL=C pacman -Qii greetd 2>/dev/null | grep -E '^([[:space:]]*Backup Files[[:space:]]*:[[:space:]]*)?[[:space:]]*(UNMODIFIED[[:space:]]+/etc/greetd/config\.toml|/etc/greetd/config\.toml[[:space:]]+\[unmodified\])[[:space:]]*$' >/dev/null || die 'Existing modified greetd config; refusing to replace it.'
        fi
    fi
}

desktop_guard_packages() {
    local pkg
    for pkg in brave-debloater polkit-gnome polkit-kde-agent lxqt-policykit tuigreet greetd-tuigreet sddm gdm lightdm swaylock waybar mako swaync; do
        if pacman -Q "$pkg" >/dev/null 2>&1; then die "Existing excluded package: $pkg. Use a fresh VM."; fi
    done
}

desktop_install() (
    local config=${XDG_CONFIG_HOME:-$HOME/.config} state=${XDG_STATE_HOME:-$HOME/.local/state}
    # shellcheck disable=SC2034 # Keeper is read and written via the shared nameref.
    local backup='' keeper='' mode=${1:-standalone}
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Install the desktop from a local text console on a fresh VM, not a desktop session.'
    [[ -z ${NOCTALIA_CONFIG_HOME:-} && -z ${NOCTALIA_STATE_HOME:-} ]] || die 'Custom Noctalia paths are not supported by the desktop installer.'
    desktop_guard_user "$config" "$state"
    desktop_guard_greeter
    desktop_guard_packages
    trap 'sudo_keepalive_stop keeper' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    log 'Desktop: verifying or installing required packages; existing user configurations are not overwritten.'
    sudo_keepalive_start keeper
    required_package_stage "$mode" "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt"
    [[ -x /usr/bin/noctalia-greeter-session && -x /usr/bin/noctalia-greeter-apply-appearance ]] || die 'Greeter executables missing.'
    [[ -r /usr/share/wayland-sessions/umbriel.desktop ]] || die 'Umbriel session entry missing.'
    getent passwd greeter >/dev/null || die 'Greeter service account missing.'
    noctalia config validate "$ROOT/config/noctalia/arch-desktop.toml" 2>&1 | tee -a "$LOG_FILE"
    mkdir -p -- "$config/noctalia"
    # Seed XDG terminal discovery on fresh installs (both profiles).
    # Respect an existing preference; the personal deploy manages its own copy.
    if [[ ! -e $config/xdg-terminals.list && ! -L $config/xdg-terminals.list ]]; then
        install -m 600 -- "$ROOT/config/xdg-terminals.list" "$config/xdg-terminals.list"
    fi
    if [[ ! -e $config/noctalia/arch-desktop.toml ]]; then install -m 600 -- "$ROOT/config/noctalia/arch-desktop.toml" "$config/noctalia/arch-desktop.toml"; fi
    noctalia config validate 2>&1 | tee -a "$LOG_FILE"
    # Check again after package installation; a stock packaged config is safe to back up and replace.
    desktop_guard_greeter
    if ! cmp -s /etc/greetd/config.toml "$ROOT/config/greetd/config.toml"; then
        backup=$(create_system_backup greeter) || die 'Cannot create greeter backup.'
        if [[ -f /etc/greetd/config.toml ]]; then sudo -n cp -a -- /etc/greetd/config.toml "$backup/config.toml"; fi
        log "Greeter backup: $backup"
        sudo -n install -o root -g root -m 644 -- "$ROOT/config/greetd/config.toml" /etc/greetd/config.toml
    fi
    sudo -n /usr/bin/noctalia-greeter-apply-appearance --setup-system 2>&1 | tee -a "$LOG_FILE"
    sudo -n systemctl enable greetd.service 2>&1 | tee -a "$LOG_FILE"
    sudo -n systemctl set-default graphical.target 2>&1 | tee -a "$LOG_FILE"
    systemctl is-enabled --quiet greetd.service || die 'greetd was not enabled.'
    desktop_session_units "${2:-vanilla}"
    log 'Graphical desktop installed. No live session was started.'
)

# Keep the compositor configuration entirely under upstream/user control.
desktop_session_units() {
    local dir=$HOME/.config/systemd/user name
    local -a files=(archcrafted-noctalia.service) wants=(archcrafted-noctalia.service)
    if [[ $1 == personal ]]; then
        files+=(archcrafted-personal.service archcrafted-compose archcrafted-proton)
        wants+=(archcrafted-personal.service)
    fi
    [[ ! -L $HOME/.config && ! -L $HOME/.config/systemd && ! -L $dir ]] || die 'Unsafe systemd user path.'
    mkdir -p -- "$dir"
    for name in "${files[@]}"; do
        if [[ -L $dir/$name || -e $dir/$name ]]; then
            if [[ ! -f $dir/$name || -L $dir/$name ]] || ! cmp -s "$ROOT/systemd/user/$name" "$dir/$name"; then
                die "Preserving existing $name"
            fi
        else
            install -m 644 "$ROOT/systemd/user/$name" "$dir/$name"
        fi
    done
    systemctl --user daemon-reload
    systemctl --user add-wants umbriel-session.target "${wants[@]}"
}
