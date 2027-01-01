# ArchCrafted Fastfetch

For both repositories, follow the [fresh and existing PC walkthrough](PC-SETUP.md).

For a linked Bash configuration using the full desktop defaults, see [Bash Stow setup](BASH-STOW.md).

In interactive Bash, use `ff` for the compact overview or `fastfetch` for
the same layout with locale, desktop styling, terminal font, audio, board,
BIOS, CPU usage and swap where available. Both use the terminal's ANSI
blue and cyan, so changing Kitty's palette also changes the overview. Use a
Nerd Font for the icons. Fastfetch detects displays, GPUs and batteries.
Both views omit network addresses but still show the user and hostname.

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

If `ff` already works, rerun only the Stow command above to link the new
`archcrafted-full.jsonc` alongside `archcrafted.jsonc`. Open a new terminal
and try both commands. The hook leaves custom aliases and functions alone.

Use `command fastfetch` for the original output. Fastfetch commands with
arguments, such as `fastfetch --version`, and non-interactive scripts bypass
the detailed preset. Stow leaves your own `config.jsonc` untouched.

The full Arch logo appears at 96 columns or wider. At 68–95 columns the
small logo leaves room for hardware names. Narrower terminals and pipes
omit the logo. Long device names may still wrap. Use `ff --logo none`
to hide the logo manually.

To disable the preset, run
`stow -D --no-folding --dir=dotfiles --target="$HOME" fastfetch`
and open a new terminal. The guarded source line can stay in place.
