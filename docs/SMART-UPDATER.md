# Smart updater: setup, use and acceptance

ArchCrafted manages official Arch packages, selected AUR targets and the
reviewed personal Noctalia Greeter. The optional Noctalia Arch Updater plugin
is a front end, not a separate package manager. Repository notifications are
independent of package updates. Nothing installs automatically in the background.

## Existing installation

Keep a reviewed checkout at a stable path. Run as your ordinary user on a
completed ArchCrafted installation, preferably on a backed-up test PC first.
Read [Arch news](https://archlinux.org/news/) and review the checkout and AUR
recipes before approving upgrades. Changed or uncertain managed AUR targets
request all downloaded recipe diffs and an interactive confirmation; current
installed versions still skip unnecessary Yay invocations. Decline unexpected
or missing review output. See [AUR maintenance](MAINTENANCE.md#2-aur-applications-and-yay).
Do not run competing package managers.

```bash
cd ~/Projects/ArchCrafted  # adjust to your actual checkout
bash install.sh --install-updater
archcrafted-update       # installs pacman-contrib through a full upgrade if needed
```

Fresh full installations already link the launchers. If they are not on PATH,
log in again or invoke `~/.local/bin/archcrafted-update` directly. The links
point to the checkout or to the retained signed-bootstrap source under
`~/.local/share/archcrafted/releases/<tag>`, so moving or deleting that tree
breaks the commands. Follow [maintenance](MAINTENANCE.md#native-updater-commands)
to relocate them safely; the combined installer is not a source-upgrade tool.

| Command | Use |
| --- | --- |
| `archcrafted-update` | Full official upgrade; optimized managed AUR updates; conditional greeter rebuild. |
| `archcrafted-update --status` | Read the latest update result and stage journal without running packages or sudo. |
| `archcrafted-update --full` | Recheck all managed optional and AUR targets; retain fingerprint checks. |
| `archcrafted-update --rebuild-aur PACKAGE` | Full upgrade and explicitly rebuild/reinstall one installed managed AUR target. |
| `archcrafted-update --rebuild-greeter` | Explicitly rebuild the reviewed personal greeter; not for vanilla. |
| `archcrafted-checkupdates` | List official installed and managed AUR package version differences. |
| `archcrafted-checkupdates --official` | Official installed packages only. |
| `archcrafted-checkupdates --aur` | Managed AUR version differences only (widget format). |
| `archcrafted-checkupdates --audit` | Read-only human-readable version/file audit and unmanaged foreign inventory. |
| `archcrafted-checkrepo [--json]` | Inspect remote main and local history for a Git checkout, or published release metadata only for a signed-bootstrap archive. |
| `archcrafted-checkrepo --notify` | Check repository and deliver deduplicated notices when warranted. |

Package checker: exit 0 with empty output means no results within its scope;
exit 1 means incomplete or failed. AUR rows represent version differences,
not necessarily newer versions. The checker does not detect missing optional
*official* packages, all unmanaged AUR packages, greeter rebuild needs or Git
changes. The widget's count is **official installed package version updates and managed AUR version differences**, not comprehensive integrity or ABI status.
Use the separate `--audit` to inspect managed file metadata and local foreign packages; never use it as the widget check command. See [AUR audit and selected rebuild](MAINTENANCE.md#read-only-aur-audit-and-selected-rebuild).
The system updater uses exit 2 for optional package failures; any
nonzero status requires review. Some packages may already have changed.
An advisory lock rejects concurrent ArchCrafted package workflows sharing
the same private state directory; do not run raw Pacman or Yay concurrently.
The updater writes a unique private stage journal, before/after inventory,
configuration and reboot diagnostics. Use `archcrafted-update --status` to
inspect it. After a failed or interrupted update, the next update requires
typing `retry` after review. See [update records and recovery](MAINTENANCE.md#update-records-and-recovery).

### Brave policy warnings

Brave package updates proceed independently of managed policy drift.
`archcrafted-update --status` includes the last recorded policy comparison.
A warning does not itself imply a failed package update or change any policy.
See [explicit policy maintenance](MAINTENANCE.md#brave-managed-policy-check-and-explicit-migration).
A required Brave package failure remains fatal.

### Greeter behavior

Official fallback requires a matching installed repository version and
successful package file checks; it does not prove graphical login.
`archcrafted-update --status` reports the last greeter checkpoint. A build or
package failure stays fatal and requires [TTY recovery review](MAINTENANCE.md#greeter-recovery-from-a-local-tty)
before logout/reboot. The updater does not automatically restart greetd,
downgrade, or overwrite appearance settings.


The first update without a trusted fingerprint builds the custom greeter;
installing `pacman-contrib` can change the dependency fingerprint method and
trigger another one-time rebuild. A subsequent unchanged run should report
`Reviewed personal greeter ... is current; skipping rebuild.` The fingerprint
is root-owned at `/var/lib/archcrafted-greeter.fingerprint` (mode 0600).
Changes to reviewed build inputs, tracked dependency versions, installed
executables or failed integrity checks can trigger rebuilding. Without
`pactree`, all installed versions are conservatively tracked. Unreviewed
upstream greeter versions retain the official fallback; do not downgrade or
bypass the guard to keep appearance features. See [package maintenance](PACKAGE-MAINTENANCE.md).

## Noctalia widget on fresh installations

A full fresh install uses a reviewed local Noctalia plugin source when the
release contains a compatible lock. Both profiles then enable Arch Updater,
World Clock and Keybind Cheatsheet. Weather remains a native widget. Tailscale is an opt-in personal integration; Home Assistant 2.1.0 is held
from fresh installs pending a credential-safe revision.
Without the lock, or if staging fails, the fresh desktop retains a built-in
bar and the terminal updater. Automatic plugin updates and moving sources
are disabled in the fresh default. See [plugin maintenance](NOCTALIA-PLUGINS.md)
for capture, intentional updates, recovery, and acceptance.
The repository notification timer is enabled during full setup; package checks
are every four hours, but installation is always initiated by the user.
Subsequent updates do not reapply starter widget preferences.

## Existing installations: optional widget migration

Enable the community plugin `yuuto/arch-updater` and add its widget to the
bar in Noctalia v5. The automatic helper uses the v5.7+ quoted-path IPC
interface. Preview, then apply in a normal graphical terminal:

```bash
cd ~/Projects/ArchCrafted
python3 scripts/configure-updater-widget.py
bash install.sh --configure-updater-widget
```

Clear configured and panel-managed ignored packages first. Review the printed
previous values and consent only if the list is empty. Save those previous
values privately for rollback. The helper changes only these plugin settings;
if unsupported, configure the plugin UI manually:

| Setting | Value |
| --- | --- |
| AUR helper | Custom |
| Custom AUR check command | `"$HOME/.local/bin/archcrafted-checkupdates" --aur` |
| Custom update command (advanced) | `"$HOME/.local/bin/archcrafted-update"` |
| Update mode | In a terminal window |
| Auto-check interval | 4 hours |
| Notify when updates are found | On |
| Include Flatpak | Off |
| Ignore packages after rollback | Off |
| Config review / automatic removal of identical config files | Off |
| Hide Polkit hint | On |
| Show download size | Off |

The plugin's own official check remains in use. Its custom update command
bypasses the normal command builder, so do not use widget-only package ignores,
rollback, background update actions or the optional Polkit authorization-cache rule.
These settings reduce routine work and accidental use; they do not remove those
upstream actions or sandbox the code. Review .pacnew files with native pacdiff
in a terminal instead. The extra download-size query is disabled because it
uses the locally available sync database and can give a stale estimate.
Flatpak and unmanaged AUR maintenance are separate. Do not infer full system
health from a zero widget counter. If check errors are not surfaced by your
plugin revision, use the native checker and inspect its exit status.

## Repository notifications

The repository checker uses public GitHub metadata and local Git history. It
can send local and remote commit IDs to the public compare API. For a
signed-bootstrap source, the local OWNER/REPO and tag marker selects a
release-only check; no Git calls, branch status or commit comparison are
performed. It does not fetch Git objects, merge, install release assets or verify signatures. Ahead
is normal on a development branch; divergence and unknown history require
manual review. A newer published release is informational, not authorization
to install. The widget's package count does not include repository notices.

```bash
archcrafted-checkrepo
archcrafted-checkrepo --json
systemctl --user daemon-reload
systemctl --user enable --now archcrafted-repository-check.timer
systemctl --user start archcrafted-repository-check.service
systemctl --user list-timers --all archcrafted-repository-check.timer
journalctl --user -u archcrafted-repository-check.service -n 30 --no-pager
```

The timer is enabled on new full installations and remains opt-in for existing
installations migrated with `--install-updater`. It checks on user-manager startup and every four hours with
random delay, and requires a working graphical notification daemon for desktop
notices. No notice is expected when there is nothing new. Check ordinary
notification delivery with `notify-send "ArchCrafted" "Notification test"`
(if installed). That tests the desktop, not upstream event detection. The
repository test fixtures exercise new-event and duplicate suppression without
fabricating GitHub releases or changing live notification state.

## Final acceptance checklist (test PC)

Use the exact candidate revision and record results in a private note. Run
source tests from its checkout (ShellCheck, Stow, Lua and GnuPG available):

```bash
git diff --check
bash tests/run.sh
bash tests/test-desktop-profile.sh
bash tests/test-desktop-capture.sh
python3 tests/test-desktop-apply.py
python3 tests/test-git-setup.py
python3 tests/test-personal-fonts.py
python3 tests/test-release-layout.py
bash tests/test-r-system-dependencies.sh
```

Then verify in the installed graphical session:

| Check | Pass condition |
| --- | --- |
| CLI launchers from home | All three resolve to the retained source (checkout or versioned archive); help/status commands work after temporary downloads have been deleted. |
| Read-only checks | Official, AUR and combined commands exit 0 with consistent results when repository state is unchanged; failures return nonzero, not a successful empty list. |
| Routine update | After review, `sudo -v; time archcrafted-update`; no unexpected greeter rebuild on unchanged inputs, no redundant managed package transactions. |
| AUR audit/reinstall | Run `archcrafted-checkupdates --audit` and compare unmanaged names with `pacman -Qm`. Verify missing metadata is unknown, not current, and local checks still run. On a backed-up test PC, explicitly rebuild/reinstall one installed managed package with `archcrafted-update --rebuild-aur PACKAGE`; review recipes, launch the app and repeat the audit. Other unchanged targets should still skip. |
| Widget setup | Preview is non-mutating; apply only after confirmation; run twice and verify idempotence. Existing bar layout and other settings remain intact. |
| Widget check | Refresh from UI; compare official and managed AUR rows with CLI. Allow for metadata changes between checks. |
| Widget update | With a real pending managed update, click Update, verify ArchCrafted output in an interactive terminal and normal authorization. If none are available, mark this check pending; do not create an artificial downgrade. |
| Notification daemon | Desktop test appears; actual upstream notice and deduplication tested when a genuine new event occurs (fixture coverage otherwise). |
| User timer | Enabled if desired, next invocation listed, service logs successful, no automatic system writes. |
| Network failure | On a disposable VM only, disconnect networking and confirm native checkers fail nonzero; restore connection and confirm recovery. Inspect widget error presentation separately. |
| Reboot and graphical login | `bash tests/acceptance.sh`, `hyprctl configerrors`, `systemctl --failed --no-pager`, `systemctl --user --failed --no-pager`; verify greeter appearance/theme handoff, monitors, lock and app launches. |
| Disconnect integration | Restore original plugin commands/helper/settings in the UI, disable timer if desired, and verify ordinary plugin behavior. Re-enable only after review. |

For new installations and actual package failures, use the broader
[acceptance matrix](ACCEPTANCE.md). Test vanilla and personal independently.
A passed fixture suite alone is not evidence of a live widget, a successful
fresh installation, or stable public-release readiness.

## Disable or recover

Disable scheduled repository notices without deleting state:

```bash
systemctl --user disable --now archcrafted-repository-check.timer
```

If a check is currently running and you wish to stop it, use
`systemctl --user stop archcrafted-repository-check.service`. To disconnect the
widget, restore the previous values you recorded; at minimum clear both
custom commands and restore the former AUR helper and update mode. These
changes do not undo installed package updates. Do not delete a greeter
fingerprint merely to troubleshoot a slow check, or delete Pacman locks while
another transaction may be active. Use [installation recovery](INSTALLATION.md)
for failed transactions. Retain the reviewed checkout until its launchers,
widget commands and optional timer are no longer used.

Before merging, commit reviewed changes, confirm CI on that commit and record
all pending native checks. Keep stable-signing and public-release licensing
gates in [release readiness](RELEASE.md) intact.
