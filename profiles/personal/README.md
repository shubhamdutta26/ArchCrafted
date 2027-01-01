# Personal desktop profile

Baseline: Hyprland 0.57.2 and Noctalia 5.7.0, from the audited desktop.
This optional profile is applied only with `--install --profile personal`.

- `packages/official.txt`: personal applications installed from trusted Arch repositories.
- `packages/aur.txt`: Quarto, RStudio, Positron, LocalSend and Air via Yay; current AUR recipes are used.
- `dotfiles/hypr/.config/hypr/hyprland.lua` (repository root): entry point; loads portable modules, existing
  installer integration, the generated theme, then optional local overrides.
- `dotfiles/hypr/.config/hypr/personal/`: appearance, animations, layout, monitor fallback,
  cursor environment, generic input, keybindings and window rules.
- `noctalia/config.toml`: bar, widgets, palette, templates, clipboard,
  lock screen and idle actions. The disabled custom lock-screen widget's
  monitor-specific placement is not portable and is omitted.
- `local.lua.example`: optional machine-specific monitor and device rules;
  a live `hypr/local.lua` is not part of the tracked profile. The upstream
  example mouse `epic-mouse-v1` is intentionally not applied everywhere.
- `wallpapers/`: future portable assets. No wallpapers were captured.

Installer integration is kept in `dotfiles/hypr/.config/hypr/arch-desktop/` and `config/noctalia/`;
there is no duplicate source of truth. The stage helper assembles both.
Noctalia owns `hypr/noctalia.lua` and regenerates it when the theme changes.
The profile tolerates its absence on first login; generated colors take
precedence over the portable fallback when present. Do not track that file.
The first-login template selections include GTK3, GTK4, Hyprland, Qt, Kitty and btop.
Kitty is the configured terminal; Starship initialization is independent
of Noctalia theme synchronization. LazyVim and Strata templates remain selected
in the profile; actual template availability is determined by Noctalia.

Noctalia loads GUI overrides from its state directory (typically
`~/.local/state/noctalia/settings.toml`) after the TOML configuration.
The capture helper uses the native merged user configuration export, with
credentials omitted, and copies only explicitly supported appearance fields.
The restore helper removes conflicting managed keys from stale GUI overrides.
Capture can report zero changes while restore still proposes consolidating managed
values into the base TOML and removing GUI overrides. Compare effective settings
after login; a nonzero restore preview alone is not proof of a broken profile.
No state files, user-specific paths or display placement are committed here.

## Validate without applying

From the repository root:

```bash
bash tests/test-desktop-profile.sh
stage=$(bash scripts/stage-desktop-profile.sh)
noctalia config validate "$stage/noctalia/config.toml"
NOCTALIA_CONFIG_HOME="$stage" NOCTALIA_STATE_HOME="$stage/state" noctalia config validate
```

On a running test desktop, copy the generated theme into the staging tree
only if present, and check the assembled Lua using the installed compositor:

```bash
if [[ -f ~/.config/hypr/noctalia.lua ]]; then
    cp ~/.config/hypr/noctalia.lua "$stage/hypr/noctalia.lua"
fi
ARCH_DESKTOP_VERIFY_CONFIG=1 Hyprland --verify-config -c "$stage/hypr/hyprland.lua"
```

The command-scoped flag skips the runtime lid timer and its cleanup hook to
work around a Hyprland 0.57.2 verifier crash. It does not disable lid handling
in the live desktop. Do not export this flag globally. Runtime behavior still
requires live testing; the verifier must exit successfully.

Repeat the verification without the staged generated theme to check first
login behavior. Use the apply helper below for validated deployment and rollback; do not manually copy the staging tree.

References: [Hyprland Lua configuration](https://wiki.hypr.land/0.57.0/configuring/core/),
[Noctalia configuration](https://docs.noctalia.dev/noctalia/v5.7.0/configuration/),
[Noctalia theme templates](https://docs.noctalia.dev/noctalia/v5.7.0/theming/app-theming/).

## Capture personal preferences

The vanilla base install uses a monolithic Hyprland entry point. Before
the modular profile is deployed, capture Noctalia only:

```bash
bash scripts/capture-desktop.sh --noctalia-only
bash scripts/capture-desktop.sh --noctalia-only --write
git --no-pager diff -- profiles/personal/
```

After deployment, edit `~/.config/hypr/personal/*.lua` and change Noctalia
preferences in its GUI. Preview and then write the portable profile:

```bash
bash scripts/capture-desktop.sh
bash scripts/capture-desktop.sh --write
git --no-pager diff -- profiles/personal/
```

Capture requires Python 3.11+ (standard library only) and Noctalia 5.7's
`config export --credentials omit` and `config validate` commands. Export
includes explicit GUI settings and user TOML; missing fields retain the
tracked profile value. This is intentionally a limited allowlist: the default
bar's layout and widgets, builtin theme/mode and template selections,
control center, clock/network/Bluetooth/tray options, corner radii, workspace
pill sizes, active-window title length and scrolling, and screenshot output preferences. Screenshot output is always
portable: `~/Pictures/Screenshots`; local absolute paths and external screenshot
commands are not captured. New supported fields are seeded with defaults for
older profiles and written to the tracked profile by capture. It does
not capture arbitrary widget configuration, custom palettes, wallpaper assets,
monitor-specific bars, plugins, credentials or runtime state. Security and
idle settings remain as curated in the tracked profile. Custom theme sources
are rejected rather than partially captured.

Full capture requires the unchanged modular entry point and installer
integration; it copies only the seven portable modules. The monitor
fallback, `local.lua`, generated `noctalia.lua` and installer files are not
captured. Put per-device rules and monitor settings in `local.lua`. Lua
syntax is checked with `luac` when available. Native Hyprland verification
of the staged result is still recommended before commit.

Preview only reports changed file names; `--write` updates the repository
files, not the desktop. No commit or push is automatic. Validation happens
before writes, each file replacement is atomic, and Git provides the recovery
point for the tracked profile. Always review the diff for private values
(including command strings or paths in Lua); filtering is not a secret
scanner. Do not capture from a machine whose desired settings are not yet
reflected in Noctalia's export. No reboot is needed.

## Personal keymap

See the complete [personal keybinding reference](../../docs/KEYBINDINGS.md)
for active shortcuts, terminal-specific behavior, and deferred features.
The personal profile loads shared integrations before replacing their default
bindings. The vanilla keymap is unchanged.

## Bar and window appearance

The 34 px personal bar has square corners, 10 px margins and widget spacing,
12 px padding and a shadow. The bar and Kitty use 94% background opacity.
Hyprland adds no global transparency. Adjacent tiles have two 5 px inner
gaps and the outer gap is 10 px. The 2 px borders follow Noctalia, with a
Nord fallback during startup. Inactive windows dim by 6%. The scratchpad
keeps the same border with its existing 30 px inset.

On an existing PC, preview with `archcrafted-update --plan`. After logout,
run `archcrafted-update --finish` from a local TTY. Review the file list
before confirming. The bar update only offers recognized previous defaults
and skips GUI overrides. Use the printed desktop backup ID with
`bash scripts/apply-desktop.sh --rollback BACKUP_ID` from a logged-out TTY
to restore the previous files.

After applying, check the bar on the smallest and largest displays, icon-only volume and battery,
workspace indicators, tray drawer, remaining widgets, fullscreen behavior,
monitor hotplug and the lid-open/close regression tests. Confirm that no
widget overlaps the clock and that tiled windows reserve the bar area.
Adjust using Noctalia Settings and capture only after successful testing.

## Screenshots and appearance

Both combined installations create `~/Pictures/Screenshots` if missing. The
personal profile uses Noctalia screenshot output defaults (PNG, clipboard,
frozen region selection, no cursor). Change these preferences in the GUI and
capture them; use PNG for lossless output. Existing screenshot files are never
copied or deleted. On an existing desktop create the folder without restoring
configuration:

```bash
python3 scripts/desktop_preferences.py
```

The tracked personal keybindings include these original screenshot shortcuts,
plus the additional shortcuts in the [keybinding reference](../../docs/KEYBINDINGS.md#screenshots-and-notifications). If adding them to another configuration,
first check for existing bindings.
`Super + Alt + S` moves a window to the scratchpad; the old `Super + Shift + S` binding is retired.

```lua
hl.bind("Print", hl.dsp.exec_cmd("noctalia msg screenshot-region --annotate"))
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("noctalia msg screenshot-fullscreen"))
hl.bind("CTRL + Print", hl.dsp.exec_cmd("noctalia msg screenshot-window --annotate"))
```

Reload Hyprland, test the shortcuts and capture the live profile before
committing. Window capture depends on compositor protocol support. See
[Noctalia screenshot settings](https://docs.noctalia.dev/noctalia/v5.7.0/desktop/screenshots/).

## Apply and roll back

A combined fresh installation with `bash install.sh --install --profile personal`
restores this profile after all base components and LazyVim, before first login.
The default combined install still uses vanilla appearance. Both initialize
Starship, Git defaults and the screenshot directory. On an existing Arch system without Starship,
install it with a full upgrade (do not rerun the base installer):

```bash
sudo pacman -Syu --needed starship
```

From the repository, preview the restore (native Hyprland and Noctalia validators
run against temporary configuration; no live configuration is changed):

```bash
bash scripts/apply-desktop.sh
```

Capture any desired Noctalia GUI settings before restoring. Existing monolithic
Hyprland changes are not automatically migrated: save them independently first.
Log out of the desktop and switch to a local text console (Ctrl+Alt+F3), log in
as your ordinary user and return to the repository. Do not use sudo:

```bash
bash scripts/apply-desktop.sh --apply
```

The script replaces only the listed managed Hyprland files, preserves
`hypr/local.lua` and the generated `hypr/noctalia.lua`, overlays the profile's
Noctalia values onto the existing user TOML, and removes only conflicting keys
from GUI overrides (`settings.toml`). Unrelated settings remain, although TOML
comments/formatting can change. Additional Noctalia TOML and custom includes
require manual review. The script also adds a guarded Starship initialization to
`.bashrc` if not already present. It leaves Noctalia's generated Starship theme
alone. No package transaction, restart, reboot, commit or push is performed.

Before modifying any files, the script saves changed originals and their modes,
including records for previously absent files, in a private directory under
`~/.local/state/arch-desktop/desktop-backups/`. Backups may contain private
configuration: do not share or commit them. A file-write failure triggers an
attempt to restore the original files automatically. Each file replacement is
atomic; a sudden power failure is not a multi-file atomic transaction. Empty
new directories can remain after rollback. Keep an independent backup as well.

Return to the greeter (typically Ctrl+Alt+F1) and log in again. If the desktop
fails, return to the TTY, ensure Hyprland and Noctalia have stopped, and run:

```bash
bash scripts/apply-desktop.sh --list-backups
bash scripts/apply-desktop.sh --rollback backup-REPLACE_WITH_ID
```

Choose the ID printed by the original apply operation. Rollback saves another
backup of the current files before restoring the selected snapshot; it does
not uninstall Starship or undo other package changes, or delete the screenshot
directory or its contents. Generated theme files,
wallpapers, greeter appearance and runtime state outside `settings.toml` are
not rolled back. Re-login to regenerate the theme. Native acceptance testing
on a disposable machine is required before using on a primary system.

### Laptop lid (clamshell mode)

The personal profile checks readable ACPI lid state every 500 ms inside
Hyprland. It disables internal eDP/LVDS/DSI panels when closed and an independent
physical external output is enabled, and restores them with preferred mode,
automatic placement and 100% scale when reopened. If the final external output is
removed or the lid state is unreadable, the internal panel is restored as a
safety fallback. No external output rule or systemd-logind policy is changed.
Desktop machines without a readable ACPI lid file do not start this timer.
Set `ARCH_DESKTOP_AUTO_LID = false` in `~/.config/hypr/local.lua` before a
configuration reload to opt out (for example, if using custom panel rules).
The automatic panel rule uses portable defaults rather than preserving custom
internal-monitor modes or scales. External monitor placement is independent.

The personal profile uses a neutral dark compositor background without Hyprland
logo or splash text when Noctalia wallpaper surfaces are temporarily absent.
This reduces visual distraction during output changes but does not animate
physical display modesetting or guarantee flicker-free hotplug.

## Typography (Phase 3.2a and terminal migration)

The personal profile uses Noto Sans for generic sans-serif, system-ui and
system requests, and Maple Mono NF for monospace (with Noto Sans Mono fallback).
Noto Serif, Noto Color Emoji and Noto CJK remain available. This avoids forcing
monospaced typography into Brave websites and other proportional text. Noctalia
explicitly selects Maple Mono NF; Qt, Kitty and the greeter retain their
explicit Maple settings. GTK uses proportional Noto Sans 10. Brave preferences and website font choices are not
modified. Other applications relying on generic UI fonts may use Noto Sans. The managed Fontconfig fragment is backed up and
restored by `apply-desktop.sh`; other font configuration is not overwritten.
Fontconfig requests contextual and standard ligatures for Maple; applications
may ignore these features. Kitty explicitly uses Maple Mono NF with ligatures
enabled; GTK and Qt application-specific settings are described below.

Fresh personal installs install the official Noto packages and download the
reviewed upstream Maple Mono NF 7.9 ZIP (SHA-256 pinned in the script). No AUR
helper or third-party repository is used. Existing installations: from the
repository root, as the ordinary user, run:

```bash
sudo pacman -Syu --needed noto-fonts noto-fonts-emoji noto-fonts-cjk
python3 scripts/install-personal-fonts.py
```

Then preview and apply the personal profile from a logged-out local TTY.
Check `fc-match sans-serif`, `fc-match system-ui`, `fc-match monospace`,
`fc-match serif` and `fc-match emoji`. Restart applications. Fonts live under
`~/.local/share/fonts/arch-desktop-maple-mono-nf-7.9`; an existing directory
is retained rather than overwritten. Rollback of the desktop profile restores
the Fontconfig fragment but does not uninstall fonts or Noto packages.
Review any existing local Fontconfig overrides if matching differs.

### Kitty and display defaults

Both installers install Kitty from Arch Extra. The personal profile deploys
`~/.config/kitty/kitty.conf` with Maple Mono NF, automatic weight/style selection,
11 pt text and ligatures enabled. This file participates in profile backup and
rollback; capture does not import arbitrary terminal settings. Kitty follows
Noctalia via its built-in template (see Phase 3.3d). The shared `TERMINAL` environment
variable directs Noctalia terminal applications to Kitty. Manual monitor scale
cycling is unchanged; personal fallback rules use 100% scale, and cursor zoom
starts at 1x. Machine-specific `local.lua` overrides still take precedence.


### GTK and Qt typography (Phase 3.2c)

The personal profile merges GTK 3/4 `gtk-font-name` (Noto Sans 10 pt) and Qt
5/6 `[Fonts]` (Maple Mono NF, 10 pt) into existing INI files; unrelated values
are retained, although INI formatting/comments may be normalized when changed.
Qt uses `QT_QPA_PLATFORMTHEME=qt5ct:qt6ct` in the personal Hyprland session.
The personal installer adds `qt5ct` and `qt6ct`. On an existing installation,
install these with `sudo pacman -Syu --needed qt5ct qt6ct`, then apply from a
local TTY using `bash scripts/apply-desktop.sh --apply`.
Noctalia owns its generated colors/CSS; see the Phase 3.3 sections below.
Existing GTK GSettings or app-specific preferences may override these defaults. Check the actual application font before changing any settings.
No forced toolkit DPI or scale factor is used. Kitty remains at 11 pt.

### GTK palette synchronization (Phase 3.3b)

Noctalia's existing `gtk3` and `gtk4` templates own the generated palette
and GTK imports. Both installers add the official Arch packages
`adw-gtk-theme`, `gtk4` and `gsettings-desktop-schemas` through the shared desktop
manifest. Both also select the native btop template. See
[default applications](../../docs/DEFAULT-APPLICATIONS.md#theme-verification) for testing.
No additional theme manager, fixed GTK theme environment variable, or custom
CSS is deployed. GTK font settings remain managed separately.

For an existing installation, run as the normal desktop user:

```bash
sudo pacman -Syu --needed adw-gtk-theme gtk4 gsettings-desktop-schemas
```

Before changing the palette, back up existing GTK configuration directories
and record `gsettings get org.gnome.desktop.interface gtk-theme` and
`gsettings get org.gnome.desktop.interface color-scheme`. In Noctalia settings,
verify that GTK 3 and GTK 4 templates are enabled; switch to light and back to
dark to regenerate colors. Check the generated `noctalia.css` and its import
in each toolkit's `gtk.css`, the active GTK theme and the system color scheme.
Restart GTK apps as needed. Test with `gtk3-demo` and `gtk4-demo` if available.
Verify Maple Mono NF is unchanged. Do not commit generated CSS or local state.
GTK and Qt theme persistence was reported working on the existing desktop;
apps may not honor every palette token. Fresh-install acceptance remains pending.
See [Noctalia GTK/Qt setup](https://docs.noctalia.dev/noctalia/v5.7.0/templates/official/gtk-qt/).

### Qt palette synchronization (Phase 3.3c)

The personal profile selects Fusion and enables the custom palette in both
Qt configuration tools. The deployment helper resolves `color_scheme_path`
to the target user's `.config/qt5ct/colors/noctalia.conf` or
`.config/qt6ct/colors/noctalia.conf` at apply time. Other INI keys (such as icon
preferences and dialog settings) are preserved, and the managed settings are
backed up for rollback. No user-specific path is stored in the profile.
Noctalia's existing Qt template generates the palettes; the installer does not
create or overwrite them. On first login the palette may be unavailable until
Noctalia generates it. Reopen Qt apps after palette changes if necessary.
Existing installations with the palette already selected need no live changes.
Verify both Qt configuration tools in light and dark mode. Vanilla is unchanged.

### Kitty palette synchronization (Phase 3.3d)

The personal profile enables the built-in `kitty` template. Noctalia generates
`~/.config/kitty/themes/noctalia.conf`, adds `include themes/noctalia.conf` to
Kitty's configuration and signals running Kitty instances to reload. The
profile retains the include on reapplication when the generated palette exists;
first-login deployment does not reference a missing palette. Generated colors
remain unmanaged and are not backed up or committed by the profile. Existing
installations can enable Kitty in Noctalia Settings → Templates without applying
the entire profile or installing additional packages. Back up local Kitty settings
first. Verify the include appears once, change palettes and test an existing and
a new terminal, then check typography and ligatures. Vanilla is unchanged.
Kitty theme persistence and palette switching were reported working on the
existing desktop. Fresh-install acceptance remains pending.

### Personal theme defaults and validation (Phase 3.3)

The captured personal defaults select Nord Dark and linked shell/system
color-scheme synchronization. Built-in templates are GTK 3/4, Hyprland, Kitty
and Qt; community templates are LazyVim and Strata. The personal Noctalia
startup hook checks both LazyVim generated files and the Strata theme file,
retrying template application up to six times with ten-second pauses when
files are missing. Community template downloads require network access on
first login. The hook never switches the active palette or overwrites app
preferences. If the network remains unavailable, connect and run
`noctalia msg templates-apply` manually; check `:echo g:colors_name` in
Neovim for `noctalia`. The personal profile also installs a local Nord Dark
fallback (`archcrafted_nord`) before first login, independent of the network.
The editor prefers the generated `noctalia` scheme when available, and retries
for two minutes if opened before generation. It stops retrying if the user
changes themes. The local fallback approximates Nord Dark; it does not replace
or modify the community template. The upstream Hyprland update-news dialog is
disabled by the shared integration, without disabling upgrades.
Startup failures can be inspected with `journalctl -b -t archcrafted-startup`.
Hyprland uses outer gaps of 10, inner gaps of 5, a 2-pixel border and square
corners. Noctalia owns generated palettes; do not commit generated files or
local machine configuration.

The existing desktop passed all nine performed reboot-persistence checks
reported on 2026-12-11, including theme retention, palette switching,
typography, window appearance, keybindings and animations. External-monitor
arrangement was not tested. End-to-end fresh-install and external-monitor
validation remain Phase 3.10 acceptance gates; neither is claimed as passed.

### Wallpaper directory (Phase 3.4a)

Noctalia remains the sole wallpaper manager. Personal deployment copies images
from the repository's root `wallpapers/` into `~/Pictures/Wallpapers`, retaining
subdirectories. Existing files are never overwritten or removed; unsafe paths
are rejected. The collection must include `nord/astronaut.png`. On first login the
profile selects that image and Nord Dark, with crop fill, an 800 ms fade and
rotation disabled. Existing wallpaper choices in configuration or GUI state
are retained. The user may change the wallpaper via Super+Ctrl+W.

On an existing desktop, run as the normal user from the repository:

```bash
python3 scripts/install_personal_wallpapers.py
noctalia msg wallpaper-set "$HOME/Pictures/Wallpapers/nord/astronaut.png"
```

The image copy is independent of configuration rollback: copied wallpaper assets
remain in Pictures after rollback. The vanilla profile is unchanged. Review
wallpaper redistribution rights before sharing the repository.

### Bibata cursor installation (Phase 3.4d)

The personal installer downloads the upstream Bibata Modern Classic v2.0.7
XCursor archive, verifies its pinned SHA-256, and installs it under
`~/.local/share/icons/Bibata-Modern-Classic`. Vanilla is unchanged. The
archive is not committed. Existing identical themes are retained; differing
files or unsafe paths require manual review. The archive metadata still
labels the theme v2.0.6; the pin identifies the v2.0.7 release asset.

On an existing desktop, install from the reviewed local archive as your
normal user:

```bash
python3 scripts/install-personal-cursor.py ~/Downloads/Bibata-Modern-Classic.tar.xz
```

### Cursor selection (Phase 3.4e)

The personal Hyprland environment selects Bibata Modern Classic at 24 px via
`XCURSOR_THEME` and `XCURSOR_SIZE`, disables native hyprcursor in favor of
XCursor, and exports the cursor environment to D-Bus/systemd activation.
Hyprland's GSettings synchronization remains enabled. GTK 3/4 cursor keys
are merged with existing toolkit settings using the profile backup mechanism.
Qt, Noctalia and other session applications inherit the XCursor environment;
application-specific behavior must be verified after a fresh graphical login.
This does not configure the separate login greeter or change vanilla defaults.

After installing the cursor archive, log out and apply the personal profile
from a local TTY with `bash scripts/apply-desktop.sh --apply`, then log in.
Check the cursor over the wallpaper, shell, terminal, browser and GTK/Qt apps.
If GTK preferences remain stale, set `org.gnome.desktop.interface` keys
`cursor-theme` to `Bibata-Modern-Classic` and `cursor-size` to `24` with
`gsettings`. These manual GSettings changes are outside file rollback.
Do not use `hyprctl setcursor` as the sole activation method for this XCursor
archive. Native graphical and reboot validation are pending.

### Login screen (Phase 3.8)

The full personal installer provisions Noctalia Greeter before the first boot.
The separate greeter account needs system-wide fonts, cursors and a readable
wallpaper. The installer reuses the existing pinned archive validators and
installs root-owned assets under `/usr/local/share`. It refuses symlinked
paths and differing existing asset directories or nonempty greeter configs.
No login service is started; the existing greetd/PAM setup is unchanged.
The vanilla workflow does not run this provisioner.

`greeter/greeter.toml` contains initial Nord Dark colors, Maple Mono NF,
Bibata 24 px, square corners, 64/18 px clock/date and the repository default
wallpaper. The Nord role mapping is a portable default, not an export of the
current desktop palette. To capture the exact colors after selecting Nord Dark
and running native Greeter Sync, use:

```bash
sudo cat /var/lib/noctalia-greeter/sync.toml | python3 scripts/capture-personal-greeter-palette.py
```

The helper imports only the 16 color roles, validates hex values, and updates
the tracked TOML. It does not copy live state or change the login screen.
The tracked greeter TOML is a seed template: the installer separates its initial
palette, dark mode and wallpaper into mutable `sync.toml` and puts only static
font, cursor, clock and layout settings in `greeter.toml`. Existing Sync
appearance is never replaced. Native auto-sync is enabled in the personal
profile; the full personal installer uses the packaged `passwordless-sync enable`
command for the installing login user only. No general sudo permission or login
bypass is granted. Vanilla retains Noctalia's default disabled auto-sync.
To revoke the grant: `sudo noctalia-greeter passwordless-sync disable "$USER"`.
Disable Auto-Sync in Noctalia settings if you do not want prompted synchronization.
No username, monitor connector or mutable `sync.toml` is tracked; the greeter uses a default scale of 1.0.

The custom greeter uses `[appearance.scheme_wallpapers]` in the tracked
`greeter/greeter.toml`. Paths are under `/usr/local/share/arch-desktop/greeter/`
and their relative paths must match files under the repository `wallpapers/`
folder. The provisioner copies and validates the mapped PNG/JPEG images.
To add a theme, add its image and an entry in this table; Synced and unmapped
schemes use the ordinary wallpaper. Theme selection is local to the greeter,
not a request to change the desktop. Set `corner_radius_scale` explicitly
in the greeter config if rounded corners are desired.

Six portable wallpaper favorites are provided: Nord, Gruvbox and Catppuccin
light/dark presets matching the repository folders. Select favorites from the wallpaper
picker to restore wallpaper and palette together; choosing a palette alone does
not change the wallpaper. Existing local favorites and GUI overrides are retained
on profile reapplication. Capture preserves the tracked favorites, not local paths.
The existing user-level font/cursor setup is unchanged (archives are retrieved
again for the user installation). Do not run the full installer on a working
system. The full personal installer builds the reviewed custom greeter; profile reapplication alone does not replace the system greeter.
Validate on a clean Arch VM before release; test login, logout, cursor and
font appearance, wallpaper, and monitor handling. If login fails, use a TTY
and inspect `journalctl -b -u greetd`.

### Personal Bash tools

The personal profile adds a guarded block to `~/.bashrc`, backed up with
the desktop transaction. Existing editor preferences and unrelated aliases are
retained; the personal profile intentionally sets interactive ls, ll, la, cat and bcat.
Open a new Bash terminal to activate the changes.

- `Ctrl+R`: fuzzy history; `Ctrl+T`: fuzzy files; `Alt+C`: fuzzy directory selection.
- `cd NAME` (or `z NAME`) and `cdi` (or `zi`): zoxide navigation (visit directories first). Existing custom cd/z initialization is left alone.
- `ls`, `ls -l`, `ll`: identical long Eza listings with icons; `ls -la` and `la` include hidden files; `lt` displays a tree.
- `cat FILE` or `bcat FILE`: identical syntax-highlighted bat output; `ff`: [compact ArchCrafted overview](../../docs/FASTFETCH.md). Use `fastfetch` for full output.
- `Tab`: Bash completion; Neovim is the default editor if unset.

Use `builtin cd`, `command ls` or `command cat` for the original commands.
`rm` remains unchanged, as do non-interactive shells. Starship continues using
its existing theme. No global npm packages, auto-started
Fastfetch, or new credentials are configured. Existing installations can
apply only the shell block with `python3 scripts/personal_shell.py` as a
normal user; the script backs up `.bashrc` before writing and upgrades the
exact previous managed block without duplicating it.

### Proton VPN startup

The personal Hyprland session imports the graphical D-Bus environment and
initializes the GNOME Keyring daemon, then waits for Secret Service and
NetworkManager before launching `protonvpn-app`, if installed. Fast unsuccessful
exits are retried; a normal exit is never restarted. The fresh personal installer
also adds optional PAM hooks to the standard greetd stack, backing up the
original under `/var/backups/arch-desktop-greetd-pam.*`. Nonstandard PAM
configurations are left alone with a warning. The login keyring password must
match the Linux account password for automatic unlock; existing credentials are
not modified. To enable this integration on an existing personal system, run
`sudo python3 -B scripts/setup-greetd-keyring.py` from the repository.
The readiness loop is bounded; failure is logged with the
`archcrafted-startup` tag. Sign in manually the first time. In Proton VPN Settings > General,
configure Auto connect and optionally Start app minimized. These settings are
not written by the installer. Do not add a second independent autostart entry.
This does not establish a VPN before graphical login or guarantee a connection
before other applications start; the existing mandatory firewall is unchanged.

### Personal writing dotfiles

The personal installer installs the base LazyVim starter and a scientific
`~/.XCompose`. Right Alt is Compose by default. Portable Neovim writing files
and shell format flags are owned by a separate dotfiles repository. See
[the dotfiles guide](../../docs/DOTFILES.md) for Compose and migration guidance.
