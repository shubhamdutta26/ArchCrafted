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

Both fresh profiles include Super+K. No plugin setup is required. For an existing
PC, first update its ArchCrafted checkout. Run `archcrafted-update --plan` to
preview and `archcrafted-update` for the regular upgrade. The widget runs the
same upgrade. The desktop review is separate because Noctalia writes settings
while running.

1. Save your work, log out, press Ctrl+Alt+F3 and sign in.
2. Run `archcrafted-update --finish`. Review the shared integration file
   (personal) or the appended section in `hyprland.lua` (vanilla). Accept
   the new binding if offered. Keep local edits you still need.
3. Accept the separate plugin removal prompt. The updater checks dmenu,
   backs up both affected settings files and recognizes stock first-login
   files by content. Plugin directories found under the standard author and
   plugin names move to the printed backup under `retired/`. The shared
   community source cache stays in place. Modified helpers are left alone.
4. Run `exit`, return to the greeter and log in. Press Super+K and search for
   Package Manager. Check that Super+Space still opens the application launcher.
   Run `archcrafted-update --plan` to check for any remaining review.

If you kept an older integration or the settings format is unsupported,
review the reported files and retry `--finish`. The updater leaves the old
plugin available until the managed integration is present. It does not remove
a plugin you deliberately re-enable after the migration.

## Native Wayland and Compose

Personal PCs can migrate Brave, Chromium, Zettlr, RStudio, Positron and
Signal to native Wayland while retaining their existing private Compose rules.
Include the missing `fcitx5` package in the normal full upgrade. After logging
out, run `archcrafted-update --finish`, accept the updated
`personal/environment.lua` and the separate application compatibility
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
3. **Desktop.** The updater compares the copied package browser and Hyprland files. The first run recognizes exact matches.
   Personal installations track the static Lua files. Vanilla keeps its
   upstream template prefix and checks the appended integration section.
   Exact Stow links stay linked. Unknown versions and local edits are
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

## If Hyprland changes are pending

A running desktop can reload Lua while several files are being updated.
Save your work, log out, press Ctrl+Alt+F3 and sign in as your normal user.
Run:

```bash
archcrafted-update --finish
```

This rechecks the current checkout, shows differences for unknown or edited
files, and asks before replacing them. Press Enter to keep your own copy.
Review the final list and approve only the files you want. It validates
the staged Hyprland configuration and creates a private backup before
writing. It does not run another system upgrade. Log back into the desktop.
You can also run a normal update from a logged-out local TTY to apply known
changes. A pending file is rechecked against current contents on each run.

For example, if you changed the border in personal/appearance.lua, a newer
copy of that file needs your review. Put machine-specific changes in
`~/.config/hypr/local.lua` to keep future updates simple. The updater leaves
that file, generated themes, wallpapers, Noctalia GUI preferences, PAM,
firewall rules and GPU selection alone. Continue using the separate reviewed
setup procedures for changes in those areas.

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
