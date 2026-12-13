# Personal writing dotfiles

ArchCrafted's personal profile restores the tracked scientific Compose table and
three LazyVim configuration files. The vanilla profile is unchanged. The
existing desktop apply transaction continues to manage the Bash aliases and
functions, Starship, toolkit settings and Hyprland input configuration. This
phase does not install R packages or modify Zettui.

## Fresh installation

`bash install.sh --install --profile personal` overlays the three editor files
onto the reviewed LazyVim starter **before** plugin bootstrap, after the sudo
timestamp is invalidated. After desktop profile restoration, it installs the
Compose file as the login user. Existing application data and an existing
`~/.XCompose` are refused by the fresh-install guard. Do not rerun the full
installer on an existing desktop.

| Repository source | Installed destination |
| --- | --- |
| `profiles/personal/XCompose` | `~/.XCompose` |
| `profiles/personal/nvim/lua/config/autocmds.lua` | `~/.config/nvim/lua/config/autocmds.lua` |
| `profiles/personal/nvim/lua/config/keymaps.lua` | `~/.config/nvim/lua/config/keymaps.lua` |
| `profiles/personal/nvim/lua/config/options.lua` | `~/.config/nvim/lua/config/options.lua` |
| `profiles/personal/hyprland/personal/input.lua` | `~/.config/hypr/personal/input.lua` (desktop apply) |

## Existing installation (no sudo)

Close Neovim, then preview the writing files and Compose refresh helper:

```sh
python3 scripts/personal-dotfiles.py
```

Inspect any differing files before replacing them. The ordinary apply refuses
all differing existing files; it can create missing ones and is idempotent.

```sh
python3 scripts/personal-dotfiles.py --apply
# Only if you reviewed and want to replace differing files:
python3 scripts/personal-dotfiles.py --apply --replace
```

This copies the three specified editor files, not the LazyVim starter or its
plugins. Existing plugins, plugin specs, theme files, local clipboard module,
`lazyvim.json` and live plugin lockfile are not replaced. Use an existing
standard LazyVim installation (copying these files alone does not install it).
No network, root, package installation or editor execution is required by
this standalone command. Standard XDG paths are required; symlinks are refused.

Changes are backed up privately at
`~/.local/state/arch-desktop/personal-dotfiles/backup-*`. The manifest contains
previous bytes (base64, not encryption) and permissions, and records hashes
of applied content. Do not publish or upload these backups. Interrupted writes
attempt automatic file rollback; newly created empty directories may remain.
For a failed automatic rollback, use the backup to recover files manually.

```sh
python3 scripts/personal-dotfiles.py --list-backups
python3 scripts/personal-dotfiles.py --rollback BACKUP_ID
```

Rollback refuses later edits rather than silently discarding them and creates
its own backup so that an ordinary rollback is itself reversible.

## Compose key and shortcuts

The personal desktop profile sets `compose:ralt`, using Right Alt as Compose;
Left Alt still acts as Alt. On an existing installation, the writing-only
command does not change Hyprland. Either log out and use the existing desktop
profile apply command after reviewing its full preview, or edit just the
`kb_options` field in `~/.config/hypr/personal/input.lua` to `"compose:ralt"`
(preserve any other XKB options, comma-separated). Log out/in or reload the
configuration and restart applications. A different keyboard option can be set
in the existing `~/.config/hypr/local.lua` override, e.g.
`hl.config({ input = { kb_options = "compose:menu" } })`.

The table includes the standard locale Compose file (`%L`) instead of an
Omarchy file. Scientific sequences override any conflicting locale sequences
intentionally. Custom Omarchy emoji shortcuts are not reproduced; ordinary
locale sequences remain available. Press and release Compose, then the listed
keys. Examples:

| Keys | Output |
| --- | --- |
| `a l` | α |
| `Shift+A Shift+L` | Α |
| `m u` | μ |
| `p m` | ± |
| `l e` | ≤ |
| `s 4` | ⁴ |
| `b 3` | ₃ |
| `r a` | → |
| `a a` | Å |

See the tracked table for all sequences. Application input-method support
varies; test Kitty, Brave and your GTK/Qt applications after login. The native
libxkbcommon fixture checks every custom sequence and a standard locale sequence.

### Private shortcuts

The private source is `~/.XCompose.local` (mode 0600). The generated
`~/.XCompose` contains both the public scientific table and the private rules
inline, because some graphical applications ignore external includes. Both
files are private; never publish the generated table or its backups.

On an existing installation, install just Compose and its refresh helper (no
Neovim or other desktop changes):

```sh
python3 scripts/personal-dotfiles.py --install-compose-refresh --replace
```

For first-time private setup only, copy the commented example if absent:

```sh
test -e ~/.XCompose.local || install -m 600 profiles/personal/XCompose.local.example ~/.XCompose.local
nvim ~/.XCompose.local
xcompose-refresh
```

The helper is installed in `~/.local/bin` with a local copy of the public table
and runs independently of the Git checkout. Use `~/.local/bin/xcompose-refresh`
if the user PATH is not loaded yet. Use the install command again after changing
the tracked public table. Use Right Alt, Space, then `n` for the name shortcut;
`Space e`, `Space g`, `Space w`, `Space p` and `Space m` are other examples.
The installer adds reminder comments to an existing private file without
changing its shortcut rules. The generated file also carries a warning not
to edit or publish it. Existing custom prefixes are preserved; edit them
locally if desired. Do not reuse any public sequence. Private rules must be direct,
not include statements. After each edit, run `xcompose-refresh` and restart
applications; removing the private source and refreshing removes private
rules from the generated file. Private backups are retained locally (not encrypted).

## Neovim writing configuration

To preview or apply **only** the three editor files (without reading or changing
Compose, its helper, Bash configuration, plugins or plugin lockfiles):

```sh
python3 scripts/personal-dotfiles.py --nvim-only
python3 scripts/personal-dotfiles.py --nvim-only --apply --replace
```

Close Neovim before applying. Review the preview first. The apply operation
uses the same private backup and rollback mechanism described above. Without
`--replace` it refuses differing existing files. It does not install LazyVim.
The personal Bash configuration supplies the optional `nvim` format flags below.

- `jj` in insert mode returns to normal mode.
- Display wrapping, linebreak and breakindent are enabled; relative line numbers
  and automatic formatting are disabled; `textwidth=0` prevents hard wrapping.
- A new `.md` file receives a YAML title, date and tags; a new `.qmd` receives
  Typst YAML or the RevealJS template. Existing nonempty buffers are not modified.
- Titles and optional author fields are escaped as quoted YAML scalars.
- Existing custom `remote_clipboard.lua` is loaded only if present. Otherwise
  Neovim uses its native clipboard discovery (`wl-copy`/`wl-paste` on Wayland).
- The RevealJS template retains 1920×1080 dimensions, R plotting theme and color
  palette. The optional `tidyplate` package is loaded if installed. The font
  defaults to `sans`; set `ARCHCRAFTED_R_FONT` to an installed font family.

Set personal identity only in your local shell (e.g. in `~/.bashrc`), or launch
Neovim with environment variables. The author is omitted when unset. The
RevealJS template uses the same value for the subtitle.

```sh
export ARCHCRAFTED_AUTHOR='Your Name'
export ARCHCRAFTED_R_FONT='Google Sans' # only if installed
nvim new-note.md
nvim document.qmd             # Typst by default
nvim document.qmd --typst     # explicit Typst
nvim slides.qmd --revealjs    # RevealJS
```

The interactive Bash `nvim` function accepts either format flag before or
after the filename, forwards other arguments unchanged, and sets `QUARTO_TYPE`
only for that invocation. `--` ends wrapper flag parsing. Without a flag, the
existing Lua template defaults to Typst unless `QUARTO_TYPE` is explicitly set.
Existing user-defined `nvim` functions or aliases are preserved. No `qvim`
function or alias is installed or removed.

To update only the managed Bash defaults (with a private `.bashrc` backup):

```sh
python3 scripts/personal_shell.py
```

Open a new terminal. The `--nvim-only` dotfiles operation remains independent
of Bash settings.

Restart Neovim after applying the dotfiles. Test clipboard with `:checkhealth`
and the `"+y`/`"+p` registers. R dependencies and rendering are validated in the
scientific environment phase, not by the writing-only installer.

## Capture and review

```sh
python3 scripts/personal-dotfiles.py --capture
```

This exports only the three managed Neovim writing files and, if present, live
`lazy-lock.json` and `lazyvim.json` to a private `capture-*` directory under
`~/.local/state/arch-desktop/personal-dotfiles/`. It never captures either Compose file (the generated table contains private text),
caches, clipboard module, arbitrary plugin specs or credentials
from other paths. The allowed files themselves can still contain personal data;
review them before copying or uploading. No live configuration, Git commit,
remote repository or tracked profile is changed by capture.

The uploaded editor configuration did not include a plugin lockfile. Fresh
installs therefore still bootstrap unlocked plugin revisions unless a reviewed
lockfile is provided. The personal install accepts a reviewed
`profiles/personal/nvim/lazy-lock.json` and uses `Lazy! restore`; vanilla retains
its existing `sources/lazyvim-lock.json` support. Do not promote a captured lock
until you have reviewed plugin URLs, specs and extras (including the captured
`lazyvim.json`), reconciled them with the tracked starter, and tested restoration
on a clean user/VM. A lockfile alone cannot reproduce untracked plugins or
extras, Mason tools or Treesitter parsers. The installed lockfile is also saved
with the existing installation record. Standalone dotfiles apply never updates
plugins or overwrites their live lockfile.

## Validation

```sh
python3 tests/test-personal-dotfiles.py
bash tests/test-lazyvim-profile.sh
nvim --headless -u NONE -i NONE -n -l tests/test-personal-nvim.lua
bash tests/run.sh
```

The native Neovim test runs without plugins; use a disposable HOME for the
standalone invocation if you have a custom local clipboard module (the main
suite already isolates HOME). Fresh personal installation and live application
clipboard/Compose behavior still require Arch acceptance testing.
