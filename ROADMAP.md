# ArchCrafted roadmap

The combined vanilla installer and optional personal profile are implemented.
A fresh personal installation has been reported working on physical hardware.
The current version is recorded in `VERSION`. Prioritize daily-driver stability,
safe updates and recovery over new features.

## Release checks

See [release readiness](docs/RELEASE.md) for evidence and remaining gates and
[native acceptance](docs/ACCEPTANCE.md) for the full test matrix.

## Daily-driver stabilization

All fourteen audit items now have code changes, documentation or an
explicit review procedure. This does **not** mean fourteen native acceptance
gates passed. Keep the final [release checklist](docs/RELEASE.md#before-stable-tagging)
as the single go/no-go record; the [source audit](docs/AUDIT.md) explains the
original findings. [Start here](docs/START-HERE.md) is the owner handbook.

| Item | Implementation / evidence | Still needed |
| --- | --- | --- |
| AC-01 | Signed archive source retention and launcher fixtures | Native signed bootstrap/timer |
| AC-02 | Interactive AUR recipe reviews | Native Yay review/abort |
| AC-03 | Captured 32-plugin base LazyVim lock and restore guards | Independent starter/plugin review, native offline restore |
| AC-04 | Package locks and update records | Actual interrupted update and restore |
| AC-05 | Managed AUR audit and selected rebuild | Actual library-update/rebuild test |
| AC-06 | Explicit backed-up Brave policy migration | Native drift/migration test |
| AC-07 | Verified greeter fallback and recovery | Native transition, TTY and authorization |
| AC-08 | Unified lid safety and panel restoration | Actual closed-lid reload/dock |
| AC-09 | Workspace ID reconciliation and wallpaper sync | External monitors, focus and hotplug (not yet tested) |
| AC-10 | Four reviewed Noctalia plugin pins; Home Assistant held | Native source retrieval and offline login |
| AC-11 | Closed LocalSend default and reversible live check | Packet/VPN tests and disk recovery/protection |
| AC-12 | Read-only doctor | Before/after native health evidence |
| AC-13 | Signed Strata 1.4.0 lock; maintainer verified installed executable matches archive | Independent key provenance, native fresh install/updater/recovery |
| AC-14 | Owner handbook, shared test command, docs checks, support scope and licensing workflow | Verify wallpaper rights/third-party notices/history, final CI and exact-commit native acceptance |

No new persistent daemon, package GUI or replacement desktop stack is planned
for this cycle. Keep existing personal workflow and appearance. Resolve
release blockers, then prioritize maintenance over new features.

## Personal desktop appearance (historical development checklist)

Historical only; the current release gate above takes precedence.

- [x] Phase 1 — Strata integration
- [x] Phase 2 — Personalized keymap
- [x] Phase 3.1 — Noctalia top bar (native indicators accepted; conditional visibility deferred)
- [ ] Phase 3.2 — Typography
  - [x] 3.2a — Maple Mono NF and Fontconfig (font inheritance verified)
  - [x] 3.2b — Noctalia typography (font inherited, user verified)
  - [ ] 3.2 preparation — Kitty migration and 100% scaling (functional retests passed; final configuration comparison pending)
  - [ ] 3.2c — GTK 3/4 and Qt 5/6 typography (implementation ready; native acceptance pending)
  - [ ] 3.2d — Application and scaling acceptance
- [ ] Phase 3.3 — Themes and application synchronization (implementation complete; existing-desktop persistence accepted, external-monitor and fresh-install gates deferred to Phase 3.10)
- [ ] Phase 3.4 — Wallpapers
- [ ] Phase 3.5 — Window decorations
- [x] Phase 3.6 — Animations
- [ ] Phase 3.7 — Desktop components
- [ ] Phase 3.8 — Login screen
- [ ] Phase 3.9 — Personalization management
- [ ] Phase 3.10 — Testing and cleanup

Keep vanilla appearance defaults unchanged except for the shared terminal migration and complete native acceptance before marking a phase done.

## After release

- Maintain reviewed upstream pins and verify compatibility after Arch updates.
- Expand hardware support only with native test evidence.
