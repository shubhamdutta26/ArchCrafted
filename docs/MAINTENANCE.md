# ArchCrafted maintenance

A practical routine for the maintainer of the personal desktop. ArchCrafted
installs the system; Pacman updates official packages, Yay updates managed and additional installed AUR packages, and Git + GNU Stow synchronize portable settings.
Do not rerun the combined installer to maintain a working PC. New users can
follow [Start here](START-HERE.md); maintainers should use the
[PC and GitHub package guide](PACKAGE-MAINTENANCE.md) for file locations,
recipe reviews and a step-by-step custom greeter maintenance workflow.

## Diagnose a problem

Run `archcrafted-doctor --issues` from a terminal. Use `archcrafted-doctor` for the full report.
See [Doctor](DOCTOR.md) for installation, focused checks and exit codes.
Use [troubleshooting by symptom](TROUBLESHOOTING.md) for recovery steps.

## Native updater commands

For a consolidated setup, widget configuration, troubleshooting and final
acceptance checklist, see [Smart updater](SMART-UPDATER.md).

Fresh full installations link the launchers into `~/.local/bin`. On an existing
installation, from the trusted checkout run `bash install.sh --install-updater`.
The symlinks point to that checkout; keep it in place and review changes before
pulling or executing them. Existing unrelated launchers are never overwritten.
If the shell cannot find the commands, log in again or invoke the absolute path.
If you moved the checkout, inspect the four links with
`ls -l ~/.local/bin/archcrafted-{update,checkupdates,checkrepo,doctor}`.
The simplest fix is to move the folder back to its original location.
For a permanent move, remove only symlinks you verified point to the old
checkout. Leave regular files and unrelated links untouched. Run
`bash install.sh --install-updater` from the new folder and verify
`readlink -e ~/.local/bin/archcrafted-update` points there.

| Command | Behavior |
| --- | --- |
| `archcrafted-update --plan` | [Preview local migrations](MIGRATIONS.md) without making changes. |
| `archcrafted-update --finish` | Review pending desktop files from a logged-out local TTY. |
| `archcrafted-update` | Full official upgrade, optimized managed package maintenance and interactive additional AUR upgrades. |
| `archcrafted-update --full` | Full official upgrade and recheck every managed optional/AUR package, retaining greeter fingerprint checks. |
| `archcrafted-update --rebuild-greeter` | Full upgrade, then force a reviewed personal greeter rebuild; version and downgrade guards still apply. Vanilla profile is rejected; an unreviewed upstream version retains the official fallback. |
| `archcrafted-update --community-plugins` | Routine system update plus explicit community plugin updates in a running Noctalia session. |
| `archcrafted-checkupdates` | Official and AUR updates, including missing managed AUR packages except Brave. |
| `archcrafted-checkupdates --official` | Official installed package updates only. |
| `archcrafted-checkupdates --aur` | Managed AUR version differences and newer additional installed AUR versions. |

Run `archcrafted-update` once after installing the launchers to install
`pacman-contrib` if needed, as part of the complete official upgrade. The checker
uses a disposable database and does not run sudo or install packages. Its stdout
is package rows (`name old -> new`); empty stdout with exit 0 means no results,
exit 1 means a failed/incomplete check (stderr diagnostic). It does not detect
missing official optional packages, greeter fingerprint changes, commit-only
development AUR updates or GitHub releases; those are separate from this package check. Fresh full
installations enable read-only repository notifications; no unattended upgrades are installed. Continue reviewing Arch
news, local repository changes and backups before updating. All update modes
acquire a temporary systemd idle/sleep inhibitor, including direct
`install.sh --update`; if it cannot be acquired, the update stops. See the
[short-timeout acceptance test](SMART-UPDATER.md#suspend-protection-during-updates).

## Periodic SSD TRIM

Fresh installations enable the packaged `fstrim.timer` for supported mounted
filesystems, using its default schedule. On existing installations, the updater offers disabled
maintenance timers together. See [timer choices](MIGRATIONS.md#what-to-expect).
To enable TRIM manually after reviewing device support, run

```bash
sudo systemctl enable --now fstrim.timer
systemctl is-enabled fstrim.timer
systemctl list-timers fstrim.timer
```

Do not rerun the installer to enable this timer.

## Pacman package cache

Fresh installations also enable the packaged `paccache.timer`, provided by the
existing `pacman-contrib` dependency. The upstream cleanup schedule and cache
retention settings are unchanged. Accept the migration offer or enable this
timer separately on an existing PC with

```bash
sudo systemctl enable --now paccache.timer
systemctl is-enabled paccache.timer
systemctl list-timers paccache.timer
```

## Noctalia Arch Updater widget

Use Noctalia v5 with the community plugin `yuuto/arch-updater` enabled and
its widget already added to the bar. The tested interface is documented by
[Arch Updater](https://github.com/noctalia-dev/community-plugins/tree/main/arch-updater)
and [Noctalia IPC](https://docs.noctalia.dev/noctalia/ipc/shell/).
Fresh full installations seed the plugin and bar layout, with first-login downloads
handled by Noctalia. See [Smart updater](SMART-UPDATER.md) for profile differences.
For existing installations, the following opt-in helper does not install a plugin,
fork it or rewrite configuration files.

From your trusted checkout in a graphical terminal:

```bash
bash install.sh --install-updater
python3 scripts/configure-updater-widget.py # preview only
bash install.sh --configure-updater-widget # read existing settings, confirm, apply
```

Use Noctalia 5.7 or newer for the IPC helper (quoted plugin paths); if IPC is
unsupported, configure the plugin's settings UI manually. Enable advanced
settings if needed. Before applying, clear all widget-only ignored packages
(including the panel-managed list), and close other settings/update windows.
The helper refuses a nonempty configured ignore list and does not clear it.
It displays previous effective values, verifies each write and attempts to
restore previous effective values on failure. Restoring values may leave GUI
settings overrides. Other bar, theme, wallpaper and plugin settings are untouched.

| Setting | Value |
| --- | --- |
| AUR helper | Custom |
| Custom AUR check command | `"$HOME/.local/bin/archcrafted-checkupdates" --aur` |
| Update command (advanced) | `"$HOME/.local/bin/archcrafted-update"` |
| Update mode | In a terminal window |
| Include Flatpak | Off |
| Ignore packages after rollback | Off |
| Auto-check interval | 4 hours |
| Notify when updates are found | On |

The plugin continues to run its own `checkupdates` for official packages, and
retains its news, reboot, history and config-review UI. The AUR command emits
managed and additional installed AUR rows in the plugin's expected format; failure diagnostics go
to stderr. Use the Check button (or right-click the widget) for a fresh check.
Click Update when updates exist, and confirm the normal terminal prompts.
If no updates exist, use `archcrafted-update` directly to test maintenance.
The existing native updater refuses root or non-terminal invocation.

**Scope and limitations:** the plugin's custom update command replaces its
normal command builder completely. Widget-only ignores are not passed to
ArchCrafted; do not use the ignore controls or widget rollback actions with
this integration. The normal Pacman configuration still applies to official
upgrades; ArchCrafted's explicit managed AUR targets follow its own policy.
Flatpak is a separate maintenance task. Do not use
background update IPC/actions or the plugin's optional Polkit rule. Existing managed AUR recipe handling is unchanged; additional AUR upgrades
require interactive review. The widget may not count missing
official packages or greeter fingerprint changes, so a zero count is not a
complete ArchCrafted maintenance status. Upstream plugin history tracks package
changes, not the custom greeter fingerprint or Git commits.

Repository/release notifications remain a separate user timer (enabled on fresh installs);
no synthetic GitHub package is added to the AUR list. Check repository status
with `archcrafted-checkrepo` or `--json`. No Git pull or release install is
performed by the widget. To disconnect, restore the prior plugin settings in
its UI (especially clear the update command and custom AUR command, then select
your previous AUR helper). Neither uninstalling a plugin nor changing widget
settings disables the separate repository timer.

## Repository updates and optional desktop notifications

Run `bash install.sh --install-updater` from the reviewed checkout after adding
this feature on an existing installation. It installs the third launcher and two
user systemd units without enabling the timer. Fresh full installations enable it. No root privileges or extra credentials are required.

- `archcrafted-checkrepo`: compare the checkout with the official GitHub
  `shubhamdutta26/ArchCrafted` **main** branch, report local modifications,
  and compare the local VERSION to the highest recognized published release
  among the latest 100 release records (including development and RC releases).
- `archcrafted-checkrepo --json`: the same status as structured JSON for future
  widget integration; independent of the package checker output.
- `archcrafted-checkrepo --notify`: report status and notify once for each new
  remote commit/release requiring review. Failed delivery is not recorded.

The checker uses HTTPS public GitHub API metadata, local Git history and, if
needed, sends local and remote commit IDs to GitHub's compare endpoint. It
never fetches Git objects, pulls, switches branches, downloads release assets,
installs or executes remote code. It does not authenticate or establish release
signature trust: review and verify updates separately. A feature branch ahead
of main is not an available upstream commit; divergence and unknown history
are reported as requiring review, not as permission to merge. Unpublished
commits can produce unknown history. A failed network/API check exits nonzero
without recording a notice. An absent release is not an error.

On existing installations, enable desktop notices only if wanted:

```bash
systemctl --user daemon-reload
systemctl --user enable --now archcrafted-repository-check.timer
systemctl --user start archcrafted-repository-check.service
systemctl --user list-timers archcrafted-repository-check.timer
journalctl --user -u archcrafted-repository-check.service -n 30 --no-pager
```

The timer checks on user-manager startup and every four hours with a small
random delay. Desktop notification delivery uses the session D-Bus service
(via `gdbus`), and requires a running notification daemon. No notification is
expected when no new upstream change is detected. The private deduplication
state is `~/.local/state/arch-desktop/repository-notifications/notified.json`
(or under an absolute XDG_STATE_HOME within your home). Disable with:

```bash
systemctl --user disable --now archcrafted-repository-check.timer
```

The timer does not install packages or alter your checkout. Existing modified
or unmanaged launcher/unit files are rejected rather than overwritten.

## 1. Routine system updates (weekly, or sooner for security fixes)

1. Read [Arch news](https://archlinux.org/news/) for manual interventions.
2. Back up important files independently; use a disposable snapshot or spare
   PC to test changes to the installer itself. Close important applications.
3. Decide whether this PC needs newer ArchCrafted source. For ordinary
   package maintenance, continue with the current reviewed checkout.
   For a newer project revision, follow [the older-PC workflow](START-HERE.md#bring-an-older-pc-up-to-date)
   instead. That procedure already includes the upgrade.
4. As your normal user, preview local changes and run one upgrade.

   ```bash
   archcrafted-update --plan
   archcrafted-update
   echo $?
   ```

   The preview is optional. The equivalent upgrade from the trusted checkout
   is `bash install.sh --update`. Follow [migration prompts](MIGRATIONS.md)
   and use `archcrafted-update --finish` after logout if requested.

   The command requires a completed installation record and an interactive
   terminal. It upgrades official packages (and newly selected personal
   targets), attempts the custom greeter on a personal installation, updates the Yay helper
   and Brave, then the personal AUR applications when applicable. Review the
   interactive full-upgrade and AUR prompts; additional sudo authentication is
   expected after the trusted package phase. Pacman displays its native
   progress in the terminal. Its commands and exit statuses are recorded in
   the private updater log; completed package transactions remain in
   `/var/log/pacman.log` (unless Pacman was configured with a different log).
   Inspect terminal diagnostics for errors that are not recorded there.
   Strata, LazyVim plugins and R libraries are not upgraded by this command.
   On personal updates the full official download preparation and upgrade still
   run. Afterward, only missing or version-mismatched optional official targets
   need a separate transaction; if inventory comparison fails, all optional
   targets are checked normally. One HTTPS request to the official AUR RPC
   checks the managed targets (including the installed Yay helper). Matching
   installed versions skip redundant Yay invocations; missing, mismatched or
   unavailable metadata falls back to the existing per-package Yay workflow.
   The helper usability check and Brave policy verification still run. This
   is a version optimization, not a recipe trust or AUR integrity check.
   Newly listed personal targets are included. Missing required official apps
   are offered for inclusion in the full upgrade. Unknown desktop files are
   preserved by default.

   | Exit/result | Response |
   | --- | --- |
   | 0 | Review warnings too; an unsupported or failed custom greeter build can fall back to official. |
   | 2 | Official upgrade completed with optional package failures or migration warnings. Inspect the report and preview pending changes. |
   | Other nonzero | Stop and inspect terminal output, the updater log and Pacman’s log. Some changes may already be installed. |

   A required Yay or Brave failure can occur **after official updates**.
   Review the log and retry after resolving the cause; do not leave an old
   browser indefinitely. See [installation and recovery](INSTALLATION.md).
5. Read Pacman warnings and inspect `.pacnew` files if present. Compare and
   merge manually; never replace all of `/etc` with old backups. Follow the
   [restart guidance](SMART-UPDATER.md#restart-guidance) in the update summary.
   After signing back in, run the following checks.

   ```bash
   systemctl --failed --no-pager
   systemctl --user --failed --no-pager
   hyprctl configerrors
   bash tests/acceptance.sh
   ```

If only official packages need updating, `sudo pacman -Syu` is valid, but it
can replace the custom greeter and does not update AUR packages. Follow up on
foreign packages and ABI changes. Never use `pacman -Sy package`, skip
signature checks, or hold back critical packages to preserve appearance.
Do not run simultaneous package managers. See [Arch system maintenance](https://wiki.archlinux.org/title/System_maintenance).

## 2. AUR applications and Yay

ArchCrafted now uses current AUR recipes via Yay instead of tracking reviewed
application commit pins. The core manifest is `packages/aur.txt`; personal
applications are listed in `profiles/personal/packages/aur.txt`.

| Package | Application |
| --- | --- |
| `brave-bin` | Brave (required) |
| `quarto-cli-bin` | Quarto |
| `rstudio-desktop-bin` | RStudio |
| `positron-ide-bin` | Positron |
| `localsend-bin` | LocalSend |
| `r-air-bin` | Air formatter |

Run the normal `bash install.sh --update` after reading Arch news and taking a
backup. It updates official packages first, then the managed AUR targets,
then checks other installed AUR packages for newer versions. See [additional AUR
maintenance](SMART-UPDATER.md#additional-installed-aur-packages).
For optional apps that failed, `bash install.sh --install-personal-packages`
retries them (and performs a full official upgrade). No stale pin is required.
Use the normal interactive `yay -S <package>` to review a recipe and manually
install a package on an already updated machine. `yay -G <package>` retrieves
recipe files for inspection. Never run Yay or makepkg with sudo; they invoke
Pacman for privileged operations. Avoid running simultaneous package managers.
Before any AUR build, ArchCrafted stops the background sudo refresh and
invalidates cached credentials. Yay and makepkg use temporary configuration
with non-caching sudo commands (`sudo -k` with the command to run), and recipe
review and transaction confirmation stay interactive. Fresh bootstrap also
requires explicit recipe approval. Additional authorization prompts are normal;
no persistent sudo, Yay or makepkg configuration is changed.
If the installed helper is unusable after an official upgrade, the updater
instead offers an interactive source build and forced reinstall of `yay`,
including replacement of `yay-bin` with your confirmation if needed. See
[Yay recovery](SMART-UPDATER.md#yay-recovery-after-an-official-upgrade).

Yay does not make AUR recipes trustworthy. The ArchCrafted path executes
current community build instructions (including `yay-bin` itself) in the
normal user's environment, not an isolated account. Removing the cached
sudo ticket reduces exposure but does not protect home files, prevent
persistence or make installed packages safe. Source verification remains
enabled but is only as strong as the recipe's declared checks. Review before
approval; do not disable checks or blindly accept unexpected conflicts.

## 3. Hyprland, Noctalia and the custom greeter

Hyprland and Noctalia are ordinary official packages. Use the normal update
routine; do not reinstall or replace your desktop configuration on every update.
Check the upstream release notes for breaking configuration/API changes. Test
login, lock, suspend, monitor docking, audio, application launch and shortcuts
on the test PC before rolling out a significant desktop upgrade.

The current custom greeter is based on official `1.7.3-1`, custom `1.7.3-1.2`.
These are the reviewed recipe versions, not claims about the current upstream
version. Integer Arch rebuilds of that tag derive a matching custom release
(e.g. `1.7.3-2.2` from official `1.7.3-2`); epochs, fractional releases
and new upstream tags require review. Check packaging changes even on Arch
rebuilds because the custom PKGBUILD is not fetched or amended automatically.
The updater validates Noctalia and requests official plugin updates when
reachable, without restarting it. See [Noctalia maintenance](SMART-UPDATER.md#noctalia-maintenance-after-updates). Check the installed and locally synchronized repository versions:

```bash
pacman -Q noctalia-greeter
LC_ALL=C pacman -Si noctalia-greeter | grep '^Version'
```

If the official version is outside the reviewed recipe, `--update` keeps the
new official package and warns that custom appearance can be missing. A fresh
personal installation also retains the official package, skips custom greeter
provisioning, disables automatic greeter sync and records the fallback. Do not freeze or
blindly downgrade the greeter. Do not restart greetd from an active session.

If a reviewed custom rebuild fails before its package is installed during an
update, the updater restores and verifies the matching official package and
continues AUR updates. If Pacman fails or verification fails, stop and inspect
the log. If graphical login is unavailable, use Ctrl+Alt+F2 and
`sudo pacman -S noctalia-greeter` after a consistent full upgrade; see the
[manual recovery steps](INSTALLATION.md#personal-greeter-package-maintenance).

Routine updates skip rebuilding a current custom greeter only if its root-owned
build fingerprint and package integrity match. A missing fingerprint triggers
one verified rebuild. See [installation maintenance](INSTALLATION.md#personal-greeter-package-maintenance)
for dependency tracking and its conservative fallback. To force a verified
rebuild for troubleshooting, remove only the fingerprint with
`sudo rm -f -- /var/lib/archcrafted-greeter.fingerprint` and run the normal
updater. Never remove the installed greeter to force a rebuild.

### Nouveau hardware cursor compatibility

On a hybrid Intel/NVIDIA laptop, external DP/HDMI outputs driven by Nouveau
showed a flickering cursor that disappeared when stationary; the Intel eDP
panel was unaffected. Forcing software cursors resolved it.

The shared `dotfiles/hypr/.config/hypr/arch-desktop/integration.lua` checks
`/sys/class/drm/card0...card63/device/uevent` for an exact
`DRIVER=nouveau` line on config load. It sets
`cursor.no_hardware_cursors = 1` only on machines with a Nouveau-bound DRM
GPU, even when undocked. Other driver configurations retain their defaults.
The setting is global to the Hyprland session (including Intel outputs on a
hybrid laptop); software cursor rendering may incur a small overhead. No
driver changes, packages, timers or background processes are introduced.

To diagnose or retest after a Hyprland/Nouveau update:

```bash
grep -H '^DRIVER=' /sys/class/drm/card[0-9]*/device/uevent 2>/dev/null
hyprctl eval 'hl.config({cursor = {no_hardware_cursors = 2}})'
# Check stationary and moving cursors on external and internal displays.
hyprctl reload   # restore the configured behavior
hyprctl configerrors
```

If the defect is resolved upstream, test docking, undocking and suspend/resume
on a Nouveau machine before retiring the workaround. An individual personal
profile can override the setting later in its existing `~/.config/hypr/local.lua`
without changing the repository. Use the normal local Stow/reviewed profile
deployment workflow; do not rerun the installer to deploy this change.

### When to retire the custom greeter

Prefer the official package once it meets the full personal-profile acceptance
criteria. [Upstream appearance sync](https://docs.noctalia.dev/greeter/sync/)
primarily documents Shell-to-greeter synchronization; that alone does not prove
that the local customizations are redundant. Verify on the exact official
package version, on a test machine, before removing any patch:

- Square corners at first login and after choosing each built-in palette, not
  only the Synced palette (`noctalia-greeter-square-corners.patch`).
- Greeter wallpaper changes immediately when a mapped palette is selected;
  Synced and unmapped palettes keep the normal wallpaper
  (`noctalia-greeter-theme-wallpapers.patch`).
- A built-in greeter palette and its mapped wallpaper are carried into the
  authenticated desktop session once, without overriding subsequent desktop
  choices or a shell restart (`noctalia-greeter-session-theme.patch`).
- Shell-to-greeter sync continues to use the upstream constrained authorization;
  retain the existing first-login font, cursor, wallpaper and configuration
  protections. No broad passwordless sudo rule is needed.

Keep the existing version guard and fallback until these checks pass. The
fallback is deliberately not equivalent to the full custom appearance.

### Rebase custom greeter when upstream changes

- Obtain the new official recipe from [Arch packaging](https://gitlab.archlinux.org/archlinux/packaging/packages/noctalia-greeter) and review the corresponding signed upstream release.
- Update `packages/custom/noctalia-greeter/PKGBUILD` against that recipe. Rebase the three patches (square corners, theme wallpapers, session theme handoff) against the new upstream source. Preserve trusted signature verification and verify source and patch hashes. Review new build/runtime dependencies and license changes.
- Choose a custom release greater than the official package for the same version using `vercmp`; update `GREETER_BASE_VERSION` and `GREETER_CUSTOM_VERSION` in `modules/greeter.sh`, artifact/version expectations, affected test fixtures and documentation together. Do not merely change the guard to accept an untested version.
- On the test PC run `bash tests/run.sh`, `python3 tests/test-personal-greeter.py` and `python3 tests/test-greeter-theme-handoff.py`. Test the actual isolated package build with `--update`, reboot, and verify login, palette/wallpaper selection and session handoff. Also test fallback to the current official greeter. Keep a snapshot and a working TTY.

Use the [step-by-step recipe guide](PACKAGE-MAINTENANCE.md#3-custom-noctalia-greeter)
for future versions. See the detailed [greeter update and recovery instructions](INSTALLATION.md#personal-greeter-package-maintenance). No new update service is required.

## 4. Strata and LazyVim

- **Strata:** use Settings > Updates for signed stable in-app updates. Review the release; verify file browsing, default applications and file chooser integration. Record the version. The installer uses signed stable metadata, not a permanently fixed release.
- **LazyVim:** back up the local `~/.config/nvim/lazy-lock.json` (if present) and plugin settings. Review [LazyVim](https://www.lazyvim.org/) changes and update plugins from `:Lazy`; use `:Lazy update` when ready. If needed, restore the saved lockfile and use `:Lazy restore`. Check `:checkhealth` and your Markdown, Typst and RevealJS templates. The pinned starter is separate from installed plugins; do not reinstall the starter on an existing editor. Review `sources/lazyvim-starter.commit` for new installs separately. The optional reviewed `sources/lazyvim-lock.json` is not currently present. Full plugin/tool reproducibility remains unverified.

## 5. Manage your dotfiles (all Linux PCs)

ArchCrafted owns the desktop, Kitty, Compose, base LazyVim and essential Bash
integration. The separate dotfiles repository owns the personal editor files,
portable shell functions and selected IDE preferences. R libraries and Zettui
are independent. Do not Stow all packages indiscriminately.

For an initial setup on ArchCrafted, clone your own reviewed dotfiles checkout
into `~/dotfiles`, after the desktop install. From that repository:

```bash
bash bin/.local/bin/setup-dotfiles.sh --plan rstudio positron
# Resolve any conflicts by backing up the existing affected files first.
bash bin/.local/bin/setup-dotfiles.sh --apply rstudio positron
```

On Omarchy or Pop!_OS, install Git, GNU Stow, Neovim/LazyVim and the applications
separately as needed. Keep the OS-owned desktop files. Use the same setup
command with `positron` only, or without optional IDE arguments. Include
`rstudio` only when `/usr/bin/r-air` is available (or adapt its external
formatter setting locally without inadvertently committing the machine-specific
change). The shared RStudio setting currently targets Arch; a portable formatter
wrapper is not implemented. On these other systems source the following in
an existing interactive Bash configuration, after distribution defaults:

```bash
[[ ! -r "$HOME/.config/bash/personal.sh" ]] || source "$HOME/.config/bash/personal.sh"
[[ ! -r "$HOME/.config/bash/local.sh" ]] || source "$HOME/.config/bash/local.sh"
```

Daily synchronization from `~/dotfiles`: `git pull --ff-only` before editing;
review `git status` and `git diff`, stage the intended files (`git add -p`
for existing tracked changes), commit and push. On another PC with no conflicting
local changes, pull the same branch. Existing symlinks follow updated file
contents; restart applications. Preview and re-run setup for new files; for
renamed/removed files review stale links and restow only affected packages.
Never use `stow --adopt` as an automatic conflict fix. A program that replaces
rather than edits a symlink may require manual link repair.

Keep identity, credentials, `~/.config/bash/local.sh`, private Compose entries,
SSH keys and research data outside the public repository. Before pulling the
cleanup on other PCs, migrate legacy private aliases/Compose/Git identity,
back up SSH archives separately and install Proton Drive independently if needed.
Removing a tracked file does not purge it from Git history; review that history
separately before publishing. See [configuration ownership](DOTFILES.md).

## 6. Change the desktop or the package selection

| Task | Location or command |
| --- | --- |
| Add/remove personal official app | `profiles/personal/packages/official.txt` |
| Review existing AUR app | `profiles/personal/packages/aur.txt` and the supported AUR list |
| Keybindings | `dotfiles/hypr/.config/hypr/personal/keybindings.lua` |
| Desktop preferences | `profiles/personal/` |
| Public scientific Compose symbols | `profiles/personal/XCompose` |
| Private Compose symbols | `~/.XCompose.local`, then `xcompose-refresh` |
| Text associations | Inspect with `xdg-mime query default text/plain`; select an installed editor using desktop preferences or `xdg-mime default` |

For new official apps, verify the name in Arch's official package database;
edit the manifest, preview the personal plan and use the normal update command.
Removing a manifest entry does not uninstall it from an existing PC. If you
no longer need a package, inspect its installed dependencies and reverse
requirements (`pacman -Qi NAME`), review `sudo pacman -Rns NAME` carefully and
cancel if it would remove anything still needed. Check `pacman -Qdt` for
orphans; do not automatically remove every listed package. Keep R library
installation independent of ArchCrafted; `setup-r.R` is not provided by this repository.

Capture supported changes from the running desktop, not entire home directories:

```bash
bash scripts/capture-desktop.sh
bash scripts/capture-desktop.sh --write
git diff -- profiles/personal/
bash tests/test-desktop-profile.sh
```

Inspect every captured file for private data. Commit only intended changes.
Use [managed migrations](MIGRATIONS.md) for routine shortcut and desktop updates.
For an intentional Personal profile restore, preview with
`bash scripts/apply-desktop.sh`. Review its full scope, save local edits and
log out before using `bash scripts/apply-desktop.sh --apply` at a local TTY.
See [configuration ownership](DOTFILES.md) for linked files.

### Package Manager on existing PCs

Fresh installations and routine `archcrafted-update` runs create
`~/.local/bin/archcrafted-packages` as a symlink to the managed browser.
The updater also installs a missing browser on older PCs. Run
`archcrafted-packages --help` to check the terminal command without installing
packages. No logout is needed for the command. Shortcut changes still use
the desktop migration below.

An existing command or unrelated symlink is preserved. To switch from a
personal script, review it and move it to a free backup path before the next
update. Custom browser files are preserved and do not get a new link.

Use the [older-PC workflow](START-HERE.md#bring-an-older-pc-up-to-date)
for both profiles. Review the package browser and
Hyprland integration in the migration preview. Use the logged-out review
step for pending files. Keep the existing profile. If the vanilla template
is unrecognized, inspect its existing integration before making a manual edit.

For earlier test versions, check for duplicate Super+Alt+P bindings and
`archcrafted-packages` window rules. Back up custom edits and remove only
confirmed duplicates. The managed launcher lives at
`~/.local/share/archcrafted/package-browser.sh`. An older personal script in
`~/.local/bin` is left alone.

Press Super+Alt+P, search for an installed package (for example Kitty),
check its marker and preview, and cancel with Esc. Verify "Package Manager"
appears in Super+K. On a test PC, also select a reviewed uninstalled package
and confirm Yay's normal interactive installation. The launcher is user-owned,
not a service, and cannot perform an unattended update.

## 7. Troubleshooting and recovery

Use a local TTY if the graphical desktop fails. Inspect first:

```bash
systemctl --failed --no-pager
journalctl -b -p warning --no-pager
systemctl status greetd --no-pager
```

From the graphical session also inspect `hyprctl configerrors` and
`systemctl --user --failed`. Logs may contain identifying data; redact before
sharing. Private installer records/logs are under
`${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop/` (legacy path intentionally
retained). The install completion marker is not a backup. Do not delete it to
force another combined install. If a required fresh installation stage fails,
restore the pre-install snapshot. If a system upgrade fails, complete a
consistent full upgrade after diagnosing the cause; do not randomly downgrade
individual libraries. Use a verified Arch recovery ISO if needed.

For a broken profile change, from a local TTY after logout:

```bash
bash scripts/apply-desktop.sh --list-backups
bash scripts/apply-desktop.sh --rollback BACKUP_ID
```

For Compose-only rollback use `python3 scripts/personal-dotfiles.py --list-backups`
and `--rollback BACKUP_ID` (old mixed editor backups require manual recovery).
Restore Stow configuration using the dotfiles repository and its independent
backups; do not overwrite symlinks with desktop backups. Recovery records can
contain private data and are not necessarily encrypted. Maintain independent
verified backups.

## 8. Test and publish a new revision

From a clean reviewed checkout, run the same core suite used in CI:

```bash
bash tests/run.sh
bash tests/test-desktop-profile.sh
bash tests/test-desktop-capture.sh
python3 tests/test-desktop-apply.py
python3 tests/test-git-setup.py
python3 tests/test-personal-fonts.py
python3 tests/test-release-layout.py
git diff --check
```

On the test PC run the native acceptance matrix, including clean vanilla and
personal installations, updates, rollback, actual desktop launching, firewall
and browser sandbox checks. Separately check portable dotfiles setup. Record
exact commits and actual results; do not count mocked checks as native passes.
See [acceptance](ACCEPTANCE.md) and [release gates](RELEASE.md).

Before publishing, review the version, changelog, licensing, private Git
history and independently trusted release keys. The signing script currently
permits development and numbered release-candidate tags only. Complete the
[licensing review](LICENSING.md) before distributing any archive. For a new,
unpublished prerelease version,
set VERSION and commit it, then create the matching annotated tag and sign
with your independently verified 40-hex fingerprint:

```bash
tag="v$(cat VERSION)"
git tag -a "$tag" -m 'Development test release'
bash scripts/sign-release.sh "$tag" YOUR_40_HEX_SIGNING_FINGERPRINT
```

Replace the fingerprint placeholder with the actual trusted fingerprint.
Check the archive stays below the bootstrap's 16 MiB download ceiling, verify
its detached signature against the independently trusted public keyring and
exercise bootstrap on a fresh test system. Publish the matching archive and
signature only after verification. Never replace already published assets at
the same tag. Do not disable the stable-signing guard until the acceptance
criteria are explicitly resolved. See [signed releases](INSTALLATION.md#signed-development-release-mechanism).

## Maintenance schedule at a glance

| When | Task |
| --- | --- |
| Weekly / security alerts | Read Arch news, review AUR changes, update, reboot if needed |
| When an AUR app fails | Review the current recipe and dependencies; resolve and retry |
| When greeter changes upstream | Rebase and validate custom recipe; accept official fallback meanwhile |
| When editing portable settings | Pull, edit, review, commit, push; other PCs pull |
| Before publishing | Full regression and native acceptance, licensing/trust review |

No unattended rolling updates, separate R installer, additional maintenance
framework or background monitoring service is necessary.
