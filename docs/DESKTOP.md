# Graphical desktop: installation and acceptance

1. Snapshot a booted x86_64 Arch VM with a normal sudo-capable user, network,
   systemd, appropriate graphics support and basic command-line prerequisites.
   Run from its local TTY, not the existing customized desktop.
2. `bash tests/run.sh`, `bash install.sh --plan`, `bash install.sh --check`.
3. `bash install.sh --install-desktop` (one initial sudo authentication).
   This runs a full pacman upgrade and installs the base and desktop manifests
   plus dependencies (including the audio, portal and clipboard packages;
   service configuration remains in the integration stage). It does not install AUR software, enable networking or
   change network configuration, or set up firewall rules. Kitty is early
   so the default terminal shortcut works. Existing unmanaged configs are refused.
4. Before reboot, `systemctl is-enabled greetd`, `systemctl get-default`,
   `noctalia config validate`, and inspect `/etc/greetd/config.toml`.
   Expected: enabled, graphical.target, valid configuration, Noctalia wrapper.
5. `sudo reboot`. Log in through Noctalia Greeter (select Hyprland if necessary).
6. Run `hyprctl configerrors`, `pgrep -a noctalia`, `echo "$XDG_SESSION_TYPE"`.
   Expect no configuration errors, a shell process and wayland.
7. Super+Q opens Kitty; Super+R or Super+Space opens launcher;
   Super+L locks (verify password required); Super+M opens Noctalia session menu.
   Test logout returns to the Noctalia Greeter and login works again.
8. Test native Polkit from Kitty: `pkexec /usr/bin/true` (cancel first,
   then retry and authenticate). If a prompt is not needed or not shown, inspect
   polkit logs and Noctalia settings; do not add permissive authorization rules.
9. Check the default bar, notifications and wallpaper; audio, clipboard storage,
   screenshot integration and additional hardware/services are configured by the application and integration components.

No auto-reboot or live display-manager restart. The first run replaces only a
stock unmodified greetd config, backing it up in `/var/backups/arch-desktop-greetd.*`.
An interrupted run can be retried from TTY before greetd starts if files still match;
post-login changes or changed upstream defaults can intentionally block reruns.
Package transactions are not rolled back automatically. If login fails, switch to
Ctrl+Alt+F2 (or another TTY), sign in and run:

```sh
sudo systemctl disable --now greetd.service
sudo systemctl set-default multi-user.target
journalctl -b -u greetd --no-pager
```

Restore the original greetd config from the backup if needed, or revert VM snapshot.
Do not run on the daily driver: this is a development-stage installer. See [installation and recovery](INSTALLATION.md) for the combined workflow,
signed bootstrap mechanism and remaining reproducibility limitations.
