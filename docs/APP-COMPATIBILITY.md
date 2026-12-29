# Native Wayland and XCompose compatibility

The personal profile uses Fcitx5 to deliver the existing scientific and private
Compose sequences to native Wayland apps. The reviewed launcher policy covers
Brave, Chromium, Zettlr, RStudio Desktop, Positron (including new-window and URL
actions) and Signal Desktop when installed. Applications that do not support
native Wayland can still use XWayland. There is no global Ozone override, no
global GTK/Qt/SDL input-method override, and no change to Hyprland blur or fonts.
The vanilla profile is unchanged.

## Existing installation

From the reviewed checkout:

```bash
archcrafted-update --plan
archcrafted-update
```

Accept the missing personal package `fcitx5` if offered. Save your work, close
the affected apps, log out and sign into a local TTY (Ctrl+Alt+F3). Run:

```bash
archcrafted-update --finish
```

Accept the update to `personal/environment.lua` and the separate native
Wayland application migration. If Fcitx5 is already installed and there is no
pending system upgrade, the TTY review can be run directly after updating the
checkout, without an extra package upgrade. Log in again. Fresh personal
installs perform the setup automatically.

The migration preserves `~/.XCompose` and `~/.XCompose.local` byte for byte.
It updates the exact old standalone X11 browser flag, keeps unrelated flags,
and inserts the tested native Wayland/IME flags. The desktop launchers preserve
arguments, file/URL field codes and desktop actions. If an older override has
the previous injected X11 flag in every Exec command, only those flags are
changed, preserving the remaining fields even if the upstream launcher changed.
Unrecognized/conflicting launchers or flags are refused rather than overwritten.
Missing optional system launchers are skipped. The one-time migration will not
undo a later manual opt-out.

A private backup is printed under `~/.local/state/arch-desktop/app-compat/`.
There are no writes to `/usr/share/applications`. For later explicit setup or
new optional applications, review and run the same compatibility helper:

```bash
python3 scripts/app-compat.py
python3 scripts/app-compat.py --apply
```

This helper does not start or restart Fcitx5 live. Its startup requires the
updated personal Hyprland environment module. Sign out and back in after
deploying the module. Launcher overrides are not silently rebuilt after
package upgrades; compare a stale local launcher with its system counterpart
before replacing it, then rerun the helper.

## Service and verification

The personal Hyprland startup imports the graphical environment before
starting `archcrafted-fcitx5.service`. It stops on session exit; systemd
supervises failures with bounded retries. The packaged Fcitx5 XDG autostart
entry is hidden for this account to avoid a second instance. The service uses
the existing Compose file and disables the redundant Fcitx clipboard-history
addon. It does not set global toolkit IM variables. Do not start a second
Fcitx5 daemon manually.

After login check:

```bash
systemctl --user status archcrafted-fcitx5.service --no-pager
hyprctl clients | grep -E 'class:|xwayland:'
```

Launch each app from the usual launcher or keybinding, check `xwayland: 0`,
and test a custom sequence, ordinary typing, menus, clipboard, file/URL
opening and any app-specific workflows (RStudio's R console, Positron's
terminal and plot viewer, Signal's attachments). Check again after logout/login
and after suspend/resume, including lock-screen typing. Brave's native
Wayland + Fcitx5 was verified interactively; the remaining applications and
supervised service require native acceptance on the target machine.

For service troubleshooting:

```bash
journalctl --user -u archcrafted-fcitx5.service -n 50 --no-pager
```

After editing `~/.XCompose.local`, run `xcompose-refresh`, then restart the
input method when ready (close affected apps first, especially Steam):

```bash
systemctl --user restart archcrafted-fcitx5.service
```

Restart apps that cache Compose tables. Avoid restarting the IM service during
critical text input. If the service fails to start because an old manually
started Fcitx5 instance is running, close the affected apps, quit that instance
with `fcitx5-remote -e`, and start the unit once.

## Per-application fallback

If an app has a native Wayland regression, close it and use its XWayland
launcher instead. For Brave or Chromium change only the managed three
Wayland/IME flags in the corresponding `~/.config/*-flags.conf` file: replace
`--ozone-platform=wayland` with `--ozone-platform=x11` and remove
`--enable-wayland-ime` and `--wayland-text-input-version=3`.
For an Electron application, make the same change in all Exec lines of its
local desktop override, including Positron's URL handler if applicable.
Other applications and XCompose remain unchanged. The migration is reviewed
once; rerunning the explicit compatibility helper opts back into the new
policy. To disable the input-method service completely, first revert the
selected app flags, then:

```bash
mkdir -p ~/.config/archcrafted
touch ~/.config/archcrafted/disable-fcitx5
systemctl --user stop archcrafted-fcitx5.service
```

Undo by removing only that marker and signing out/in. If using another
desktop environment, review the local Fcitx5 autostart override too.
