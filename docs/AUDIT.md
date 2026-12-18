# ArchCrafted — daily-driver readiness audit

**Date:** 2026-12-17
**Audited source:** `ArchCrafted-audit.zip` (Git archive of `3fa40e5d744dd3b5fe1b78acd353633ba4fe69a5`)
**Version:** `0.8.0-rc.1`
**Decision:** Continue using the validated installation cautiously; **do not promote this source to a stable release yet.**

## 1. Executive summary

ArchCrafted has a coherent architecture: one desktop shell providing the core desktop services, explicit package lists, separated personal configuration, small shell/Python helpers, and an extensive offline regression suite. It is already considerably closer to a practical daily driver than a typical collection of dotfiles.

The next development cycle should focus on preventing broken login, incomplete updates, loss of configuration, and unreviewed third-party code execution. Do not add a new package GUI, telemetry service, duplicate shell, or large framework in this cycle.

The source audit and tests below are not a penetration test or native Arch certification. This review used the committed snapshot, not the running main PC, current Arch package databases, Git history, or upstream source trees. Not every dependency or upstream implementation was independently audited.

### Priorities

- **P0:** stable-release gate. Address or explicitly remove the affected support path before stable release.
- **P1:** high-value improvement for reliability/security and everyday maintenance.
- **P2:** scope/performance refinement; measure before changing working behavior.
- **Public release gate:** redistribution/licensing work; distinct from private daily use.

## 2. Evidence from this review

| Test | Result |
| --- | --- |
| `bash tests/run.sh` | Exit 0; 72 reported checks passed. Includes Bash syntax, fixtures, Python tests, mocked sudo/pacman, and Nord fallback via texlua. |
| `bash tests/test-desktop-profile.sh` | Exit 0; mocked lid, scaling, window animations, clipboard and 160-described-keybinding tests passed using texlua. |
| `bash tests/test-desktop-capture.sh` | Exit 0; fixture capture and privacy guards passed. |
| `python3 tests/test-desktop-apply.py` | 28 tests passed. |
| `python3 tests/test-git-setup.py` | 6 tests passed. |
| `python3 tests/test-personal-fonts.py` | 6 tests passed. |
| `python3 tests/test-release-layout.py` | Exit 0 but **all 12 tests skipped**: gpgv unavailable. This is not signature-test success. |
| `bash tests/test-r-system-dependencies.sh` | Exit 0; offline fixtures passed. |
| ShellCheck / luac | Not installed; checks skipped. |
| Targeted bootstrap lifecycle reproduction | Confirmed 3 working launcher links become 3 dangling symlinks when the temporary source tree is removed. |
| Targeted archive repository checker | Confirmed `rev-parse` fails with exit 128 outside a Git repository. |
| Targeted lid opt-out fixture | Confirmed parse-time disable runs before the normal local.lua override and the opted-out timer does not undo it. |
| Native live acceptance / performance | Not run. Requires a booted Arch system, systemd, actual compositor, network, GPU, displays and privileged operations. |

Environment: Debian 13 workspace, ordinary user, texlua available, no native desktop installation. No live packages, system services, firewall, user settings, or original ZIP were modified. Historical test results in docs/RELEASE.md are valuable but not proof for this exact commit.

## 3. What to preserve

- Keep the Noctalia bar, launcher, native lock screen, notification center and Polkit agent instead of introducing competing services.
- Preserve the separation of common install, optional personal appearance, portable dotfiles, and machine-specific local.lua.
- Keep full official package upgrades, signature policy checks and clear AUR boundaries.
- Keep the curated greeter build isolated in a transient unprivileged account with no home access, verified source hashes and version guards (`modules/greeter.sh`).
- Keep user-private logs, root-owned system backups, configuration ownership checks and atomic desktop config writes.
- Keep read-only update checks, deduplicated repository notification, conditional greeter rebuild and the existing 4-hour check interval.
- Keep consistent Nord/other theme support, square corners, Maple Mono, Bibata, synchronized wallpaper and first-login Nord fallback. Appearance should remain cohesive rather than become feature-heavy.

## 4. Findings and required actions

### AC-01 — Signed bootstrap leaves broken updater launchers (P0; reproduced)

**Evidence:** `scripts/bootstrap.sh:12-13,25` extracts to a temporary directory, invokes the installer there and removes that directory at exit. `modules/workflow.sh:80-90` invokes the updater installation; `scripts/install-updater.py:14,39,61` places three symlinks under ~/.local/bin pointing into the installer source tree. A git archive also lacks .git, yet `scripts/repository_updates.py:98-102` requires Git HEAD and status.

**Impact:** signed archive installation can succeed, then archcrafted-update, archcrafted-checkupdates, archcrafted-checkrepo and the enabled repository timer cannot work. The current tests use a harmless stub installer, so do not cover this lifecycle.

**Reproduction:** call the actual install-updater.py setup() with a temporary fake home and a copied scripts/systemd source directory. Before removal, all three links resolve; after removing source, all three are dangling. Running repository_updates.py --json in the extracted archive also returns local Git check failure.

**Fix:** choose a durable release location (e.g. a private versioned directory under XDG data, separate from the checkout path). Install or atomically promote the verified source before linking. For archives, support a release-version-only status check rather than inventing Git status; alternatively make the repository timer opt-in for actual checkouts. Do not create a fake Git repository. Preserve the current clone-based flow and reject unmanaged links. Test new and old versions, failed promotion, and removal of the download directory.

**Gate:** actual signed bootstrap produces working commands after temporary cleanup; a checkout and archive both report meaningful status and do not leave a failing timer. Until verified on native Arch, use the reviewed Git checkout method for daily driving.

**Implementation follow-up (AC-01):** The bootstrap now retains a private, versioned source tree before invoking install.sh; existing targets are refused and a failed installer retains the source and status for recovery. The local marker enables release-only checks without Git, with separate deduplication state. The new lifecycle fixture uses a mock verifier and exercises real launcher setup, cleanup, failure, legacy layout and collision guards. The real-signature fixture now installs launchers into a disposable home. Native signed-bootstrap and live timer acceptance remain pending.

### AC-02 — Automated AUR execution trust boundary (P0; source-confirmed)

**Evidence:** `modules/aur.sh:12-29,47-55` clones a moving Yay recipe and executes makepkg with --syncdeps/--install/--noconfirm; app installs deliberately skip clean/diff/edit review. `modules/workflow.sh:130-138,201-225` maintains sudo authorization around portions of these operations. `docs/SECURITY.md` acknowledges ordinary-user builds access home and the sudo session.

**Impact:** package-name allowlisting does not review recipe content, dependencies, source or install scripts. User-level malicious code could access sensitive personal/development data; the cached sudo context and root-installed package introduce additional trust. This is not evidence of currently malicious packages.

**Fix:** use explicit recipe revision/diff review before building or installing changed managed packages, including bootstrap and dependencies; record approved revision and outcome. Keep fast unchanged-version checks. Prefer official repository alternatives where genuinely equivalent. Separate build from privileged installation where feasible and do not keep credentials/sudo authorization unnecessarily active around unreviewed execution. Review binary source signatures/hashes independently. Avoid permanently pinning stale browser binaries; prioritize timely reviewed security updates.

**Gate:** a changed recipe or unapproved revision cannot silently execute; review workflow remains practical with one clear confirmation, required failures distinguished from optional ones. Do not call this an isolated AUR build system unless implemented.

**Implementation follow-up (AC-02):** Bootstrap now displays the complete cloned
recipe and commit, rejects a missing terminal or non-affirmative response, and
checks the checkout again before makepkg. Managed installations request all
native Yay recipe diffs and retain interactive confirmation; the personal AUR
manifest no longer occupies stdin. Private logs record bootstrap approval,
observed build-checkout revisions and transaction outcomes. Version-only skipping
is unchanged. Fixtures cover refusal/EOF, dirty checkout, failed review,
interactive-wrapper arguments, transaction failure and manifest input handling.
Native confirmation/abort behavior (including dependencies), independent binary
authentication and the remaining cached-sudo/build-isolation risk still need
acceptance or explicit risk decisions; this is not a closed P0 gate.

### AC-03 — LazyVim plugin reproducibility (P0; source-confirmed)

**Evidence:** `modules/lazyvim.sh:9,17-24` uses sources/lazyvim-lock.json if present; the archive has only sources/lazyvim-starter.commit. Stable install otherwise runs Lazy sync against moving plugin revisions.

**Impact:** two fresh installs can obtain different plugins or tools; plugin bootstrap can fail or execute newly changed code. Pinning the starter alone is insufficient.

**Fix:** commit a reviewed working lock from the test PC, restore it by default, document how to review and refresh it; account for Mason and Tree-sitter tool versions where needed. Keep normal-user execution after sudo invalidation and retain the offline Nord fallback. Do not freeze all Arch packages indefinitely.

**Gate:** fresh install and first offline login work without manual repair; locked plugin restore and intentional updates are tested.

**Implementation follow-up (AC-03):** The installer now requires a base lock,
pre-fetches exact lazy.nvim and LazyVim commits before Neovim startup, restores
instead of syncing, and compares local lock contents, the plugin directory set
and actual Git HEADs. Offline fixtures cover invalid/duplicate locks, missing
or changed plugins, core checkout ordering and restore failures. The base
lock supplied from the test PC's installation record has 32 structurally
validated plugin entries and is included in the repository; the test suite
validates the committed file. Confirm the record's starter pin matches this
repository, review the actual upstream plugin revisions, and exercise native
restore/first offline login before closing the gate. Mason, Tree-sitter and
build artifacts are not pinned; post-restore verification is not execution isolation.
See [LazyVim lock maintenance](LAZYVIM.md).

### AC-04 — Update workflow lacks end-to-end transaction guard/recovery state (P0; design gap)

**Evidence:** `modules/workflow.sh:112-126` creates a persistent install lock for initial install; workflow_update() at lines 182-230 has no equivalent cross-stage exclusion or structured per-stage recovery inventory. Pacman's DB lock protects individual transactions, not work between official, greeter and AUR stages. Official packages can have been changed when a later stage fails.

**Impact:** simultaneous updater invocations or an interrupted upgrade across stages may leave a mixed state; failures are not distinguished clearly enough from a failed download, a completed official transaction, or a failed post-upgrade optional operation. Do not assume the machine is rolled back.

**Fix:** introduce one nonblocking workflow lock spanning the complete ArchCrafted update (coordinate standalone package mutations too); keep pacman's native DB lock. Record start/end, phase outcomes, actual before/after versions, and reboot/recovery advice in private state. Show pending .pacnew/.pacsave and failed units without auto-merging. Require a tested independent backup before risky upgrades; support existing snapshot tools as documented options rather than inventing a snapshot engine.

**Gate:** exercise second invocation, canceled download, failed official transaction, failed AUR/greeter after a successful official upgrade, and restoration to a bootable system on disposable hardware. No blind replay or automatic removal of locks.

**Implementation follow-up (AC-04):** Package-mutating installer actions, the
native/widget updater and the standalone R system dependency installer use a
nonblocking advisory lock within the same private state directory. The kernel
releases it when the holders exit; the lock inode is retained. Update records
distinguish download, full official upgrade, optional official targets, greeter,
Yay, Brave and optional AUR stages; they preserve before/after inventories,
actual outcomes, pending configuration files, failed units and conservative
reboot candidates. Required failures do not masquerade as optional exit 2;
interrupted/stale-running or failed records require explicit retry approval.
Offline fixtures exercise real flock exclusion, stage failures, interruption,
optional failures and retry refusal. The lock does not coordinate raw Pacman/Yay,
other users or alternative state directories; the native Pacman lock remains
necessary. There is no automatic rollback. Native update/abort and bootable
snapshot recovery remain pending. See [maintenance](MAINTENANCE.md#update-records-and-recovery).

### AC-05 — Version-only AUR skipping and unmanaged packages (P1)

**Evidence:** `modules/aur.sh:61-75,118-133` limits checks to managed targets; equality of package versions skips Yay, not proof of intact files, unchanged recipe or ABI compatibility. `modules/update-check.sh` reports those same managed targets only.

**Fix:** clearly label the widget's coverage; display unmanaged foreign packages for manual review (pacman -Qm), and add an opt-in rebuild/integrity check after library updates. Report unsupported/missing metadata separately from up-to-date results. Retain optimized routine mode. No new timer or automatic AUR-wide upgrade.

**Implementation follow-up (AC-05):** Routine version-equality skipping is
unchanged and the widget's version-row output remains compatible.
`archcrafted-checkupdates --audit` distinguishes unavailable metadata,
same-version matches, version ordering and missing packages; checks installed
managed package files with `pacman -Qkk`; and lists unmanaged foreign packages
using the local repository database (`pacman -Qm`). Incomplete metadata and
file discrepancies return a nonzero audit result. The read-only report does
not prove content authenticity or shared-library/ABI compatibility.
`archcrafted-update --rebuild-aur PACKAGE` forces a reviewed reinstall of
one already-installed target managed by the active profile, after the usual
full upgrade. It omits `--needed` for that target, uses native Yay `--rebuild`
and retains interactive recipe review. Unknown metadata or a detected older
AUR version refuse the forced rebuild; metadata is a point-in-time check,
not a pinned recipe. Unmanaged packages are reported rather than force-upgraded.
Fixtures exercise the separate audit output, warning/missing metadata,
foreign inventory, argument guards and rebuild flags. Native file checks,
reviewed reinstall and runtime ABI testing remain pending.

### AC-06 — Browser policy drift aborts the update after package change (P1; source-confirmed)

**Evidence:** `modules/brave.sh:5-13` updates Brave before comparing managed policy; `modules/workflow.sh:222-224` invokes it before optional personal AUR updates. Any legitimate local policy or checkout change can therefore abort the remainder even if the browser package update succeeds.

**Fix:** separate initial policy provisioning, read-only drift detection, and explicit policy migration (backup, review, apply). Avoid overwriting a local custom policy during routine updates. Keep the browser's security patches independent of cosmetic policy drift. Add a fixture for changed policy and expected update status.

**Implementation:** routine and forced updates use the update-only Brave
path. Package failure remains fatal; policy drift is a warning recorded in
`brave-policy.txt`, visible via `archcrafted-update --status`. Missing,
changed, unsafe or unreadable policy is never installed, replaced or followed
during an update. Fresh provisioning remains guarded. The separate
`scripts/brave-policy.sh --check/--apply` command validates JSON, previews
changes, requires interactive confirmation, backs up the previous file, checks
the reviewed bytes again and publishes atomically. Offline fixtures cover
drift, fresh provisioning, failure and unsafe paths. Native policy acceptance
and voluntary migration on a disposable machine remain pending. Policy
matching does not establish browser support for each policy key.

### AC-07 — Login-critical custom greeter fallback and recovery (P0 native gate)

**Evidence:** `modules/greeter.sh:3-4,130-137,190-217` supports exact base version 1.7.3-1; builds and fingerprints its modified package. The full official upgrade occurs before the custom build. Official fallback is deliberate, but config/PAM/theme-sync behavior when the custom package goes away or fails to rebuild needs a native test.

**Fix:** retain existing fallback and never hold an old security-sensitive greeter version for cosmetic reasons. Test supported custom build, subsequent official-version transition, failure during rebuild, PAM/keyring login and logout, Polkit, passwordless appearance authorization and disabling/re-enabling sync. Always retain reliable TTY login. Consider retiring individual patches as upstream supports them; do not add a second greeter.

**Implementation:** confirmed fallback requires installed/repository version
equality and successful package file checks. Update checkpoints distinguish
build dependencies, isolated build, package replacement and verification;
failure leaves the journal and explicit TTY recovery warning. No automatic
downgrade, second greeter, service restart, PAM change or config rewrite is
introduced. Mocked failures cover pre-write, write and verification boundaries,
and unsupported/mismatched/altered packages. The documented native login,
authorization, fallback and recovery checks remain release-blocking.

### AC-08 — Closed-lid opt-out not honored during config parse (P1; reproduced with mock)

**Evidence:** `dotfiles/hypr/.config/hypr/personal/monitors.lua:42,72-96` checks ARCH_DESKTOP_AUTO_LID in runtime sync but not the early parse-time disable block. `dotfiles/hypr/.config/hypr/hyprland.lua:2,28` loads monitors before local.lua. A closed-lid startup fixture with an external monitor disables eDP, then the opt-out is loaded; subsequent timer ticks do nothing. The existing opt-out test only toggles after initial parsing.

**Fix:** separate machine policy values (loaded first) from machine-specific rules (applied later); honor opt-out at parse and runtime; ensure synthetic/mirrored outputs never qualify as the sole external monitor. Preserve manual scale/position when removing/reconnecting dock. Add closed-at-login/reload disabled-controller fixtures and a native test. Do not remove the working clamshell workaround blindly.

**Implementation:** preserve the existing late local.lua override order but
activate the lid controller only after that file has loaded and before
workspace setup. A disabled opt-out performs no ACPI discovery or timer
registration. Parse/runtime share one physical-output predicate including
fallback, headless and mirror rejection. The optional machine-local
`set_panel_rule` helper replays an explicit internal panel rule on reopen
and avoids an intermediate enable rule during closed-lid reload. Temporary
internal scale changes are remembered until config reload. Existing plain
custom internal monitor rules must use this helper or opt out to avoid
portable default restoration; no attempt is made to infer arbitrary rule
fields. Offline mocks load the actual entrypoint and exercise the failure,
opt-out, custom rules and hotplug cases. Native closed-lid and docking tests
remain pending.

### AC-09 — Adaptive workspace and wallpaper regression coverage (P1)

**Evidence:** `personal/workspaces.lua:15,109-152` sorts connections, allocates 5/5 or 4/3/3, and reconciles via timer; primary is a local variable edited in tracked code. `personal/wallpaper_sync.lua` uses monitor and reload events with bounded multi-attempt shell IPC. The current profile fixture covers monitor lid and shortcut behavior, but no dedicated mocked workspace topology or wallpaper hotplug test.

**Fix:** expose optional machine-local primary selection; test 1, 2, 3 and more monitors, connector combinations, mirrored/disabled/fallback monitors, occupied overflow workspaces, rapid dock changes and reload with lid closed. Add retry/single-flight test for wallpaper sync; ensure reload does not move focus. Retain current behavior until native measurements validate changes.

**Implementation:** the personal workspace controller reads optional
`ARCH_DESKTOP_PRIMARY_MONITOR` in local.lua, shares the active-output
filter with the wallpaper event controller, skips unchanged allocation
work and explicitly moves only managed IDs. Empty numeric overflow
repair excludes named/occupied workspaces. Existing 5/5 and 4/3/3
allocations, internal-panel ordering and timer interval stay unchanged.
Wallpaper hotplug/reload workers now coalesce through two advisory
runtime locks (one active and at most one waiting), query actual outputs
after obtaining the lock, recheck current wallpaper and topology, and
have bounded IPC/retry timeouts. No new packages or recurring timer are
required. Fixtures exercise one through eleven simulated displays, rapid
topology changes, occupied/named overflow, stable reload, wallpaper
deduplication, missing/changed IPC state and real concurrent flock
serialization. Native focus, wallpaper and docking acceptance remains
pending; mock results do not establish hardware behavior.

### AC-10 — Community plugins are enabled from moving sources (P1)

**Evidence:** `scripts/provision-updater-widget.py:73-77,127-150` seeds Arch Updater, World Clock and Keybind Cheatsheet in both profiles; Tailscale and Home Assistant in personal. Auto-update is disabled, a good choice, but fresh first-login materialization still depends on current plugin content. Home Assistant/Tailscale are optional personal integrations; weather has additional network needs.

**Fix:** document and review plugin source revisions at release, use native version pinning if available and verified, otherwise record tested revisions and add a safe no-plugin first-login fallback. Make Tailscale/Home Assistant explicit choices for other machines; store their credentials only locally. Preserve your Super+K and updater. Only enable weather/world clock where useful to the user.

**Implementation:** exact Git revisions and SHA-256 content matching, allowlisted
plugin source staging, disabled moving sources on fresh installs, built-in
fallback, and opt-in personal integrations. Existing desktops are unchanged.
Offline fixture tests exercise matching, validation, staging and fallback.
See [plugin maintenance](NOCTALIA-PLUGINS.md).

**Source review:** the captured five plugin trees matched their lock digests.
The four accepted versions (three core, optional Tailscale) are now pinned
for Noctalia 5.8.0-1. Home Assistant 2.1.0 is held because its token lacks
credential metadata; existing installations remain unchanged. Updater defaults
disable config scanning, automatic config removal and the extra size query,
and hide the Polkit hint. No rule is installed; widget rollback remains unsupported.

**Remaining gate:** verify direct upstream retrieval, native path-source
loading and fresh offline-login acceptance, including Super+K and the updater.
The source review is scoped and not proof of absence of vulnerabilities.

### AC-11 — Firewall and encryption scope (P0 native gate; P1 docs)

**Evidence:** `config/security/nftables*.conf` default-deny inbound and forward, preserve outbound/DHCP/ICMP. `modules/security.sh` checks existing owners, loads and verifies policy, and installs NetworkManager dependency. The personal LocalSend rules accept private/link-local IPv4 on LAN-style interfaces, not a trusted Wi-Fi detection mechanism. The project does not provision LUKS/Secure Boot.

**Fix:** keep the basic firewall and normal browser sandbox. Test IPv4/IPv6 and actual inbound packet behavior, after reboot, after update, after suspend and with Proton/Tailscale toggles as used. Verify that local TTY recovery remains possible if firewall loader fails. Document LocalSend risk on public Wi-Fi and safe opt-in. Keep VPNs and other rule owners explicit; don't broadly open ports or turn off the firewall. Recommend LUKS during base install for laptops, verified backups and optional Secure Boot once recovery keys and boot path are tested.

**Implementation:** closed LocalSend defaults for both fresh profiles, a
reversible opt-in switch with exact disk and full live-table checks, isolated
canonical rendering, root-owned backups and failure recovery fixtures.
Existing desktops remain unchanged. No service restart, global ruleset
flush, disk modification or additional runtime package is introduced.
[Security](SECURITY.md) now documents packet/VPN tests and disk/boot recovery.

**Remaining gate:** native nft/namespace behavior and IPv4/IPv6 packet tests,
LocalSend in both modes, suspend/reboot/update and VPN checks. Review actual
root/home/data/swap encryption and tested backups on each daily driver.
The fixture suite is not evidence of live filtering or encrypted storage.

### AC-12 — Preflight does less than the installer requires (P1)

**Evidence:** `modules/preflight.sh` verifies OS/architecture/systemd/tool presence; explicitly does not verify connectivity, free space, package availability, signature policy, hardware or sudo. `modules/workflow.sh` adds further checks only when applying.

**Fix:** add separate read-only `archcrafted doctor` or `--check --extended` support. Show root/cache/home/boot free space, existing pacman transactions, signatures, recent package state, special hardware warnings, config errors, timer/service failures, stale AUR checks, updater paths and reboot/backup advice. Use existing system utilities. Labels PASS/WARN/FAIL/UNKNOWN; don't silently install tools or expose private paths/raw secrets. Keep normal --check no-network and no sudo.

**Implementation:** `bash install.sh --doctor` or `archcrafted-update --doctor`
reports local capacity, package/signature health, status/records, desktop and
services, saved firewall policy, launcher paths (without printing private
paths), hardware caveats and memory/package baselines. No new dependencies,
daemon, repair, logs, privilege elevation or remote update checks. It uses
bounded read-only native probes with fixed output labels and nonzero exit for
FAIL; UNKNOWN is explicitly incomplete. AUR freshness, live firewall,
encryption and backup restorability are not inferred. The offline fixture
suite covers healthy, missing, locked, failed, timeout and redaction cases.

**Remaining gate:** run on native Arch in a graphical terminal and local TTY,
compare observations with the detailed commands, and record a comparable
baseline before/after updates; this is not a production certification. See
[doctor and interpretation](DAILY-DRIVER.md#lightweight-system-health-check-doctor).

### AC-13 — Strata release selection is signed but moving (P1)

**Evidence:** `modules/strata.sh:3-10` uses latest release URLs; `modules/strata_verify.py` verifies a configured Ed25519 key, exact archive size/hash and an allowlist of regular files.

**Fix:** preserve signature verification. Record tested Strata version/manifest/key fingerprint in sources; distinguish "verified signature" from "tested compatibility." Independently confirm key provenance and document key rotation and safe restore. Keep Strata in-app updates documented; ensure update failures do not break file chooser or default browser launches.

**Implementation:** exact stable release tag and key ID, raw signed manifest
digest, source commit and archive identity in a reviewed release lock.
No moving latest URL or automatic key import; signature and lock must match
before asset retrieval, and the archive SOURCE_COMMIT must match after
bounded allowlisted extraction. The existing in-app update path is separate
and local preferences remain unchanged. Public review metadata capture,
key-rotation policy, backup, GTK chooser fallback and native tests are
documented in [Strata maintenance](STRATA.md).

**Verified candidate:** the original 1.4.0 manifest signature validates under
the unchanged embedded key. The supplied upstream key list contains that
key, and the signed archive digests match the upstream published release
assets. The exact candidate lock and original public metadata are retained
in the repository and covered by an offline regression test.

**Native evidence:** on December 18 the maintainer ran the review script:
the exact real archive and SOURCE_COMMIT verified and the installed
executable matched the archive. The main suite reported 77 checks passed.

**Remaining gate:** independently confirm signing-key provenance.
Test fresh installation, file operations, chooser/default browser, native
stable updates and recovery on a spare machine. A verified signature and
passing fixtures cannot certify upstream software or current library
compatibility.

### AC-14 — Documentation drift, source licensing, and support scope (P1 + public release gate)

**Evidence:** ROADMAP.md calls the version 0.7.0-dev while VERSION is 0.8.0-rc.1. docs/RELEASE.md says widget should not be enabled automatically, conflicting with current fresh install behavior. docs/LICENSING.md already identifies six wallpapers with unverified distribution rights. A Git archive cannot reveal secrets or license obligations in Git history.

**Fix:** correct stale status; maintain one operational daily-driver checklist linking existing detailed docs, one prioritized roadmap, and tested release records per commit. Keep historical evidence clearly marked. Review actual Git history and upstream license terms locally before a public release; retain or replace only properly licensed wallpapers. Prefer original/publicly authorized art. No need to rewrite all good existing docs.

**Implementation:** the [owner handbook](START-HERE.md) is the single
beginner entry point for installed-system updates and intentional
repository maintenance. One `bash tests/check.sh` command is shared by
maintainers and CI; offline checks guard local Markdown links and version
labels. The [release checklist](RELEASE.md#before-stable-tagging) records
native evidence and support scope. Existing wallpapers remain unchanged
at the maintainer's request; the [licensing workflow](LICENSING.md) records
what must be established before further public distribution.

**Remaining gate:** the actual upstream notices, wallpaper rights, complete
original Git history, exact-commit CI and outstanding native acceptance
must be reviewed locally. This audit used an imported snapshot with local
patch commits, not the full upstream history. Neither a passing source
suite nor the presence of a license file establishes redistribution rights.


## 5. Lightweight audit

### Explicit package targets (not dependency counts)

| Manifest | Targets |
| --- | ---: |
| packages/base.txt | 10 |
| packages/desktop.txt | 27 |
| packages/apps.txt | 28 |
| packages/aur.txt | 1 |
| packages/security.txt | 1 |
| **Common static targets** | **67** |
| profiles/personal/packages/desktop-required.txt | 8 |
| profiles/personal/packages/greeter-build.txt | 6 |
| profiles/personal/packages/official.txt | 51 |
| profiles/personal/packages/aur.txt | 5 |
| **Additional personal targets including conditional greeter build tools** | **70** |
| R native compilation manifest (separate, overlaps others) | 22 |

The count excludes hardware-selected packages, Yay, transitive dependencies and non-Pacman Strata assets. The personal list attempts optional packages, so it is not proof of installed count. The combined total is 137 explicit static targets when the conditional build-tool group is used.

### Proposed package organization, not automatic removals

| Group | Candidates / policy |
| --- | --- |
| Core | Hyprland, Noctalia, greetd, one terminal, audio stack, NetworkManager, necessary portal/polkit/storage and security components. Preserve needed native dependencies and compatibility. |
| Personal / research | Keep Zotero, Zettlr, R/RStudio/Positron, Typst, Quarto, Pandoc, TeX and relevant fonts; isolate from default lightweight profile. User's workflow matters more than fewer packages. |
| Export tooling | Chromium is intentionally used for Decktape/Reveal.js export; move it from universal apps.txt to personal research/export group, not remove it from the user's PC. Node/npm, larger TeX sets and jre-openjdk likewise belong to workflows that need them. |
| Development/build | base-devel is needed by AUR path; tree-sitter-cli and editor tooling may be needed by LazyVim. Keep when required. Audit unused compiler tools and greeter build dependencies; consider marking actual build-only packages as dependencies when safe rather than explicit permanent requirements. |
| Network/portable | gvfs-smb and gvfs-mtp are valuable for NAS/mobile access; consider optional in minimal profile (retain for user's network shares). Bluetooth tools and service can be opt-in for machines that don't use Bluetooth, but default behavior for current profile must remain stable. |
| Utility | Review lazygit, GitHub CLI, ShellCheck, man-pages and optional fonts by profile. Do not weaken security tools or remove accessibility/font coverage to save space. |
| VPN/backup | Keep keyring if Proton requires it. Keep Pika Backup, VPN clients if used. Opt-in autostart and Home Assistant/Tailscale widgets by machine rather than uninstalling useful applications. |

Introduce a genuinely minimal install option only after identifying direct runtime dependencies of Strata/Noctalia/Hyprland and validating fresh install, first login, file chooser, audio, PDF and updates. Keep the existing personal profile equivalent for backward compatibility. Avoid auto-removing orphans or all build dependencies; explicit package usage may be outside the manifest.

### Runtime and storage

- Two in-process 500-ms timers (`personal/monitors.lua` on lid-equipped machines; `personal/workspaces.lua` generally) are the most interesting desktop hot path. No new polling daemon is needed. Measure CPU wakeups and suspend/idle power first; consider event-driven topology plus debounced retries when upstream event delivery is reliable, preserving the documented Hyprland workaround.
- `personal/environment.lua` starts Proton at every personal session when installed, with readiness retries and duplicated environment export relative to arch-desktop/services.lua. Make autostart explicit; share the environment export where safe. Measure startup, not just process count.
- Community status widgets can perform work even when idle; measure actual process CPU and network rather than guessing. Avoid repeated update checks from multiple tools. Both project repository and package notifications operate about every four hours; no automated privileged upgrades.
- The archive contains 197 files, 13,880,835 uncompressed bytes. Six wallpapers represent 12,995,662 bytes (93.6% of payload). Optimize large images or use a separate provenance-reviewed optional asset pack, retaining resolution/quality; this is download/storage size, not idle RAM.
- `modules/common.sh:init_log` creates unique logs; profile and system backups accumulate. Provide dry-run retention/reporting with explicit user approval, retain installation records and latest known-good recovery points. Prefer pacman-contrib paccache for managed cache maintenance after checking actual disk pressure. No forced cleanup.

### Capture native measurements on the test PC

Take measurements after cold boot and five minutes of idle (same power profile, same displays, same background-app state). Compare before/after the same workload. Do not claim this audit measured runtime resource use.

```bash
free -h
systemd-analyze
systemd-analyze blame
systemctl --failed
systemctl --user --failed
ps -eo pid,comm,%cpu,rss --sort=-rss | head -25
pacman -Qqe | wc -l
pacman -Qm
pacman -Qdtq
df -h / /boot /home
du -sh /var/cache/pacman/pkg ~/.cache ~/.local/state/arch-desktop
```

RSS values include shared memory; do not sum them as unique memory. Use repeated idle readings (or PSS when available), cold boot to usable login, package/cache disk size, and battery percentage/energy over matched overnight suspend tests. Redact usernames, machine identifiers, serials, local paths and tokens before sharing logs.

Acceptance target: no new persistent daemon for a diagnostic or package-search task, no unexplained regression in boot time, RAM or power versus the same machine's baseline, no unnecessary duplicate desktop component. Set numeric budgets after baseline measurement rather than guessing.

## 6. Implementation sequence

1. **Stabilize:** AC-01, AC-03 and AC-04. Native backup/recovery and test PC only.
2. **Secure update flow:** AC-02, AC-05, AC-06, AC-07 and AC-11. Test nontrivial updates, AUR change reviews, policy drift, greeter fallback and firewall/VPN transitions.
3. **Daily-driver polish:** AC-08, AC-09, AC-10 and AC-12. Keep existing appearance and controls; introduce read-only diagnostics.
4. **Lean profiles:** measure, then move optional packages and widgets carefully; AC-13 source review, CI and native acceptance.
5. **Release:** finish AC-14, close native acceptance gates on exact commit, use release candidate, soak, then tag stable only on explicit approval.

Use small independent branches/patches with focused regression tests. Do not combine packaging, security policy, greeter and visual changes into one unreviewable patch. Do not use the daily-driver PC as the first install or update test. Public release acceptance also includes licensing and distribution trust.

## 7. Minimal documentation and maintenance policy

Keep docs/INSTALLATION.md and docs/ACCEPTANCE.md for detailed installation and hardware testing; docs/MAINTENANCE.md for commands and workarounds; docs/SECURITY.md for trust model; docs/SMART-UPDATER.md for routine checks; docs/PACKAGE-MAINTENANCE.md for packaging and greeter; docs/DOTFILES.md for ownership. Add a concise DAILY-DRIVER.md operational index, roadmap with active gates, and link these from README. Avoid duplicate sprawling documentation.

Stable should mean tested for a stated hardware/profile range, a known-good source revision, current supported repositories, recovery tested, and documented limitations. Arch's rolling-release updates still require active maintenance; no claim of perpetual compatibility or fully audited dependencies.

### External maintenance references

- ArchWiki, System maintenance: https://wiki.archlinux.org/title/System_maintenance
- ArchWiki, Arch User Repository: https://wiki.archlinux.org/title/Arch_User_Repository
- ArchWiki, Security: https://wiki.archlinux.org/title/Security

These sources support the recommendations to review unofficial package recipes, keep full system upgrades current, check errors and maintain backups; the concrete issues above derive from the uploaded source, not from upstream speculation.
