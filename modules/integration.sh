#!/usr/bin/env bash
integration_guard_packages() {
    local pkg
    for pkg in pulseaudio pipewire-media-session tuned tlp; do
        if pacman -Q "$pkg" >/dev/null 2>&1; then die "Conflicting package: $pkg"; fi
    done
    # Do not overwrite existing driver setups, or silently substitute Nouveau for them.
    for pkg in nvidia-open nvidia-open-dkms nvidia nvidia-dkms nvidia-utils nvidia-580xx-dkms nvidia-580xx-utils; do
        if pacman -Q "$pkg" >/dev/null 2>&1; then die "Existing NVIDIA driver package: $pkg. Hardware integration supports a clean Mesa baseline only."; fi
    done
}

integration_install() (
    local work keeper='' hypr=$HOME/.config/hypr/hyprland.lua mode=${1:-standalone}
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local text console before reboot.'
    [[ ${XDG_CONFIG_HOME:-$HOME/.config} == "$HOME/.config" ]] || die 'Standard XDG config path required.'
    [[ -f $hypr && ! -L $hypr && ! -L $HOME/.config && ! -L $HOME/.config/hypr ]] || die 'Expected application-integrated Hyprland config.'
    systemctl --user show-environment >/dev/null || die 'A working systemd user session is required.'
    services_guard
    systemctl is-active --quiet NetworkManager.service || die 'NetworkManager must already be running; configure networking during base Arch installation.'
    pacman -Q linux >/dev/null 2>&1 || die 'The standard Arch linux kernel is required.'
    integration_guard_packages
    work=$(mktemp -d)
    trap 'if [[ -n $keeper ]]; then kill "$keeper" 2>/dev/null || true; wait "$keeper" 2>/dev/null || true; fi; rm -rf -- "$work"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    render_hyprland /usr/share/hypr/hyprland.lua "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/integration.lua" "$work/expected.lua" || die 'Unexpected upstream Hyprland template.'
    cat "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/applications.lua" >> "$work/expected.lua"
    cp "$work/expected.lua" "$work/integrated.lua"
    cat "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/services.lua" >> "$work/integrated.lua"
    if ! cmp -s "$hypr" "$work/expected.lua" && ! cmp -s "$hypr" "$work/integrated.lua"; then die 'Existing Hyprland config differs from generated application or service configuration; refusing to modify.'; fi
    hardware_packages /sys/bus/pci/devices > "$work/hardware.txt" || die 'Hardware inspection failed.'
    hardware_plan
    sudo -v
    local keeper_owner=$BASHPID
    sudo_keepalive "$keeper_owner" &
    keeper=$!
    required_package_stage "$mode" "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt" "$work/hardware.txt" 2>&1 | tee -a "$LOG_FILE"
    # A rolling upgrade may change the template. Stop rather than silently regenerate it.
    render_hyprland /usr/share/hypr/hyprland.lua "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/integration.lua" "$work/after.lua" || die 'Upstream Hyprland template changed during upgrade.'
    cat "$ROOT/dotfiles/hypr/.config/hypr/arch-desktop/applications.lua" >> "$work/after.lua"
    cmp -s "$work/expected.lua" "$work/after.lua" || die 'Upstream Hyprland template changed during upgrade; review before continuing.'
    services_guard
    services_enable 2>&1 | tee -a "$LOG_FILE"
    install -m 600 "$work/integrated.lua" "$hypr"
    log 'Hardware and desktop integration installed; services enabled for next boot, no network restart. Follow docs/INTEGRATION.md for acceptance.'
)
