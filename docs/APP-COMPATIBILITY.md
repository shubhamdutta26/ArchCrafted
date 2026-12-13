# XCompose compatibility

The personal profile selects XWayland for Brave, Zettlr, Positron (including
new-window and URL actions) and RStudio. The desktop remains native Wayland.
GTK 3/4 use Noto Sans 10; Qt, Kitty, Noctalia and greeter settings are unchanged.
Application and website font preferences are not edited. XWayland has weaker
cross-client isolation and may render less sharply at fractional scaling.

The fresh personal installer applies the launcher settings automatically;
missing optional application launchers are skipped. The vanilla profile is
unaffected. On existing installations, close the affected apps and run:

```bash
python3 scripts/app-compat.py
python3 scripts/app-compat.py --apply
```

This adds one Brave flag while preserving other flags, and copies the current
system launchers with the X11 flag inserted before existing arguments and
field codes. It refuses conflicting flags and unrelated/stale local launchers.
It never writes to `/usr/share/applications`. Identical existing overrides are
accepted. Backups are private under `~/.local/state/arch-desktop/app-compat/`.
For existing GTK font settings, change only `gtk-font-name` in GTK 3/4 to
`Noto Sans 10`, or apply the tracked desktop profile from a logged-out TTY.

To verify, reopen the applications via the launcher, run
`hyprctl clients | grep -E 'class:|xwayland:'` and test Compose in a text field.

To opt out, remove only `--ozone-platform=x11` from `~/.config/brave-flags.conf`
and remove the corresponding local desktop override(s) after reviewing/backing
up any personal edits. Restart the affected apps. The normal system update does
not reapply these overrides. If a package update changes its launcher, compare
local and system versions, back up the local launcher, remove it if appropriate,
and rerun the compatibility helper to regenerate it from the new system file.
