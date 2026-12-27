# ArchCrafted script reference

Reference for the tracked ArchCrafted scripts, excluding generated caches.

All filenames are relative to `scripts/`. Preview commands do not change live configuration or packages, but may perform network reads or create temporary files. Run from a trusted checkout.

## Installation and updates

| Script | Purpose | When / effects | Usage or options |
|---|---|---|---|
| `bootstrap.sh` | Downloads a tagged source release and signature, verifies with an independently trusted keyring, checks the version and launches the full installer. | Fresh installation; downloads and installs. | `bash scripts/bootstrap.sh OWNER/REPO TAG /absolute/keyring.gpg`; optional `--legacy-layout` |
| `archcrafted-doctor.sh`, `doctor.py` | [Local diagnostics](DOCTOR.md) for the installed desktop. | Read-only, ordinary user. | `archcrafted-doctor`, `--issues`, `--json` or selected groups |
| `update_summary.py` | Reports package changes, restart guidance and optional desktop review. | Runs automatically as the current user and appends to the update log. | Called by the update workflow. |
| `archcrafted-update.sh` | Invokes the full official upgrade, managed and interactive additional AUR upgrades and conditional reviewed greeter rebuild, Noctalia validation and controlled plugin updates through `install.sh --update` (shared systemd idle/sleep inhibitor). | Interactive user; privileged package changes. | `archcrafted-update`; `--full`; `--rebuild-greeter`; `--community-plugins` |
| `review-arch-news.py` | Fetches official news and requests acknowledgement only when needed before package updates. | Private per-user state; called interactively by the updater. | Normally use `archcrafted-update`. |
| `archcrafted-packages.sh` | Interactive official/AUR package search with installed markers and previews; runs confirmed Yay installs with non-caching sudo. | User, via the centered Kitty window; no persistent process. | Super+Alt+P or `bash scripts/archcrafted-packages.sh`; `--help`. |
| `archcrafted-checkupdates.sh` | Lists official and installed AUR package updates for the installed profile. | Read-only package check. | `archcrafted-checkupdates`; `--official`; `--aur` |
| `archcrafted-checkrepo.sh` | Shell wrapper for the upstream repository status checker, used by the installed command and notification timer. | Read-only by default. | `archcrafted-checkrepo`; `--json`; `--notify` |
| `repository_updates.py` | Compares local history/version with upstream main and published releases; optionally sends deduplicated notifications. Never pulls or merges. | Internal checker; notification mode writes user state. | Normally use `archcrafted-checkrepo`. |
| `install-updater.py` | Creates updater/checker symlinks in `~/.local/bin` and installs user service/timer unit files without enabling the timer. | Full-install step or manual user setup. | `bash install.sh --install-updater` |
| `configure-updater-widget.py` | Configures Noctalia's existing Arch Updater plugin via IPC with ArchCrafted-specific commands. | Preview by default; confirmed changes in graphical session. | `python3 scripts/configure-updater-widget.py`; `bash install.sh --configure-updater-widget` |
| `provision-updater-widget.py` | Seeds fresh Noctalia widget/plugin defaults, stages first-login cheatsheet activation and enables the repository timer. | Installer-only, fresh TTY; modifies user config and timer. | Called with `vanilla` or `personal`. |
| `updater_widget_defaults.py` | Shared constants for the Arch Updater plugin and command/settings defaults. | Internal import; no standalone setup. | Do not run directly. |

## Desktop, profiles and dotfiles

| Script | Purpose | When / effects | Usage or options |
|---|---|---|---|
| `apply-desktop.sh` | Shell wrapper for the personal desktop profile deployment engine. | User; preview by default. | `bash scripts/apply-desktop.sh`; `--apply`; `--list-backups`; `--rollback BACKUP_ID` |
| `apply-desktop.py` | Validates and deploys the tracked personal Hyprland, Noctalia, Kitty, toolkit, shell and editor profile; copies assets, respects Stow ownership, and backs up/restores configuration. | Automatic personal install; manual apply/rollback after logout. | Use `apply-desktop.sh`; installer also uses `--require-lazyvim` and possibly `--no-greeter-sync`. |
| `capture-desktop.sh` | Shell wrapper to capture portable desktop preferences into the repository. | Maintainer/user; preview by default. | `bash scripts/capture-desktop.sh`; `--write`; `--noctalia-only` |
| `capture-desktop.py` | Captures reviewed Noctalia preferences and portable modular Hyprland Lua; filters machine-specific values and optionally updates tracked files. Does not modify the live desktop or commit. | Maintainer/user; repository writes only with `--write`. | Use `capture-desktop.sh`; review diff for private data. |
| `desktop_preferences.py` | Supplies portable Noctalia defaults, TOML serialization and screenshot/wallpaper paths. Direct execution creates `~/Pictures/Screenshots`. | Automatic user setup and internal import. | `python3 scripts/desktop_preferences.py` |
| `desktop_prompt.py` | Shares normal-user, home directory and standard XDG path checks between desktop and Git setup. Each caller checks its own Noctalia or Git overrides. Provides guarded file access, atomic writes and backups; directly adds a managed Starship Bash prompt block. | Automatic user setup and internal import. | `python3 scripts/desktop_prompt.py` |
| `personal_shell.py` | Sets personal Bash completion, fzf, zoxide, Eza/Bat/Fastfetch aliases and managed shell-block migrations. Preserves unrelated settings. | Personal profile or manual user setup; backs up changes. | `python3 scripts/personal_shell.py` |
| `personal-dotfiles.py` | Applies, refreshes or rolls back scientific XCompose and related private environment/refresh configuration. | Personal profile; preview by default. | `--apply`; `--install-compose-refresh`; `--refresh-compose`; `--list-backups`; `--rollback BACKUP_ID`; reviewed `--replace` |
| `export-dotfiles.py` | Exports allowlisted committed portable desktop inputs from Git HEAD or a Git ZIP, or stages working-tree inputs for testing. | Maintainer; export/staging only, no live deployment. | `python3 scripts/export-dotfiles.py NEW_OUTPUT_DIR`; `--archive FILE.zip`; `--stage-profile` |
| `export-stow-draft.sh` | Produces a review-only Stow-shaped export of committed Hyprland, Noctalia and fontconfig; separates files requiring merges or generation. | Maintainer; creates export directory. | `bash scripts/export-stow-draft.sh NEW_OUTPUT_DIR` |
| `stage-desktop-profile.sh` | Creates a disposable staging tree from working-tree desktop inputs for native validation. | Maintainer/test; no live desktop changes. | `bash scripts/stage-desktop-profile.sh` |
| `hypr_stow.py` | Checks the exact static Hyprland files and Stow ownership so profile deployment does not overwrite managed symlinks. | Internal import. | Do not run directly. |
| `stow-hypr.py` | Migrates identical tracked Hyprland copies to GNU Stow symlinks with conflict checks; restores ordinary copies if requested. | Manual user; preview by default; migration/restoration after logout. | `python3 scripts/stow-hypr.py`; `--apply`; `--restore-copies` |

## Appearance, applications and user preferences

| Script | Purpose | When / effects | Usage or options |
|---|---|---|---|
| `app-compat.py` | Adds reviewed X11/Ozone compatibility flags to Brave, Zettlr, Positron and RStudio for XCompose compatibility using user-owned configuration/launcher overrides. | Personal install; preview by default. | `python3 scripts/app-compat.py`; `--apply` |
| `setup-default-apps.py` | Registers MIME defaults, LazyVim launcher and editor environment settings while normally preserving explicit user selections. | Initial application setup; user preview/apply. | `--plan` (default); `--apply` fills missing defaults; `--fresh` installer-only. |
| `setup-strata-preferences.py` | Seeds Strata integration preferences only if user settings do not already exist. | Automatic application setup; user. | `python3 scripts/setup-strata-preferences.py` |
| `setup-user-path.py` | Sets managed Bash PATH and environment.d integration for `~/.local/bin`, with backups and guarded writes. | Automatic application setup; user. | `python3 scripts/setup-user-path.py` |
| `setup-git.sh` | Shell wrapper for portable Git default setup. | User; preview by default. | `bash scripts/setup-git.sh`; `--apply` |
| `setup-git.py` | Installs low-priority Git defaults and include configuration without managing identity or credentials. | Full-install step; user preview/apply. | Use `setup-git.sh`. |
| `install-personal-fonts.py` | Installs the pinned, reviewed Maple Mono NF archive per user; refreshes and verifies fontconfig. | Personal install or manual user setup; downloads if required. | `python3 scripts/install-personal-fonts.py [reviewed ZIP]` |
| `install-personal-cursor.py` | Installs pinned Bibata Modern Classic cursor theme from a reviewed archive without executing archive code or overwriting differing themes. | Personal install or manual user setup; downloads if required. | `python3 scripts/install-personal-cursor.py [reviewed archive]` |
| `install_personal_wallpapers.py` | Copies bundled wallpapers into `~/Pictures/Wallpapers` without overwriting local images; also provides profile application helpers. | Personal profile or manual user setup. | `python3 scripts/install_personal_wallpapers.py` |
| `install-personal-greeter.py` | Provisions personal greeter fonts, cursor, wallpapers and appearance; seeds Sync only once, verifies asset access, and leaves login authentication unchanged. | Privileged fresh personal install with reviewed custom greeter. | Installer-managed. |
| `capture-personal-greeter-palette.py` | Extracts 16 reviewed Nord color roles from the greeter Sync export to tracked personal greeter TOML, without changing live settings. | Maintainer; writes checkout. | Pipe `sudo cat /var/lib/noctalia-greeter/sync.toml` to `python3 scripts/capture-personal-greeter-palette.py`. |
| `cheatsheet_categories.py` | Generates compact category metadata from the profile's Lua keybinding descriptions for the Noctalia cheatsheet. | Internal provisioning or manual user generation; writes metadata, not live settings. | `python3 scripts/cheatsheet_categories.py personal` or `vanilla` |
| `cheatsheet-first-login.py` | Restores pending cheatsheet categories and enables the plugin after Noctalia IPC becomes available; retries on subsequent login and respects explicit removal. | Automatic first-login helper; user plugin state. | Staged by fresh widget provisioning. |

## Security and optional system maintenance

| Script | Purpose | When / effects | Usage or options |
|---|---|---|---|
| `setup-fingerprint.py` | Configures dedicated sudo/Polkit fingerprint PAM, three attempts, passphrase fallback and root-only enrollment. Leaves login/LUKS unchanged and supports removal. | Privileged fresh install or explicit existing-system setup; added by fingerprint patch. | `sudo /usr/bin/python3 -I -B scripts/setup-fingerprint.py`; `--remove` |
| `setup-greetd-keyring.py` | Adds optional GNOME Keyring PAM hooks to standard greetd, backs up prior config and refuses nonstandard stacks. Unlocks keyring on password login; does not enable fingerprint login. | Privileged optional personal installer step. | Installer-managed. |
| `enable-localsend-firewall.sh` | Migrates the reviewed managed vanilla nftables config to the personal LocalSend policy, validates it and activates it. | Manual user with sudo; changes live firewall. | `bash scripts/enable-localsend-firewall.sh` |
| `r-system-dependencies.sh` | Installs optional system libraries used to compile native R packages; separate from full-install manifests. | User preview/check; install performs full upgrade. | `--plan` (default); `--check`; `--install` |
| `setup-snapshots.py` | Opt-in Snapper setup for the reviewed Btrfs @ layout and separate systemd-boot FAT32 ESP; refuses conflicting setups. | Root; read-only check by default, apply changes fstab and creates independent snapshot storage and hooks. | `sudo /usr/bin/python3 -I -B scripts/setup-snapshots.py --check`; `--apply` |
| `archcrafted-boot-backup.py` | Root-owned Pacman hook helper; copies only the mounted ESP into protected Btrfs storage, with phase and checksum verification. | Internal helper installed by snapshot setup; read-only verification of selected snapshot backup. | Refer to [SNAPSHOTS.md](SNAPSHOTS.md); do not run copy manually without understanding its snapshot phase. |

## Release engineering

| Script | Purpose | When / effects | Usage or options |
|---|---|---|---|
| `sign-release.sh` | Creates deterministic source tarball from committed tag, checks tag/version, produces detached GPG signature and SHA-256 checksums. Currently only development/release-candidate tags are allowed. | Maintainer only; writes artifacts, does not publish. | `bash scripts/sign-release.sh TAG SIGNING-FINGERPRINT` |

## Maintenance notes

- Use the shell entry points where provided; paired Python scripts contain the implementation.
- Do not rerun the full installer on an existing desktop just to apply a preference.
- Keep imported helpers with their callers; updater launchers point to the local checkout.
- Administrative fingerprint authentication retains fingerprint-hijacking risk even with passphrase fallback and root-only enrollment. See [SECURITY.md](SECURITY.md#fingerprint-authentication).
- For further workflows, see [INSTALLATION.md](INSTALLATION.md), [MAINTENANCE.md](MAINTENANCE.md), [DOTFILES.md](DOTFILES.md), [SMART-UPDATER.md](SMART-UPDATER.md) and [RELEASE.md](RELEASE.md).
- Update this inventory whenever a script is added, removed, renamed or changes purpose.
