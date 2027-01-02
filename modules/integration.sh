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
    # shellcheck disable=SC2034 # Keeper is read and written via the shared nameref.
    local work keeper='' mode=${1:-standalone}
    [[ -t 0 && -z ${WAYLAND_DISPLAY:-} && -z ${DISPLAY:-} && ${XDG_SESSION_TYPE:-tty} == tty ]] || die 'Use a fresh Arch VM from a local text console before reboot.'
    [[ ${XDG_CONFIG_HOME:-$HOME/.config} == "$HOME/.config" ]] || die 'Standard XDG config path required.'
    [[ ! -L $HOME/.config ]] || die 'Unsafe configuration directory.'
    systemctl --user show-environment >/dev/null || die 'A working systemd user session is required.'
    services_guard
    systemctl is-active --quiet NetworkManager.service || die 'NetworkManager must already be running; configure networking during base Arch installation.'
    pacman -Q linux >/dev/null 2>&1 || die 'The standard Arch linux kernel is required.'
    integration_guard_packages
    work=$(mktemp -d)
    trap 'sudo_keepalive_stop keeper; rm -rf -- "$work"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    hardware_packages /sys/bus/pci/devices > "$work/hardware.txt" || die 'Hardware inspection failed.'
    hardware_plan
    sudo_keepalive_start keeper
    required_package_stage "$mode" "$ROOT/packages/base.txt" "$ROOT/packages/desktop.txt" "$work/hardware.txt"
    services_guard
    services_enable 2>&1 | tee -a "$LOG_FILE"
    local units=$HOME/.config/systemd/user target=archcrafted-autostart.target
    [[ ! -L $HOME/.config/systemd && ! -L $units && ! -L $units/$target ]] || die 'Unsafe systemd user path.'
    mkdir -p -- "$units"
    if [[ -e $units/$target ]]; then
        if [[ ! -f $units/$target ]] || ! cmp -s "$ROOT/systemd/user/$target" "$units/$target"; then
            die "Preserving a modified autostart target."
        fi
    else
        install -m 644 "$ROOT/systemd/user/$target" "$units/$target"
    fi
    systemctl --user daemon-reload
    systemctl --user add-wants umbriel-session.target "$target"
    log 'Hardware and desktop integration installed; services enabled for next boot, no network restart. Follow docs/INTEGRATION.md for acceptance.'
)
