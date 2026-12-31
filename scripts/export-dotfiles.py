#!/usr/bin/env python3
"""Export committed desktop inputs or stage a working-tree profile; never deploy."""
import argparse
import io
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile

from desktop_prompt import atomic_file, read_file
from hypr_stow import FILES as HYPR_FILES

ROOT = Path(__file__).resolve().parents[1]
PROFILE = 'profiles/personal/'

# Only static, reviewed profile inputs. Mutable Noctalia/toolkit settings and
# system-level greeter assets are seeds, not Stow packages.
HYPR_STAGE = {'dotfiles/hypr/' + name: name.removeprefix('.config/') for name in HYPR_FILES}
FONT = 'fontconfig/conf.d/60-arch-desktop-fonts.conf'
PROFILE_SEEDS = ('noctalia/config.toml', 'kitty/kitty.conf', 'gtk-3.0/settings.ini',
                 'gtk-4.0/settings.ini', 'qt5ct/qt5ct.conf', 'qt6ct/qt6ct.conf')
BASE_SEEDS = ('noctalia/arch-desktop.toml', 'xdg-terminals.list')
STAGE_FILES = HYPR_STAGE | {PROFILE + name: name for name in (*PROFILE_SEEDS, FONT)} | {
    'config/' + name: name for name in BASE_SEEDS}
FILES = {src: 'stow/hypr/.config/' + dest for src, dest in HYPR_STAGE.items()}
FILES["systemd/user/archcrafted-autostart.target"] = "stow/hypr/.config/systemd/user/archcrafted-autostart.target"
FILES[PROFILE + FONT] = 'stow/fontconfig/.config/' + FONT
for name in ('nvim/colors/archcrafted_nord.lua', 'nvim/lua/plugins/zz_archcrafted_theme.lua'):
    FILES[PROFILE + name] = 'stow/nvim-theme/.config/' + name
for name in (*PROFILE_SEEDS, 'greeter/greeter.toml'):
    FILES[PROFILE + name] = 'seeds/' + name
for name in (*BASE_SEEDS, 'strata/settings.toml'):
    FILES['config/' + name] = 'seeds/' + name
for name in ('nord/astronaut.png', 'nord/ign_lighthouse.webp',
             'gruvbox/canopy.jpg', 'gruvbox/gruvbox_astro.jpg',
             'catpuccin/space.png', 'catpuccin/waves.webp'):
    FILES['wallpapers/' + name] = 'seeds/wallpapers/' + name
FILES[PROFILE + 'local.lua.example'] = 'examples/hypr/local.lua.example'

README = '''# ArchCrafted dotfiles migration draft

Source: exact committed Git archive; no live home directory was read.

- `stow/hypr`: static Lua configuration, including Noctalia integration,
  keyboard shortcuts, square corners, shadows, laptop lid logic and the XDG autostart target.
- `stow/fontconfig`: font preferences.
- `stow/nvim-theme`: existing LazyVim Nord fallback and bounded startup retry.
  Requires a separately installed LazyVim; portable editor files stay separate.
- `seeds/`: Noctalia, Kitty, GTK/Qt, Strata, greeter and wallpaper inputs.
  These are not Stow packages. The current installer merges or deploys them.
- `examples/`: optional machine-local Hyprland override example.

Do not manually Stow over an existing ArchCrafted installation. For Hyprland,
use the canonical checkout and scripts/stow-hypr.py per docs/DOTFILES.md.
Other packages remain migration candidates. Do not use --adopt or replace
existing files to resolve conflicts.

To inspect the Hyprland package without changing a live desktop, use a
disposable target directory (from the exported directory):

    preview=$(mktemp -d)
    stow --simulate --verbose --no-folding --dir "$PWD/stow" --target "$preview" hypr
    rmdir "$preview"

Noctalia-generated palettes (Hyprland, Kitty, Strata, LazyVim, GTK/Qt),
GUI state, private Compose, local overrides, credentials and lockfiles are
not exported. Keep generated output writable and outside Stow ownership.
Noctalia seeds still need the existing merge/default and first-login hooks;
Qt palette paths need per-user resolution. Greeter needs system installation
and its existing version/authorization guards. Strata portal needs registration.
This archive is not a standalone desktop installer or a visual-equivalence test.
'''


def export(archive, output):
    commit = archive.comment.decode('ascii')
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', commit):
        raise ValueError('Expected a ZIP created by git archive with a commit ID.')
    payload = {}
    for src, dest in FILES.items():
        info = archive.getinfo(src)
        mode = info.external_attr >> 16
        # Git writes ordinary non-executable files with DOS attributes (mode 0).
        if (info.is_dir() or info.external_attr & 0x10 or
                (mode and not stat.S_ISREG(mode)) or not info.file_size):
            raise ValueError(f'Expected a nonempty regular tracked file: {src}')
        payload[dest] = archive.read(info)
    payload['SOURCE-COMMIT'] = (commit + '\n').encode()
    payload['README.md'] = README.encode()
    # mkdir fails on an existing directory, file or symlink. Never adopt it.
    output.mkdir(mode=0o700)
    try:
        for dest, content in payload.items():
            target = output / dest
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as handle:
                handle.write(content)
    except (OSError, ValueError):
        shutil.rmtree(output)
        raise
    return commit


def stage_profile(root):
    """Stage working-tree inputs for native validation, without reading the live home."""
    stage = Path(tempfile.mkdtemp(prefix='arch-desktop-profile.'))
    try:
        for src, dest in STAGE_FILES.items():
            entry = read_file(root / src)
            if entry is None or not entry[0].strip():
                raise ValueError(f'Missing or empty profile input: {src}')
            atomic_file(stage / dest, (entry[0], 0o600))
    except BaseException:
        shutil.rmtree(stage)
        raise
    return stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, help='new directory with an existing parent')
    parser.add_argument('--stage-profile', action='store_true', help='stage working-tree files for native validation')
    parser.add_argument('--archive', type=Path, help='use an existing git archive ZIP instead of HEAD')
    args = parser.parse_args()
    if args.stage_profile:
        if args.output or args.archive:
            parser.error('--stage-profile cannot be combined with an export destination or archive')
        try:
            print(stage_profile(ROOT))
        except (OSError, ValueError) as exc:
            parser.exit(1, f'Staging failed: {exc}\n')
        return
    if args.output is None:
        parser.error('an export destination is required')
    try:
        source = args.archive if args.archive else io.BytesIO(subprocess.check_output(
            ['git', '-C', str(ROOT), 'archive', '--format=zip', 'HEAD']))
        with zipfile.ZipFile(source) as archive:
            commit = export(archive, args.output)
        print(f'Exported {commit} to {args.output} (review only; not deployed).')
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Export failed: {exc}\n')


if __name__ == '__main__':
    main()
