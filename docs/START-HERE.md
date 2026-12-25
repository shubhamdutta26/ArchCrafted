# ArchCrafted: start here

ArchCrafted is a setup and maintenance script for ordinary Arch Linux, not a
separate Linux distribution or package repository. Arch supplies the operating
system; Hyprland manages windows; Noctalia supplies the desktop shell. This
repository selects packages and configures the pieces to work together.

## 1. Know which PC you are using

| Where | What to do |
| --- | --- |
| Test PC or disposable VM | Try new installer revisions, package recipe changes, recovery and clean installation. |
| Main PC | Use the last tested revision; perform reviewed routine updates and keep independent backups. |
| GitHub | Store source, package lists, recipes and documentation; review changes and run CI. |

A Git commit is a saved revision of source files. A branch is a separate line
of development. Pulling downloads repository changes; pushing uploads commits.
Neither operation installs packages or automatically deploys copied dotfiles.
CI (continuous integration) runs source tests when you push; it is not a real
Arch installation test.

## 2. First installation (fresh test PC only)

Back up everything important to another drive. Installing Arch can erase the
selected disk. Use the official [Arch installation guide](https://wiki.archlinux.org/title/Installation_guide)
and [archinstall guide](https://wiki.archlinux.org/title/archinstall).

Choose a minimal installation, the standard `linux` kernel, NetworkManager,
a bootloader appropriate for your machine and a normal user with sudo access.
Include `git`, `curl`, `sudo` and the appropriate firmware. Configure disk
layout, LUKS encryption and Secure Boot separately if desired. Do not choose
another desktop environment. Reboot into the new Arch text console (TTY).

Connect to the internet. For Wi-Fi, `nmtui` provides a text interface to
NetworkManager. Read [Arch news](https://archlinux.org/news/) before upgrading.

Clone the repository as your normal user. For the current development test,
use this branch; after a release, use the explicitly tested tag or commit
instead. Do not install an unknown moving branch blindly.

```bash
git clone -b refactor/dotfiles-first https://github.com/shubhamdutta26/ArchCrafted.git
cd ArchCrafted
git log -1 --oneline
```

Compare the displayed commit with the revision selected for your test. For a
specific reviewed commit, use `git checkout --detach COMMIT` (replace COMMIT
with the actual hash). Return to a named branch before doing development.

```bash
bash install.sh --plan --profile personal
bash install.sh --check
```

The plan shows intended components. The check examines local prerequisites
and creates a private log; it does not guarantee internet, disk space or
hardware compatibility. When both look correct, and after reviewing the
[AUR trust limitations](MAINTENANCE.md#2-aur-applications-and-yay), run **one**
installation command:

```bash
bash install.sh --install --profile personal
```

For vanilla appearance instead, use `bash install.sh --install` in place of
that command. Do not run both. Never run the full installer over a working PC.
Enter the sudo password when requested. The installer reuses authorization
only during trusted system setup. Review AUR recipes and package transactions
when prompted; additional authentication is expected during AUR installation.

Immediately check the exit code with `echo $?`. A result of `0` means the
required workflow completed; read warnings, especially about the greeter.
`2` means optional personal packages failed. Other nonzero results mean stop
and investigate. Do not delete the installation lock or blindly restart the
installer. See [installation and recovery](INSTALLATION.md).

After successful installation, save work and run `sudo reboot`. Log in through
the greeter. Open Kitty with **Super+Return**, go to the checkout and run:

```bash
bash tests/acceptance.sh
hyprctl configerrors
systemctl --failed --no-pager
systemctl --user --failed --no-pager
```

Expect zero failures and no Hyprland configuration errors. A custom greeter
fallback is an explicitly different appearance mode, not proof that custom
features work. See [native acceptance](ACCEPTANCE.md) for manual tests.

## 3. Everyday desktop use

Super is the Windows/logo key. These are personal-profile shortcuts; see the
[full keybinding reference](KEYBINDINGS.md) for alternatives and vanilla details.

| Shortcut | Action |
| --- | --- |
| Super+Space | App launcher |
| Super+Return | Kitty terminal |
| Super+Shift+B | Brave |
| Super+Shift+F | Strata file manager |
| Super+Shift+N | LazyVim |
| Super+W or Super+Q | Close window |
| Super+Escape | Session menu |
| Super+Ctrl+L | Lock session |

Use Noctalia settings to change themes and wallpaper. The personal profile
includes Nord fallback colors for LazyVim and a custom greeter when the
reviewed recipe matches the official version. Account sign-ins and personal
files are not restored by the installer.

## 4. Weekly updates (installed ArchCrafted PC)

Read [Arch news](https://archlinux.org/news/), make a backup, close important
applications, and go to your trusted repository checkout. Stay on the branch
or revision that you have reviewed and tested. On a named branch with no
conflicting changes:

```bash
git status --short
git pull --ff-only
```

Review incoming changes before executing the script. Do not pull into a dirty
checkout or use a force reset to discard local changes. A detached release
checkout needs an explicit switch to another reviewed revision, not a pull.

```bash
bash install.sh --update
```

Read the result and check `echo $?` immediately. Reboot when required, then
run the checks from section 2 again. Never use the full installer for routine
updates. Arch updates must be full-system upgrades, not partial upgrades.

| Software | How it updates |
| --- | --- |
| Arch packages, Hyprland, Noctalia, Kitty, Neovim | Normal updater (Pacman) |
| Brave, Yay and selected personal AUR apps | Normal updater (Yay) |
| Custom Noctalia Greeter | Normal updater builds reviewed recipe; repository maintenance needed for a new official version |
| Strata | Settings > Updates; installer uses signed stable release metadata |
| LazyVim plugins | Back up `lazy-lock.json`, review changes, then `:Lazy update` |
| R libraries and separate personal dotfiles | Independent maintenance |

The updater does not automatically apply all new repository configurations to
your home directory. See [dotfiles ownership](DOTFILES.md) before applying
changes. See [maintenance](MAINTENANCE.md) for details and exit codes.

## 5. Maintain the GitHub repository (test PC)

For a new change, start from a reviewed clean branch. Use a new named branch,
edit only the necessary files, then run the tests. For example:

```bash
git switch -c maintenance/package-review
bash tests/run.sh
git diff --check
git status --short
git diff
```

Stage specific files with `git add PATH` (replace PATH), commit with a useful
message, and push the branch with `git push -u origin HEAD`. Check the
[Actions page](https://github.com/shubhamdutta26/ArchCrafted/actions) and open
a pull request into the intended integration branch. Before merging, test
runtime changes on the test PC; never assume green CI means the desktop works.
See [release readiness](RELEASE.md) for the full gate and exact CI commands.

The [package maintenance guide](PACKAGE-MAINTENANCE.md) explains which files to
edit and how to maintain the custom greeter for future installs. You normally
**do not** commit installed packages, built binaries or a new version number
for every regular Arch upgrade. Commit source changes only when needed.

## 6. If something breaks

Use Ctrl+Alt+F3 to switch to a local text console. Log in and inspect:

```bash
systemctl status greetd --no-pager
systemctl --failed --no-pager
journalctl -b -p warning --no-pager
```

Exit the console with `exit` and switch back to the graphical VT (usually
Ctrl+Alt+F1 on ArchCrafted). Do not restart greetd from an active graphical
session. See [recovery](MAINTENANCE.md#7-troubleshooting-and-recovery).

With the default state path, the original installation log can be found with:

```bash
run=$(cat ~/.local/state/arch-desktop/install.lock/run)
cat "$run/log-path"
```

For updates, list recent logs using `ls -lt ~/.local/state/arch-desktop/*.log`.
The installation record points at the original install, not the most recent
update. Logs and backups may contain private information; inspect and redact
before sharing. Do not publish your home directory, keyring, passwords, VPN
tokens, private keys or generated private Compose rules.

Configuration backups are not a full system backup. A failed or interrupted
installation should be recovered from a verified independent backup or clean
VM snapshot. Keep a bootable recovery ISO available.
