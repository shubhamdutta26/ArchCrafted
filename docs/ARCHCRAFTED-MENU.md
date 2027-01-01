# ArchCrafted tools

Super+M opens a Noctalia dmenu of available maintenance commands in the
personal profile. Each command has a short description beneath its name.
For example, Doctor runs all checks and Doctor Issues filters the report to
warnings and failures. Noctalia receives one tab-separated title and
description per row. The menu accepts only complete rows it offered.

Super+A, Super+Space and Super+K retain their existing
actions. Escape cancels. Only exact menu choices can open Kitty and the
system update still requires confirmation.

## Installation and migration

The standard launcher installer links ~/.local/bin/archcrafted-menu to
scripts/archcrafted-menu.sh in the checkout. Fresh installations and the
existing launcher migration use the same link. Keep the checkout in place. The personal keymap
owns the shortcut. The vanilla profile has no new binding.

For an existing personal desktop, run these from the repository root
as the logged-in desktop user after applying the patch.

```bash
bash tests/test-archcrafted-menu.sh
python3 -I scripts/archcrafted-menu.py --activate
```

Activation checks live shortcuts, accepts the tracked personal keymap
or its exact pre-menu version, and removes only the previous installer’s
marked Lua block. Backups of changed Lua files go under
~/.local/state/archcrafted-menu. Linked files are edited at their real
paths. Check git status if using Stow. On failed verification the Lua
changes are rolled back. Activation restores the prior launcher on verification failure.

If the personal keymap has diverged, compare it with the repository and
review the normal desktop migration before retrying. Custom commands
and symlinks are preserved. The recognized standalone Super+M script
can be upgraded in place. Old trial application entries are removed
only by successful activation. No desktop entries are generated.

## Checks

Run ~/.local/bin/archcrafted-menu to test independently of Hyprland.
Check Super+K for one ArchCrafted tools entry. Test Super+M, Escape,
Updater Help, and the normal Super+Space launcher. Verify again after
logging in. Changes to the repository menu take effect on the next launch.
