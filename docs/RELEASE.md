# ArchCrafted v0.7.0 release readiness

The current version is a development candidate. No stable tag or public
support promise is implied. Use [Start here](START-HERE.md) for normal
installation and [Package maintenance](PACKAGE-MAINTENANCE.md) for future
package and greeter changes.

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
7. Record the tested commit. Keep `0.7.0-dev` and the stable-signing guard until
   the stable gates below are resolved. For an optional signed development
   release, use a new unpublished matching version/tag and independently
   trusted signing key as explained in [Maintenance](MAINTENANCE.md#8-test-and-publish-a-new-revision).
   Do not reuse or replace an existing tag. Never publish signing secrets.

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
- [ ] Review public distribution licensing, Git history for private data and release trust. Public visibility alone grants no project license.
- [ ] Test signing and bootstrap with trusted keys; maintainers must explicitly approve any reduced acceptance scope.

See [native acceptance](ACCEPTANCE.md) and [installation and recovery](INSTALLATION.md).
The existing stable-signing guard must remain in place until these gates are
resolved; no stable tag or release is implied by preparing this version.

## Local verification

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
```

On the installed graphical desktop run `bash tests/acceptance.sh`. Review the
live firewall with `sudo nft list table inet arch_desktop`; successful service
execution is not proof that rules remain loaded. Do not reinstall over the
existing system. Test new releases on fresh snapshots or spare physical PCs with independent backups.
