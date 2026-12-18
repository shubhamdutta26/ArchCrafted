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

- [ ] AC-01: archive lifecycle fix implemented; verify real signatures and native retained-source/timer acceptance.
- [ ] AC-02: interactive AUR recipe review implemented; verify real Yay review/abort behavior and assess remaining trust boundary.
- [ ] AC-03: locked bootstrap and captured 32-plugin base lock implemented; confirm starter provenance, review plugin revisions and run native restore/offline-login acceptance.
- [ ] AC-04: cross-stage package lock, update journal and failure/retry fixtures implemented; verify native concurrency, real interrupted update and snapshot recovery.
- [ ] AC-05: opt-in managed AUR file/version audit, foreign inventory and targeted reviewed rebuild implemented; verify native checks/rebuild after a library upgrade.
- [ ] AC-06: non-fatal policy drift, recorded status and explicit backed-up migration implemented; verify native update/migration.
- [ ] AC-07: verified fallback and recovery checkpoints implemented; native greeter transition, TTY recovery, login and authorization acceptance remain release-blocking.
- [ ] AC-11: closed LocalSend defaults, reversible switch, full-table verification and encryption/recovery guidance implemented; verify native packet and VPN tests plus actual disk protection.
- [ ] AC-08: lid activation after machine overrides, unified safety checks and panel rule restoration implemented; verify native closed-lid reload/dock acceptance.
- [ ] AC-09: local primary selection, managed-ID reconciliation and serialized wallpaper sync implemented; native multi-monitor/focus acceptance remains pending.
- [ ] AC-10: four-plugin lock and source review completed; Home Assistant held pending credential-safe revision. Verify native retrieval, path-source loading and offline login.
- [ ] Review remaining optional dependencies (AC-13).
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
