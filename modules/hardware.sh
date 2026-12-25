#!/usr/bin/env bash
# Read PCI sysfs only. Never infer a compatible NVIDIA kernel driver from vendor alone.
hardware_packages() {
    local pci=$1 dev vendor class
    local intel=0 amd=0 nvidia=0 virtual=0 intel_audio=0 other=0
    for dev in "$pci"/*; do
        [[ -r $dev/vendor && -r $dev/class ]] || continue
        read -r vendor < "$dev/vendor" || return 1
        read -r class < "$dev/class" || return 1
        if [[ $vendor == 0x8086 && $class == 0x040[13]* ]]; then intel_audio=1; fi
        [[ $class == 0x03* ]] || continue
        case "$vendor" in
            0x8086) intel=1 ;;
            0x1002) amd=1 ;;
            0x10de) nvidia=1 ;;
            0x1af4|0x15ad|0x80ee|0x1234|0x1414|0x1b36) virtual=1 ;;
            *) other=1 ;;
        esac
    done
    if (( intel )); then printf '%s\n' vulkan-intel intel-media-driver; fi
    if (( amd )); then printf '%s\n' vulkan-radeon; fi
    if (( nvidia )); then printf '%s\n' vulkan-nouveau; fi
    if (( virtual || other || !(intel || amd || nvidia) )); then printf '%s\n' vulkan-swrast; fi
    if (( intel_audio )); then printf '%s\n' sof-firmware; fi
    return 0
}
hardware_nvidia_present() {
    local dev vendor class
    for dev in "$1"/*; do
        [[ -r $dev/vendor && -r $dev/class ]] || continue
        read -r vendor < "$dev/vendor" || return 1
        read -r class < "$dev/class" || return 1
        if [[ $vendor == 0x10de && $class == 0x03* ]]; then return 0; fi
    done
    return 1
}
hardware_plan() {
    printf '\nHardware and services: desktop services, Mesa graphics, audio firmware and session integration.\n'
    printf '  Hardware-selected packages (this machine only):\n'
    hardware_packages /sys/bus/pci/devices | sed 's/^/    /'
    if hardware_nvidia_present /sys/bus/pci/devices; then
        printf '  NVIDIA detected: Nouveau path; modern proprietary-userland driver selection not automated.\n'
    fi
    printf '  Enable NetworkManager, Bluetooth, fstrim.timer, paccache.timer and user audio units; power/portals/storage use activation.\n'
}
