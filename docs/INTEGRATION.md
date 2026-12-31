# Hardware and services: installation and acceptance

Use a fresh Arch x86_64 VM snapshot, not an existing workstation. Hardware and service integration runs
from a local TTY after desktop and application installation, before the first reboot. The base system
must use the standard `linux` kernel, firmware, and working NetworkManager
networking (including a saved Wi-Fi connection if needed). Do not switch a live
network manager with this installer. A conflicting active/enabled manager is
rejected; configure NetworkManager during the base Arch installation instead.

```bash
bash tests/run.sh
bash install.sh --plan
bash install.sh --check
# Fresh VM only, after installing desktop and apps:
bash install.sh --install-integration
sudo reboot
```

The static desktop manifest adds Mesa, VA-API Mesa and ALSA UCM profiles. PCI
sysfs detects Intel, AMD, NVIDIA, and virtual/unknown graphics; it selects
Vulkan packages and Intel SOF firmware as needed. Multiple GPUs are supported
by selecting packages for each vendor. This is vendor detection, not a claim
of support for every GPU generation. Nouveau is the initial NVIDIA path;
modern NVIDIA kernel modules, older legacy drivers, Secure Boot and hybrid GPU
routing require hardware-specific review and testing before claiming support.
The VM/unknown fallback uses the software Vulkan implementation; the VM still
needs a working DRM graphics device (prefer virtio with 3D acceleration where
supported). CPU microcode and bootloader configuration remain base-install
responsibilities. No initramfs, kernel command line, or driver blacklist is
edited. No additional display manager, locker or Polkit agent is introduced.

NetworkManager and Bluetooth are enabled for next boot, not restarted. The
packaged `fstrim.timer` is also enabled for both desktop profiles to periodically
trim supported mounted filesystems. No immediate trim or custom discard settings
are applied during installation. The packaged `paccache.timer` from
`pacman-contrib` is also enabled for both profiles to clean older Pacman cache
entries on its default schedule, retaining the upstream default number of
cached versions. No cache cleaning is run by the installer. User
PipeWire sockets, WirePlumber and XDG user directories are enabled. UDisks,
portals, RealtimeKit and power profiles use packaged D-Bus activation. Hyprland exports
only WAYLAND_DISPLAY and XDG_CURRENT_DESKTOP for portal activation; the
packaged backend selection remains unchanged. No custom audio or power tuning.

## Acceptance after reboot

- Sign in through Noctalia Greeter; verify Noctalia lock, unlock, logout.
- Check `systemctl is-active NetworkManager bluetooth` and `nmcli device status`.
- Check `systemctl is-enabled fstrim.timer paccache.timer` and
  `systemctl list-timers fstrim.timer paccache.timer`.
- Check `systemctl --user is-active pipewire pipewire-pulse wireplumber` and
  `wpctl status`; play audio, test microphone and Bluetooth headset if available.
- Run `powerprofilesctl list`; check available power profiles in Noctalia.
- Mount/unmount a removable drive in Strata; confirm Noctalia handles any
  Polkit password prompt. Do not format or erase a drive during testing.
- Open a Brave file chooser; test screen sharing with explicit consent; check
  `systemctl --user status xdg-desktop-portal xdg-desktop-portal-hyprland`.
- Run `hyprctl systeminfo`, inspect `journalctl -b -p warning`, and check
  hardware acceleration in `brave://gpu`. Test suspend/resume on real hardware.
- Test `grim -g "$(slurp)" /tmp/arch-desktop-screenshot.png` and clipboard.

If installation fails, inspect the private log and restore the VM snapshot.
No automatic rollback of package transactions is promised. The integration component may rerun
before reboot on a clean, unchanged application or integration config. The
combined installer is available, but does not promise full idempotence. Live GPU, portals, audio,
Bluetooth and graphical authentication testing remain pending.

## XDG autostart on both desktop profiles

At Hyprland startup, ArchCrafted imports the display environment into D-Bus
and systemd, reloads the user manager to regenerate desktop entries, and starts
`archcrafted-autostart.target`. This pulls in the passive systemd target
`xdg-desktop-autostart.target`. Entries from /etc/xdg/autostart and
~/.config/autostart follow systemd's desktop filters and user overrides.
Review those directories for unwanted or duplicate entries before signing in.
The personal profile already suppresses the packaged Fcitx5 entry when using
its own supervised service. Avoid adding parallel launch commands for XDG apps.

For existing PCs, run `archcrafted-update --plan` from the patched checkout.
Log out, sign in on a TTY and run `archcrafted-update --finish`. Review the
new target and the shared services.lua (the combined hyprland.lua on vanilla).
Stow users already have the linked Lua changes and need the target installed.
Sign in again. Reloading Hyprland alone does not emit the startup event.

Before opening Pika, check the following as your desktop user.

```bash
systemctl --user is-active archcrafted-autostart.target xdg-desktop-autostart.target
systemctl --user list-dependencies xdg-desktop-autostart.target
systemctl --user status app-org.gnome.World.PikaBackup.Monitor@autostart.service
journalctl --user -b -t archcrafted-startup
```

Both targets should be active. Check individual services separately because a
failed application does not prevent the target starting. For Pika, enable a
schedule and choose a preferred time. Close the window, keep the machine awake
and signed in with the destination accessible, then check for a new archive.
The monitor checks periodically. This integration neither wakes the computer
nor changes repository settings, passwords, retention or backup times.
