# Daily-driver operations and release gate

ArchCrafted is a rolling-release Arch desktop installer, not a distribution with
a fixed dependency snapshot or an automatic rollback system. This guide is the
detailed diagnostic and operating reference for a working PC. The
[owner handbook](START-HERE.md#4-weekly-updates-installed-archcrafted-pc)
has the short weekly routine; use this page when you need more detail.

Current source is a release candidate; consult [the audit](AUDIT.md),
[release readiness](RELEASE.md) and [roadmap](../ROADMAP.md) before a stable tag.

## Design contract

- Use the native Arch/Hyprland/Noctalia stack wherever practical.
- Keep the personal scientific/writing setup useful. Don't remove research
  tools to achieve an artificial package-count target.
- No additional persistent service solely for diagnostics, package search or
  maintenance; make background work bounded, infrequent and measurable.
- Keep packages and credentials under their appropriate trust and ownership
  boundaries. Never weaken signatures, browser sandbox or authentication for
  convenience.
- Keep desktop visual coherence and support local machine overrides.
- Never make cosmetic changes a prerequisite for receiving security updates.
- Always maintain a known recovery route independent of the graphical shell.

## Everyday update checklist

1. Check [Arch News](https://archlinux.org/news/) and local project changes.
   Review known upstream breakage, especially login, graphics, VPN and AUR
   packages. Don't blindly pull a moving branch and execute its installer.
2. Confirm backup is current and restorable, and space is adequate on root,
   boot, cache and home. Save open work and connect laptop power for substantial
   upgrades.
3. From the trusted, persistent local checkout or installed command path:

   ```bash
   archcrafted-update --doctor
   archcrafted-checkrepo
   archcrafted-checkupdates
   ```

   For signed archives built with the AC-01 fix, the updater uses the retained
   versioned source and checks release metadata only. This path still needs
   native signed-bootstrap acceptance before production support. The package
   checker covers official and managed
   AUR targets, not every foreign package. A failed check isn't zero updates.
4. Review downloaded AUR recipes and source/install scripts at the installer's
   interactive Yay prompts. If the review output is unavailable or insufficient,
   decline and follow [AUR maintenance](MAINTENANCE.md#2-aur-applications-and-yay).
   This is not a sandbox or independent signature verification. A current
   installed version skips the review because it skips the build. Do not run
   competing package managers concurrently.
5. Run the native updater from a terminal as your ordinary user:

   ```bash
   archcrafted-update --status
   archcrafted-update
   ```

   Do not prepend sudo. The status command is read-only and the updater
   excludes concurrent ArchCrafted package-writing workflows using the same
   state directory. No partial Arch upgrades or automated unattended
   privileged upgrades. Read the actual result; exit 2 signals reported
   personal-package failures. If any required stage fails, the system may
   already have been upgraded: inspect the journal with `archcrafted-update --status`.
   A failed or interrupted previous update requires explicit retry approval;
   this is not automatic rollback. See [update recovery](MAINTENANCE.md#update-records-and-recovery).
6. Review errors, .pacnew/.pacsave hints, Brave policy warnings and any reboot requirement.
   Local policy drift does not block a browser upgrade and is not overwritten;
   [review it separately](MAINTENANCE.md#brave-managed-policy-check-and-explicit-migration). After
   meaningful system library updates, `archcrafted-checkupdates --audit`
   provides managed file metadata and foreign-package diagnostics; review
   [AUR audit and selected rebuild](MAINTENANCE.md#read-only-aur-audit-and-selected-rebuild)
   if an installed app requires repair. The widget is version-only. After
   kernel/session-critical updates, reboot when safe and repeat the checks
   below. Strata and LazyVim have separate reviewed update procedures in
   [Maintenance](MAINTENANCE.md).

### Lightweight system health check (doctor)

Run before and after substantial updates, after reboot, or when something
feels wrong. Use your normal user account in a graphical terminal or local TTY:

```bash
archcrafted-update --doctor
```

If the installed updater points to an older signed release or is missing, run
from the current reviewed checkout instead:

```bash
bash install.sh --doctor
```

The doctor is an on-demand snapshot. It has no background service, new
package, cache, updater-link changes, or report file. It does not run sudo,
refresh repositories, contact update servers, repair configuration, restart
services, or install anything. It calls local read-only probes with bounded
subprocess timeouts (a 45-second aggregate command budget; filesystem
operations can still wait on an unhealthy mount). The normal installer
`--check` remains unchanged.

| Result | Meaning |
| --- | --- |
| PASS | That particular observation matched expectations. |
| WARN | Review a possible issue or maintenance item; not necessarily a fault. |
| FAIL | A material check failed; investigate before updating. |
| UNKNOWN | Data was missing, inaccessible, deferred, or timed out. Not a pass. |

Exit 0 means no FAIL was observed, not that all checks were possible or that
the machine is production-ready. Exit 1 signals at least one FAIL; invalid
invocations return nonzero. A point-in-time observation is not an update lock or a
guarantee that conditions will not change.

What it checks:

- **Capacity:** free space on root, actual user home, boot, optional EFI
  directory and each configured Pacman cache directory. Warning/failure
  thresholds are 5/1 GiB for root and cache, 1 GiB/128 MiB for home, and
  256/64 MiB for boot/EFI; any filesystem at 95% use also warns. These
  are conservative prompts, not estimates of the next upgrade's size.
  Paths can share a filesystem; do not add their free-space figures.
  Confirm the intended boot/EFI mounts separately.
- **Package health:** effective global/per-repository signature settings
  (same official repository policy as the installer), configured database
  lock, local `pacman -Dk` consistency check when unlocked, package counts,
  and most recent visible ALPM transaction in a bounded log tail. Age over
  30 days warns; a completed transaction does not establish security-update
  freshness. AUR check freshness is UNKNOWN because the updater does not
  persist a successful-check timestamp. Run `archcrafted-checkupdates`
  separately when online; the doctor does not perform that network operation.
- **Desktop and services:** failed system/user unit counts, expected boot
  service enablement and key runtime state, repository timer, current Hyprland
  parsing diagnostics, and Noctalia validator results including advisory
  warnings. A TTY without Hyprland or a missing session bus is UNKNOWN.
- **Saved policy and recovery:** exact saved firewall template and boot
  dependency metadata/content when readable, local install and latest-update
  records, pacdiff/diagnostic markers, and recorded reboot candidates versus
  boot time. A LocalSend-enabled saved mode warns because LAN-style addresses
  are not proof of a trusted network. The doctor does not inspect the live
  firewall, actual disk encryption, backup restorability, or VPN behavior.
- **Lightweight baseline:** installed and explicit package counts, memory use
  estimated from MemAvailable, running kernel module-directory presence,
  NVIDIA PCI warning (not driver verification), and whether the three updater
  commands resolve to this checkout/source on PATH. Record before/after
  snapshots under comparable idle workloads; counts alone are not a bloat score.

For detailed diagnosis, use the original native commands locally, for example:

```bash
systemctl --failed --no-pager
systemctl --user --failed --no-pager
hyprctl configerrors
noctalia config validate
pacman -Dk
archcrafted-update --status
```

The doctor reports counts, fixed messages and allowlisted statuses only; it
does not print usernames, private filesystem paths, repository names, unit
names from arbitrary failed services, plugin settings, raw config errors,
or package logs. The native diagnostic commands above can reveal private
details. Review and redact any output before sharing. See the upstream
[Pacman manual](https://man.archlinux.org/man/pacman.8.en),
[Hyprland IPC commands](https://wiki.hypr.land/configuring/core/advanced-configuration/using-hyprctl/)
and [Noctalia configuration validator](https://docs.noctalia.dev/noctalia/v5.6.0/configuration/#validating-your-configuration)
for exact command semantics.

For a security check, use `bash scripts/localsend-firewall.sh --check` from
the repository. It compares the whole managed live table with the saved
reviewed policy. Confirm the required VPN/local networking behavior
separately. LocalSend mode is persistent; close and disable it before using
untrusted networks. See [Security](SECURITY.md) for packet tests, recovery,
and [disk encryption readiness](SECURITY.md#disk-encryption-and-boot-trust).

Don't post complete raw logs or credentials publicly. Share redacted excerpts
only.

## If something breaks

| Symptom | First action |
| --- | --- |
| Update aborts | Check the stage and private log in ~/.local/state/arch-desktop. Check pacman journal/log and database consistency. Do not assume an aborted command undid earlier transactions. |
| Greeter or Hyprland broken | Use a local TTY (Ctrl+Alt+F2/F3 if available). Inspect greetd and compositor logs; verify package versions and known-good config. Follow [greeter recovery](MAINTENANCE.md#greeter-recovery-from-a-local-tty). |
| Profile config broken | Use the existing profile backup list and rollback on a TTY, following [Dotfiles](DOTFILES.md) or [Maintenance](MAINTENANCE.md). Save local changes first. |
| Firewall/VPN/network broken | Use a local console and inspect live rules/services. Follow [Security recovery](SECURITY.md); avoid flushing foreign rules or disabling all protection as a routine workaround. |
| Disk approaching full | Inspect /var/cache/pacman/pkg, logs, old backups and cache. Keep known-good versions and backups. Use reviewed cache cleanup only, never blanket deletion. |
| Main PC not booting after upgrade | Use the independent verified backup or documented boot/recovery media path. Use a spare machine to research the problem. |

Don't rerun the full installer over a working or partially installed system.
Don't delete pacman locks without establishing that no transaction is running.
Don't restore all of /etc or downgrade one library indiscriminately. The full
recovery instructions live in [Installation](INSTALLATION.md).

## Production acceptance policy (proposed)

The [release checklist](RELEASE.md#before-stable-tagging) is the single
go/no-go record, with the detailed [acceptance matrix](ACCEPTANCE.md) for
native steps. Record actual evidence on the exact candidate; PASS from
doctor and fixtures is not production certification. Keep deferred hardware
tests pending and never test destructive recovery using production data.
Do not tag stable or publish unresolved assets until relevant gates are
explicitly approved.

## Further reading

- [Audit findings](AUDIT.md) — exact source paths, priorities, tests and
  proposed improvements.
- [Smart updater](SMART-UPDATER.md) — updater behavior and widget setup.
- [Noctalia plugin maintenance](NOCTALIA-PLUGINS.md) — deliberate plugin updates, lock capture, validation and rollback.
- [Package maintenance](PACKAGE-MAINTENANCE.md) — review recipes, manage the
  custom greeter and upstream compatibility.
- [Maintenance](MAINTENANCE.md) — everyday administration and known workarounds.
- [Security](SECURITY.md) — trust model, firewall and recovery.
- [Dotfiles](DOTFILES.md) — portable settings vs local overrides.
