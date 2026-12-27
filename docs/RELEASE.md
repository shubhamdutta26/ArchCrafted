# ArchCrafted v0.8.0-rc.1 release readiness

The current version is the first release candidate, not a stable release. No stable tag or public
support promise is implied. Use [Start here](START-HERE.md) for normal
installation and [Package maintenance](PACKAGE-MAINTENANCE.md) for future
package and greeter changes.

## Current decision

**Keep this revision as a candidate.** The maintainer reported 89 passing
checks after the installation recovery work. On an existing Personal PC,
`archcrafted-doctor --system` found a completed installation with no
warnings or failures. Both boot hooks were present, but restoration was
untested. These observations predate this documentation change and have
no recorded final commit ID here. Repeat checks on the revision you plan
to ship. Check counts can vary with the available tools.

### Evidence still needed

| Test | Where to run it | What to record |
| --- | --- | --- |
| Source and CI | Clean checkout with all assets and [test tools](#local-verification) | Commit ID, workflow result and every skip. Investigate missing coverage. |
| Fresh install | Separate clean vanilla and Personal VM snapshots | Exit code, prompts, greeter mode, first login and second reboot. Confirm the desktop works without manual repairs. |
| Upgrade | Backed-up older installation with a local edit | Record old and new revisions. Review `archcrafted-update --plan`, run the update, finish deferred files after logout and confirm the edit survived. |
| Recovery | Disposable VM or spare disk | Test an interruption outside a package write. Confirm the record and log, restore the clean snapshot and verify boot. Test a real file restore and the [supported boot recovery procedure](SNAPSHOTS.md) separately. |
| Hardware and security | Supported physical hardware | Record monitor and lid behavior, password fallback, live firewall and browser checks. Report untested devices explicitly. |
| Distribution | Maintainer review | Resolve [asset permissions and notices](LICENSING.md), including bundled wallpapers, before a public archive or tag. Verify release keys and a signed bootstrap in isolation. |

Use [the native test matrix](ACCEPTANCE.md) and the [record template](#test-record-template).
Keep the [stable checklist](#before-stable-tagging) open until the evidence
covers the candidate. Keep the signing guard in place while any item remains open.

## Historical evidence

The following are maintainer-reported results from December 15, 2026. They
are historical evidence, not a certification of the final documentation commit
or a new clean install. Record actual results for each future revision.

| Area | Result |
| --- | --- |
| Fresh personal install | Physical test PC working; two missing LazyVim fallback files were repaired manually. Installer correction subsequently passed fixtures. |
| Regression suite | 66 checks passed on Arch after audit cleanup (`6a5bcc2`); ShellCheck compatibility patch subsequently reported passing. |
| CI | ShellCheck compatibility fixed; verify the green workflow for the exact final revision before merging. |
| Native acceptance | 62 passed, 0 failed, 0 skipped before and after update on the working installation. |
| Update (`732f139`) | Official/AUR packages already current, custom greeter rebuilt with 22/22 upstream tests; one sudo prompt recorded. Substantial upgrades and new Yay bootstrap not exercised. |
| Reboot | No Hyprland config errors or failed system/user services. |
| Authentication | Polkit success and cancellation, GNOME Keyring unlocked after reboot; greetd logs confirm login keyring unlocked. |
| Recovery | Private user and root-owned system backups present; TTY login verified. Fixture rollback passed; live restoration and interrupted-install recovery pending. |
| Firewall and GUI | Maintainer reported live firewall rules, LocalSend and desktop appearance working on earlier revision; repeat final checks. |

## Smart updater acceptance evidence

Maintainer-reported results on December 16, 2026, from the staged updater
branch (not certification of the final revision):

| Area | Result |
| --- | --- |
| Phase 1 | 67 source checks passed; fingerprint mode 0600/root; unchanged update skipped build in 8.76 s. |
| Phase 2 | 68 checks passed; optional official and managed AUR transactions skipped when current. |
| Phase 3 | 69 checks passed; launcher and read-only checker worked from home; initial pacman-contrib migration rebuilt greeter (22 upstream tests passed); next unchanged update 4.18 s with sudo cached. |
| Phase 4 | 70 checks passed including ShellCheck; live GitHub status and user service succeeded. Timer schedule and live notification delivery not evidenced. |
| Phase 5 | Native plugin IPC/configuration and update-button validation not yet evidenced. |

The earlier 5m40s update included a greeter rebuild and a Brave download;
these are not equivalent benchmark workloads. Re-run tests on the final
revision; use the [smart updater acceptance checklist](SMART-UPDATER.md#final-acceptance-checklist-test-pc).
Both fresh profiles now enable the [Arch Updater widget](SMART-UPDATER.md#noctalia-widget-on-fresh-installations).
Verify the widget opens the expected interactive updater and the timer
delivers a repository notice when a change is available. On an existing PC,
[adding the widget](SMART-UPDATER.md#existing-installations-optional-widget-migration)
is optional. Confirm updates preserve the user's existing choices.

## Beginner release workflow

1. Keep the working main PC unchanged; perform experiments on a backed-up test
   PC or disposable VM.
2. Commit reviewed changes on a named branch. Run the local checks below and
   confirm [GitHub Actions](https://github.com/shubhamdutta26/ArchCrafted/actions)
   is green for that exact commit.
3. Test live restoration and interrupted-install recovery on disposable systems.
   Record actual results, not just the presence of backup folders.
4. Perform the final fresh personal installation from the selected commit.
   Confirm the first-login LazyVim fallback and fresh Yay bootstrap without
   manual repair, actual password prompt count, greeter mode, theme handoff,
   ProtonVPN, keyring, Polkit, firewall, shortcuts and application launches.
   Reboot again. Use the full [acceptance matrix](ACCEPTANCE.md).
5. Review documentation, licensing, Git history and third-party assets. Define
   the hardware/support scope explicitly. A personal tested revision is not a
   general stable distribution release.
6. Review the final diff and open a pull request to `main`; merge only after
   checks and the agreed scope pass. Verify CI again on the merged commit.
   If code changed, repeat the affected native tests.
7. Record the tested commit. The `VERSION` file uses `0.8.0-rc.1` (the Git tag
   would be `v0.8.0-rc.1`). Use `0.8.0-rc.2` if a published candidate needs
   changes; never move or replace a published tag. Keep the stable-signing
   guard until all stable gates below are resolved. Before publishing any
   archive or tag publicly, complete [licensing and asset review](LICENSING.md).
   See [Maintenance](MAINTENANCE.md#8-test-and-publish-a-new-revision) for signing.
   Never publish signing secrets.

### Version numbers

Use a SemVer-inspired convention: `0.8.0-rc.1` is a candidate, `0.8.0`
is the eventual final release, `0.8.1` a bug-fix revision, and `0.9.0` a
new feature revision. Major zero denotes ongoing development; a `1.0.0`
release needs a defined compatibility contract. The `VERSION` file has no
`v` prefix; Git tags do. Update `VERSION`, the changelog heading and current
README status together. Verify `bash install.sh --version` and CI.
Ordinary upstream package upgrades do not require changing ArchCrafted's
version. A changed recipe, configuration or installer may warrant a new
ArchCrafted revision. Package versions are independent of this version.

For your own future installs, cloning and checking out an explicitly reviewed
commit is sufficient; a signed public release is a separate process.

### Test record template

Copy this to a private note for every clean install or important update. Share
only redacted results. Do not commit raw logs or machine identifiers.

```text
Date:
Git commit / version:
Test hardware or VM / kernel:
Profile: personal or vanilla
Install or update exit status:
Number of sudo prompts:
Greeter mode and package version:
Regression and CI results:
Acceptance passed / failed / skipped:
First login, theme, VPN, keyring, Polkit:
Second boot, service/config errors:
Firewall, sandbox and manual GUI tests:
Recovery/restore tested:
Known limitations and follow-up:
```

## Before stable tagging

- [ ] On the final revision, run every local test suite and confirm GitHub CI.
- [ ] Record post-reboot acceptance for a clean vanilla and clean personal installation; verify screenshot shortcuts, actual PNG output and desktop appearance.
- [ ] Exercise native rollback, failure/snapshot recovery and repeat profile application; confirm effective settings after first login.
- [ ] Verify hardware and security checks for the supported scope, including live IPv4/IPv6 firewall tests and browser sandbox behavior.
- [ ] Test the update path and review the current Brave recipe; review and lock LazyVim bootstrap/plugins/tools and Strata versions as required by the existing acceptance policy.
- [ ] Define supported hardware and reproducibility scope. The rolling Arch repositories are not pinned to identical versions.
- [ ] Resolve [third-party licensing and asset provenance](LICENSING.md), verify copyright-holder authorization, review Git history for private data and establish release trust. This gate also applies to public prerelease archives.
- [ ] Test signing and bootstrap with trusted keys; maintainers must explicitly approve any reduced acceptance scope.

See [native acceptance](ACCEPTANCE.md) and [installation and recovery](INSTALLATION.md).
The existing stable-signing guard must remain in place until these gates are
resolved; no stable tag or release is implied by preparing this version.

## Local verification

Use a clean clone including the wallpaper files. Run each command separately
from the project root and stop on a failure. Compare the commands with
[GitHub Actions](../.github/workflows/ci.yml). The main suite runs the
documentation check, but the additional suites below remain separate.
Check for skipped tools before recording a pass.

```bash
git status --short --branch
git rev-parse HEAD
bash install.sh --version
for tool in shellcheck lua luac git gpg gpgv stow python3; do
    command -v "$tool" || printf 'Missing test tool: %s\n' "$tool"
done
```

Use the CI environment for consistent tool names and Lua 5.4. The release
layout tests skip when Git, GnuPG or `gpgv` is unavailable. The offline
tests use temporary keys. They do not establish trust in a real release key.

```bash
bash tests/run.sh
bash tests/test-desktop-profile.sh
bash tests/test-desktop-capture.sh
python3 tests/test-desktop-apply.py
python3 tests/test-git-setup.py
python3 tests/test-personal-fonts.py
python3 tests/test-release-layout.py
bash tests/test-r-system-dependencies.sh
git diff --check
git diff --cached --check
```

On the installed graphical desktop run `bash tests/acceptance.sh`. Review the
live firewall with `sudo nft list table inet arch_desktop`; successful service
execution is not proof that rules remain loaded. Do not reinstall over the
existing system. Test new releases on fresh snapshots or spare physical PCs with independent backups.
