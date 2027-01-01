# ArchCrafted: start here

ArchCrafted adds a desktop to Arch Linux. Hyprland arranges your windows.
Noctalia provides the bar, launcher and lock screen.

| My situation | Start here |
| --- | --- |
| I have a fresh, minimal Arch installation | [Choose a profile and install](#2-first-installation-fresh-test-pc-only) |
| My desktop is already working | [Routine updates](#4-weekly-updates-installed-archcrafted-pc) |
| Another PC is missing recent changes | [Update an older PC](#bring-an-older-pc-up-to-date) |
| I want to restore Bash, Fastfetch and personal dotfiles | [Fresh and existing PC tutorial](PC-SETUP.md) |
| Something went wrong | [Find the symptom](TROUBLESHOOTING.md) |
| I maintain the project | [Development workflow](#5-maintain-the-github-repository-test-pc) |

Run commands one line at a time. Stop on an unexpected error. Use your
normal account. When `sudo` asks for your password, type it and press Enter
even if no characters appear. A TTY is a text console on the PC itself.
A checkout is the local folder containing this project.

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

### Get the installer

Use a permanent folder. The updater will use this copy after installation.
If you already have the folder, inspect it before proceeding. Do not clone
over it. The examples use `~` for your home directory.

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone --branch main https://github.com/shubhamdutta26/ArchCrafted.git
cd ArchCrafted
git log -1 --oneline
```

The short string at the start of the Git log line identifies the revision.
Compare it with the one you reviewed before running scripts. The main branch can change.
For a repeatable test, use `git switch --detach COMMIT` with the reviewed
commit ID in place of `COMMIT`. Keep a record of `git rev-parse HEAD`.

### Choose one profile

| Profile | Choose it if you want | Preview |
| --- | --- | --- |
| Vanilla | The standard desktop with fewer personal customizations | `bash install.sh --plan` |
| Personal | The tracked layout, extra apps, keyboard shortcuts and greeter preferences | `bash install.sh --plan --profile personal` |

Run the preview for your choice, then run `bash install.sh --check`. This
checks local prerequisites and writes a private log. Verify your connection,
available disk space and backup separately. A preview for a fresh install
is different from the migration preview on an existing PC.

Pacman installs official Arch packages. The Arch User Repository (AUR)
contains community build instructions. Yay helps build those packages.
Read [how to review recipes](SMART-UPDATER.md#aur-authorization-and-review)
before proceeding. If you are unsure about a prompt, pause and investigate.

**Only on the fresh test machine**, run one command from this table.
Never run both or add `sudo` in front of the installer.

| Choice | Install |
| --- | --- |
| Vanilla | `bash install.sh --install` |
| Personal | `bash install.sh --install --profile personal` |

Stay at the console. The installer reuses authorization
only during trusted system setup. Review AUR recipes and package transactions
when prompted; additional authentication is expected during AUR installation.

Run `echo $?` immediately after the installer returns. It shows the result
of the last command.

| Result | Next action |
| --- | --- |
| 0 | Read warnings. The desktop is installed. |
| 2 | The required desktop finished. Review the [optional package report](INSTALLATION.md#check-installation-status) before retrying missing apps. |
| Other nonzero result | Stop. Keep the installation lock. Follow [installation recovery](INSTALLATION.md#inventory-and-recovery). |

### First login

Once the required installation has completed and you have reviewed the
result, save your work and run `systemctl reboot`. Sign in on the graphical
login screen. Open Kitty with **Super+Return** on Personal or launch Kitty
from the application menu. The Super key usually has a Windows logo.

```bash
cd ~/Projects/ArchCrafted
archcrafted-doctor --issues
hyprctl configerrors
systemctl --failed --no-pager
systemctl --user --failed --no-pager
bash tests/acceptance.sh
```

Expect zero failures and no Hyprland configuration errors. Read any
warnings and skipped checks. If you see an official greeter fallback warning,
the standard login screen may look different. Record that result separately
when testing the custom greeter. See [native acceptance](ACCEPTANCE.md) for manual tests.

## 3. Everyday desktop use

Super is the Windows/logo key. These are personal-profile shortcuts; see the
[full keybinding reference](KEYBINDINGS.md) for alternatives and vanilla details.

| Shortcut | Action |
| --- | --- |
| Super+Space | App launcher |
| Super+K | Keyboard shortcut guide |
| Super+Alt+P | Package manager |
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

Back up important files, read [Arch news](https://archlinux.org/news/)
and save your work. Close other package managers. For ordinary updates,
open the Noctalia update widget **or** run this in Kitty from any folder.

```bash
archcrafted-update
echo $?
```

Stay at the terminal and review the proposed changes. The second command
shows the updater result if you run it immediately afterward.

| Result | What to do |
| --- | --- |
| 0 | Read the summary at the end. Follow the restart advice and review any warnings. |
| 2 | The official upgrade finished with follow-up work. Check for optional package failures or a migration warning. |
| Other nonzero result | Some packages may already have changed. Read the [interrupted update guide](SMART-UPDATER.md#package-safety-and-interrupted-updates). |

If you see **Restart recommended**, save your work and choose Restart in
the session menu. If the updater asks you to check boot files, resolve any
errors first. After restarting, run `archcrafted-doctor --issues`.

**Optional desktop review** means you can keep your current settings.
For example, a proposed change to window animations needs no restart.
To review it, follow the [logout steps](#finish-deferred-desktop-changes).
Restarting alone will not apply it. See [restart guidance](SMART-UPDATER.md#restart-guidance)
for details.

A routine package update uses your current local checkout.

### Bring an older PC up to date

A migration brings selected new settings and packages to an existing
installation. For example, a new shortcut may require both a new package
and a changed Hyprland file. First update the project folder on **that PC**,
then let the updater offer the changes. Back up your files and read
[Arch news](https://archlinux.org/news/) first. You do not need to reinstall.

1. Find the local copy. If you used the folder above, run the following.
   Otherwise use your actual folder. The last command shows the source of
   the installed launcher if it exists.

   ```bash
   cd ~/Projects/ArchCrafted
   git status --short --branch
   readlink -e ~/.local/bin/archcrafted-update || echo "Launcher missing or broken"
   ```

2. For a clean checkout tracking `main`, expect a line like
   `## main...origin/main` with no changed files below it. If you see edits,
   a different branch, a detached commit or a different launcher location,
   stop and review before proceeding. Do not discard your edits.
   For a release archive without Git, use a reviewed replacement revision
   and follow [launcher relocation](MAINTENANCE.md#native-updater-commands).

3. Fetch the history and inspect incoming changes. Press **q** to leave the
   viewer. A linked configuration may change as soon as you update the files.

   ```bash
   git fetch origin
   git log --oneline HEAD..origin/main
   git diff --stat HEAD..origin/main
   git diff HEAD..origin/main
   ```

4. After reviewing the revision, advance to that fetched copy. A failed
   fast-forward means you should stop and inspect branch history.

   ```bash
   git merge --ff-only origin/main
   archcrafted-update --plan
   ```

   The preview reads the local checkout without installing anything.
   Use `archcrafted-checkupdates` to list ordinary package updates.
   If an older PC has no launcher yet, use
   `bash scripts/archcrafted-update.sh --plan` from this folder.

5. Run `archcrafted-update` once, or `bash scripts/archcrafted-update.sh`
   if the launcher is missing. Review missing packages, timers, desktop
   files and defaults. Accept missing launchers if offered. Pressing Enter
   may defer a decision. Follow the text at each prompt. Read the exit code
   and warnings as described above.

### Finish deferred desktop changes

Only when the updater asks, save your work and **log out of Hyprland**.
Locking the screen leaves the desktop running. Press **Ctrl+Alt+F3**,
sign in with your usual account at the text console and run

```bash
archcrafted-update --finish
```

Review the differences. Press Enter to keep an edited file. Confirm only
changes you want. This step does not repeat the full package upgrade.
Type `exit`, return to the graphical login screen (usually **Ctrl+Alt+F1**)
and sign in again. Run `archcrafted-update --plan` to check what remains.
A preserved local edit can appear again. See [migrations and rollback](MIGRATIONS.md).

### What updates separately?

| Software | How it updates |
| --- | --- |
| Arch packages, Hyprland, Noctalia, Kitty, Neovim | Normal updater (Pacman) |
| Brave, Yay and selected personal AUR apps | Normal updater (Yay) |
| Custom Noctalia Greeter | Normal updater builds reviewed recipe; repository maintenance needed for a new official version |
| Strata | Settings > Updates; installer uses signed stable release metadata |
| LazyVim plugins | Back up `lazy-lock.json`, review changes, then `:Lazy update` |
| R libraries and separate personal dotfiles | Independent maintenance |

Use `bash scripts/apply-desktop.sh` to preview a deliberate Personal profile
restore. The `--apply` option can replace tracked settings. A routine update
does not require a full profile restore. Review [configuration ownership](DOTFILES.md)
before restoring a profile.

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

Start with `archcrafted-doctor --issues`. If the desktop will not open, use
**Ctrl+Alt+F3** to sign in on a text console. The [troubleshooting guide](TROUBLESHOOTING.md)
covers missing commands, failed updates, login problems and recovery.
Keep logs private and remove personal details before sharing excerpts.
