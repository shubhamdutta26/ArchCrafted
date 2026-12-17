# ArchCrafted roadmap

The combined vanilla installer and optional personal profile are implemented.
A fresh personal installation has been reported working on physical hardware.
The current version is v0.8.0-rc.1. Prioritize daily-driver stability,
safe updates and recovery over new features.

## Release checks

See [release readiness](docs/RELEASE.md) for evidence and remaining gates and
[native acceptance](docs/ACCEPTANCE.md) for the full test matrix.

## Daily-driver stabilization (next)

See [source audit](docs/AUDIT.md) for the evidence and findings. Use the
[daily-driver release gate](docs/DAILY-DRIVER.md) to record native acceptance.

- [ ] Correct signed archive updater lifecycle (AC-01).
- [ ] Establish practical AUR recipe review and reviewed LazyVim lock (AC-02/03).
- [ ] Add cross-stage update lock, result tracking and failure/restore tests (AC-04).
- [ ] Test meaningful package/greeter upgrades, policy drift and firewall/VPN (AC-05/06/07/11).
- [ ] Fix lid opt-out; exercise monitor/workspace/wallpaper regressions (AC-08/09).
- [ ] Review community plugin revisions and optional dependencies (AC-10/13).
- [ ] Add read-only diagnostics and measure baseline before trimming packages (AC-12).
- [ ] Close documentation, licensing, native acceptance and release gates (AC-14).

No new persistent daemon, new shell or package GUI is planned in this
stabilization cycle. Preserve existing personal workflow and appearance.

## Personal desktop appearance (historical development checklist)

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
