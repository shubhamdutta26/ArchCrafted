# Bash with user-owned dotfiles

For both repositories, follow the [fresh and existing PC walkthrough](PC-SETUP.md).

For a linked ~/.bashrc, keep the link in your personal repository. The
automatic PATH, Starship and personal desktop setup steps leave that file
alone. A broken link still raises an error. The environment.d PATH file
remains managed independently. Regular Bash files keep their existing
managed blocks. Do not combine those blocks with the defaults hook.

From the ArchCrafted checkout, run as your normal user on each machine.

```bash
stow --no-folding --dir=dotfiles --target="$HOME" bash fastfetch
```

The bash package owns only archcrafted-defaults.sh. The fastfetch package
keeps its existing archcrafted.sh and JSON preset. Use a trusted checkout
because Bash sources the linked code on startup.

In the personal Bash file, replace the old ArchCrafted PATH, prompt and
personal blocks plus the trailing Fastfetch hook with the following lines
after the interactive guard and before Conda. Preserve any local edits.
Personal and local overrides load even on systems without ArchCrafted.

```bash
[[ ! -r "$HOME/.config/bash/archcrafted-defaults.sh" ]] || source "$HOME/.config/bash/archcrafted-defaults.sh"
[[ ! -r "$HOME/.config/bash/archcrafted.sh" ]] || source "$HOME/.config/bash/archcrafted.sh"
[[ ! -r "$HOME/.config/bash/personal.sh" ]] || source "$HOME/.config/bash/personal.sh"
[[ ! -r "$HOME/.config/bash/local.sh" ]] || source "$HOME/.config/bash/local.sh"
```

Check with `bash -n ~/.bashrc`, then open a new terminal and run
`type ff ls cat cd`. Keep the current terminal open until verified.
The standalone linked Fastfetch migration is unnecessary here.

To roll back the migration, reverse the personal Bash change first,
then run `stow -D --no-folding --dir=dotfiles --target="$HOME" bash`.
Keep fastfetch installed if it was already in use. Open a fresh shell.
Older desktop backups containing .bashrc cannot overwrite a symlink.
