# Personal keyboard shortcuts

Reference for the personal profile (Hyprland 0.57.2 / Noctalia 5.7.0).
Source of truth: [keybindings.lua](../dotfiles/hypr/.config/hypr/personal/keybindings.lua).
Both profiles share the searchable Super+K cheatsheet and Super+Alt+P Package Manager. The installer deploys
the personal keymap when invoked with
`bash install.sh --install --profile personal`.

| Modifier | Purpose |
|---|---|
| Super | Core menus, windows, workspaces and clipboard |
| Super+Shift | Apps, with exceptions for window actions and toggles |
| Super+Ctrl | System panels and controls |
| Super+Ctrl+Alt | Quick actions and variants |
| Alt | Variants and window/group navigation |

`Super` means the Windows/logo key. A slash between shortcuts lists alternatives;
all listed bindings use the same physical keys as the Lua configuration.

## Searchable keybind cheatsheet (both profiles)

Press **Super+K** to search the active shortcuts in Noctalia. Type an action
such as `terminal` or `scratchpad`. Use the arrow keys to browse and Esc to
close. Enter closes the picker without running the selected action.
**Super+Space** still opens the regular launcher.

The shared Hyprland integration reads `hyprctl binds -j` each time and sends
described bindings to `noctalia dmenu`. Add a description to custom bindings
so they appear. If the picker does not open, try
`printf 'Test\tSuper + K\n' | noctalia dmenu -p "Keyboard Shortcuts"`
in the running desktop. Use a Noctalia version with dmenu support.

On existing PCs follow the [Super+K upgrade](MIGRATIONS.md#keyboard-shortcuts).
The updater offers to retire the previous plugin after installing the picker.
No category refresh or first-login helper is required.
Run `bash tests/test-keybind-cheatsheet-live.sh --personal` to check the live
bindings (omit `--personal` on vanilla).

## Essential shortcuts and applications

The personal profile loads the shared installer integrations first, then replaces
only their default bindings, except for the shared cheatsheet and Package Manager. The vanilla
profile otherwise retains its original keymap.

| Shortcut | Action |
|---|---|
| Super+Space | Noctalia launcher |
| Super+M | [ArchCrafted tools](ARCHCRAFTED-MENU.md) in Noctalia dmenu (personal) |
| Super+K | Search keyboard shortcuts |
| Super+Alt+P | Package Manager (official repositories and AUR, both profiles) |
| Super+Escape | Noctalia session menu |
| Super+Ctrl+L | Lock session |
| Super+Return | Kitty |
| Super+B | Search browser bookmarks in Noctalia |
| Super+Shift+Return / Super+Shift+B | Brave |
| Super+Shift+Alt+B | Brave private window |
| Super+Shift+F | Default file manager (Strata) |
| Super+Shift+N | Neovim / LazyVim in Kitty |
| Super+Shift+R | RStudio |
| Super+Shift+P | Positron |
| Super+Shift+K | Zettlr |
| Super+Shift+Z | Zotero |
| Super+W / Super+Q | Close active window |
| Super+T | Toggle floating (centered, 70% of monitor width and height) |

Super+B replaces the vanilla Brave shortcut. The vanilla Super+E/L/M/R bindings are retired in this profile.
Super+C/V now perform clipboard actions. Keep a terminal open while testing;
check `~/.config/hypr/local.lua` for conflicting machine-specific overrides.

## Package Manager (both profiles)

Press **Super+Alt+P** to open the package browser in a centered floating Kitty
window sized to 80% of the current monitor's width and 75% of its height.
It inherits Kitty's Noctalia-generated palette. No separate theme, service or
additional package is required.

- Type a package name to search official repositories and the AUR.
- `[installed]` marks packages present in Pacman's local database, including
  installed AUR packages; it does not indicate whether an update is available.
- The right panel shows package information from Yay. Tab selects multiple
  packages; Enter starts an interactive Yay transaction; Esc cancels without
  installing anything. Already-current packages are skipped with `--needed`.
- Review the package transaction and any AUR recipes; the browser uses the
  installer's non-caching sudo policy and private temporary Yay/makepkg
  configuration. It does not refresh the package databases, uninstall packages,
  or replace the full system updater. Run `archcrafted-update` regularly.

The launcher is deployed to `~/.local/share/archcrafted/package-browser.sh` on
fresh installs and when applying the personal profile. The shared application
binding and rule are in
[applications.lua](../dotfiles/hypr/.config/hypr/arch-desktop/applications.lua).
The live description is **Package Manager** in the picker. See [existing-PC setup](MAINTENANCE.md#package-manager-on-existing-pcs)
for deployment, including the previous local test implementation.

## Windows and workspaces

| Shortcut | Action |
|---|---|
| Super+F | Toggle fullscreen |
| Super+Ctrl+F | Client fullscreen inside the existing tile (app support varies) |
| Alt+Tab / Alt+Shift+Tab | Cycle next / previous window |
| Super+L | Toggle Dwindle and Scrolling on the current numbered workspace |
| Super+Ctrl+Wheel up / down | Focus the left / right column in Scrolling |
| Super+Alt+[ / ] | Cycle to the narrower / wider column preset in Scrolling |
| Super+P | Toggle pseudotiling |
| Super+J | Toggle split orientation (Dwindle only) |
| Super+Left Mouse (drag) | Move window |
| Super+Right Mouse (drag) | Resize window |
| Super+Arrows | Directional focus |
| Super+Shift+Arrows | Swap with a neighboring window |
| Super+1–9/0 | Select global workspace ID (0 = 10) |
| Super+Shift+1–9/0 | Move window and follow |
| Super+Shift+Alt+1–9/0 | Move window without following |
| Super+Tab / Super+Shift+Tab | Next / previous existing workspace on focused monitor |
| Super+Ctrl+Tab | Former workspace on focused monitor |
| Super+Scroll | Cycle existing workspaces on focused monitor |

Numbered workspaces retain Hyprland global IDs, not Omarchy's monitor-local
numbering. Cross-monitor swaps and client fullscreen depend on layout and app
behavior. Full-width mode remains deferred.

To try Scrolling, press Super+L on an empty workspace and open three terminals
with Super+Enter. Hold Super+Ctrl and roll the wheel to move between columns.
A single column fills the display. With several columns, the bracket shortcuts
cycle through the width presets. Super+L returns to Dwindle. The switch is
temporary and resets on a configuration reload or new session. Close the
scratchpad before switching. Super+Ctrl+L still locks the personal session.
The vanilla profile keeps Super+L for locking.

## Multiple monitor management

| Shortcut | Action |
|---|---|
| Super+Ctrl+Shift+Arrows | Move focused window to the neighboring monitor and follow |
| Super+Alt+Shift+Arrows | Move the active workspace to the neighboring monitor |
| Ctrl+Alt+Tab | Focus next monitor |
| Ctrl+Alt+Shift+Tab | Focus previous monitor |

Directions use the compositor's configured output positions, not physical
cable order. Inspect `hyprctl monitors` before testing. Use at least two enabled,
non-mirrored outputs; skip directions with no neighboring output. With two
monitors both focus-cycle directions select the other monitor. Layouts and workspace
numbering are unchanged. Machine-specific output rules belong in `local.lua`.

## Screen zoom and scaling

| Shortcut | Action |
|---|---|
| Super+Ctrl+Z | Increase cursor-centered magnification by 0.25, up to 3x |
| Super+Ctrl+Alt+Z | Reset magnification to 1x |
| Super+Slash | Cycle focused display scale forward |
| Super+Alt+Slash | Cycle focused display scale backward |

Scaling cycles valid values from 100%, 125%, 150%, 175% and 200%, skipping
values with nonintegral logical dimensions. It supports a single display or a
contiguous top-aligned row of ordinary unrotated, non-mirrored SDR displays
without active VRR. Displays to the right may move logically to keep the row
contiguous. Zoom uses the compositor-wide cursor zoom setting, not per-display
scale. Changes are temporary: reload Hyprland to restore configured rules.
The personal default is 100%; the lid manager restores 100% internal scaling
on reopening. Custom monitor rules (including ICC/HDR/VRR) are not preserved by these runtime rules;
set `ARCH_DESKTOP_RUNTIME_SCALE = false` in `local.lua` for custom setups.
Use `hyprctl reload` if monitor hotplug or scaling causes a bad arrangement.

## Resizing, groups and scratchpad

| Shortcut | Action |
|---|---|
| Super+S / Super+Alt+S | Show or hide scratchpad / move active window to it silently |
| Super+Minus / Equal | Increase / decrease width by 50 px |
| Super+Shift+Minus / Equal | Decrease / increase height by 50 px |
| Super+Alt+Minus / Equal | Width adjustment, 10 px |
| Super+Ctrl+Minus / Equal | Width adjustment, 100 px |
| Super+G / Super+Alt+G | Toggle group / move window out of group |
| Super+Alt+Tab / Super+Alt+Shift+Tab | Next / previous group tab |
| Super+Alt+Scroll | Cycle group tabs |
| Super+Alt+1–5 | Select group tab by index |
| Super+Alt+Arrows | Move window into an existing group in that direction |
| Super+Ctrl+Left / Right | Previous / next group tab |

Resize keys use US keysyms and relative pixel deltas; the layout determines
which edge moves. The scratchpad retains the existing `magic` special workspace
and slides in from above with a fade; a full-screen scratchpad and saved window widths are deferred.
Floating uses a 70% logical monitor size when entering floating mode; a smaller tiled window may grow, and application size constraints may override the target.
Create a group before attempting to insert a neighbor. No extra packages are needed.

## System panels

Use native Noctalia 5.7 control center tabs; no additional packages or scripts.

| Shortcut | Panel |
| --- | --- |
| Super+Ctrl+A | Audio |
| Super+Ctrl+B | Bluetooth |
| Super+Ctrl+N | Network |
| Super+Ctrl+D | Monitor / brightness |
| Super+Ctrl+P | Power |
| Super+Ctrl+Alt+D | Calendar |
| Super+Ctrl+O | Control Center |
| Super+Ctrl+H | System / hardware |

The monitor tab is for brightness, not resolution or scaling. Hardware controls
require corresponding devices and services. Power needs UPower or
power-profiles-daemon; the System tab requires the system monitor service to be
enabled in Noctalia. Hidden or unavailable tabs may fall back to another tab.
These bindings open panels, not radio, power or other hardware toggles.
Monitor movement, focus, zoom and scaling are separate shortcuts.
See [Noctalia 5.7 Control Center](https://docs.noctalia.dev/noctalia/v5.7.0/control-center/).

## Clipboard

| Shortcut | Graphical apps | Kitty (including Neovim) |
| --- | --- | --- |
| Super+A | Select all (Ctrl+A) | No action |
| Super+C | Copy (Ctrl+C) | Copy selected text (Ctrl+Shift+C) |
| Super+X | Cut (Ctrl+X) | No action |
| Super+V | Paste (Ctrl+V) | Paste (Ctrl+Shift+V) |
| Super+Ctrl+V | Noctalia clipboard history | Noctalia clipboard history |

Native app shortcuts remain unchanged. Only the currently focused window
receives the synthesized shortcut. The terminal exception recognizes the
standard Kitty class/app ID and the ArchCrafted package browser class; other
terminal emulators or custom class names need an explicit exception before use. Terminal copy requires a text
selection; Neovim still controls editing and may interpret pasted content
according to its current mode. Apps with nonstandard shortcuts may not respond.
Test using harmless text and disposable files, not passwords or sensitive data.
No additional clipboard service or package is required.

## Hardware and media

Hardware keys use Noctalia 5.7 native IPC, without `brightnessctl` or
`playerctl` dependencies in the personal profile. The default vanilla keymap
is unchanged.

| Key | Action |
|---|---|
| Volume Up/Down | Adjust output by 5 percentage points |
| Alt + Volume Up/Down | Adjust output by 1 percentage point |
| Mute / Mic Mute | Toggle output / input mute |
| Brightness Up/Down | Adjust current display by 5 percentage points |
| Alt + Brightness Up/Down | Adjust current display by 1 percentage point |
| Shift + Brightness Up/Down | Set display to 100% / 5% |
| Play / Pause | Toggle playback / pause |
| Next / Previous | Change track |
| Alt + Play / Alt + Shift + Play | Next / previous track |
| Shift + Play | Cycle active MPRIS player |

Incremental adjustments repeat when held; mute and playback actions do not.
These media keys remain available while locked, as in the previous profile.
Brightness needs a supported writable display backlight and may be quantized by
hardware. The 5% minimum shortcut is not a global brightness floor. Playback
requires an application exposing MPRIS; player cycling needs multiple players.
Keyboard backlight, touchpad toggle and audio output cycling
are deferred. See [system controls](https://docs.noctalia.dev/noctalia/v5.7.0/ipc/system-controls/)
and [media IPC](https://docs.noctalia.dev/noctalia/v5.7.0/ipc/media-and-ui/).

## Screenshots and notifications

Capture and notification keys use native Noctalia 5.7 IPC. No new packages
are required; the vanilla profile is unchanged.

| Key | Action |
|---|---|
| Print | Select a region and annotate |
| Shift + Print | Capture focused monitor |
| Ctrl + Print | Capture focused window and annotate |
| Super + Ctrl + Alt + C | Same region capture as Print |
| Super + Ctrl + C | Frozen-screen annotation editor (alternative to capture menu) |
| Super + Print | Pick a color into the clipboard |
| Super + comma | Open/toggle notification history |
| Super + Shift + comma | Dismiss active notifications, retain history |
| Super + Ctrl + comma | Disabled (default-action invocation deferred) |
| Super + Ctrl + Alt + comma | Toggle Do Not Disturb |

Window capture depends on compositor protocol support. Default-action invocation
is commented out after live testing; clearing active toasts is not clearing history.
The history panel also provides notification controls.
The redundant Super+Shift+Alt+comma shortcut is retired.
Do Not Disturb suppresses toasts, not history. The exact Omarchy capture menu,
single-toast dismissal (Super+Alt+comma), OCR (Super+Ctrl+Print), and video
download (Alt+Shift+D) remain deferred. Capture and notification actions are
not enabled on the lock screen. Super+Ctrl+Alt+D remains the calendar shortcut.
See [Noctalia media and UI IPC](https://docs.noctalia.dev/noctalia/v5.7.0/ipc/media-and-ui/)
and [Control Center](https://docs.noctalia.dev/noctalia/v5.7.0/control-center/).

## Appearance and toggles

| Key | Action |
|---|---|
| Super + Ctrl + T | Open Noctalia theme settings |
| Super + Ctrl + W | Wallpaper picker |
| Super + Backspace | Toggle focused-window opacity (85% / normal) |
| Super + Shift + Space | Toggle bar visibility |
| Super + Shift + Backspace | Toggle window gaps (restore previous values) |
| Super + Ctrl + I | Toggle caffeine (inhibit idle actions) |
| Super + Ctrl + Alt + F | Hide bar and gaps / restore gaps and show bar |

The combined toggle follows the gap state, not the current bar state: when
restoring gaps it explicitly shows the bar. Runtime gap changes reset on a
Hyprland reload. The bar toggle can allow edge reveal; the combined hide uses
explicit bar-hide. Caffeine also inhibits other idle actions, not manual lock;
turn it off after use. Theme settings use the native settings window instead of
Omarchy's theme picker. No layout, monitor or default appearance changes are
made; no new dependencies. The vanilla profile remains unchanged.

## Calculator and activity monitor

| Shortcut | Action |
| --- | --- |
| Super + Shift + Q | Open GNOME Calculator |
| Calculator key (XF86Calculator) | Open Noctalia calculator mode (`/calc`) |
| Super + Shift + T | Open Noctalia system/activity panel (same panel as Super + Ctrl + H) |

GNOME Calculator comes with both installation profiles. The personal profile binds Super + Shift + Q to `gnome-calculator`.
New GNOME Calculator windows open centered and floating (420 × 600 logical pixels).
With the calculator focused, press Super + T to tile it. Press it again to
restore the centered portrait size. You can resize it freely while floating.
The activity panel uses Noctalia’s system monitoring service.
Optional apps, terminal working-directory detection, advanced
layout cycling, reminders and OCR remain deferred.

## Deferred and disabled shortcuts

These are intentionally not active: advanced layout cycling (Super+Alt+L),
full-width mode, sticky floating windows,
saved window widths, fullscreen scratchpad, monitor-local workspace numbering,
keyboard backlight and touchpad controls, audio-output cycling, notification
default-action invocation (Super+Ctrl+comma), single-toast dismissal, OCR,
video downloading, reminders, optional apps, terminal working-directory
launching. The old duplicate notification
history shortcut (Super+Shift+Alt+comma) is retired.

## Verification and deployment

Run `bash tests/test-desktop-profile.sh` for the staged profile audit and
`hyprctl binds` to inspect the actual registered shortcuts. Local overrides
and generated configuration may affect the running desktop. Follow the
[profile deployment and rollback guide](../profiles/personal/README.md#apply-and-roll-back)
and the [acceptance matrix](ACCEPTANCE.md) for native testing. Physical media
keys and multi-monitor behavior not tested on a given machine should be marked
not verified, not passed.

## Browser bookmarks

In the personal profile, Super+B opens Noctalia's searchable list of HTTP and
HTTPS bookmarks. Each title has a subtitle like `Personal · mail.google.com`.
Nested folders use `›`. Identical labels for different URLs get a number
starting at 2. Select a row to open the full saved URL in your default browser.
Escape cancels. The `--list` command still prints full URLs.
Super+Shift+B still opens Brave. Vanilla keeps Super+B for Brave.

Personal installation and desktop migration deploy the picker and user units.
For an existing checkout, log out of Hyprland, sign in on a TTY and run
`python3 -B scripts/migrate-desktop.py personal finish` from the repository.
Review the proposed files, including any older standalone picker. Keep local
edits you still need. If you previously defined Super+B in
`~/.config/hypr/local.lua`, remove only that duplicate bookmark binding.
Stow users also need the migration to deploy the Python script and units.
The picker does not edit Lua or register shortcuts at runtime.

The first search builds a private HTML cache. Searches refresh it after five
minutes and can use the last good copy if refresh fails. To override browser
detection, put the absolute path to a Chromium-family `Bookmarks` file or a
Firefox/Zen `places.sqlite` file on one line in
`~/.local/share/archcrafted-bookmarks/source.txt`. Force a refresh after changing
profiles. The cache and override stay outside the repository.

```bash
picker="$HOME/.local/share/archcrafted-bookmarks/archcrafted-bookmarks.py"
python3 "$picker" --sync
python3 "$picker" --list
```

Background refresh every five minutes is optional. Existing timer enablement
is preserved. To enable it after installation, run the following as your user.

```bash
systemctl --user daemon-reload
systemctl --user enable --now archcrafted-bookmarks.timer
```

To stop background checks, run `systemctl --user disable --now archcrafted-bookmarks.timer`.
