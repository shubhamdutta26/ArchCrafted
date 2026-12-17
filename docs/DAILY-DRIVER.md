# Daily-driver operations and release gate

ArchCrafted is a rolling-release Arch desktop installer, not a distribution with
a fixed dependency snapshot or an automatic rollback system. This guide is the
short operational path for a working PC. Use the detailed linked guides for
actual configuration, recovery and testing.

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
   archcrafted-checkrepo
   archcrafted-checkupdates
   ```

   If using the signed archive path, see audit AC-01; this is not currently a
   supported production path. The package checker covers official and managed
   AUR targets, not every foreign package. A failed check isn't zero updates.
4. Review any changed AUR recipes and source/install scripts separately. The
   current automatic updater does **not** perform interactive recipe review.
   Use the manual review workflow in [package maintenance](PACKAGE-MAINTENANCE.md)
   until a review gate is implemented. Only proceed if the selected recipe
   changes are trusted. Do not run competing package managers concurrently.
5. Run the native updater from a terminal as your ordinary user:

   ```bash
   archcrafted-update
   ```

   Do not prepend sudo. No partial Arch upgrades or automated unattended
   privileged upgrades. Read the actual result; exit 2 signals reported
   personal-package failures. If any required stage fails, the system may
   already have been upgraded: inspect logs, don't blindly retry.
6. Review errors, .pacnew/.pacsave hints, and any reboot requirement. After
   kernel/session-critical updates, reboot when safe and repeat the checks
   below. Strata and LazyVim have separate reviewed update procedures in
   [Maintenance](MAINTENANCE.md).

### Lightweight post-update health check

These checks are read-only and can run on the working graphical session:

```bash
systemctl --failed --no-pager
systemctl --user --failed --no-pager
hyprctl configerrors
noctalia config validate
pacman -Dk
pacman -Qm
df -h / /boot /home
```

Inspect warnings; unexpected failed services, compositor errors, missing
package dependencies or a full filesystem need investigation. Foreign packages
are not necessarily malicious, and absence from pacman -Qm is not proof of
official provenance. Verify installed updater links if the checkout moved:

```bash
for name in archcrafted-update archcrafted-checkupdates archcrafted-checkrepo; do
    test -x "$HOME/.local/bin/$name" &&
        printf '%s OK\n' "$name" ||
        printf '%s MISSING or broken\n' "$name"
done
systemctl --user list-timers archcrafted-repository-check.timer
```

For a security check, inspect the live firewall as administrator:
`sudo nft list table inet arch_desktop`. Confirm the expected policy and the
required VPN/local networking behavior. Validate firewall changes in a local
console on a disposable test system rather than altering rules remotely.

Don't post complete raw logs or credentials publicly. Share redacted excerpts
only.

## If something breaks

| Symptom | First action |
| --- | --- |
| Update aborts | Check the stage and private log in ~/.local/state/arch-desktop. Check pacman journal/log and database consistency. Do not assume an aborted command undid earlier transactions. |
| Greeter or Hyprland broken | Use a local TTY (Ctrl+Alt+F2/F3 if available). Inspect greetd and compositor logs; verify package versions and known-good config. Follow the documented recovery path. |
| Profile config broken | Use the existing profile backup list and rollback on a TTY, following [Dotfiles](DOTFILES.md) or [Maintenance](MAINTENANCE.md). Save local changes first. |
| Firewall/VPN/network broken | Use a local console and inspect live rules/services. Follow [Security recovery](SECURITY.md); avoid flushing foreign rules or disabling all protection as a routine workaround. |
| Disk approaching full | Inspect /var/cache/pacman/pkg, logs, old backups and cache. Keep known-good versions and backups. Use reviewed cache cleanup only, never blanket deletion. |
| Main PC not booting after upgrade | Use the independent verified backup or documented boot/recovery media path. Use a spare machine to research the problem. |

Don't rerun the full installer over a working or partially installed system.
Don't delete pacman locks without establishing that no transaction is running.
Don't restore all of /etc or downgrade one library indiscriminately. The full
recovery instructions live in [Installation](INSTALLATION.md).

## Production acceptance policy (proposed)

A passing offline suite is necessary but not sufficient. Validate the exact
candidate commit on a clean test system and the actual supported hardware.

| Gate | Required evidence |
| --- | --- |
| Clean setup | Vanilla and personal fresh installs; no manual repair of required features, two successful boots and normal TTY access. |
| Session | Greeter, keyring, lock/unlock/logout, Polkit, Noctalia widgets, screenshot, clipboard, audio, Wi-Fi, sleep/resume, external display hotplug and reasonable power usage. |
| Workspace/theme | Actual single/dual/triple monitor workspace allocations; closed-lid reload; pointer/focus and wallpaper synchronization; no unexpected workspaces. |
| Workload | Browser, Strata and file chooser, Zathura, LazyVim, and for personal: RStudio/Positron, Zettlr, Zotero, Quarto/Typst, exports and VPN/NAS/LocalSend as applicable. |
| Update | Actual nontrivial official/AUR upgrade, review gate, no-change fast path, concurrent update rejection, changed dependency/greeter fallback, intentional failure and recovery. |
| Security | Live inbound firewall tests for IPv4/IPv6, preserved browser sandbox, reliable VPN/keyring, no unintended listener, verified reviewed dependency path. |
| Recovery | Recover data, config and bootable OS from known-good independent backups; test with disposable VM or spare PC. |
| Performance | Matched before/after baseline for boot, idle resources, start and resume, docked and battery behavior. No unexplained regression. |
| Source/release | Exact green CI with ShellCheck/Lua/GnuPG/Stow fixtures; complete audit blockers; tested signed release lifecycle if advertised; review licenses and secrets prior to public publishing. |

Use the detailed [Acceptance matrix](ACCEPTANCE.md) for test steps. Fill in the
existing [release test record](RELEASE.md) with observed results, not estimates.
A 7–14 day ordinary-use soak is a useful proposed threshold for the physical
test PC or validated candidate installation: include at least one actual update,
multiple suspend/resume cycles and dock transitions, with backup/restore
verified separately. This is a release policy proposal, not a guarantee of
future compatibility. Do not use production data to test destructive recovery.

Treat release blockers as gates, not optional enhancements. If a candidate fails
a gate, keep the existing known-good daily-driver setup, fix the issue in a
small patch, and repeat affected verification. Stable tagging remains an explicit
maintainer decision.

## Further reading

- [Audit findings](AUDIT.md) — exact source paths, priorities, tests and
  proposed improvements.
- [Smart updater](SMART-UPDATER.md) — updater behavior and widget setup.
- [Package maintenance](PACKAGE-MAINTENANCE.md) — review recipes, manage the
  custom greeter and upstream compatibility.
- [Maintenance](MAINTENANCE.md) — everyday administration and known workarounds.
- [Security](SECURITY.md) — trust model, firewall and recovery.
- [Dotfiles](DOTFILES.md) — portable settings vs local overrides.
