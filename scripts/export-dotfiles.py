#!/usr/bin/env python3
"""Export an allowlisted desktop draft from a committed Git archive; never deploy."""
import argparse
import io
from pathlib import Path
import re
import shutil
import stat
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PROFILE = 'profiles/personal/'

# Only static, reviewed profile inputs. Mutable Noctalia/toolkit settings and
# system-level greeter assets are seeds, not Stow packages.
FILES = {
    'dotfiles/hypr/.config/hypr/' + name: 'stow/hypr/.config/hypr/' + name
    for name in ('hyprland.lua', *('personal/' + n + '.lua' for n in
        ('animations', 'appearance', 'environment', 'input', 'keybindings',
         'layout', 'monitors', 'rules')))
}
FILES.update({f'dotfiles/hypr/.config/hypr/arch-desktop/{n}.lua': f'stow/hypr/.config/hypr/arch-desktop/{n}.lua'
              for n in ('applications', 'integration', 'services')})
for name in ('fontconfig/conf.d/60-arch-desktop-fonts.conf',
             'nvim/colors/archcrafted_nord.lua',
             'nvim/lua/plugins/zz_archcrafted_theme.lua'):
    package = 'nvim-theme' if name.startswith('nvim/') else 'fontconfig'
    FILES[PROFILE + name] = f'stow/{package}/.config/{name}'
for name in ('noctalia/config.toml', 'kitty/kitty.conf', 'gtk-3.0/settings.ini',
             'gtk-4.0/settings.ini', 'qt5ct/qt5ct.conf', 'qt6ct/qt6ct.conf',
             'greeter/greeter.toml'):
    FILES[PROFILE + name] = 'seeds/' + name
for name in ('noctalia/arch-desktop.toml', 'strata/settings.toml', 'xdg-terminals.list'):
    FILES['config/' + name] = 'seeds/' + name
for name in ('nord/astronaut.png', 'nord/ign_lighthouse.webp',
             'gruvbox/canopy.jpg', 'gruvbox/gruvbox_astro.jpg',
             'catpuccin/space.png', 'catpuccin/waves.webp'):
    FILES['wallpapers/' + name] = 'seeds/wallpapers/' + name
FILES[PROFILE + 'local.lua.example'] = 'examples/hypr/local.lua.example'

README = '''# ArchCrafted dotfiles migration draft

Source: exact committed Git archive; no live home directory was read.

- `stow/hypr`: static Lua configuration, including Noctalia integration,
  keyboard shortcuts, square corners, shadows and laptop lid logic.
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

After ownership migration, on a fresh test account with all required apps:

    stow --simulate --verbose --no-folding --dir stow --target "$HOME" hypr fontconfig nvim-theme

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new directory with an existing parent')
    parser.add_argument('--archive', type=Path, help='use an existing git archive ZIP instead of HEAD')
    args = parser.parse_args()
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
