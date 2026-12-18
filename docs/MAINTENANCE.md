# ArchCrafted maintenance

Technical reference. For the short everyday routine and repository-maintenance
decision guide, use [Start here](START-HERE.md) first. This page is for when
you need more detail. ArchCrafted
installs the system; Pacman updates official packages, Yay updates managed AUR packages, and Git + GNU Stow synchronize portable settings.
Do not rerun the combined installer to maintain a working PC. New users can
follow [Start here](START-HERE.md); maintainers should use the
[PC and GitHub package guide](PACKAGE-MAINTENANCE.md) for file locations,
recipe reviews and a step-by-step custom greeter maintenance workflow.

## Native updater commands

For a consolidated setup, widget configuration, troubleshooting and final
acceptance checklist, see [Smart updater](SMART-UPDATER.md).

Fresh full installations link the launchers into `~/.local/bin`. On an existing
installation, from the trusted checkout run `bash install.sh --install-updater`.
The symlinks point to that checkout, or to the retained versioned source for
a signed-bootstrap installation. Keep the target source in place and review
changes before pulling or executing them. Existing unrelated launchers are
never overwritten. If the shell cannot find the commands, log in again or
invoke the absolute path.

To move or switch to a reviewed source, **do not run the full installer**.
Inspect all three symlinks with:

```bash
for name in archcrafted-update archcrafted-checkupdates archcrafted-checkrepo; do
    ls -ld "$HOME/.local/bin/$name"
done
```

Only after verifying that each is an obsolete ArchCrafted link (not an
unrelated executable), remove those specific links and run
`bash install.sh --install-updater` from the new reviewed source directory.
Do not delete the old versioned source until the new links all resolve and
the commands work. This also repairs dangling links from old bootstrap
installs after a suitable source is independently verified. The timer can
be temporarily stopped during relinking; no launcher is automatically
overwritten. See [Smart updater](SMART-UPDATER.md) for acceptance.

| Command | Behavior |
| --- | --- |
| `archcrafted-update` | Existing full official upgrade and optimized managed package maintenance. |
| `archcrafted-update --full` | Full official upgrade and recheck every managed optional/AUR package, retaining greeter fingerprint checks. |
| `archcrafted-update --rebuild-aur PACKAGE` | Full update, explicitly rebuild/reinstall one installed managed AUR target. |
| `archcrafted-update --rebuild-greeter` | Full upgrade, then force a reviewed personal greeter rebuild; version and downgrade guards still apply. Vanilla profile is rejected; an unreviewed upstream version retains the official fallback. |
| `archcrafted-checkupdates` | Official updates and managed AUR version differences, including missing managed AUR packages. |
| `archcrafted-checkupdates --official` | Official installed package updates only. |
| `archcrafted-checkupdates --aur` | Managed AUR version differences only. |
| `archcrafted-checkupdates --audit` | Read-only human-readable AUR metadata, file checks and unmanaged foreign package inventory. |

Run `archcrafted-update` once after installing the launchers to install
`pacman-contrib` if needed, as part of the complete official upgrade. The checker
uses a disposable database and does not run sudo or install packages. Its stdout
is package rows (`name old -> new`); empty stdout with exit 0 means no results,
exit 1 means a failed/incomplete check (stderr diagnostic). It does not detect
missing official optional packages, greeter fingerprint changes, unmanaged AUR
packages or GitHub releases; those are separate from this package check.
The opt-in `--audit` uses a separate human-readable format; do not configure
it as the widget's machine-readable check command. Fresh full
installations enable read-only repository notifications; no unattended upgrades are installed. Continue reviewing Arch
news, local repository changes and backups before updating.

## Noctalia Arch Updater widget

Use Noctalia v5 with the community plugin `yuuto/arch-updater` enabled and
its widget already added to the bar. The tested interface is documented by
[Arch Updater](https://github.com/noctalia-dev/community-plugins/tree/main/arch-updater)
and [Noctalia IPC](https://docs.noctalia.dev/noctalia/ipc/shell/).
Fresh full installations stage the reviewed plugin source before first login
and seed the bar layout, with built-in-only fallback if verification or
version compatibility fails. See [plugin maintenance](NOCTALIA-PLUGINS.md). See [Smart updater](SMART-UPDATER.md) for profile differences.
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
only managed AUR rows in the plugin's expected format; failure diagnostics go
to stderr. Use the Check button (or right-click the widget) for a fresh check.
Click Update when updates exist, and confirm the normal terminal prompts.
If no updates exist, use `archcrafted-update` directly to test maintenance.
The existing native updater refuses root or non-terminal invocation.

**Scope and limitations:** the plugin's custom update command replaces its
normal command builder completely. Widget-only ignores are not passed to
ArchCrafted; do not use the ignore controls or widget rollback actions with
this integration. The normal Pacman configuration still applies to official
upgrades; ArchCrafted's explicit managed AUR targets follow its own policy.
Flatpak and unmanaged AUR packages are separate maintenance tasks. Do not use
background update IPC/actions or the plugin's optional Polkit rule. Existing
ArchCrafted AUR recipe handling is unchanged. The widget may not count missing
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
  Signed-bootstrap installations instead compare only the local VERSION
  against published release metadata for the recorded OWNER/REPO, without
  running Git or inventing commit history.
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
(or under an absolute XDG_STATE_HOME within your home). Archive release
notices use a separate state file under
`repository-notifications/releases/<owner>/<repo>/notified.json`; no
Git-commit notifications are produced in this mode. Disable with:

```bash
systemctl --user disable --now archcrafted-repository-check.timer
```

The timer does not install packages or alter your checkout. Existing modified
or unmanaged launcher/unit files are rejected rather than overwritten.

## 1. Routine system updates (weekly, or sooner for security fixes)

1. Read [Arch news](https://archlinux.org/news/) for manual interventions.
2. Back up important files independently; use a disposable snapshot or spare
   PC to test changes to the installer itself. Close important applications.
3. In your trusted ArchCrafted checkout, inspect and update the Git branch:

   ```bash
   git status --short
   git pull --ff-only
   ```

   Pull only when on the intended branch with a clean working tree; review
   incoming changes. Git pull does not update the installed system.
4. Review AUR trust and current Arch news, then run as your regular user:

   ```bash
   bash install.sh --update
   ```

   The command requires a completed installation record and an interactive
   terminal. It upgrades official packages (and newly selected personal
   targets), attempts the custom greeter on a personal installation, updates the Yay helper
   and Brave, then the personal AUR applications when applicable. It uses noninteractive Pacman transactions
   after sudo authorization; do not run it until you have reviewed the update.
   AUR builds use interactive recipe review and confirmation.
   Strata, LazyVim plugins and R libraries are not upgraded by this command.
   Both profiles separate full official download preparation and the full
   upgrade so failure reports distinguish the two. On personal updates these
   stages still run. Afterward, only missing or version-mismatched optional official targets
   need a separate transaction; if inventory comparison fails, all optional
   targets are checked normally. One HTTPS request to the official AUR RPC
   checks the managed targets (including the installed Yay helper). Matching
   installed versions skip redundant Yay invocations; missing, mismatched or
   unavailable metadata falls back to the existing per-package Yay workflow.
   The helper usability check and read-only Brave policy comparison still run. This
   is a version optimization, not a recipe trust or AUR integrity check.
   Newly listed personal official/AUR packages are included; the updater does
   not reconcile every changed core manifest or deploy all changed dotfiles.

   | Exit/result | Response |
   | --- | --- |
   | 0 | Review warnings too; an unsupported custom greeter can fall back to official. |
   | 2 | Required update completed but optional packages failed. Read the report and correct the cause. |
   | 1 | Required stage failed, or a guard prevented the workflow. Inspect the journal/log. |
   | 130 / 143 | Interrupted by signal; inspect the record and package database before retrying. |

   A required Yay or Brave failure can occur **after official updates**.
   Review the log and retry after resolving the cause; do not leave an old
   browser indefinitely. See [installation and recovery](INSTALLATION.md).
5. Read Pacman warnings and inspect `.pacnew` files if present. Compare and
   merge manually; never replace all of `/etc` with old backups. Reboot after
   kernel/firmware or major desktop/library updates. Verify after login:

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

### Update records and recovery

Before a risky update use a tested independent backup or a restorable test
snapshot; the following records contain package metadata, not backups.
Use the updater as the normal desktop user; it shares an advisory nonblocking
`package-workflow.lock` with the full installer, standalone package-writing
stages and `scripts/r-system-dependencies.sh --install`. The kernel releases
the lock once the owning processes close their descriptors, including any
still-running package operation. The lock file stays on disk; **never delete
it to force an update**. This coordinates only ArchCrafted commands for the
same user and state directory, not raw Pacman/Yay, other accounts, or other
state paths. The standard Pacman DB lock remains active. Read-only checks
and `--status` do not acquire the workflow lock.

```bash
archcrafted-update --status
```

The output reports the latest run path and phase journal. Each
`~/.local/state/arch-desktop/update.XXXXXXXX/` contains:

| File | Purpose |
| --- | --- |
| `status`, `start.utc`, `end.utc`, `exit-code` | Result and timestamps. A hard-killed process can leave `running` without end/exit files. |
| `stages.tsv`, `stage-exit-code`, `log-path` | Phase start/completion/failure events, original exit code, and detailed private log. |
| `before.packages.txt`, `after.packages.txt`, `*.explicit.txt`, `package-changes.diff` | Actual package versions and explicit packages before/after; after capture is best effort even on failure. |
| `optional-failures.txt` | Optional package failures, if any. |
| `pacdiff.txt`, `failed-*-units.txt`, `reboot-candidates.txt` | Read-only configuration, service and conservative reboot hints, never automatic merging or rebooting. |
| `database-check.txt`, `diagnostic-warnings.txt` | Local DB check after failure when unlocked, and any incomplete diagnostics. |

Pacdiff runs in output-only mode as the user; restricted paths may be missed.
Reboot candidates are a version-change heuristic, not proof that a reboot is
unnecessary when the list is empty. Review Pacman warnings and service health
independently. Records are private and retained locally; do not publish full
logs or personal inventory without reviewing/redacting them.

If the last update failed or was interrupted:

1. Ensure the prior update and package managers have actually stopped.
   Do not remove either the ArchCrafted lock file or Pacman's DB lock.
   If the update was hard-killed, `running` alone does not establish whether
   processes are still active.
2. Read `archcrafted-update --status`, the journal and detailed log. Determine
   whether the sync database was refreshed, a full upgrade finished, or a
   later greeter/AUR stage failed. An unsuccessful download can still have
   refreshed sync databases; do not install selected packages against those
   databases without completing a full upgrade.
3. If no package manager is operating, run `pacman -Dk` and investigate errors,
   package hooks, .pacnew files and failed units. Resolve the actual cause.
   If the desktop cannot be safely recovered, restore the verified snapshot
   or use a known-working rescue environment.
4. Retry the full updater only after review. It requires typing `retry` for
   a prior failed, interrupted or stale-running record. A new record is made
   without overwriting history. An optional-only failure is reported as exit
   2; inspect the report before retrying optional packages.
5. Never automatically downgrade individual packages or assume a failed update
   undid changes. Reboot when appropriate and re-run the native acceptance
   checks.

### Brave managed policy: check and explicit migration

Regular package updates **never modify** the installed policy at
`/etc/brave/policies/managed/arch-desktop.json`. Missing, different, unreadable
or unsafe policy paths are reported as warnings, independently of the Brave
package result. The status reflects the last recorded update, not a live
policy check. Required browser package failures remain fatal.

From the trusted checkout (or retained signed release source):

```bash
bash scripts/brave-policy.sh --check
```

Exit 0 means the file matches the reviewed `config/brave/desktop.json`.
Exit 1 indicates a difference, absence, or check failure. Custom settings may
be intentional; do not replace them just to clear a warning. If the file is
unsafe or unreadable, inspect its ownership, mode, parent directories and
symlinks with an administrator before changing anything.

Only when you intend to replace this one managed file with the reviewed
repository policy, run:

```bash
bash scripts/brave-policy.sh --apply
```

Review the displayed diff and type `apply` to proceed. It validates JSON,
acquires the existing workflow lock, requests sudo only after confirmation,
refuses unsafe paths or stale previews, and atomically replaces the file.
If an old policy existed, the output identifies its root-only backup under
`/var/backups/arch-desktop-brave-policy.*/arch-desktop.json`. Keep the exact
path for manual administrator recovery if needed. A previously absent policy
has no old file to back up. Other policy files are untouched. No browser
process is restarted by this command. Reload at `brave://policy`
and verify expected effective settings and any unknown/error entries;
matching JSON alone does not establish that Brave recognizes every key.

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
backup. It updates official packages first, then the managed AUR targets.
For optional apps that failed, `bash install.sh --install-personal-packages`
retries them (and performs a full official upgrade). No stale pin is required.
Use the normal interactive `yay -S <package>` to review a recipe and manually
install a package on an already updated machine. `yay -G <package>` retrieves
recipe files for inspection. Never run Yay or makepkg with sudo; they invoke
Pacman for privileged operations. Avoid running simultaneous package managers.
During installer-driven Yay bootstrap, makepkg uses a temporary configuration
with `PACMAN_AUTH=(sudo -n)` to reuse the existing installer authorization.
If authorization is unavailable, bootstrap fails rather than prompting again.
No persistent sudo or makepkg configuration is changed.

### Read-only AUR audit and selected rebuild

After a significant official library or kernel upgrade, or if a managed AUR
application stops working, run this as the ordinary desktop user:

```bash
archcrafted-checkupdates --audit
```

It reports the installed version and AUR RPC metadata for each managed target,
and checks installed package files with `pacman -Qkk` (including available
mtree metadata). A matching version is only a version match, not a check of
the recipe revision, upstream binary signature, content hash or ABI. The audit
also lists packages outside the managed list that `pacman -Qm` classifies as
foreign relative to **local sync databases**. They may be locally built or
manually installed, not necessarily AUR packages; an official-name custom
package is not necessarily foreign. No package is automatically removed,
rebuilt or added to the managed list.

An audit result of 0 means checks completed without file-check findings;
available version updates, missing managed packages and listed foreign packages
are informational, not proof of a current system. Exit 1 means unavailable
metadata, failed checks or file discrepancies requiring review. Missing RPC
metadata is explicitly unknown, and local diagnostics still run. Normal user
permissions, expected config modifications and missing mtree data can produce
warnings; investigate the actual diagnostics rather than treating them as
evidence of compromise. No sudo or writes are used by the audit.

If you determine that a managed package needs rebuilding, for example after
an ABI change, take a verified backup and use the targeted command:

```bash
archcrafted-update --rebuild-aur brave-bin
```

Replace `brave-bin` with one **installed managed AUR target** shown in the
audit (including the installed Yay helper or personal-profile AUR apps).
This is a full system update, not a partial upgrade or an isolated package
transaction; other managed targets still use their normal update policy.
The selected target bypasses version equality and `--needed`, requests Yay's
`--rebuild` with a fresh temporary build directory and retains recipe review.
It does not force-rebuild the entire dependency tree. Missing AUR metadata
or a detected older AUR version refuses the requested rebuild; the official
system may already have been upgraded when this happens. AUR RPC is only
a point-in-time version report: review actual recipe diffs and decline any
unexpected downgrade, sources or dependencies at the native confirmation.

This is distinct from `--full`, which rechecks all managed targets but
retains Yay's `--needed` behavior. A binary package is reinstalled from the
reviewed recipe, not magically rebuilt from source against local libraries;
even a successful source build does not prove runtime compatibility. Reopen
the affected app and repeat the audit and relevant acceptance checks. For
unmanaged foreign packages, review and maintain their actual upstream
sources separately; no automatic AUR-wide upgrade is introduced.

### Reviewing a managed AUR transaction

- Unchanged installed versions skip Yay in routine updates. Missing, changed or
  unknown versions use the interactive workflow; `--full` forces rechecking
  but does not force reinstalls. Use the separate targeted rebuild when needed.
- If Yay itself must be bootstrapped, inspect the full recipe and displayed
  commit (including any install scripts). Type `yes` to authorize the build;
  any other response or EOF refuses it.
- For other managed AUR transactions the installer uses Yay's native
  `--diffmenu --answerdiff All` in a fresh temporary build directory. Expect
  full downloaded recipe diffs rather than a persistent last-approved baseline.
  Review the PKGBUILD, install hooks, patches, sources, checksums and expected
  dependencies; accept the subsequent interactive prompt only if satisfied.
  If the diffs are missing, a dependency is unexpected, or you cannot review
  the source, decline or abort. Manually inspect with `yay -G <package>` if needed.
- A declined required Brave or Yay operation stops the installer/updater.
  Declined optional personal applications are reported as failures; the
  official system may already have been upgraded. Inspect the private log
  under `~/.local/state/arch-desktop/` and retry only after resolving the concern.
  Logs show the helper revision/approval and observed Yay checkout revisions
  when available, plus the transaction result. They are not tamper-proof proof
  of approval or a persistent approved-revision database.

Yay does not make AUR recipes trustworthy. Builds are not isolated from the
user's home or cached sudo session. Native confirmation depends on the installed
Yay implementation and is not independent validation of every executable source
or binary. Source verification remains enabled but is only as strong as the
recipe's declared checks. Do not disable checks or blindly accept unexpected
conflicts. Prefer trusted official packages where equivalent; keep security
updates timely rather than pinning a stale browser.

## 3. Hyprland, Noctalia and the custom greeter

Hyprland and Noctalia are ordinary official packages. Use the normal update
routine; do not reinstall or replace your desktop configuration on every update.
Check the upstream release notes for breaking configuration/API changes. Test
login, lock, suspend, monitor docking, audio, application launch and shortcuts
on the test PC before rolling out a significant desktop upgrade.

The current custom greeter is based on official `1.7.3-1`, custom `1.7.3-1.2`.
These are the reviewed recipe versions, not claims about the current upstream
version. Check the installed and locally synchronized repository versions:

```bash
pacman -Q noctalia-greeter
LC_ALL=C pacman -Si noctalia-greeter | grep '^Version'
```

If the official version is outside the reviewed recipe, `--update` keeps the
repository-version package only after its installed version matches the
repository and Pacman file checks pass. This is not a native login test. It
warns that custom appearance can be missing. A version mismatch or failed
file check stops the update for investigation; it never silently labels a
remaining custom package as official fallback. A fresh
personal installation also retains the official package, skips custom greeter
provisioning, disables automatic greeter sync and records the fallback. Do not freeze or
blindly downgrade the greeter. Do not restart greetd from an active session.

Routine updates skip rebuilding a current custom greeter only if its root-owned
build fingerprint and package integrity match. A missing fingerprint triggers
one verified rebuild. See [installation maintenance](INSTALLATION.md#personal-greeter-package-maintenance)
for dependency tracking and its conservative fallback. To force a verified
rebuild for troubleshooting, run `archcrafted-update --rebuild-greeter`
from a trusted source. Never remove the installed greeter to force a rebuild.
A change to the fingerprinted greeter module, including the AC-07 update,
causes one recheck/rebuild when the reviewed base is still supported.

### Greeter recovery from a local TTY

**Do not log out or reboot after a failed greeter update until you have
verified a recovery route.** The updater does not restart greetd, change PAM,
rewrite appearance settings, or attempt a downgrade after a failed build or
package transaction. A package surviving an isolated build failure may still
be incompatible with libraries from the completed system upgrade.

1. Save work; switch to a local text console (usually Ctrl+Alt+F2 or F3).
   Check you can log in as your ordinary user and authenticate for sudo.
   If graphical login is already broken and no console is reachable, use
   your bootloader's one-time kernel command-line editor to append
   `systemd.unit=multi-user.target`, or verified recovery media.
2. Check the update record and system state without changing packages:

   ```bash
   archcrafted-update --status
   pacman -Q noctalia-greeter greetd
   LC_ALL=C pacman -Si noctalia-greeter
   sudo pacman -Qkk -- noctalia-greeter
   systemctl is-enabled greetd.service
   systemctl get-default
   sudo journalctl -b -u greetd.service --no-pager -n 100
   sudo pacman -Dk
   ```

   The last recorded `greeter-stage.txt` checkpoint (not a live test) means:

   | Checkpoint | Interpretation |
   | --- | --- |
   | checking | Repository/version, fingerprint or fallback checks underway or failed |
   | build-dependencies | Build-tool transaction underway or failed |
   | isolated-build | Build/artifact preparation; custom package write not yet attempted |
   | package-install | Custom Pacman replacement underway or failed; no rollback assumed |
   | package-verify | Custom write returned successfully; subsequent verification pending or failed |
   | official-fallback | Repository-version package matched and file check passed |
   | custom-unchanged / custom-rebuilt | Reviewed custom package passed the relevant checks |

   Review the journal and `/var/log/pacman.log`. Confirm all package
   managers have finished; do not remove database locks or run a competing
   transaction. If database consistency or a package write failed, resolve
   that first. Do not use unsupported partial upgrades, dependency bypasses,
   --overwrite, or disabled signature checks.
3. If the system is otherwise consistent and you intentionally want to
   recover the distribution's greeter rather than retry the custom build,
   use a local TTY after saving/logging out of any graphical sessions. With
   normal Arch signature verification enabled and current official mirror
   metadata, review this interactive full upgrade/reinstall:

   ```bash
   sudo pacman -Syu noctalia-greeter
   ```

   Check the repository and target version at the prompt. An explicit
   replacement of custom `1.7.3-1.2` with official `1.7.3-1` is a lower
   packaging release of the **same upstream version**, not a reason to
   install an old upstream version. Accept only the current reviewed
   official target with compatible dependencies; never select a stale
   upstream package to preserve cosmetics. If uncertain, cancel and use
   the verified snapshot/recovery route. This manual transaction is not an
   ArchCrafted update record; the previous record remains historical.
4. Recheck the package, `/etc/greetd/config.toml`, and any .pacnew or
   .pacsave files. The normal configuration uses
   `/usr/bin/noctalia-greeter-session`, owned by the greeter package, and
   the greeter service account. Verify the executable and account:

   ```bash
   test -x /usr/bin/noctalia-greeter-session
   pacman -Qo /usr/bin/noctalia-greeter-session
   getent passwd greeter
   ```

   Preserve greeter preferences in `/var/lib/noctalia-greeter`; compare
   with the upstream documentation if a newer version rejects a custom
   setting. Do not delete the state or replace PAM files wholesale. Only
   from a local TTY with **no active graphical session**, start greetd if
   stopped (restart only if already running and no session is active):

   ```bash
   sudo systemctl start greetd.service
   ```

   Verify login, logout, lock/unlock, Polkit and keyring behavior. If
   appearance sync is incompatible, switch off Noctalia's Auto-Sync Greeter
   setting. Check the installed CLI's help and, when supported, inspect
   and optionally revoke only your managed appearance authorization:

   ```bash
   sudo noctalia-greeter passwordless-sync status "$USER"
   sudo noctalia-greeter passwordless-sync disable "$USER"
   ```

   The second command is an optional change, not required for checking.
   Do not relax PAM, general sudo, or Polkit policy. Re-enable this narrow
   rule only after verifying the packaged constrained sync helper; see
   [upstream authorization](https://docs.noctalia.dev/greeter/sync/#authorization).
   Restore a verified snapshot or use recovery media if login remains broken.

References: [Arch system maintenance](https://wiki.archlinux.org/title/System_maintenance),
[systemd targets](https://wiki.archlinux.org/title/Systemd),
[Noctalia greeter troubleshooting](https://docs.noctalia.dev/greeter/troubleshooting/).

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

- **Strata:** use Settings > Updates for signed stable in-app updates. Review the release; verify file browsing, default applications and file chooser integration. Record the version. Fresh installation uses an exact reviewed signed release lock, refreshed deliberately after testing. Existing Strata installations are not downgraded to the pin. See [Strata](STRATA.md) for the review and recovery procedure.
- **LazyVim:** back up the local `~/.config/nvim/lazy-lock.json` (if present) and plugin settings. Review [LazyVim](https://www.lazyvim.org/) changes and update plugins from `:Lazy`; use `:Lazy update` when ready. If needed, restore the saved lockfile and use `:Lazy restore`. Check `:checkhealth` and your Markdown, Typst and RevealJS templates. The pinned starter is separate from installed plugins; do not reinstall the starter on an existing editor. Review `sources/lazyvim-starter.commit` for new installs separately. The reviewed `sources/lazyvim-lock.json` is required for fresh installs and is separate from the live editor lock; see [LazyVim lock maintenance](LAZYVIM.md). Native lock acceptance and full external tool reproducibility still need testing.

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
Preview the tracked profile before applying to an existing PC. Log out to a
local TTY for the actual apply:

```bash
bash scripts/apply-desktop.sh
bash scripts/apply-desktop.sh --apply
```

For shortcuts alone, review the diff between the tracked and live keybindings,
back up the live file, copy the intended file and run `hyprctl reload` in the
graphical session. Do not overwrite unrelated machine-specific settings.
Keep the text defaults and 160 expanded keybindings covered by their tests.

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
bash tests/check.sh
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
