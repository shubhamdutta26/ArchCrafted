# ArchCrafted roadmap

The combined vanilla installer and optional personal profile are implemented.
A fresh personal installation has been reported working on physical hardware.
The current version is v0.7.0-dev. Personal appearance development is in
progress; release verification remains required.

## Release checks

See [release readiness](docs/RELEASE.md) for evidence and remaining gates and
[native acceptance](docs/ACCEPTANCE.md) for the full test matrix.

## Personal desktop appearance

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

## Deferred security improvements

- [ ] **AUR recipe review (deferred):** Show the PKGBUILD diff and other changed
  AUR build/install files before building or updating a changed recipe. Require
  explicit approval before executing it; do not silently approve new or
  changed recipes. Preserve normal official Pacman updates and unchanged AUR
  recipe handling. Test declined reviews and dependency recipes.

## After release

- Maintain reviewed upstream pins and verify compatibility after Arch updates.
- Expand hardware support only with native test evidence.
