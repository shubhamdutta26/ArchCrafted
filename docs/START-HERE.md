# ArchCrafted: start here

ArchCrafted is a setup and maintenance script for ordinary Arch Linux, not a
separate Linux distribution or package repository. Arch supplies the operating
system; Hyprland manages windows; Noctalia supplies the desktop shell. This
repository selects packages and configures the pieces to work together.

**Bookmark this page.** You do not need to edit code or make a GitHub release
to keep your PC updated. For ordinary use, read sections 3, 4 and 6. Section 5
is only for maintaining ArchCrafted itself. Detailed troubleshooting and
technical explanations are linked instead of requiring you to memorize them.

| If you want to… | Do this |
| --- | --- |
| Check whether your PC is healthy | `archcrafted-update --doctor` |
| Check for package updates | `archcrafted-checkupdates` |
| Check whether the project has changed | `archcrafted-checkrepo` |
| Upgrade your PC, after the checks below | `archcrafted-update` |
| See what happened in the last update | `archcrafted-update --status` |
| Test changes you made to the repository | `bash tests/check.sh` from the checkout |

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
Include `git`, `curl`, `sudo`, `python`, `openssl` and the appropriate firmware. Configure disk
layout, LUKS encryption and Secure Boot separately if desired. Do not choose
another desktop environment. Reboot into the new Arch text console (TTY).

Connect to the internet. For Wi-Fi, `nmtui` provides a text interface to
NetworkManager. Read [Arch news](https://archlinux.org/news/) before upgrading.

Clone the repository as your normal user. Clone only if you do not already
have the repo. Select the exact commit you intend to test. Do not install an
unknown moving branch blindly; the default branch may not contain the candidate.

```bash
git clone https://github.com/shubhamdutta26/ArchCrafted.git
cd ArchCrafted
git log -1 --oneline
```

For an existing checkout, use `cd ~/Projects/ArchCrafted` instead.
Compare the displayed commit with the revision selected for your test. If
it differs, select your reviewed branch or use `git checkout --detach COMMIT`
(replace COMMIT with the actual tested hash). Return to a named branch before
doing development. A local branch with uncommitted patches is not yet a
reproducible installation source.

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
Enter the sudo password when requested. The installer aims to reuse this
authorization; an expired or incompatible sudo policy may cause failure.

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

**A regular update does not require Git, a new ArchCrafted version, or editing any locks.**

1. Read [Arch news](https://archlinux.org/news/). Confirm your independent
   backup is current, close important work and connect laptop power.
2. From your known-reviewed installed source, as your normal user, check your system:

   ```bash
   archcrafted-update --doctor
   archcrafted-checkupdates
   ```

   PASS is good; WARN needs review; UNKNOWN means not checked; FAIL means stop
   and investigate. A failed network check is not proof that there are no updates.
   See the [health check guide](DAILY-DRIVER.md#lightweight-system-health-check-doctor).
3. Run the normal, interactive updater (**no sudo prefix**):

   ```bash
   archcrafted-update
   ```

   Read the displayed package list and AUR recipe changes. If you cannot
   recognize the source or understand a change, decline and inspect it before
   retrying. See [AUR recipe review](MAINTENANCE.md#reviewing-a-managed-aur-transaction).
   Do not run another package manager at the same time.
4. Check the result with `archcrafted-update --status`. If it failed, see
   section 6; it may have updated some packages already. Reboot when needed
   (especially after a kernel update) and run `archcrafted-update --doctor`
   again. Check your actual desktop and important applications.

If a launcher is missing, use `bash install.sh --doctor` or
`bash install.sh --update` from the trusted checkout. See
[updater setup](SMART-UPDATER.md) for repairing launchers. Do not rerun the
full installer or use a partial Arch upgrade.

| Software | Normal update method |
| --- | --- |
| Arch packages, Hyprland, Noctalia, Brave, managed AUR applications | `archcrafted-update` |
| Custom greeter | Same updater; falls back to official greeter when the custom recipe is not reviewed for the upstream version |
| Strata | Settings > Updates, intentionally after a backup; [Strata guide](STRATA.md) |
| LazyVim plugins | Intentional editor update, not every week; [LazyVim guide](LAZYVIM.md) |
| Noctalia community plugins | Intentional reviewed update; [plugin guide](NOCTALIA-PLUGINS.md) |
| R packages, separate personal dotfiles, unmanaged AUR and Flatpak apps | Independent maintenance |

The updater does not overwrite all your home configuration with repository
files. The [daily-driver guide](DAILY-DRIVER.md) explains diagnostic details
and recovery. For dotfiles, see [ownership and synchronization](DOTFILES.md).

## 5. Maintain the GitHub repository (test PC)

Use the test PC for code and configuration changes, not your working main PC.
There are only two separate workflows: **update the installed PC** (section 4)
and **maintain the source for future installations** (this section).

### When do I actually need to change the repository?

| Situation | Action |
| --- | --- |
| A normal package receives an update | Nothing in Git. Use section 4. |
| GitHub reports a new ArchCrafted commit | Review it first; test in a separate checkout or on the test PC. |
| Add/remove a default app | Edit the right manifest in [Package maintenance](PACKAGE-MAINTENANCE.md#2-add-or-remove-an-application). Removing a name does not uninstall the app. |
| Hyprland/Noctalia appearance or keybind change | Review tracked [dotfiles](DOTFILES.md) rather than committing machine-generated config. |
| Custom greeter switches to official fallback | This is intentional; no emergency downgrade. Review the [greeter recipe guide](PACKAGE-MAINTENANCE.md#3-custom-noctalia-greeter) when convenient. |
| Important Strata security/bug fix or reviewed new version | Test the version and capture new signed evidence using the [Strata review procedure](STRATA.md#review-a-new-release-not-every-package-update). Update the fresh-install lock and evidence together. |
| LazyVim plugin fix or major starter change | Review and test the **base** starter/lock using [LazyVim maintenance](LAZYVIM.md#intentional-plugin-updates). Don't copy a customized live editor lock into the base. |
| Noctalia plugin fix or a shell upgrade makes plugins incompatible | Follow [plugin review and update](NOCTALIA-PLUGINS.md#intentional-updates-and-review). The built-in bar is the safe fallback; never turn on automatic community plugin upgrades just to repair the bar. |
| Everything works; no significant upstream fix | Leave the reviewed pins alone. Don't change them on a calendar merely to make versions newest. |

Review important security fixes promptly. Check pinned software regularly
(e.g. monthly), but change locks only after a relevant update has been reviewed
and tested. For exact commands and files, use the dedicated linked guide.
There is no new maintenance service to configure.

### Your normal Git workflow

Before editing, check your branch and working state:

```bash
cd ~/Projects/ArchCrafted
git status --short
git branch --show-current
```

A blank status means no uncommitted changes. If you already have an active
feature branch with changes, finish or deliberately commit those changes
before switching branches. Never use a force reset to clear unfamiliar files.

When starting a **new** task from the intended clean base:

```bash
git switch -c maintenance/my-change
```

Make the smallest necessary edit. Then run the same source tests as GitHub:

```bash
bash tests/check.sh
git status --short
git diff
```

One-time test-PC prerequisites (Arch): Git, Python, OpenSSL, ShellCheck,
Lua, GnuPG (both `gpg` and `gpgv`) and GNU Stow. If those are missing, use a
reviewed full upgrade on the development/test PC, not necessarily the main PC:

```bash
sudo pacman -Syu --needed git python openssl shellcheck lua gnupg stow
```

The runner refuses missing CI tools by default; it does not install
anything. `bash tests/check.sh --allow-missing-tools` is useful for limited
development environments, but a partial run is not release evidence.
The tests use temporary fixtures; real hardware/installed-app and recovery
tests are separate.

After reviewing the changes (including untracked files) and testing affected
features, stage only the files you intended to modify with `git add PATH`
(replace PATH with the intended file). Review `git diff --cached`, then
`git commit -m "Describe your change"`. When rights and privacy are approved
for the intended destination (see [licensing](LICENSING.md)), publish the
branch with `git push -u origin HEAD`. Use local/private development while
distribution rights remain unresolved.
Check [GitHub Actions](https://github.com/shubhamdutta26/ArchCrafted/actions),
open a pull request to the intended integration branch and review the diff.
Do not merge/publish code solely because fixture tests pass. Read the
[release checklist](RELEASE.md) first, including licensing.

### Getting reviewed source changes onto another PC

Changing the repository is separate from upgrading packages. Once a change
is committed, reviewed and tested, use `git fetch origin` on the other PC.
Inspect what changed with `git log --oneline HEAD..origin/main` and
`git diff HEAD..origin/main`. Only on a clean, reviewed `main` checkout and
after verifying the intended remote commit, use `git merge --ff-only origin/main` to integrate the already fetched, reviewed
commit. For a feature branch or detached release, explicitly select the intended
reviewed revision instead. Never blindly pull and execute unknown scripts.
Git does not automatically deploy copied home configurations.

## 6. If something breaks

If a routine update fails, **stop rather than rerun the installer**:

```bash
archcrafted-update --status
archcrafted-update --doctor
```

Read the reported stage and private log. Follow
[update recovery](MAINTENANCE.md#update-records-and-recovery) before approving
a retry. Do not delete Pacman locks or downgrade libraries to bypass errors.
If a network-only repository check failed, retry it when online; a failed
notification is not a broken desktop.

If the graphical session is unusable, use Ctrl+Alt+F3 to switch to a local
text console. Log in and inspect:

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
