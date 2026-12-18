# ArchCrafted v0.8.0-rc.1 release readiness

The current version is the first release candidate, not a stable release. No stable tag or public
support promise is implied. Use [Start here](START-HERE.md) for normal
installation and [Package maintenance](PACKAGE-MAINTENANCE.md) for future
package and greeter changes.

## What is supported?

**Target, not a certification:** x86_64 Arch Linux with the standard `linux`
kernel, standard XDG user directories, local installation from a TTY,
NetworkManager, Hyprland and Noctalia. Both vanilla and the explicitly
selected personal profile are maintained. The installer does not partition
disks, configure Secure Boot or provide a full OS rollback system.

- First prove the candidate on the test PC/VM. For personal daily use, scope
  acceptance to the actual machine, apps, networking, displays and power
  behavior you rely on. Record explicitly what you did not test.
- A tested laptop or VM does not certify all GPUs, docks, multi-monitor
  layouts or arbitrary kernels. NVIDIA, hybrid graphics and physical
  peripherals need their own native evidence. External-monitor testing has
  been deferred; it is not a PASS.
- Detached release archives, plugin locks and standard paths improve
  repeatability, but rolling Arch package dependencies and external tools
  are not byte-for-byte reproducible.
- No unattended privileged updates or automatic OS rollback are provided.
  A known-good revision and a tested independent backup are essential.

A **private development test** is not a public release. The currently
public repository also needs its rights/history reviewed promptly. Keep
the stable signing guard and do not publish additional release assets
until the relevant gates below are approved.

## Evidence to date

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
The historical Phase 5 evidence predates fresh-install defaults. Current fresh
installs seed Arch Updater, World Clock and Keybind Cheatsheet and enable the
repository timer; existing installs retain manual opt-in. Repeat acceptance of
these defaults on the exact release candidate. See [daily-driver operations](DAILY-DRIVER.md)
and the [source audit](AUDIT.md).

## Production-readiness audit evidence (December 18, 2026)

The maintainer reported on the AC-13 development working tree (not the final
committed AC-14 candidate):

- Main source suite: **77 checks passed**.
- Doctor: 25 PASS, 2 WARN, 0 FAIL, 4 UNKNOWN. The failed repository-check
  unit was associated with temporary DNS resolution failure; a manual
  repository check then succeeded. Final post-update/reboot health not yet
  recorded.
- LocalSend saved policy enabled and managed live table matched; packet,
  interface and VPN behavior still need separate native evidence.
- Strata 1.4.0: verified upstream signature, exact archive size/hash and
  SOURCE_COMMIT; installed executable matched the reviewed archive.
  Independent signing-key provenance, fresh install, native updater and
  recovery still need review.
- External monitor testing is deferred.

These are partial observed results. Do not copy them into a later release
record as if that exact commit and hardware passed.

## Beginner release workflow

1. Keep the working main PC unchanged; perform experiments on a backed-up test
   PC or disposable VM.
2. Commit reviewed changes on a local named branch and run the local checks
   below. If using public GitHub, complete the rights/privacy review before
   publishing the branch. Use private CI if appropriate.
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
6. Once publication rights and privacy have been resolved for the destination,
   review the final diff, push the branch, open a pull request to `main` and
   confirm [GitHub Actions](https://github.com/shubhamdutta26/ArchCrafted/actions)
   for that exact commit. Merge only after checks and the agreed scope pass.
   Verify CI again on the merged commit.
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
`v` prefix; Git tags do. Update `VERSION`, the changelog heading, current
README status and the `docs/RELEASE.md` title together. Verify `bash install.sh --version` and CI.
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

Use this as the authoritative release checklist (not an automatic
certification). Copy it into your private test record, mark a box only when
you have observed the requirement on the intended candidate, and keep
unavailable tests pending. No destructive testing on the main PC.

| Gate | Do this / record |
| --- | --- |
| [ ] Source tests | Run `bash tests/check.sh` with all CI tools, review skips, commit the intended files and confirm GitHub Actions for that exact commit. |
| [ ] Clean install | On a clean test VM/PC install vanilla and personal separately; record exit status, prompt count, greeter mode, first login and second boot. [Acceptance steps](ACCEPTANCE.md). |
| [ ] Daily use | Doctor before/after, no unexpected failed services or Hyprland errors; session authorization, keyring, lock/unlock, browser, file chooser, screenshots/clipboard, audio, VPN/NAS and actual science/writing apps. [Acceptance matrix](ACCEPTANCE.md#5-manual-desktop-acceptance-matrix). |
| [ ] Hardware | Test the actual supported displays, hotplug, workspace allocations, wallpaper, lid and focus, suspend/resume and battery. Pending external monitors are not a pass. [Physical-hardware gates](ACCEPTANCE.md#7-physical-hardware-and-release-gates). |
| [ ] Update/recovery | On disposable systems exercise a real official/AUR upgrade, Yay abort/review, unchanged fast path, AUR audit/rebuild, concurrency/failure/retry, greeter fallback, restorable backups and boot recovery. [Updater tests](SMART-UPDATER.md#final-acceptance-checklist-test-pc). |
| [ ] Security | Check live IPv4/IPv6 firewall and LocalSend/VPN behavior, keyring/Polkit/browser sandbox, disk protection and independent restore. [Security](SECURITY.md). |
| [ ] Dependency review | Confirm LazyVim starter/plugins/tools, restore and offline use; Noctalia plugin lock retrieval, path-source activation and offline login; Strata independent key review, exact binary, fresh install and in-app updates/recovery. [LazyVim](LAZYVIM.md), [plugins](NOCTALIA-PLUGINS.md), [Strata](STRATA.md). |
| [ ] Archive lifecycle | On disposable systems verify signing with trusted keys and bootstrap, retained source for all three launchers, release-only status without Git and timer; exercise Git checkout separately. [Signed releases](INSTALLATION.md#signed-development-release-mechanism). |
| [ ] Performance | Compare like-for-like boot, idle resources, app start, suspend/resume, dock/battery behavior. Investigate unexplained regression. [Daily driver](DAILY-DRIVER.md). |
| [ ] Publication rights & privacy | Resolve all bundled images, source/notice rights, original MIT authorization and history review. [Licensing](LICENSING.md). This ALSO blocks public prerelease archives. |
| [ ] Final review | Record exact commit, VERSION, tested scope and known limitations, and verify CI on merged revision. Repeat affected native tests if source changed. |

Use the test record above for evidence. A suggested 7–14 day ordinary-use
soak on the test PC includes at least one real update, reboot and multiple
suspend/dock transitions; a quiet day cannot substitute for a missing test.
A reduced personal scope does not certify general hardware support.
The existing stable-signing guard remains in place until the maintainer
explicitly resolves all applicable release gates. No stable tag is created
by preparing or merging this documentation.

## Local verification

```bash
bash tests/check.sh
```

The test runner is shared by CI. See the
[owner handbook](START-HERE.md#your-normal-git-workflow) for one-time test tools.
`--allow-missing-tools` is not full CI evidence.

On the installed graphical desktop run `bash tests/acceptance.sh`. Review the
live firewall with `sudo nft list table inet arch_desktop`; successful service
execution is not proof that rules remain loaded. Do not reinstall over the
existing system. Test new releases on fresh snapshots or spare physical PCs with independent backups.
