#!/usr/bin/env python3
"""Generate a compact, scan-only category index for Noctalia's live Lua keymap."""

import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CATEGORY_FILE = '.config/noctalia/archcrafted-keybind-categories.lua'
CATEGORY_HEADER = re.compile(r'^\s*--\s*(\d+)\.\s+(.+?)\s*$')
DESCRIPTION = re.compile(r'\bdescription\s*=\s*("(?:[^"\\]|\\.)*")')


def category_index(profile, root=ROOT):
    if profile not in ('personal', 'vanilla'):
        raise ValueError('Unknown desktop profile.')
    # Read only the tracked binding definitions, never the recursive Hyprland
    # config tree (which may include unrelated or machine-specific modules).
    hypr = root / 'dotfiles/hypr/.config/hypr'
    sources = ['arch-desktop/integration.lua', 'arch-desktop/applications.lua']
    if profile == 'personal':
        sources.append('personal/keybindings.lua')

    # A description identifies a category, not a key or an executable action.
    # Personal definitions take precedence over shared ones.
    rules = {}
    for source in sources:
        category = None
        for line in (hypr / source).read_text(encoding='utf-8').splitlines():
            heading = CATEGORY_HEADER.match(line)
            if heading:
                category = (int(heading[1]), heading[2])
                continue
            if category is None or line.lstrip().startswith('--'):
                continue
            match = DESCRIPTION.search(line)
            if not match:
                continue
            literal = match[1]
            suffix = line[match.end():].lstrip()
            if '..' in literal:
                continue
            if not suffix.startswith('..'):
                rules[literal] = category
            elif (re.match(r'\.\.\s*i\s*[},]', suffix)
                  and source == 'personal/keybindings.lua'):
                # The three workspace descriptions use i=1..10. Emit exact
                # strings instead of prefix rules, which cost more per bind.
                for i in range(1, 11):
                    rules[literal[:-1] + str(i) + '"'] = category
            # Unknown dynamic descriptions remain visible under Other.

    lines = ['-- ArchCrafted generated category metadata; not a Hyprland config.',
             'return {']
    for category in sorted(set(rules.values())):
        lines.append(f'-- {category[0]}. {category[1]}')
        lines.extend(f'{{description = {literal}}},'
                     for literal, group in rules.items() if group == category)
    lines.append('}')
    return ('\n'.join(lines) + '\n').encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=('personal', 'vanilla'))
    args = parser.parse_args()
    # Reuse the installer's guarded, atomic file handling. Do not change live
    # Noctalia settings: users can select the generated file in the plugin UI.
    from desktop_prompt import safe_path, atomic_file
    home = Path.home()
    path = safe_path(home, CATEGORY_FILE)
    atomic_file(path, (category_index(args.profile), 0o600))
    print(path)


if __name__ == '__main__':
    main()
