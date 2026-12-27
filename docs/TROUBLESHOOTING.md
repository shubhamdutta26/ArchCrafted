# Troubleshooting ArchCrafted

Start in Kitty as your usual user. This check reads the system without
installing packages or changing settings.

```bash
archcrafted-doctor --issues
```

Read the first failure and its suggested next step. If nothing appears
except the totals, run `archcrafted-doctor` for the full report. A skipped
check is still unverified. [Doctor](DOCTOR.md) explains the groups and
how to export JSON for local analysis.

| Symptom | First step |
| --- | --- |
| Command not found or broken updater widget | [Check the launcher](#check-the-launcher) |
| New shortcut, app or border missing after a pull | [Check pending changes](#check-pending-changes) |
| Update declined, interrupted or returned 2 | [Identify the update result](#identify-the-update-result) |
| Installation stopped or a previous install was detected | [Check the installation record](INSTALLATION.md#check-installation-status) |
| Login screen missing or desktop fails to load | [Use a text console](#use-a-text-console) |
| Profile change broke the desktop | [Restore the right backup](#restore-the-right-backup) |
| Display or lid behaves unexpectedly | Run `archcrafted-doctor --hardware` in Hyprland. Compare the connected outputs with `hyprctl monitors all`. |
| An app still uses the old colors | Reopen the app and follow [theme verification](DEFAULT-APPLICATIONS.md#theme-verification). |

## Check the launcher

The launcher is a link to a script in your ArchCrafted folder. If you
moved the folder, the link can still point to the old location. Inspect it
before changing anything.

```bash
command -v archcrafted-update
ls -l ~/.local/bin/archcrafted-*
```

If you see a valid link but the command is missing, sign out and back in.
If the links are absent, open the reviewed checkout. Replace the example
folder with your own. Stop if the folder cannot be opened.

```bash
cd ~/Projects/ArchCrafted
bash scripts/archcrafted-doctor.sh --system
```

On a completed installation, `bash install.sh --install-updater` adds
missing commands and user unit files. It leaves the notification timer
alone. If the tool reports an unmanaged file, inspect it and follow
[launcher relocation](MAINTENANCE.md#native-updater-commands). Avoid deleting
the entire bin directory. For a working terminal command but broken bar
button, check [widget setup](SMART-UPDATER.md#existing-installations-optional-widget-migration).

## Check pending changes

```bash
archcrafted-update --plan
archcrafted-doctor --desktop
```

- **No proposed changes** — confirm the launcher points to the checkout you
  updated. A Git pull changes the project files. Installation uses the
  profile recorded on this PC. Follow [the older-PC procedure](START-HERE.md#bring-an-older-pc-up-to-date).
- **Missing packages** — run the normal updater and review the package offer.
  Skipping it leaves the apps missing. Package checks and migration previews
  answer different questions.
- **Deferred or locally edited files** — save your work, log out and
  [review the differences at a local text console](START-HERE.md#finish-deferred-desktop-changes).
  Keep any edits you still need. A full Personal profile restore can replace
  several settings at once.

## Identify the update result

If the command just finished, run `echo $?` before typing anything else.
For a previous run, use the terminal output and [logs](#find-the-right-log).

| What happened | Next action |
| --- | --- |
| Another package operation is running | Wait for it to finish. Leave Pacman's lock in place. |
| Cancelled at the confirmation prompt before any package writes | Run `archcrafted-update` when ready. A successful full upgrade clears the pending marker. |
| Exit 2 with a migration warning | Run `archcrafted-update --plan`. Review the warning and [migration options](MIGRATIONS.md#recovery-and-maintenance). |
| Exit 2 with an optional package failure | Identify the package in the report. Resolve the specific problem and retry through the updater. |
| Power loss or failure during package writes | Stop. Inspect the log and [interrupted update guidance](SMART-UPDATER.md#package-safety-and-interrupted-updates) before further changes. Keep the lock and pending marker. |
| Official greeter fallback warning | Test ordinary login. Custom appearance may be unavailable. Review [greeter behavior](SMART-UPDATER.md#greeter-behavior) before attempting a rebuild. |

The package browser may stay blocked after an interrupted update. Do not
run the full installer to clear it. A failed fresh install has a separate
[recovery procedure](INSTALLATION.md#inventory-and-recovery).

## Use a text console

Press **Ctrl+Alt+F3** and sign in with your normal account. A text console
is useful even when the graphical desktop fails. Start with these checks.

```bash
systemctl status greetd --no-pager
systemctl --failed --no-pager
systemctl --user --failed --no-pager
journalctl -b -u greetd -n 40 --no-pager
```

If the launcher is available, run `archcrafted-doctor --services`. Some
journal entries may be hidden from your account. Avoid restarting greetd
while a graphical session is active because you could lose unsaved work.
See [recovery steps](MAINTENANCE.md#7-troubleshooting-and-recovery).
Type `exit` when done. The graphical login is usually on **Ctrl+Alt+F1**.

## Restore the right backup

A desktop backup restores selected files. A system snapshot covers a
different set of paths. Save changes made after the backup before restoring.

| Problem | Recovery path |
| --- | --- |
| Copied desktop file or app default changed by migration | After logging out, run `bash scripts/apply-desktop.sh --list-backups` in the checkout. Match the printed backup ID to the operation before following [desktop rollback](MIGRATIONS.md#recovery-and-maintenance). |
| Configuration linked with GNU Stow | Inspect the linked source and its history using the [ownership guide](DOTFILES.md). |
| Failed fresh installation | Preserve diagnostics and restore the verified pre-install backup or clean VM snapshot. |
| Unbootable system with a configured Snapper layout | Read [snapshot coverage and recovery](SNAPSHOTS.md) from a working device. Confirm the layout and matching boot backup before restoring. |

## Find the right log

For the default state location, list recent activity with

```bash
ls -lt ~/.local/state/arch-desktop/
tail -n 50 /var/log/pacman.log
```

The first command lists private installation and update records. The second
shows recent package transactions. For the **original installation**, run

```bash
cat ~/.local/state/arch-desktop/install.lock/run
```

The result is a folder. Its `log-path` file points to the original log.
Newer records include `last-stage`. If you request help, include the
command, exit code, version and relevant error lines. Redact usernames,
device identifiers, secrets and private paths. Keep raw logs local.
