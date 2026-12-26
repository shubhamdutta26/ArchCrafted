#!/usr/bin/env python3
"""Check compact category metadata against the real tracked keymap."""
import re
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from cheatsheet_categories import category_index


def read_categories(profile):
    current = None
    result = {}
    for line in category_index(profile).decode().splitlines():
        if match := re.fullmatch(r'-- \d+\. (.+)', line):
            current = match[1]
        elif match := re.fullmatch(r'\{description = "([^"]+)"\},', line):
            if current is None or match[1] in result:
                raise AssertionError(f'Invalid or duplicate entry: {line}')
            result[match[1]] = current
        elif line not in ('-- ArchCrafted generated category metadata; not a Hyprland config.',
                          'return {', '}'):
            raise AssertionError(f'Unexpected category index line: {line}')
    return result


class CategoryTests(unittest.TestCase):
    def test_personal_categories(self):
        categories = read_categories('personal')
        for description, group in {
            'Toggle keybind cheatsheet': 'Help',
            'Open Zettlr': 'Applications',
            'Package Manager': 'Applications',
            'Open application launcher': 'Menus and session',
            'Open audio controls': 'System controls',
            'Close window': 'Window management',
            'Open clipboard history': 'Clipboard',
            'Focus next monitor': 'Monitors',
            'Toggle scratchpad': 'Scratchpad',
            'Capture focused monitor': 'Screenshots',
            'Toggle bar visibility': 'Appearance and toggles',
        }.items():
            self.assertEqual(categories[description], group)
        for i in range(1, 11):
            for prefix in ('Focus workspace ', 'Move window and follow to workspace ',
                           'Move window silently to workspace '):
                self.assertEqual(categories[prefix + str(i)], 'Workspaces')

    def test_compact_exact_rules_only(self):
        data = category_index('personal')
        self.assertNotIn(b'require(', data)
        self.assertNotIn(b'hl.bind(', data)
        self.assertNotIn(b'..', data)
        # Avoid regressing to a sizeable recursive config scan.
        self.assertLess(len(data), 10_000)

    def test_vanilla_only_shared_categories(self):
        categories = read_categories('vanilla')
        self.assertEqual(categories['Toggle keybind cheatsheet'], 'Help')
        self.assertEqual(categories['Open file manager'], 'Applications')
        self.assertEqual(categories['Package Manager'], 'Applications')
        self.assertNotIn('Open Zettlr', categories)
        self.assertNotIn('Focus workspace 1', categories)

    def test_actual_registered_descriptions_have_categories(self):
        if shutil.which('lua'):
            lua = ['lua']
        elif shutil.which('texlua'):
            lua = ['texlua']
        elif shutil.which('nvim'):
            lua = ['nvim', '--headless', '-u', 'NONE', '-l']
        else:
            self.skipTest('Lua interpreter unavailable')
        output = subprocess.check_output(lua + [
            str(ROOT / 'tests/test-keybind-cheatsheet.lua'),
            str(ROOT / 'dotfiles/hypr/.config/hypr'), '--dump',
        ], text=True)
        descriptions = {line.rsplit('\t', 1)[1] for line in output.splitlines() if '\t' in line}
        self.assertTrue(descriptions)
        self.assertEqual(descriptions, set(read_categories('personal')))

    def test_unknown_profile(self):
        with self.assertRaises(ValueError):
            category_index('unknown')


if __name__ == '__main__':
    unittest.main()
