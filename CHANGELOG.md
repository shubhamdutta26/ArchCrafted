# Changelog

## Unreleased

- Personal desktop users can open [ArchCrafted tools](docs/ARCHCRAFTED-MENU.md) with Super+M.

- Both Hyprland profiles now start eligible XDG applications after importing the
  session environment. Existing PCs can apply the change with `archcrafted-update --finish` from a TTY.

- Personal desktop: replace the former X11 launch policy for Brave, Zettlr,
  RStudio and Positron with native Wayland and Fcitx5 Compose support; include
  Chromium and Signal. Add a supervised session service and reviewed migration,
  preserve private Compose and unrelated launcher flags, and retain XWayland
  for compatibility. Native acceptance beyond the Brave manual test is pending.

- Super+K searches live keyboard shortcuts in the native Noctalia launcher
  on both profiles. Fresh installs check dmenu support. Existing PCs can
  retire the former plugin with a backed-up review in `archcrafted-update --finish`.

- Package updates now explain when to restart, sign out or review desktop
  settings. Routine checks remain available in the update log.

- Preview changes on an existing PC with `archcrafted-update --plan`.
  The updater offers missing official packages, maintenance timers, launchers,
  application defaults and selected managed desktop files. Review deferred
  changes with `archcrafted-update --finish` after logout. Local edits are
  preserved by default.
- Add read-only `archcrafted-doctor` diagnostics for installation state,
  packages, services, desktop configuration, security and hardware.
- Refine Personal window spacing, focus, shadows, bar appearance and animations.
  Protect the different theme defaults of both profiles with regression tests.
- Share home directory and XDG checks between desktop and Git setup. Validate
  LocalSend backup paths and clear temporary sudo authorization on exit.
- Record the last installation stage entered and report the original log
  location after an interruption. Distinguish optional failures from an
  incomplete installation and preserve the installation lock.
- Separate first installation, everyday updates and older-PC upgrades in
  [Start here](docs/START-HERE.md). Add [troubleshooting by symptom](docs/TROUBLESHOOTING.md)
  and checks for documentation links, command options and release instructions.

## 0.8.0-rc.1

- Add a lightweight Super+Alt+P Package Manager to both profiles using existing Kitty, fzf, Pacman and Yay. Search official/AUR package names, mark installed packages, preview details and select multiple packages. Launch centered at 80% monitor width and 75% height; retain Noctalia's terminal theme and the native cheatsheet description. Deploy through fresh application installation and personal-profile apply/rollback; preserve the previous local test script and interactive AUR authorization. Add offline and documented native acceptance checks.

- Install gThumb (Thumbnails), Celluloid, Baobab and btop from the official repositories in both fresh profiles. Register common image and media associations, enable shared Noctalia GTK 3/4 and btop templates, and seed the btop theme preference only when absent on a fresh installation. Preserve existing MIME choices and btop settings; no gThumb-specific launcher override or background theme service. Document existing-PC setup and offline regression tests; native GUI acceptance pending.

- Derive the reviewed personal Noctalia greeter custom pkgrel from ordinary integer Arch rebuilds of the pinned upstream version (for example, official 1.7.3-2 becomes custom 1.7.3-2.2). Version-specific fingerprints, isolated signed-source and patch checks, downgrade protection and matching official fallback remain mandatory; new upstream versions, epochs and fractional releases require review.
- Validate the effective Noctalia configuration after system updates and request official plugin updates in a running graphical session. Keep background auto-updates off; opt in to community sources per run with `archcrafted-update --community-plugins`. Warn without changing the package result on maintenance errors; do not restart the shell. Offline fixtures cover failure and routing; native acceptance pending.

- Enable and verify the packaged Pacman cache cleanup timer for fresh vanilla and personal installations with upstream scheduling and retention unchanged. Document one-time enablement on existing PCs; test both installer plans and failed timer verification.

- Enable and verify the packaged periodic TRIM timer for fresh vanilla and personal installations. Preserve deferred service activation; document one-time enablement on existing PCs and cover both plans and service verification in offline fixtures.

- Replace signal-based sudo keepalive shutdown with a private stop channel and timed shell read, eliminating startup and sleep-child races. Reap the worker (including any in-flight refresh) before sudo invalidation; add deterministic stop-before-read, rapid-restart and already-exited-worker fixtures.

- Preserve Pacman’s native terminal progress, prompts and warnings during official downloads/upgrades, optional package installation, and custom/official greeter transactions. Record command and exit status in the private installer log instead of piping package output through tee; keep isolated greeter build diagnostics and Pacman’s own transaction log. Add terminal-stream regression fixtures; native progress verification pending.

- Stop and reap sudo keepalives before every AUR phase in the updater and full/standalone installers. Clear cached authorization, enable interactive recipe/transaction review (including fresh Yay bootstrap), and use private non-caching sudo settings for makepkg and Yay. Extra authentication is intentional; no permanent sudo configuration changes or sandbox claims. Add offline authorization-boundary and refresh-race fixtures; native acceptance pending.

- Recover an unusable installed Yay by reviewing and building source `yay` against current system libraries, forcing reinstallation without `--needed` and retaining interactive conflict approval for replacement of `yay-bin`. Verify the database and executable, stop on failure and avoid redundant self-updates; preserve normal fresh binary bootstrap. Add offline success/failure coverage; native recovery acceptance pending.

- Check and offer interactive upgrades for additional installed AUR packages with newer published versions, including widget/CLI detection. Keep managed package/greeter targets excluded from the general upgrade, invalidate the sudo keepalive before this new stage, preserve fresh installations, and report incomplete upgrades. Add offline coverage; native acceptance pending.

- Allow Pacman's normal confirmation and conflict-resolution prompts during full official upgrades on both installed profiles, including all updater modes. Preserve noninteractive download-only retries and fresh installation; stop before greeter/AUR updates if the full upgrade is declined or fails. Add offline confirmation-path coverage.

- Add opt-in, guarded Snapper setup for the reviewed single-device Btrfs @ layout with a separate systemd-boot ESP. Pair native snap-pac hooks with verified EFI copies and a sibling @snapshots mount; preserve home, logs and cache subvolumes. Document live-USB recovery, independent backups, retention and offline test coverage; native installation and rollback acceptance pending.

- Review recent official Arch news before update transactions, prompting only on the first or changed feed (or unavailable news). List pending package configuration files with output-only pacdiff after updates, preserving the package result and leaving AUR recipe approval unchanged. Add offline tests; live feed and native update acceptance pending.

- Restore and verify the matching official Noctalia greeter when a reviewed custom rebuild fails before installation during an update; warn and continue AUR updates. Keep package-write failures and unsafe recovery fatal, preserve custom-build retries, and document TTY recovery. Add offline failure-path fixtures; native login acceptance pending.

- Protect interactive system updates with a temporary systemd idle/sleep block inhibitor at the shared installer entry point. Abort if the inhibitor is unavailable; keep read-only checks and Noctalia preferences unchanged. Add offline routing/failure fixtures and a short-timeout native acceptance test.

- Seed the Noctalia Arch Updater, Weather and World Clock on fresh installs; the personal profile adds Tailscale and Home Assistant in the right lane. Enable the repository-check timer, keep upgrades interactive and preserve user plugin choices on later profile application.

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
