# Bringing an existing ArchCrafted PC up to date

For both repositories, follow the [fresh and existing PC walkthrough](PC-SETUP.md).

## Normal use

The update widget and `archcrafted-update` use the same migrations. They use the
reviewed checkout on this computer. Check for project changes with
`archcrafted-checkrepo`. Review upstream changes before updating your checkout.
The updater never pulls Git commits, switches branches, or installs a release.

After bringing your trusted local checkout up to date, run:

```bash
archcrafted-update --plan
archcrafted-update
```

The first command is optional. It previews local migrations without sudo, network
requests, package database refreshes or state changes. It does not list ordinary
package upgrades. Use `archcrafted-checkupdates` for that. If this PC has no
launchers yet, use `bash scripts/archcrafted-update.sh --plan` and then
`bash scripts/archcrafted-update.sh` from the checkout. Accept the missing
launcher offer. A complete ArchCrafted installation record is required.

## Keyboard shortcuts

ArchCrafted leaves Umbriel bindings untouched. See [shortcuts](KEYBINDINGS.md).

## Native Wayland and Compose

Personal PCs can migrate Brave, Chromium, Zettlr, RStudio, Positron and
Signal to native Wayland while retaining their existing private Compose rules.
Include the missing `fcitx5` package in the normal full upgrade. After logging
out, run `archcrafted-update --finish` and accept the native Wayland application
review, then log in again. See [Native Wayland and XCompose compatibility](APP-COMPATIBILITY.md)
for verification and per-application fallback. Vanilla is unaffected.

## What to expect

1. **Packages.** The updater reads the recorded profile and lists missing official
   packages from base, desktop, apps and security. Personal PCs also use
   `profiles/personal/packages/desktop-required.txt`. Answer **y** to include
   them in the full upgrade. Press Enter to skip the group and continue updating.
   Missing packages are offered again next time. Review Pacman's proposed
   replacements and conflicts. No migration requests package removals.
   The existing pacman-contrib prerequisite, optional personal packages,
   interactive AUR review and custom greeter checks remain separate.
2. **Maintenance.** A one-time prompt offers disabled fstrim and paccache timers.
   Choose **y** to enable the listed timers, **n** to keep current settings or
   Enter to decide later. Masked timers are left alone.
3. **Desktop.** Review the package browser, autostart target and personal bookmarks.
   Unknown versions and local edits are
   preserved by default. A missing file may be offered for installation.
   The previous safety patch still refreshes its known pre-lock browser.
   On personal desktops with the previous stock bar, a separate one-time
   choice after logout changes the top margin from 8 to 10 px and opacity
   from 85% to 94%. Enter skips the bar change. Other settings, widget order
   and GUI overrides are preserved. The ordinary desktop backup includes
   config.toml if you accept the bar update.
4. **Launchers and defaults.** Missing updater launchers and user unit files
   can be installed without enabling the notification timer. You may fill
   missing application associations and editor defaults. Existing explicit
   MIME choices are retained. Enter defers the defaults prompt. Answer **n**
   to skip this revision.

## Recovery and maintenance

Review `archcrafted-update --plan` after an interruption. Finish any incomplete
package upgrade before applying desktop changes. A timer or desktop migration
error returns status 2 after the package upgrade. A deliberate deferral or
a preserved custom file is reported separately. Review messages even after
a successful package upgrade.

State lives in `~/.local/state/arch-desktop/migrations/`. The timer decision,
desktop fingerprints and pending list, and defaults revision are independent.
Installed package names and launcher paths are checked directly. There is no
single version flag that can hide incomplete work. Keep this state on this PC.

To undo desktop or application-default changes, use the printed backup ID from
a logged-out local TTY in the checkout. Each operation has its own backup.

```bash
bash scripts/apply-desktop.sh --list-backups
bash scripts/apply-desktop.sh --rollback backup-REPLACE_ME
```

Rollback restores the files in that backup, including any later edits to those
paths. Save later edits first. It does not undo Pacman transactions, timer
choices or newly installed updater symlinks. A restored older file can appear
as a local difference on the next preview.

For maintainers, add a new required official application to the appropriate
manifest. Update the static profile sources for desktop changes. For one-time
actions, add an explicit reviewed function with a new numbered state entry,
a read-only preview, verification and a retry test. Never source migration
scripts from user state or record completion before verification.
