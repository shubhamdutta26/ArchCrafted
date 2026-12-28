# Default applications

Fresh full and application-only installations read `config/defaults/mimeapps.list`.
Edit this file before installing to choose a different installed desktop entry.
Use one desktop ID ending in `;` per MIME type. The supplied choices are Brave,
Strata, Zathura (Poppler PDF plugin), LazyVim (Neovim in Kitty), gThumb
(Thumbnails, for common images: JPEG, PNG/APNG, WebP, GIF, TIFF, SVG,
HEIC/HEIF, AVIF and JPEG XL), and Celluloid (common audio/video files). Chromium is in `packages/apps.txt` for rendering;
it is not the default browser.

On an existing PC, the [updater](MIGRATIONS.md) offers missing associations.
To inspect defaults separately, use the following commands from the checkout.
Run the preview first and use the second command only if you want its changes.

```bash
python3 scripts/setup-default-apps.py --plan
python3 scripts/setup-default-apps.py --apply
```

This fills missing explicit user associations only; existing MIME selections and
unrelated file settings are retained. It skips unavailable desktop entries.
The helper refuses symlinked managed destinations; edit your dotfiles source
instead if one is Stow-managed. Backups of modified files are placed under
`~/.local/state/arch-desktop/default-apps-*`. To deliberately change an existing
association, use `xdg-mime default` (or edit your own MIME settings):

```bash
xdg-mime default org.pwmt.zathura-pdf-poppler.desktop application/pdf
xdg-mime default archcrafted-lazyvim.desktop text/plain text/markdown
```

`config/defaults/environment.conf` supplies EDITOR and VISUAL fallbacks for the
systemd user session after logout/login. It does not rewrite shell configuration;
for shells that do not inherit the user environment, set `EDITOR` and `VISUAL`
in your own shell startup file. The terminal keybinding and Strata portal are
unchanged. The migration leaves existing explicit choices in place.

## Everyday applications and theme synchronization

The shared application manifest installs gThumb, Celluloid, Baobab, GNOME Calculator and btop
in fresh vanilla and personal installations. gThumb may appear as
**Thumbnails** and supports crop, resize, rotation and color adjustments.
Celluloid is the media player, Baobab analyzes disk usage, and btop monitors
system resources in the terminal.

Both profiles enable Noctalia's built-in `gtk3`, `gtk4` and `btop` templates
and color-scheme synchronization. The GTK theme dependencies are shared;
Noctalia owns the generated CSS and btop theme, not ArchCrafted. The fresh
application setup seeds `~/.config/btop/btop.conf` with
`color_theme = "noctalia"` only if the config does not exist. All other
btop settings remain upstream defaults. No gThumb-specific theme overrides,
launcher edits, custom palettes, or background services are installed.

### Existing PC

Use the [older-PC steps](START-HERE.md#bring-an-older-pc-up-to-date) to
update the checkout and preview missing packages. During `archcrafted-update`,
accept the reviewed missing official apps and the missing defaults you want.
An existing default viewer stays selected. To fill associations separately
after adding an app, use the preview and apply commands above.

In Noctalia Settings → Templates, enable GTK 3, GTK 4
and btop while retaining other selections. Enable color-scheme synchronization.
Open btop, press F2, select the `noctalia` theme, and exit with q if needed.
If another viewer is already selected and you want to
switch to gThumb, explicitly set its current desktop ID:

```bash
xdg-mime default org.gnome.gthumb.desktop image/jpeg image/png image/apng image/webp image/gif image/tiff image/svg+xml image/heic image/heif image/avif image/jxl
```

### Theme verification

Both profiles enable GTK3, GTK4, btop and Strata templates. Personal also
enables Hyprland, Kitty, Qt and LazyVim. These are installation defaults.

After the first graphical login, wait for Noctalia's initial template
generation. With Strata open, switch from light to dark and back, then try
a second palette. On Personal, keep Kitty and LazyVim open too. If an app
looks unchanged, reopen it to distinguish a delayed refresh from a missing
theme.

- Celluloid: open a local MP4; check the interface (not the video content).
- Baobab: scan a folder; check the interface (not necessarily the chart colors).
- btop: open in Kitty and verify the Noctalia theme is selected. Reopen after
  switching palette if needed. If the initial selection is unavailable,
  wait for template generation, then select `noctalia` under F2 → Options.
- gThumb: open a disposable image, crop and save a copy. No special
  live-refresh or light/dark workaround is provided. RAW camera formats
  are not assigned by ArchCrafted.

Check the generated files as the normal desktop user:

```bash
ls -l ~/.config/gtk-{3,4}.0/{gtk,noctalia}.css
ls -l ~/.config/btop/themes/noctalia.theme
grep '^color_theme' ~/.config/btop/btop.conf
```

Each GTK `gtk.css` should import the generated `noctalia.css`. Some
applications may only reread the palette when restarted; not every widget
honors every GTK palette token. The integration uses the same native
templates tested on the existing PC; fresh graphical acceptance is pending.

## DeckTape

If DeckTape is installed separately, you can explicitly use system Chromium:

```bash
decktape --chrome-path /usr/bin/chromium reveal slides.html slides.pdf
```

No browser sandbox restrictions are disabled. Installing Chromium does not install
DeckTape itself or guarantee compatibility with every Puppeteer version.

## Verification

```bash
xdg-mime query default application/pdf
xdg-mime query default text/plain
xdg-mime query default text/markdown
xdg-mime query default x-scheme-handler/https
xdg-mime query default inode/directory
xdg-mime query default image/jpeg
xdg-mime query default image/png
xdg-mime query default video/mp4
xdg-mime query default audio/mpeg
chromium --version
python3 tests/test-default-apps.py
```
