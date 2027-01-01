# ArchCrafted Fastfetch

For both repositories, follow the [fresh and existing PC walkthrough](PC-SETUP.md).

For a linked Bash configuration using the full desktop defaults, see [Bash Stow setup](BASH-STOW.md).

The personal Bash profile provides `ff` on demand. It uses the terminal's ANSI
blue and cyan, so changing Kitty's palette also changes the overview. Use a
Nerd Font for the icons. Fastfetch detects displays, GPUs and batteries.
The overview omits network addresses but still shows the user and hostname.

## Enable in an existing checkout

Run these commands as your normal user from the ArchCrafted root.

```bash
stow --no-folding --dir=dotfiles --target="$HOME" fastfetch &&
if [[ -L ~/.bashrc ]]; then
    readlink -f ~/.bashrc
    python3 scripts/personal_shell.py --linked-fastfetch
else
    python3 scripts/personal_shell.py
fi
```

For a symlink, inspect the target with `readlink -f ~/.bashrc` before running
the install commands. The explicit `--linked-fastfetch` option backs up the
target and adds one guarded source line for ~/.config/bash/archcrafted.sh.
It replaces the exact temporary inline Fastfetch block if present and
rejects edits to that block. The file may belong to a separate dotfiles
checkout. The symlink stays in place. Its target must be a user-owned
regular file under your home with no other hard links. Automatic desktop setup leaves a valid linked Bash file alone.

Stow owns ~/.config/bash/archcrafted.sh and ~/.config/fastfetch/archcrafted.jsonc.
Run the Stow step on each machine. Without the hook the stock alias in
the personal profile continues to work. Keep config.jsonc for plain
`fastfetch`. Existing custom aliases and functions take priority over
the preset. Open a fresh Bash terminal and check `type ff` and `ff`.

The full Arch logo appears at 96 columns or wider. At 68–95 columns the
small logo leaves room for hardware names. Narrower terminals and pipes
omit the logo. Long device names may still wrap. Use `ff --logo none`
to hide the logo manually.

To disable the preset, run
`stow -D --no-folding --dir=dotfiles --target="$HOME" fastfetch`
and open a new terminal. The guarded source line can stay in place.
