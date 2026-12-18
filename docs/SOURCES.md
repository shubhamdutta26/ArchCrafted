# Software sources

- Arch packages: https://archlinux.org/packages/
- Noctalia: https://docs.noctalia.dev/noctalia/getting-started/installation/
- Noctalia Greeter: https://docs.noctalia.dev/greeter/installation/
- Brave Stable: https://brave.com/linux/ (AUR recipe: https://aur.archlinux.org/packages/brave-bin)
- Strata: https://github.com/lgse/strata (upstream release and signed manifest;
  see [exact release lock and key review](STRATA.md)).
- LazyVim: https://github.com/LazyVim/starter (reviewed starter commit and captured base plugin lock; native acceptance and external-tool locking remain pending).

Package names are not version locks. AUR and upstream software require explicit
review and verification. Do not run unverified remote scripts as root. Record
release identifiers, trusted verification keys and checksums when reviewing updates.

Desktop: https://docs.noctalia.dev/noctalia/v5.7.0/compositor-settings/hyprland/
- https://docs.noctalia.dev/noctalia/v5.7.0/configuration/general/
- https://docs.noctalia.dev/noctalia/v5.7.0/configuration/
- https://docs.noctalia.dev/greeter/installation/
- https://github.com/hyprwm/Hyprland/blob/v0.57.2/example/hyprland.lua

Applications: https://github.com/lgse/strata/blob/main/data/update-keys.json
- https://support.brave.app/hc/en-us/articles/360039248271-Group-Policy
- https://github.com/archlinux/aur/blob/brave-bin/PKGBUILD
- https://www.lazyvim.org/installation

Hardware and services: https://wiki.archlinux.org/title/Graphics_processing_unit
- https://wiki.archlinux.org/title/NVIDIA
- https://wiki.archlinux.org/title/PipeWire
- https://wiki.archlinux.org/title/NetworkManager
- https://wiki.hypr.land/hypr-ecosystem/user/xdg-desktop-portal-hyprland/

Security: https://wiki.archlinux.org/title/Nftables
- https://wiki.archlinux.org/title/Security
- https://man.archlinux.org/man/pacman.conf.5.en
- https://wiki.archlinux.org/title/Pacman/Package_signing
