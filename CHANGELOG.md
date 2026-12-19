# Changelog

## 0.8.0-rc.1

- Fix native Strata metadata download timeout: reuse authenticated committed metadata, retry the exact archive, verify or accept an offline-transferred copy before package/configuration writes, and offer a guarded retry only for the original Stage 3 Strata download failure. Native recovery remains to be exercised.

- Production-readiness audit AC-01 through AC-14: retain authenticated archive sources; review managed AUR recipes; pin initial LazyVim and Strata; journal package updates and support explicit recovery; add managed AUR audit, Brave policy review, greeter fallback guards, lid/workspace safeguards, reviewed Noctalia plugin locks and read-only doctor. See [audit findings](docs/AUDIT.md) and [release readiness](docs/RELEASE.md) for remaining native gates.
- Establish an owner handbook for ordinary updates and intentional pin changes; use a single complete source-check command locally and in CI, with version/link checks. Record supported target scope and explicit publication rights gates; preserve existing wallpapers and installed desktop settings. No stable release or additional service is introduced.

- Default both fresh profiles to a closed LocalSend port. Add an explicit, reversible managed-firewall switch with full-table checks, backup and failure recovery; document native packet/VPN acceptance and base-system encryption scope. Existing rules are preserved.
- Pin four reviewed Noctalia plugins for 5.8.0-1. Fresh installs use an integrity-checked local source with Arch Updater, World Clock and Keybind Cheatsheet; Tailscale is opt-in. Hold Home Assistant 2.1.0 pending secret-token metadata. Fall back to the built-in bar if the lock cannot be restored; preserve existing plugin choices and keep upgrades interactive. Enable repository-check timer. Native validation remains pending.

- Consolidate smart updater setup, scope, recovery and native acceptance documentation; record staged test evidence separately from final widget and release gates.

- Add opt-in Noctalia v5 Arch Updater integration through its native custom commands and configuration IPC. Keep interactive updates and separate repository notifications; preserve unrelated widget and shell preferences.

- Add read-only GitHub main and published release checks, structured status output and opt-in deduplicated desktop notifications through a user systemd timer. No automatic Git or package changes.

- Add native updater launchers, read-only official and managed AUR update checks, explicit full recheck and reviewed greeter rebuild options. Install pacman-contrib in the next full upgrade on existing installations.

- Optimize routine updates: retain the required full official upgrade and download retries, skip optional official transactions for matching installed/repository versions, and use one read-only AUR metadata request to avoid unnecessary Yay invocations. Missing or uncertain versions retain the existing install and failure paths.

- Skip unchanged custom greeter rebuilds using a root-owned fingerprint of reviewed inputs, dependency versions and installed executables. Preserve isolated signed builds and upstream fallback; first migration update establishes the record. Native unchanged-update path reported working; final acceptance pending.

- Prepare the first dotfiles-first release candidate. The installer version, README and release guide now agree.
- Support numbered release-candidate tags in signed release tooling without enabling stable signing. Test both development and candidate archive layouts and signatures.
- Add MIT terms for original ArchCrafted contributions and document separate third-party licensing and unresolved wallpaper provenance. Public release remains gated.
- Includes the refactor, fallback fixes, recovery logging, CI compatibility and beginner maintenance guides listed in the development history below. Final native acceptance and recovery remain pending.

## 0.7.0-dev

### Dotfiles-first refactor and release preparation

- Consolidate desktop configuration into tracked Hyprland inputs and personal
  profile seeds; provide commit-based dotfiles export and optional guarded,
  reversible Hyprland Stow ownership. Keep generated themes writable.
- Consolidate official package transactions, service integration, greeter
  version checks and configuration rollback helpers while retaining download
  retry and failure guards.
- Require both LazyVim offline Nord fallback files after the base bootstrap,
  independent of `lazyvim.json`, and verify their deployment before completion.
- Reuse sudo authorization during Yay bootstrap with a temporary makepkg
  configuration; fail safely rather than introducing passwordless sudo.
- Record the original installer log path before installation, require Stow in
  CI and address older ShellCheck diagnostics without removing tests.
- Add beginner installation and routine maintenance instructions, a separate
  custom greeter rebase guide and a repeatable release evidence checklist.
- Native update/reboot, Polkit, keyring and TTY checks reported successful.
  Final clean installation with the two fixes, live restoration and stable
  release gates remain pending. See `docs/RELEASE.md`.

### Earlier development changes

- Replace six application AUR recipe pins and duplicated build code with automatic Yay bootstrap and explicit managed targets. Resolve dependencies through Yay, retain required Brave and optional personal failure handling, preserve official full-upgrade and signature policy, and leave Strata, Bibata and the custom greeter unchanged. Unattended current AUR recipes replace isolated reviewed builds; native acceptance pending.

- Update the custom Noctalia Greeter recipe to official 1.7.3-1 and custom 1.7.3-1.2. All three customization patches apply unchanged to upstream v1.7.3; pin the new source digest, retain signed tag verification and test newer and older version guards. Native package build and login acceptance pending.

- Make fresh personal installs resilient to unreviewed official greeter versions and unavailable custom build dependencies. Keep the signed official greeter, skip custom provisioning and disable ungranted greeter auto-sync. Record the selected mode, update acceptance checks and retry required downloads without replaying failed package writes. Preserve clean-install and security guards; native acceptance pending.

- Consolidate configuration ownership: separate portable Neovim writing files and shell format flags into the dotfiles repository. Keep base LazyVim, desktop integration and Compose generation in ArchCrafted. Migrate known Bash blocks safely; no editor files are overwritten by Compose operations.

- Personal package selection: add GNU Stow, CMake, GCC Fortran, ShellCheck and zram-generator; stop explicitly installing FiraCode Nerd Font. Retain research applications, TeX Live and other fonts. No package removals or swap configuration changes on existing systems. R libraries remain separate.

- Integrate portable scientific XCompose, Right Alt Compose in the personal profile, and the personal LazyVim writing configuration before plugin bootstrap. Add explicit writing-dotfile preview, backup, rollback and private capture; preserve vanilla and existing Bash defaults. Personal plugin lockfile still requires review.

- Consolidate combined installation into one required full Arch package transaction; verify later stages without refreshing again. Centralize personal desktop, greeter build and reviewed AUR dependency lists. Preserve standalone full upgrades, report optional skips with exit status 2, stop on failed package writes and log personal pacman diagnostics. Native acceptance pending.

- Rebrand the project as ArchCrafted. Keep installed-system identifiers stable; use `archcrafted` for new signed release assets and support explicit legacy bootstrap layout selection. No desktop migration or package changes.

- Personal profile: retry missing LazyVim theme generation after Noctalia IPC is ready, preserving native palette generation and live updates. Add first-login acceptance checks. Native fresh-login validation pending.

- Personal profile: make interactive `cat` and `bcat` equivalent and launch Proton VPN once per graphical login when installed. Preserve shell migration safeguards, manual VPN sign-in, user connection settings and vanilla defaults.

- Make firewall loading mandatory during installation and before NetworkManager startup; verify live kernel policies. Disable only the personal top-bar shadow. Deduplicate optional failure reports, guard database consistency during download fallback and reduce repetitive retry test output.

- Personal profile: configure a narrowly scoped IPv4 LocalSend firewall exception for standard Ethernet/Wi-Fi interfaces; preserve vanilla default-deny rules and provide a guarded existing-system migration. Native firewall syntax, post-reboot rules and LocalSend transfers reported working on the test PC.

- Restore selected TeX Live packages; retry downloads, isolate failed optional packages, report failures without aborting required desktop setup. Required upgrade and database guards remain strict. Integrate reviewed LocalSend binary recipe with official dependencies; retain default-deny firewall.

- Personal Bash environment: completion, fzf bindings, zoxide navigation and optional tool aliases; retain Starship and existing user configuration. Remove Btop and select GNOME Keyring for Proton VPN secret storage.

- Personal applications: official packages (research, writing, fonts, VPN, backup, filesystems, TeX Live and command-line tools) and reviewed Quarto, RStudio and Positron AUR recipes in the personal profile; standalone installation and profile updates supported. Vanilla remains unchanged. Native acceptance pending.

- Personal profile: restore proportional Noto Sans generic UI and web font defaults while retaining Maple Mono NF for monospace and explicit desktop typography. Leave Brave preferences unchanged; browser rendering acceptance pending.

- Personal profile: use nord/astronaut.png as the initial desktop and greeter wallpaper; remove the redundant root wallpaper preset (six favorites remain). Existing user wallpapers are not automatically deleted.

- Personal profile: use 1-pixel theme-aware window borders and center floating windows at 75% of logical monitor dimensions on Super+T; preserve gaps, opacity, shadow, blur and existing fullscreen and resize shortcuts. Native visual acceptance pending.

- Personal profile: seed first-login Nord appearance in mutable Sync state, enable native automatic greeter synchronization with the official per-user constrained authorization, and ship seven portable wallpaper/theme favorites. Live dynamic synchronization and favorite selection accepted; clean VM validation pending.

- Personal profile: provision the Noctalia login greeter before first boot with pinned Maple Mono NF and Bibata assets, Nord Dark colors and the default wallpaper. Preserve authentication and mutable Sync state; refuse differing existing configurations. Native fresh-install testing pending.

- Personal profile: select Bibata Modern Classic XCursor at 24 px in Hyprland and GTK 3/4, export the session cursor environment, and retain native GSettings synchronization. Native graphical validation pending.

- Personal profile: Nord Dark and initial default.png wallpaper, non-overwriting wallpaper collection deployment, crop fill and 800 ms fade. Preserve existing wallpaper selections; native visual validation pending.

- Install personal-only Bibata Modern Classic from the SHA-256 pinned v2.0.7 upstream XCursor archive; reject unsafe members and preserve existing themes. Cursor selection and graphical validation are separate.

- Capture Gruvbox automatic mode and personal Hyprland appearance (10 outer gap, 5 inner gap, 2-pixel border, square corners). Existing-desktop reboot persistence: 9/9 performed checks passed; external monitors and fresh-install validation deferred to Phase 3.10.

- Personal profile: enable Noctalia Kitty palette synchronization, retain the generated palette include during profile reapplication, and avoid referencing a missing palette on first login. Preserve managed terminal typography and vanilla defaults. Existing-desktop theme persistence reported working.

- Personal profile: select Fusion and Noctalia custom palettes for Qt 5/6 with per-user palette paths at deployment; preserve unrelated INI settings and generated files. Existing-desktop theme persistence reported working.

- Personal profile: provision official GTK theme dependencies for Noctalia GTK 3/4 templates; retain independent font settings and unchanged vanilla installation. Existing-desktop theme persistence reported working.

- Register Kitty with XDG terminal discovery on fresh installations and personal profile deployments, with rollback support; add a full weekday/month clock and fixed spacer before the anchored Noctalia clock. Native Strata file opening and clock layout acceptance pending.

- Personal profile: set GTK 3/4 and Qt 5/6 fonts to Maple Mono NF 10 pt; merge only toolkit font keys with backup/rollback. Install Qt configuration tools only for the personal profile. Native rendering acceptance pending.

- Make Kitty the sole default terminal in both installer profiles and update launchers, terminal-safe clipboard shortcuts and acceptance checks. Deploy personal Maple Mono NF typography with ligatures enabled and default monitor scaling and cursor magnification at 100%. Preserve manual scaling, local overrides and lid safety.

- Add personal-only Maple Mono NF 7.9 installation from a SHA-256 pinned upstream archive, official Noto fallback fonts and reversible Fontconfig defaults for UI and monospace requests. Request standard and contextual ligatures where supported; explicit application typography remains pending.

- Refine the personal Noctalia top bar with floating square-corner geometry, compact spacing and a minimal widget layout: workspaces only on the left, centered clock, icon-only volume and battery, and no launcher, active-window or control-center buttons. Preserve shortcuts, theme and animations; extend portable capture for widget label preferences. Native visual acceptance pending.

- Reduce lid-state polling interval to 500 ms and suppress the Hyprland logo and splash in the personal profile, using a neutral dark fallback while wallpaper surfaces are absent. Retain monitor rules, last-display safety, verifier guard and tested animations.

- Refine personal shell transitions with 1.2× Noctalia animation speed and 200/150 ms compositor layer fades; capture and restore the two portable shell animation preferences. Preserve window, scratchpad and workspace animations.

- Animate normal workspace changes with matched 300 ms horizontal slides and cubic easing; retain independent dropdown scratchpad and window animations.

- Refine personal window opening/closing with restrained 90% scale and synchronized fades (300/200 ms); shorten border focus transitions to 200 ms while preserving floating, scratchpad, workspace and layer behavior.

- Center personal floating windows at 70% of the active monitor dimensions on Super+T; add smooth geometry and top-origin scratchpad animations without changing layout or monitor management.

- Skip runtime lid timer registration during explicit Hyprland configuration verification, including the desktop apply helper; preserve normal lid behavior and strict validation.

- Add bounded cursor zoom and runtime monitor-scale cycling for simple horizontal display arrangements; leave layout cycling deferred.

- Add automatic personal-profile laptop lid display management with a last-display safety fallback; preserve external monitor rules and logind suspend policy.

- Add personal monitor-only window/workspace movement and focus cycling. Keep layout cycling, scaling and zoom deferred; preserve Super+T and global workspace IDs.

- Consolidate the personal keymap reference and audit expanded workspace chords, modifier-order collisions and deferred shortcuts; preserve all tested runtime bindings.

- Add personal calculator and activity panel shortcuts using existing Noctalia providers; no additional app dependencies.

- Add personal appearance shortcuts for theme settings, wallpapers, per-window opacity, bar visibility, gap toggling and caffeine. Disable the failed notification default-action shortcut while retaining history and DND.

- Add native Noctalia screenshot aliases, annotation, color picker and notification shortcuts to the personal profile; preserve notification history and existing screenshot preferences. Prioritize history on Super+comma, move default-action invocation to Super+Ctrl+comma, and retire the duplicate history shortcut.

- Replace personal hardware/media key dependencies with native Noctalia IPC, including fine adjustments and media-player cycling.

- Add focused-app clipboard shortcuts with terminal-safe copy/paste and native Noctalia history.

- Add eight personal Noctalia Control Center shortcuts for system panels; preserve existing window controls.

- Add personal keyboard resizing and native tabbed groups; move scratchpad insertion to Super+Alt+S.

- Extend the personal keymap with native fullscreen, directional swaps, window cycling and monitor-relative workspace navigation. Retain global workspace IDs.

- Migrate personal keymap essentials to Omarchy-style shortcuts; retain vanilla bindings and existing workspace/media controls.

- Add Strata user PATH setup, GVFS SMB/MTP backends and RealtimeKit; preserve signed installation.
- Automatically configure the native Strata file chooser after sudo authorization is released, preserving existing portal backends.
- Seed the Noctalia theme and stable signed Strata update checks on fresh installs; retain existing Strata settings.
- Disable automatic greeter appearance sync in both profiles without changing authorization policy.

- Add modular personal Hyprland and Noctalia profiles with portable preferences.
- Fix native acceptance for the nftables oneshot loader; live rule inspection remains required.
- Retain the scratchpad shortcut and remove its duplicate screenshot binding.
- Remove tracked Python bytecode; document public-repository hygiene and release gates.

- Create a private screenshot output directory when missing; retain existing files.
- Extend portable Noctalia capture and restoration to include corner radii, workspace pill sizes and screenshot output preferences.
- Document the screenshot shortcuts and fresh-install profile acceptance checks.

- Integrate optional personal profile restoration into the combined installer; record the selected profile.
- Add GitHub CLI and portable Git defaults, with non-destructive standalone setup and private backups.

- Add portable desktop profile capture, validated offline restoration and private rollback backups.
- Include less and Starship in the base manifest; initialize Starship in Bash without replacing user settings.

- Replace development-stage labels with descriptive installer messages and documentation.
- Retain legacy generated configuration markers for compatibility; no installation logic changes.

## 0.6.1-dev

- Fix missing /var/backups on barebones Arch for greeter and firewall backups.
- Install base dependencies before desktop and application integration, including xdg-utils.
- Check application tools before third-party downloads/builds and verify all manifest packages before marking completion.
- Add non-mutating regression tests for the first physical installation failures.

## 0.6.0-dev

- Combine installation stages with inventory, failure marker and deferred LazyVim bootstrap.
- Isolate Brave builds in a temporary restricted system service and require a current reviewed recipe.
- Add official package/Brave update command and development release signing/bootstrap.
- Remove redundant Mesa VA-API virtual package name and declare Brave build dependencies.
- Document snapshot recovery and outstanding dependency-lock and native-test blockers.

## 0.5.0-dev

- Require trusted signatures for official repository packages in mutating actions.
- Add dual-stack nftables firewall and conservative sysctl hardening, deferred to reboot.
- Protect existing firewall and security configuration; log enabled services.
- Fix ShellCheck false positive in mocked service test.

## 0.4.0-dev

- Add PCI vendor graphics detection, Mesa/VA-API, Intel audio firmware and VM Vulkan fallback.
- Enable selected system/user services without restarting the live network.
- Add portal activation integration, fixture tests and acceptance guide.

## 0.3.0-dev

- Add signed Strata installation, reviewed Brave AUR build and managed policies,
  reviewed LazyVim starter bootstrap, application dependencies and MIME/keybindings.
- Require source review pins before application installation; clean VM only.
- Add signature and archive tamper tests.


## 0.2.0-dev

- Add partial official-package desktop installation, upstream Lua integration,
  native Polkit configuration, Noctalia Greeter setup and safe TTY checks.
- Add fixture tests and VM acceptance/recovery instructions.

## 0.1.0-dev

- Added non-destructive installer entry point, private logs and preflight checks.
- Added declarative package manifests and upstream source inventory.
- Added Bash tests and read-only GitHub Actions CI definition.
- Full desktop installation and security configuration remain unimplemented.
