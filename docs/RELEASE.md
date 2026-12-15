# ArchCrafted v0.7.0 release readiness

The v0.7.0-dev version prepares the next release without claiming stable
acceptance. This review is based on the committed snapshot supplied by the
maintainer (4f6020526b2e7903a51f6b1c2c9e27f0c08fabd7) and the reported native
installation results. It does not validate other commits or Git history.

## Evidence to date

| Area | Result |
| --- | --- |
| Fresh personal install | Maintainer reports working installation on physical hardware. |
| Live firewall | Maintainer supplied native syntax check, post-reboot input/forward drop and output accept, and NetworkManager Requires/After nftables. LocalSend transfers reported working. Final revision boot and peer tests still required. |
| Initial native smoke tests | 39 passed, 1 false-positive nftables activity check; corrected helper present in supplied snapshot. Exact final native test summary not supplied. |
| Capture | Full capture preview reported no changes after matching effective Noctalia template selection. |
| Apply | Working modular desktop deployment reported on test system; backup ID observed. Final reapply/first-login equivalence not independently established. |
| Local automated tests | Run the fixture suites below against the final checkout; not a substitute for native tests. |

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
