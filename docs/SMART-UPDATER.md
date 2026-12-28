# Smart updater: setup, use and acceptance

ArchCrafted manages official Arch packages, selected AUR targets, additional installed AUR upgrades and the
reviewed personal Noctalia Greeter. Fresh installations enable the Noctalia Arch Updater plugin
in both profiles. It opens the same updater you can run in a terminal. Repository notifications are
independent of package updates. Nothing installs automatically in the background.
Optional [Snapper setup](SNAPSHOTS.md) uses native Pacman hooks, so snapshots
and EFI backup protection also cover direct Pacman transactions.

## Existing installation

For a working launcher, start with `archcrafted-update --plan` and use
`archcrafted-update` when ready. To bring an older copy up to date, follow
[the Git and migration steps](START-HERE.md#bring-an-older-pc-up-to-date).
The following setup is for missing launchers.

Keep a reviewed checkout at a stable path. Run as your ordinary user on a
completed ArchCrafted installation, preferably on a backed-up test PC first.
Read [Arch news](https://archlinux.org/news/) and review the checkout and AUR
recipes before approving upgrades. Do not run competing package managers.

```bash
cd ~/Projects/ArchCrafted  # adjust to your actual checkout
bash install.sh --install-updater
archcrafted-update       # installs pacman-contrib through a full upgrade if needed
```

Fresh full installations already link the launchers. If they are not on PATH,
log in again or invoke `~/.local/bin/archcrafted-update` directly. The links
point to the checkout, so moving or deleting it breaks the commands. Follow
[maintenance](MAINTENANCE.md#native-updater-commands) to relocate them safely.

| Command | Use |
| --- | --- |
| `archcrafted-update --plan` | [Preview local migrations](MIGRATIONS.md) without making changes. |
| `archcrafted-update --finish` | Review pending desktop files from a logged-out local TTY. |
| `archcrafted-update` | Full official upgrade; managed AUR and interactive additional AUR updates; conditional greeter rebuild; validate Noctalia and update official plugins in a running session. |
| `archcrafted-update --full` | Recheck all managed optional and AUR targets; retain fingerprint checks. |
| `archcrafted-update --rebuild-greeter` | Explicitly rebuild the reviewed personal greeter; not for vanilla. |
| `archcrafted-update --community-plugins` | Routine system update plus explicit opt-in to community plugin updates. |
| `archcrafted-checkupdates` | List official and AUR package version differences (including missing managed targets except Brave). |
| `archcrafted-checkupdates --official` | Official installed packages only. |
| `archcrafted-checkupdates --aur` | Managed and additional installed AUR only. |
| `archcrafted-checkrepo [--json]` | Inspect remote main, local history and published release metadata. |
| `archcrafted-checkrepo --notify` | Check repository and deliver deduplicated notices when warranted. |

Package checker: exit 0 with empty output means no results within its scope;
exit 1 means incomplete or failed. Managed AUR rows represent version differences; additional installed AUR rows
only represent newer published versions. The checker does not detect missing
optional *official* packages, greeter rebuild needs, commit-only development
package changes or Git changes. The system updater returns 2 for optional package failures or migration
warnings. Review the output for any nonzero status. Some packages may already have changed.

### Official upgrade confirmation

All update modes on either profile allow Pacman to ask for approval of the
full official upgrade and any conflicting-package removals. Review the
transaction before answering; do not accept unexpected removals. If Pacman
reports a failed or declined upgrade, the updater stops before the greeter
and AUR stages. For the personal profile, download-only preparation remains
noninteractive and retryable; the actual upgrade uses the existing repository
databases and asks for approval. Fresh installation and standalone package
installation retain their existing automation. Optional manifest package
and custom greeter transactions are unchanged.

### Yay recovery after an official upgrade

The updater verifies that Yay can start before trying other AUR packages.
A working `yay` or `yay-bin` is left alone by recovery; normal version-based
helper updates still run. If the installed helper cannot start (for example,
after a `libalpm` upgrade), recovery clones the current source `yay` recipe,
shows the PKGBUILD and requires an explicit review acknowledgement. It then
uses `makepkg --syncdeps --install --force` **without** `--needed` or
`--noconfirm` to compile against the installed libraries and reinstall even
when the version is unchanged. For a broken `yay-bin`, the source build
replaces it only through Pacman's normal conflict confirmation; there is no
preemptive removal or attempted incompatible binary reinstall. Go and other
build dependencies may be needed; review the transaction.

The updater checks package-database consistency, the installed helper name
and `yay --version`, and skips redundant self-updates after verified recovery.
If the build, installation, verification or approval fails, it stops before
continuing with AUR applications. Do not create library symlinks, downgrade
Pacman or remove the old helper before building. Retry after resolving the
error, or follow [Yay's source installation instructions](https://github.com/Jguer/yay#source)
on a fully updated system. Fresh installation still bootstraps `yay-bin`, now with explicit recipe review.
See the authorization policy below; source review is not isolation.

### Additional installed AUR packages

All update modes check installed foreign packages (outside the enabled official
repositories) after managed packages finish. Only packages with a newer
published AUR version trigger the additional interactive `yay -Sua` step;
local-only packages with no AUR record are not direct upgrade targets. If the
AUR metadata request fails, Yay checks interactively instead. Version checks
are read-only and also appear in `archcrafted-checkupdates --aur` and the widget.
Commit-only changes to development (`-git`) packages are not detected by the
version check. Pacman/Yay ignore settings still apply to the actual upgrade;
the read-only version list may show ignored updates.

The additional stage excludes managed targets, both Yay package names and
`noctalia-greeter` from its direct upgrade targets. Dependencies and conflicts
still require review: do not approve unexpected replacements or removals.
Like managed targets, the additional stage uses interactive review and
non-caching authorization. A declined or failed extra upgrade reports an
optional failure (exit 2), unless the package database is inconsistent, in
which case the updater stops with a fatal error.

### AUR authorization and review

All installation and update paths stop and reap trusted-phase sudo refresh
processes and invalidate cached authorization before any AUR transaction.
Yay uses a private configuration with `--sudoflags=-k`,
`--diffmenu --confirm` and no automatic diff-menu answers. Bootstrap and Yay
builds use a temporary makepkg configuration with `PACMAN_AUTH=(sudo -k)`;
a command invoked with sudo's `-k` flag ignores the cached timestamp and
does not update it after authentication under normal sudo policy. The
temporary configuration is removed and the timestamp is invalidated again
when the AUR transaction finishes or fails. AUR review, build output and
authentication stay on the live terminal; the updater log retains stage and
result summaries, and Pacman records package transactions in its own log.
Review the PKGBUILD, install
scripts, sources and dependency changes; decline unexpected changes.

Additional sudo prompts are expected for actual package installation and for
the final pacdiff check, even when all AUR targets are current. The updater
does not change sudoers or the user's Yay/makepkg configuration. This is not a
sandbox: AUR code still runs with access to the user's files, may persist
processes or code, and package installation can execute privileged hooks.
Existing passwordless sudo rules, separate sessions or authentication later
in the workflow can still expose privileges. Do not build untrusted recipes.

### Native package-manager progress and logs

Pacman runs directly on the interactive terminal during download preparation,
full upgrades, optional package transactions and greeter installations or
fallbacks. Its native progress bars, prompts and warnings are visible instead
of being piped through `tee`. AUR operations also keep terminal output live.
If no packages need updating, there may be little or no progress to display.

The private ArchCrafted log retains stage summaries, each Pacman command and
its exit status, plus the isolated greeter build transcript and fingerprint
diagnostics. Actual package transactions remain in Pacman's own configured
log (normally `/var/log/pacman.log`); transient download/build progress and
interactive prompts are not copied to the ArchCrafted log. Inspect terminal
output as well as both logs if an operation fails. Download-only retry and
package-write failure policies are unchanged.

### Update hygiene

All update modes fetch recent headlines and article links from the
[official Arch news RSS feed](https://archlinux.org/feeds/news/) before sudo
authorization or package transactions. The first run and any changed feed
require one explicit acknowledgement after review; an unchanged, previously
acknowledged feed does not prompt again. The newest headline is still shown.
If the fetch fails, review [Arch news](https://archlinux.org/news/) manually
and explicitly choose whether to continue. Declining stops before package
changes; a failed fetch is never cached as reviewed. The feed covers recent
news only, so check older announcements after extended gaps between updates.
The acknowledgement is private per user, not a guarantee that manual steps
were completed; it is separate from AUR recipe approval.

After official, greeter and AUR operations complete, including reported
optional AUR failures, `sudo pacdiff -o --nocolor` lists pending .pacnew,
.pacsave and .pacorig files. It never merges files. If the scan fails, the
updater warns and preserves the package-update result. Consult
[maintenance](MAINTENANCE.md) to reconcile configuration changes manually.

### Noctalia maintenance after updates

After Pacman, AUR and the read-only pacdiff scan, the updater runs
`noctalia config validate` as the normal desktop user even from a TTY. This
validates the merged effective configuration without changing it. Diagnostics
are logged. Validation errors skip plugin updates; fix the configuration and
validate again. Plugin IPC is used only when a Wayland session is present and
Noctalia answers its status request. After clearing cached sudo authorization,
routine updates request official source updates and let Noctalia hot-reload
compatible enabled plugins. Community sources are opt-in per run:

```bash
archcrafted-update --community-plugins
```

This is a routine full system update, not a separate plugin-only operation.
The launcher accepts only one update option. To update just the plugins,
review their changes and run these commands in a graphical terminal without sudo:

```bash
noctalia config validate
noctalia msg plugins update official
noctalia msg plugins update community
```

Validation and IPC timeouts/failures are warnings, not package failures.
Noctalia itself checks the running shell's plugin API compatibility; a
successful update request does not guarantee that every plugin was upgraded.
If a new shell package was installed, log out/in or reboot when convenient
and rerun plugin updates if needed. The updater never kills or restarts
Noctalia. Background updates remain disabled for fresh profiles; existing
user preferences are not overwritten. Plugins under the home directory are
separate from Pacman transactions and root snapshots; back up user state
separately. See [Noctalia plugin documentation](https://docs.noctalia.dev/noctalia/plugins/).

Native acceptance: from a graphical terminal run a normal update and check
validation and official source status; verify community is unchanged. Run the
opt-in mode and confirm the selected community widgets still work. Separately
run from a local TTY and confirm plugin IPC is skipped. Do not introduce an
invalid live config just to test the failure path; offline fixtures cover that.

### Suspend protection during updates

All updater modes, including direct `bash install.sh --update` and the
Noctalia widget, acquire an `idle:sleep` block inhibitor through the existing
systemd-logind service before running the update workflow. If the inhibitor
cannot be acquired, the update stops rather than proceeding unprotected.
The lock is released when the inhibited command ends, including a nonzero exit.
No new package, daemon, privilege rule or desktop preference is required.
Read-only checks, help, installation and other maintenance actions are not
inhibited.

The inhibitor is intended to prevent automatic suspend through logind. It does
not disable the lock screen or display blanking, and does not block shutdown,
forced sleep, low-level lid-switch handling that ignores inhibitors, or power
loss. Keep the laptop open/on reliable power and do not manually suspend or
reboot during an update. See [systemd-inhibit(1)](https://www.freedesktop.org/software/systemd/man/latest/systemd-inhibit.html).

**Safe native acceptance test (no package changes):**

1. Save open work, confirm no update is running, connect AC power, and make sure
   Noctalia caffeine and unrelated sleep inhibitors are off. In Noctalia's Idle
   settings, temporarily set the suspend behavior timeout to 60 seconds (or the
   shortest available value). Record the original setting first; the tracked
   personal profile uses 900 seconds. With no inhibitor, confirm the test PC
   really suspends after that timeout, then wake and unlock it.
2. In a terminal run the same inhibitor used by the updater, with a harmless
   command instead of a package transaction:

   ```bash
   systemd-inhibit --what=idle:sleep --mode=block \
       --who=ArchCrafted --why='ArchCrafted update' sleep 180
   ```

3. While the sleep command runs, check from a second terminal:

   ```bash
   systemd-inhibit --list --no-pager
   ```

   Confirm `ArchCrafted`, `idle:sleep`, `ArchCrafted update`, and `block` are
   listed together. Leave the computer untouched for longer than the configured
   suspend timeout but less than 180 seconds. The display may lock or turn off,
   but the machine must remain awake. Wake the display, not the computer, and
   inspect `journalctl -b -u systemd-suspend.service --no-pager` for any suspend
   during the test interval.
4. Let the dummy command finish (or interrupt only that dummy with Ctrl+C).
   Confirm the ArchCrafted entry is gone, and confirm idle suspend works again
   after fresh user activity and another idle interval. Restore the original
   Noctalia timeout even if any check fails.
5. On the next planned real update, confirm the same lock appears for the
   whole update and disappears afterward. Do not deliberately interrupt a
   package transaction to test failure handling.

If the desktop still suspends with the lock held, do not mark native acceptance
as passed. Investigate the installed Noctalia/logind versions and sleep path
before relying on unattended updates. Offline tests verify routing, arguments,
failure behavior and status propagation with a mock inhibitor; they do not
exercise real logind or Noctalia.

### Greeter behavior

The first update without a trusted fingerprint builds the custom greeter;
installing `pacman-contrib` can change the dependency fingerprint method and
trigger another one-time rebuild. A subsequent unchanged run should report
`Reviewed personal greeter ... is current; skipping rebuild.` The fingerprint
is root-owned at `/var/lib/archcrafted-greeter.fingerprint` (mode 0600).
The first update from v2 rebuilds once to establish the v3 record.
Changes to reviewed sources, compiled inputs or installed executables
trigger rebuilding, as do failed integrity or runtime linkage checks.
Routine runtime package updates alone no longer trigger compilation.
See [installation](INSTALLATION.md) for linkage check limits. An incomplete
`pactree` inventory cannot authorize a skip. Unreviewed
upstream greeter versions retain the official fallback; do not downgrade or
bypass the guard to keep appearance features. Ordinary integer Arch package
release bumps of the reviewed upstream tag are supported (e.g. 1.7.3-2
produces 1.7.3-2.2). Only the isolated recipe copy's pkgrel changes; the
fingerprint and artifact verification use the derived pair. Epoch and
fractional-release changes require manual review, as do new upstream tags. See [package maintenance](PACKAGE-MAINTENANCE.md).

If a reviewed build fails before installing the custom package, the updater
reinstalls and verifies the matching official greeter using the existing
repository databases, warns about lost custom features and continues the AUR
updates. A subsequent update retries the custom build. If package writes or
fallback verification fail, it stops rather than reporting success. If the
graphical login is unavailable, press Ctrl+Alt+F2, log in and use
`sudo pacman -S noctalia-greeter` after confirming a consistent completed
official upgrade. See [manual recovery](INSTALLATION.md#personal-greeter-package-maintenance).

## Noctalia widget on fresh installations

A full fresh install stages Noctalia's native plugin configuration before first
login. Both profiles enable Arch Updater and World Clock and place Weather,
World Clock and Arch Updater immediately to the right of the clock. The personal
profile also adds Tailscale and Home Assistant directly after Tray, before Network,
and keeps the clock spacer and the existing left-side widgets. The vanilla
profile retains its upstream start/end lanes and does not add personal services.
The shell fetches the selected plugins from its built-in official and community
sources on first connected login; no local plugin fork or copied credentials.
Background plugin updates remain disabled (`plugins.auto_update = "none"`).
The user-initiated system updater requests official source updates; community
revisions require an explicit opt-in or manual update after review. Initial
downloads are not pinned by ArchCrafted.
If a plugin cannot be materialized (offline or incompatible API), review the
Noctalia plugin list and retry from Settings when connected. Weather location,
World Clock timezones, Home Assistant URL/token, and Tailscale login are local
user choices. The existing personal package list supplies the Tailscale client
and jq; configure the daemon/login separately, without new privilege rules.
The repository notification timer is enabled during full setup; package checks
are every four hours, but installation is always initiated by the user.
Subsequent updates do not reapply the starter widget preferences. Personal
profile reapplication preserves bar lanes once the updater has been configured. To opt out,
remove the widgets/disable plugins in Noctalia settings and disable the timer.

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

The plugin's own official check remains in use. Its custom update command
bypasses the normal command builder, so do not use widget-only package ignores,
rollback, background update actions or optional passwordless Polkit policy.
Flatpak maintenance is separate. Do not infer full system
health from a zero widget counter. If check errors are not surfaced by your
plugin revision, use the native checker and inspect its exit status.

## Repository notifications

The repository checker uses public GitHub metadata and local Git history. It
can send local and remote commit IDs to the public compare API. It does not
fetch Git objects, merge, install release assets or verify signatures. Ahead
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
| CLI launchers from home | All three resolve to this checkout; help/status commands work. |
| Read-only checks | Official, AUR and combined commands exit 0 with consistent results when repository state is unchanged; failures return nonzero, not a successful empty list. |
| Suspend protection | Pass the harmless short-timeout inhibitor test above, then check the inhibitor during the next planned real update. |
| Routine update | After review, `time archcrafted-update`; no unexpected greeter rebuild on unchanged inputs, no redundant managed package transactions. |
| Native Pacman progress | During a naturally pending official update, observe download and installation progress in a terminal and verify the command/exit status in the private log and completed transactions in Pacman’s log. If no updates are available, leave native progress acceptance pending. |
| Widget setup | Preview is non-mutating; apply only after confirmation; run twice and verify idempotence. Existing bar layout and other settings remain intact. |
| Widget check | Refresh from UI; compare official and AUR rows with CLI. Allow for metadata changes between checks. |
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

## Restart guidance

Read the summary at the end of a package update. ArchCrafted never restarts
the computer or closes your session automatically.

| Message | What to do |
| --- | --- |
| No system restart recommended | Keep working. Reopen updated apps or sign out and back in if prompted to reload desktop components. |
| Restart recommended | Save your work and restart to use the updated system components listed in the summary. |
| Check the kernel or boot files | The running kernel's module index is missing. This can happen after a kernel upgrade. Check for errors during kernel installation and boot image generation. Stay signed in if unsure. |
| Restart status unavailable | Read the package output and run `archcrafted-doctor --system`. Doctor cannot verify that the next boot will succeed. |
| Optional desktop review | Keep your current files or [review the changes after logging out](START-HERE.md#finish-deferred-desktop-changes). |
| Update stopped | Check the last error and the [recovery steps](#package-safety-and-interrupted-updates) before restarting. |

The count compares installed names and versions before and after the run.
It includes additions and removals and excludes same-version reinstalls.
A second check compares local Pacman installation times for `linux`,
`linux-firmware` and its split packages, Intel and AMD microcode, `systemd`
and `glibc` against boot time. A previous update or reinstall can therefore
trigger a recommendation even when this run changed nothing.

This is conservative advice for the standard ArchCrafted kernel. It cannot
cover every custom kernel, driver or running service. Always read package
warnings. The log shown at the end includes routine checks and the plain
summary. Set `NO_COLOR=1` to disable summary colors in the terminal.

## Package safety and interrupted updates

Use the widget or `archcrafted-update` as usual. Close old package browser
windows before the first update. The updater refreshes the exact previous
stock browser automatically. If it reports a custom copy, compare
`~/.local/share/archcrafted/package-browser.sh` with
`scripts/archcrafted-packages.sh` and merge the safety changes before
relying on those checks. No other desktop configuration needs redeployment.

- One package operation at a time is allowed for ArchCrafted commands
  sharing the same user state directory. The installer and updater use
  `flock` on that directory. The browser takes the lock after selection.
  Browsing and read-only update checks remain available. Other users,
  manually invoked Pacman or Yay, and older browser copies are outside
  this guard. Wait for a running transaction to finish.
- A full refresh creates `upgrade-pending` in the ArchCrafted state
  directory (normally `~/.local/state/arch-desktop`). Even a cancelled
  confirmation or failed download can leave this marker. The browser
  refuses installs until a successful full official upgrade clears it.
  After a cancellation before writes, run `archcrafted-update` again.
  If power failed or package writes were interrupted, inspect
  `/var/log/pacman.log` and follow the installation recovery guide before
  retrying. The guard does not repair damaged packages or replay writes.
  Never remove Pacman's lock while a transaction may be running.
- Fresh installs still include Brave. If you remove it, updates skip it
  and the checker omits the missing browser. Reinstall the reviewed
  `brave-bin` package through the package browser to resume maintenance.
- Without a top-level `.git` entry, `archcrafted-checkrepo` compares
  VERSION with published release metadata only. JSON reports the
  relation as `archive` and unavailable Git fields as null. Release
  notifications never download or install executable code.
