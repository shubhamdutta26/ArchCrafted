# ArchCrafted

Minimal, modular, security-focused Arch Linux + Hyprland + Noctalia, with
a reproducible personal desktop profile.
Status: **v0.8.0-rc.1** (release candidate; final clean-install validation pending). A fresh personal installation
on physical hardware has been reported working. See [release readiness](docs/RELEASE.md)
for verified results and outstanding stable-release gates.

## Start here

New to Arch or Git? **Bookmark [Start here — the owner handbook](docs/START-HERE.md).**
It contains the everyday update routine, the few situations where you need
to change the repository, and what to do when something breaks. You do not
need to make a release or change source pins for ordinary package updates.

| I want to… | Read this |
| --- | --- |
| Install or learn the desktop | [Start here](docs/START-HERE.md) |
| Maintain my daily driver safely | [Weekly update instructions](docs/START-HERE.md#4-weekly-updates-installed-archcrafted-pc) |
| Review production-readiness findings | [Source audit](docs/AUDIT.md) |
| Update my PC or troubleshoot | [Maintenance](docs/MAINTENANCE.md) |
| Set up update notifications and Noctalia widget | [Smart updater](docs/SMART-UPDATER.md) |
| Review and safely update Strata | [Strata maintenance](docs/STRATA.md) |
| Maintain ArchCrafted on GitHub | [Owner handbook: repository maintenance](docs/START-HERE.md#5-maintain-the-github-repository-test-pc) |
| Change shortcuts | [Keybindings](docs/KEYBINDINGS.md) |
| Save and synchronize settings | [Dotfiles](docs/DOTFILES.md) |
| Recover from a problem | [Installation and recovery](docs/INSTALLATION.md) |
| Review security trade-offs | [Security](docs/SECURITY.md) |
| Test and publish a revision | [Release readiness](docs/RELEASE.md) |

**Git pull updates the source checkout, not your installed packages.** On a
completed ArchCrafted installation, use `archcrafted-update` (or
`bash install.sh --update` from a reviewed checkout) after reading Arch news
and backing up. See [smart updater setup](docs/SMART-UPDATER.md) for existing
installations, read-only checks and desktop notifications. Fresh installations
preconfigure the Noctalia update widgets and enable repository notifications. Do not rerun the full
installer for maintenance.

Before or after an update, run `archcrafted-update --doctor` (or
`bash install.sh --doctor` from the checkout) for a read-only local health
report. See [health checks and interpretation](docs/DAILY-DRIVER.md#lightweight-system-health-check-doctor).

## Target

Arch x86_64, standard Linux kernel, Bash, Hyprland, Noctalia (including native
bar, launcher, notifications, locking, logout, wallpaper and clipboard), greetd
with Noctalia Greeter, Strata, Brave Stable with managed policies, Kitty,
Neovim/LazyVim, Git and GitHub CLI, Starship (Bash prompt), PipeWire/WirePlumber, NetworkManager, BlueZ, Polkit with Noctalia's
native agent, Hyprland/GTK portals, grim/slurp, wl-clipboard, power-profiles-daemon.
No alternate greeter, locker, authentication agent, shell, bar or app launcher.
No brave-debloater or Brave Origin in the base install. An optional
[personal desktop profile](profiles/personal/README.md) is maintained separately.
Essential dependencies may be pulled in by the selected packages.

## Quick start

Start with a fresh x86_64 Arch installation, the standard `linux` kernel,
a working NetworkManager connection and an ordinary sudo-capable user.
Use a local TTY, not SSH or an existing graphical session. Take a VM snapshot
or a verified independent backup before installation. In archinstall choose
Minimal, standard `linux`, NetworkManager and a sudo-capable user; add `git sudo curl python openssl`.
Clone the reviewed branch/tag of this repository before proceeding (see the
[beginner guide](docs/START-HERE.md#2-first-installation-fresh-test-pc-only)).
From the repository:

```bash
bash install.sh --check
bash install.sh --install
```

For the same installation with the tracked personal desktop, replace the last
command with `bash install.sh --install --profile personal` (preview it with
`bash install.sh --plan --profile personal`). Both combined modes configure
Starship and portable Git defaults. Git identity and login are configured by
the user, never stored in the installer.

For a dotfiles-first personal setup, keep the checkout at a stable path and
use the optional, reversible Hyprland Stow migration after testing the normal
installation. See [configuration ownership and dotfiles](docs/DOTFILES.md).
The fresh installer does not require Stow links to remain usable.

The combined install retries required downloads up to three times, then performs
one full official package write transaction. If the custom greeter recipe is
incompatible or its build dependencies cannot be downloaded, the official greeter
is retained and personal greeter auto-sync is disabled; the desktop installation
continues. No package downgrade or signature-policy change is used.
Optional personal downloads are retried and unavailable builds are reported;
required failures and failed package writes abort. Exit status `2` indicates
a completed required workflow with optional personal package failures. See the installation record and
[recovery instructions](docs/INSTALLATION.md). To add official personal packages,
edit `profiles/personal/packages/official.txt` (one name per line).

When installation completes successfully:

```bash
sudo reboot
```

After graphical login, run `bash tests/acceptance.sh` to check the installed system.
See [installation, updates and recovery](docs/INSTALLATION.md) for details.
For everyday updates, AUR package maintenance, dotfiles and release preparation, see
[the maintenance guide](docs/MAINTENANCE.md).

## Repository rename

ArchCrafted was previously named `arch-desktop-vanilla`. The rebrand does not
require reinstalling an existing desktop. See [rename and compatibility](docs/REBRAND.md)
for updating Git remotes, retained internal identifiers and signed release layouts.

## Installer commands

| Command | Purpose |
| --- | --- |
| `bash install.sh` or `bash install.sh --check` | Check local prerequisites; no installation. |
| `bash install.sh --plan` | Validate manifests and show planned components. |
| `bash install.sh --install` | Install the complete desktop and applications with vanilla appearance. |
| `bash install.sh --install --profile personal` | Install the desktop, attempt personal packages, and restore the personal profile before first login (status 2 if optional packages fail). |
| `bash install.sh --install-personal-packages` | Install personal official and Yay-managed AUR applications on an existing Arch system (full upgrade). |
| `bash install.sh --plan --profile personal` | Preview the personalized installation without changes. |
| `bash install.sh --update` | Upgrade official packages and Yay-managed AUR applications on a completed installation (including personal packages for personal profiles). |
| `bash install.sh --help` | Show all options. |
| `bash install.sh --version` | Print the installer version. |

`--check` writes only a private log in
`${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop/` (0700 directory, 0600 log).
It does not use sudo, connect to the network or modify packages, services or
configuration. Sudo authorization, internet access, storage capacity, package
versions, GPU support and signature policy are not validated by this check.
`--plan` is non-mutating and works on a suitable Bash Linux host.

For staged debugging on a fresh test system only, run these in order before reboot:

1. `bash install.sh --install-desktop` — [graphical desktop](docs/DESKTOP.md).
2. `bash install.sh --install-apps` — [applications and source review](docs/APPLICATIONS.md).
3. `bash install.sh --install-integration` — [hardware and services](docs/INTEGRATION.md).
4. `bash install.sh --install-security` — [security configuration](docs/SECURITY.md).

The combined install is the recommended path; do not mix it with the individual
commands or blindly retry a partial installation. Restore the clean snapshot
or backup if installation fails. Mutating commands check effective official
repository signature policy. If Git/curl/sudo/Python/OpenSSL are missing, provision them during
base installation or use a full upgrade (`pacman -Syu --needed`).
For update progress and recovery, run `archcrafted-update --status` to inspect the last private stage journal. [Update records and recovery](docs/MAINTENANCE.md#update-records-and-recovery). Strata and LazyVim updates are separate. Yay is bootstrapped for Brave and the personal AUR apps if needed. Review the complete bootstrap recipe and the diffs for downloaded AUR packages before approving installation. Matching installed versions still skip redundant Yay transactions in routine updates. For an opt-in read-only audit run `archcrafted-checkupdates --audit`; use `archcrafted-update --rebuild-aur PACKAGE` only when a specific installed managed package needs a reviewed rebuild/reinstall. See [AUR maintenance](docs/MAINTENANCE.md#2-aur-applications-and-yay).

New installations require the reviewed base [LazyVim lock](docs/LAZYVIM.md); existing editor configuration and plugin updates remain separate. The personal profile includes scientific Compose shortcuts and the base LazyVim setup.
Portable editor settings and Quarto shell flags belong to a separate dotfiles repository.
See [DOTFILES.md](docs/DOTFILES.md) for ownership, Compose preview, private backup and rollback.
Signed development bootstrap scripts are provided, but release trust setup
and verification are still pending.

## Design

- Manifests contain package names only, one per line, comments begin with `#`.
- Modules are functions sourced by the entry point, never run implicitly.
- Privileged operations must be narrow, explicit and fail closed.
- Keep upstream configuration defaults except necessary integration/security.
- No personal paths, keys, tokens, or private repository details in source.
- Full-system upgrades only; never use `pacman -Sy` followed by selective installs.
- Do not weaken package signature checks, browser sandboxing or sudo policies.
- Bootstrap verifies a versioned release using an independently trusted keyring;
  never pipe a moving remote branch to Bash.
- LUKS2 and Secure Boot are separate base-install decisions, not automated here.
- Arch rolling-release package manifests alone do not ensure identical versions.

## Personal desktop profile

See [profile capture, restoration and rollback](profiles/personal/README.md) and the
[complete personal keyboard shortcut reference](docs/KEYBINDINGS.md). The base
installer applies this profile only when requested with `--install --profile personal`. On an existing desktop, preview with `bash scripts/apply-desktop.sh`;
apply from a local TTY after logging out with `bash scripts/apply-desktop.sh --apply`.
Both combined installations create `~/Pictures/Screenshots`; the personal profile
also manages supported Noctalia screenshot output and widget rounding preferences.
Capture your customized live desktop before testing a fresh personal installation.

To save subsequent customizations, edit `~/.config/hypr/personal/` and use the
Noctalia settings UI, then run from the repository:

```bash
bash scripts/capture-desktop.sh          # preview
bash scripts/capture-desktop.sh --write  # save supported settings
git diff -- profiles/personal/
```

Review the diff, commit and push manually. The personal install restores the
tracked supported preferences and bundled wallpaper seeds; it does not copy
your private data, credentials, personal wallpapers, untracked palettes or
hardware-specific settings. On an existing
installation use the standalone apply helper from a local TTY, not the installer.

## Git configuration

Both combined installations include `github-cli` and portable defaults from
[`config/git/config`](config/git/config), installed in
`~/.config/git/arch-desktop.conf` and included before your own settings in
`~/.config/git/config`. Existing explicit values take precedence. To configure
Git on an already installed system without reinstalling the desktop:

```bash
bash scripts/setup-git.sh          # preview
bash scripts/setup-git.sh --apply  # back up and configure
```

Set your own identity with `git config --global user.name "YOUR NAME"` and
`git config --global user.email "YOUR EMAIL"`; use `gh auth login` and
`gh auth setup-git` when needed. Never commit credentials or identity to the
shared defaults. See [Git configuration and recovery](docs/GIT.md).

## Testing

Run the same complete source-check command as GitHub Actions:

```bash
bash tests/check.sh
```

It requires the developer tools described in the
[owner handbook](docs/START-HERE.md#your-normal-git-workflow). It checks
local documentation links/current version labels and runs all existing
offline fixtures, including ShellCheck, Lua, GnuPG and Stow. A limited
environment may use `--allow-missing-tools`, but skipped tests are not
release evidence. CI is not an Arch installation test.

For fresh-VM installation, post-reboot checks, failure recovery and release gates,
see [native acceptance testing](docs/ACCEPTANCE.md). Run `bash tests/acceptance.sh`
only after graphical login on the disposable test system.

See [roadmap](ROADMAP.md), [sources](docs/SOURCES.md), and [changelog](CHANGELOG.md).
This repository is public. Review every captured diff for private information.
ArchCrafted’s original contributions are offered under the [MIT License](LICENSE).
Third-party materials retain their own terms; see [licensing and asset review](docs/LICENSING.md).
Do not publish a release archive until redistribution rights and notices are verified.
See [release readiness](docs/RELEASE.md) for the remaining gates.
