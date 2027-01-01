# Restore a personal ArchCrafted PC

Use this guide for the Personal profile and the companion dotfiles repository.
Choose [fresh installation](#fresh-installation) or [existing pc](#existing-pc).
Both paths meet at [link the shell files](#link-the-shell-files).
Already set up? See [routine maintenance](#routine-maintenance).

## What an update changes

| Action | Result |
| --- | --- |
| Update widget or `archcrafted-update` | Upgrades packages and runs supported migrations from the checkout already on this PC. Review prompts and deferred work. |
| `archcrafted-update --full` | Rechecks package targets. It does not synchronize either Git repository. |
| Fast-forward ArchCrafted | Updates scripts and the targets of existing ArchCrafted symlinks. Copied files still need the appropriate migration. |
| Fast-forward personal dotfiles | Changes existing linked personal files, including a linked .bashrc. New files need linking. |
| GNU Stow | Creates links for selected packages. It does not download source or upgrade applications. |

Keep both checkouts at their permanent paths. Run as your regular user.
Review incoming shell code before changing a linked checkout. Keep the
current terminal open until a second terminal works. Run each block only
after checking the preceding result.

## Fresh installation

### 1. Install the desktop first

Start with a backed-up minimal Arch test PC or VM, standard kernel,
NetworkManager, Git, curl, sudo and a normal user on a local TTY.
Follow [base preparation](START-HERE.md#2-first-installation-fresh-test-pc-only).
Use the combined installer only on a fresh system. Leave personal dotfiles
unlinked until installation is complete.

```bash
mkdir -p ~/Projects
git clone --branch main https://github.com/shubhamdutta26/ArchCrafted.git ~/Projects/ArchCrafted
cd ~/Projects/ArchCrafted
git log -1 --oneline
bash install.sh --plan --profile personal
bash install.sh --check
```

Review the revision, plan and prerequisites. After a successful check,
run the following at the console. Review package and AUR prompts.

```bash
bash install.sh --install --profile personal
echo "$?"
```

Exit 0 means the required install completed. For 2 review the optional
failures in [installation status](INSTALLATION.md#check-installation-status).
For other nonzero results stop and follow [recovery](INSTALLATION.md#inventory-and-recovery).
After reviewing success, reboot with `systemctl reboot`. Log in, open Kitty
with Super+Return and check the desktop.

```bash
archcrafted-doctor --issues
hyprctl configerrors
systemctl --user --failed --no-pager
```

### 2. Restore the companion repository

Use your own reviewed fork if applicable. Clone only when ~/dotfiles
does not already exist. A personal repository can include machine-specific
paths, especially Conda paths. Inspect them before linking.

```bash
git clone --branch main https://github.com/shubhamdutta26/dotfiles.git ~/dotfiles
git -C ~/dotfiles log -1 --oneline
```

Continue at [link the shell files](#link-the-shell-files). The installer
normally leaves a regular .bashrc. The backup step below handles it.

## Existing PC

### 1. Review both checkouts

Never repeat the combined installation here. Close applications that
write tracked preferences or statistics. Back up current writing statistics
and other local work before updating. If ~/dotfiles is absent, use the clone
command above and skip its pull this time.

```bash
git -C ~/Projects/ArchCrafted status --short --branch
git -C ~/dotfiles status --short --branch
readlink -f ~/.bashrc
readlink -f ~/.local/bin/archcrafted-update
```

The updater should resolve to scripts/archcrafted-update.sh in the intended
checkout. If it points elsewhere, use the explicit script from the reviewed
checkout and inspect [launcher setup](SMART-UPDATER.md). Avoid switching a
live linked checkout between branches just to update it.

For each repository on main, fetch and inspect the incoming changes.
Fetching leaves working files alone.

```bash
git -C ~/Projects/ArchCrafted fetch origin main
git -C ~/Projects/ArchCrafted diff HEAD..origin/main --stat
git -C ~/dotfiles fetch origin main
git -C ~/dotfiles diff HEAD..origin/main -- shell/
```

Review the actual changed scripts with `git -C ~/Projects/ArchCrafted diff HEAD..origin/main`.
If RStudio preferences or Zettlr statistics are modified, leave that repository
alone until you have saved and reconciled them. You can still update a clean
ArchCrafted checkout. Avoid blanket staging, hard resets and forced pulls.

### 2. Update the desktop

On a clean, reviewed ArchCrafted main branch, fast-forward to the revision
you just fetched. A divergence error needs review.

```bash
cd ~/Projects/ArchCrafted
git merge --ff-only origin/main
bash scripts/archcrafted-update.sh --plan
```

The plan previews local migrations. It does not list ordinary package
updates. Run the updater once, review offers and read its final report.

```bash
bash scripts/archcrafted-update.sh
```

If asked to finish desktop changes, save work, log out of Hyprland, press
Ctrl+Alt+F3, sign in locally and run the following. Review proposed changes
before accepting. Skip this step if no desktop work is pending.

```bash
cd ~/Projects/ArchCrafted
bash scripts/archcrafted-update.sh --finish
```

Exit the TTY, sign in graphically and check `archcrafted-update --plan`.
See [migration details](MIGRATIONS.md) for declined changes. On Personal,
check Super+K, Super+M and Super+B. See [tools menu](ARCHCRAFTED-MENU.md)
and [bookmarks](KEYBINDINGS.md#browser-bookmarks) if needed. The optional
bookmark timer has separate enablement. A linked keymap alone cannot install
the bookmark helper or user units.

### 3. Update personal files separately

Only on a clean, reviewed dotfiles main branch with the incoming changes
checked above, run the following. Keep your existing terminal open because
linked files change immediately.

```bash
git -C ~/dotfiles merge --ff-only origin/main
```

If you only want the stock personal profile with a regular .bashrc, skip
the personal repository and follow [Fastfetch only](FASTFETCH.md). For a
linked shell continue below.

## Link the shell files

### 1. Check that both repositories are ready

```bash
command -v stow fastfetch
test -f ~/Projects/ArchCrafted/dotfiles/bash/.config/bash/archcrafted-defaults.sh && echo "Defaults available"
grep -nE 'archcrafted-defaults.sh|archcrafted.sh|personal.sh|local.sh|arch-desktop personal shell|conda' ~/dotfiles/shell/.bashrc
```

Expect the defaults file and four source lines in [this order](BASH-STOW.md).
If the defaults hook is absent or an inline personal block is still present,
stop before replacing your Bash file. Check that the personal migration
was merged and pushed, or review the manual migration in that guide.
On the PC where you did the migration, check the published version with
`git -C ~/dotfiles fetch origin main` followed by
`git -C ~/dotfiles show origin/main:shell/.bashrc | grep -F archcrafted-defaults.sh`.
If this is empty, inspect `git -C ~/dotfiles branch -avv` and
`git -C ~/dotfiles status --short --branch` before merging or pushing.
A local working shell does not prove that another PC can clone the same setup.

Check any hard-coded Conda directory against this PC. If Stow or Fastfetch is missing, run
`sudo pacman -Syu --needed stow fastfetch`. Conda is a separate installation.

### 2. Link ArchCrafted defaults and Fastfetch

Review any custom .stowrc first. From the ArchCrafted checkout, simulate,
inspect the output and apply only when the simulation succeeds.

```bash
cd ~/Projects/ArchCrafted
stow --simulate --verbose --no-folding --dir=dotfiles --target="$HOME" bash fastfetch
```

```bash
stow --no-folding --dir=dotfiles --target="$HOME" bash fastfetch
```

Already-correct links can stay in place. Leave ~/.config/bash as a real
directory so both repositories can link individual files into it.

### 3. Choose the personal files to restore

For Bash alone, use this preview. For Bash plus the three portable Neovim
files, use the second preview instead. The companion installer always
selects both nvim and shell. Close Neovim before migrating its files.

```bash
cd ~/dotfiles
stow --simulate --verbose --no-folding --target="$HOME" shell
```

```bash
cd ~/dotfiles
./install.sh --plan
```

If ~/.bashrc already points at ~/dotfiles/shell/.bashrc, leave it there.
If it points elsewhere, inspect the owner before proceeding. If the preview
reports a regular file conflict, compare first. A diff exit code of 1 means
the files differ.

```bash
ls -ld ~/.bashrc ~/.config/bash
diff -u ~/.bashrc ~/dotfiles/shell/.bashrc
```

Preserve local settings in ~/.config/bash/local.sh and keep credentials
out of Git. Only if you have chosen the repository version, move the
regular file to a unique backup. Save the printed path. This skips links.

```bash
if [[ -f "$HOME/.bashrc" && ! -L "$HOME/.bashrc" ]]; then
    backup=$(mktemp -d "$HOME/.bashrc-backup.XXXXXXXX") &&
        mv -- "$HOME/.bashrc" "$backup/.bashrc" &&
        printf 'Saved original in %s\n' "$backup"
fi
```

Repeat your selected preview. Resolve all other conflicts individually.
Apply **one** row from ~/dotfiles.

| Selection | Command |
| --- | --- |
| Bash only, clean preview | `stow --no-folding --target="$HOME" shell` |
| Bash and Neovim, clean preview | `./install.sh --apply` |
| Only recognized LazyVim starter conflicts remain | `./install.sh --apply --migrate-starter` |

The last command applies changes and saves recognized starter files in a
printed backup directory. Modified files need manual review. Follow the
companion README for optional packages, writing statistics and other apps.
Neither selection restores credentials, personal data or Conda environments.

## Verify in a second terminal

First run `bash -n ~/.bashrc` in the original terminal. Open a second Kitty
window and check the following.

```bash
readlink -f ~/.bashrc
readlink -f ~/.config/bash/{archcrafted-defaults.sh,archcrafted.sh,personal.sh}
readlink -f ~/.config/fastfetch/{archcrafted,archcrafted-full}.jsonc
type ff ls ll cat cd
echo "$EDITOR"
ff
fastfetch
```

The rc and personal.sh should resolve inside ~/dotfiles. The other four
paths should resolve inside ~/Projects/ArchCrafted. Expect the compact
ArchCrafted view for ff, detailed view for fastfetch, Eza listings, Bat
and Zoxide if installed. EDITOR defaults to nvim unless overridden.
Check `conda --version` only on machines with Conda. For portable Neovim,
check `readlink -f ~/.config/nvim/lua/config/options.lua`.

## Routine maintenance

After the one-time setup, run the normal updater for packages. When a new
project revision is available, repeat the [existing PC review](#existing-pc).
Once the relevant checkout advances, existing links pick up edits to their
targets. Open a new terminal for Bash changes. Revisit the linking steps for
new, moved or missing files. A clean migration plan cannot verify personal
dotfiles. Keep a record of both tested revisions with `git -C ~/Projects/ArchCrafted rev-parse HEAD`
and `git -C ~/dotfiles rev-parse HEAD`.

## Troubleshooting and rollback

| Symptom | Action |
| --- | --- |
| ff looks like standard Fastfetch | Check `type -a ff`, the Fastfetch hook and preset links. Inspect personal.sh and local.sh for later overrides. Open a fresh terminal. |
| No prompt or aliases | Check the defaults hook, interactive guard and installed tools. Start `bash --noprofile --norc` if startup fails. |
| Stow reports a conflict | Inspect `ls -ld` and `readlink` on the exact path. Compare, back up and resolve that file. Avoid --adopt and directory-wide deletion. |
| Missing launcher | Use the checkout script and review the launcher offer in [migrations](MIGRATIONS.md). |
| Guard rejects a link | Check for broken targets or a linked parent directory. Keep the repositories at stable paths. |
| Missing glyphs | Select a Nerd Font in Kitty. The compact logo depends on terminal width. |

For a **new** shell link, preview removal from ~/dotfiles with
`stow -D --simulate --verbose --no-folding --target="$HOME" shell`.
This includes personal.sh. Do not remove links that predated this setup.
If all listed links are new and you want to undo them, run
`stow -D --no-folding --target="$HOME" shell` from ~/dotfiles.
Restore the original in the terminal holding the backup variable only
when the destination is absent.

```bash
if [[ -n ${backup:-} && -f "$backup/.bashrc" && ! -e "$HOME/.bashrc" && ! -L "$HOME/.bashrc" ]]; then
    cp -ip -- "$backup/.bashrc" "$HOME/.bashrc"
fi
```

For an existing linked shell, restore the reviewed prior shell revision in
your personal repository first. Keep unrelated work intact. From the
ArchCrafted checkout, simulate removal with
`stow -D --simulate --verbose --no-folding --dir=dotfiles --target="$HOME" bash`.
After review, omit --simulate to remove only the newly added defaults.
Keep a pre-existing Fastfetch package linked. For a newly added Fastfetch
package see [Fastfetch removal](FASTFETCH.md). Verify again in a new shell.
