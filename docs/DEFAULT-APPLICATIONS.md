# Default applications

Fresh full and application-only installations read `config/defaults/mimeapps.list`.
Edit this file before installing to choose a different installed desktop entry.
Use one desktop ID ending in `;` per MIME type. The supplied choices are Brave,
Strata, Zathura (Poppler PDF plugin), and LazyVim (Neovim in Kitty). Chromium is
in `packages/apps.txt` for rendering; it is not the default browser.

On an existing ArchCrafted installation, run as your normal user from the repo:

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
unchanged. The defaults are not reapplied by normal system updates.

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
chromium --version
python3 tests/test-default-apps.py
```
