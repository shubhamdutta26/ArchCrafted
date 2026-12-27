#!/usr/bin/env bash
brave_install() (
    local policy
    aur_ensure_helper
    aur_install_target brave-bin || die 'Required Brave installation failed; inspect Yay output.'
    policy=/etc/brave/policies/managed/arch-desktop.json
    if [[ -e $policy || -L $policy ]]; then
        if [[ ! -f $policy || -L $policy ]] || ! cmp -s "$policy" "$ROOT/config/brave/desktop.json"; then
            die 'Existing Brave policy differs.'
        fi
    else
        sudo -k install -d -m 755 /etc/brave/policies/managed
        sudo -k install -o root -g root -m 644 "$ROOT/config/brave/desktop.json" "$policy"
    fi
    if [[ ${update_display:-false} == true ]]; then
        pacman -Q brave-bin >> "$LOG_FILE"
    else
        pacman -Q brave-bin
    fi
)
