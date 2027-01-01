# Configuration ownership

For both repositories, follow the [fresh and existing PC walkthrough](PC-SETUP.md).

ArchCrafted manages the desktop, base LazyVim starter, toolkit and terminal
settings, basic Bash defaults, and private local Compose generation. The
separate dotfiles repository owns the three portable Neovim Lua files and
interactive `nvim` Quarto flags. R libraries remain independent. Zettui is not
managed by this installer.

| Owner | Files |
| --- | --- |
| ArchCrafted | Hyprland, Noctalia, Kitty, GTK/Qt, app compatibility, Compose, base shell and Git defaults |
| Dotfiles | `~/.config/nvim/lua/config/{autocmds,keymaps,options}.lua`, `~/.config/bash/personal.sh` |
| Local user | `~/.config/bash/local.sh`, `~/.XCompose.local`, identity, credentials, plugin extras and live lockfiles |

Fresh personal installs are usable without the separate repository. After first
login, use the dotfiles repository's portable Stow instructions. Do not stow
legacy Omarchy Bash, Kitty, Hyprland, Git or Compose over this desktop.
ArchCrafted does not clone or run a user's dotfiles repository automatically.

For an existing regular `.bashrc`, stage the portable dotfiles first, then run
`python3 scripts/personal_shell.py` to migrate the known managed block and
load the optional portable shell fragment followed by local settings. The
script refuses manually edited managed blocks and backs up `.bashrc`. Open a
new terminal. This Bash migration does not write editor files. The combined
installer and personal desktop apply helper do deploy the two managed LazyVim
theme fallback files; the portable editor settings remain separate. The live LazyVim plugin lockfile is not managed by Stow.
The base installer still accepts a reviewed `sources/lazyvim-lock.json` if
provided; without one plugin revisions are resolved during bootstrap.

## Compose management

Preview with `python3 scripts/personal-dotfiles.py`; apply with `--apply`, or
`--apply --replace` after reviewing conflicts. `--install-compose-refresh` is
retained as an alias for the same Compose installation. All changes have private
backups under `~/.local/state/arch-desktop/personal-dotfiles/`. No Neovim files
are read or written by these commands. The former `--nvim-only` and `--capture`
commands are retired; edit/review portable files directly in dotfiles. Never
capture the generated or private Compose files into a public repository.

List backups using `--list-backups`; restore a Compose-only backup with
`--rollback BACKUP_ID`. Legacy mixed backups containing editor files remain on
disk but automatic rollback refuses them to avoid overwriting Stow-managed
files. Their `manifest.json` preserves original bytes in base64 (not encryption)
and file modes; recover any needed files privately and manually.

## Compose key and shortcuts

The personal desktop profile sets `compose:ralt`, using Right Alt as Compose;
Left Alt still acts as Alt. On an existing installation, the Compose-only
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
not include statements. After each edit, run `xcompose-refresh`, close affected
applications and run `systemctl --user restart archcrafted-fcitx5.service`
if the personal Wayland service is active, then restart applications; removing the private source and refreshing removes private
rules from the generated file. Private backups are retained locally (not encrypted).

## Validation

```sh
python3 tests/test-personal-dotfiles.py
python3 tests/test-personal-shell.py
bash tests/test-lazyvim-profile.sh
bash tests/run.sh
```

The portable editor and format-flag tests now live in the dotfiles repository.

## Dotfiles-first migration draft

Export only committed desktop inputs, without changing the current desktop:

```sh
python3 scripts/export-dotfiles.py ~/archcrafted-dotfiles-draft
```

The destination must not exist. The export records the source commit and
includes static Stow candidates for Hyprland, fontconfig and the LazyVim
fallback, plus separate mutable Noctalia, Kitty, GTK/Qt, Strata and system
Greeter seeds and wallpapers. It deliberately excludes generated themes,
private Compose, credentials, live state and untracked files. Use the
exported README for review. Use the opt-in Hyprland migration below. Other exported packages remain
review-only; the profile writer still rejects unmanaged symlinks.
An existing `git archive --format=zip HEAD` can be supplied with `--archive`.

### Canonical Hyprland package

The twelve static Lua files now live in `dotfiles/hypr/.config/hypr/`.
Both the personal profile and the vanilla integration read this single
source; the vanilla profile still uses only the three shared integration
modules. No Lua behavior changes in this migration.

For a conflict-free Stow preview in a disposable directory (requires GNU Stow):

```sh
preview=$(mktemp -d)
stow --simulate --verbose --no-folding --dir "$PWD/dotfiles" --target "$preview" hypr
rmdir "$preview"
```

### Opt-in ownership transfer (existing personal desktop only)

The normal fresh installer still copies the profile. After testing on a VM,
commit reviewed configuration changes and keep the checkout at a stable path.
Install GNU Stow if needed (`sudo pacman -Syu --needed stow`). From the checkout:

```sh
python3 scripts/stow-hypr.py
```

Preview must find twelve existing, byte-identical static files. Missing or
modified files, foreign/partial links and extra package files are conflicts;
never use `--adopt`. Log out to a local TTY before applying:

```sh
python3 scripts/stow-hypr.py --apply
```

The script shares the desktop apply lock, makes a private snapshot of original
copies, runs Stow without directory folding, and restores original copies on
ordinary failure. It does not manage `local.lua`, `noctalia.lua`, or any other
configuration. In case of an uncatchable interruption, retain the printed
snapshot path and review the affected twelve paths before manual recovery.

The personal profile writer validates all Lua sources but skips the twelve
Stow-owned live files. Full capture still expects regular files: edit the
tracked Lua directly and use `bash scripts/capture-desktop.sh --noctalia-only`
for Noctalia. Do not run vanilla desktop/application/integration setup stages
against the linked personal profile. Do not move or delete the checkout, switch
to an incompatible branch, or pull unreviewed changes while linked.

To return to regular files, log out to a local TTY and run:

```sh
python3 scripts/stow-hypr.py --restore-copies
```

This copies current repository bytes (mode 0600), not the old snapshot. Restore
copies before rolling back a desktop backup containing Hyprland paths. The
ordinary desktop rollback command can then restore the original snapshot if
needed. Do not Stow the font, LazyVim or other migration candidates yet.
Real Stow migration and restoration are covered by the fixture suite; live graphical equivalence still requires a fresh Arch test.

### Noctalia ownership

Keep `profiles/personal/noctalia/config.toml` as the reviewed portable seed,
not a symlink to the live configuration. Profile apply and GUI capture share
one TOML writer, but capture retains its stricter portable-value policy and
explicit leaf allowlist. Existing local state, wallpaper choices, generated
palettes and the greeter handoff remain governed by the existing merge rules.
Use `bash scripts/capture-desktop.sh --noctalia-only` to preview a capture;
add `--write` only after reviewing the intended changes. Do not Stow the
active Noctalia configuration or its state directory.

### Shared configuration transactions

Desktop profile application, private Compose updates and application compatibility
setup now share the existing atomic-write and failure-recovery helper in
`scripts/desktop_prompt.py`. Backup locations, manifest formats, and restore
commands are unchanged. The desktop and Compose operations share lock logic
(but retain separate lock files); the desktop lock also coordinates Stow
migration. The installed Compose refresh bundle already includes this helper
and remains self-contained. Existing backup records remain readable; no
configuration migration is required by this refactor.

A detected intervening change to a destination aborts the remaining writes.
Recovery attempts all already-attempted paths and reports the private backup
if it cannot fully restore them. This is not a filesystem transaction or a
replacement for logging out and keeping other configuration writers stopped.

### Recommended everyday workflow

Use one reviewed checkout and a fresh Arch TTY for the combined personal
installation (`bash install.sh --install --profile personal`). Keep its normal
copy-based deployment: it is self-contained and does not depend on a persistent
checkout, unlike symlinked dotfiles. The signed release bootstrap also uses a
temporary checkout, so it must never create links to that checkout.

The optional Hyprland Stow migration above is for a persistent personal checkout
only. Keep that checkout at the same path while linked. Use the separate portable
editor/shell dotfiles as before; Noctalia and generated palettes remain writable
local files. Do not run a second configuration installer over linked paths.

The committed exporter and disposable working-tree staging helper now share the
same Hyprland allowlist and seed definitions. `bash scripts/stage-desktop-profile.sh`
retains its original interface, including support for inspecting uncommitted
profile changes; `python3 scripts/export-dotfiles.py DEST` still reads only Git
HEAD. Neither deploys any live configuration. The capture writer uses the shared
atomic file helper, but capture remains a per-file repository update rather than
a rollback transaction.

For user-owned ~/.bashrc symlinks, see [Bash Stow setup](BASH-STOW.md).
