# Applications: installation and acceptance

Do not run mutating commands on a working desktop. Take a clean VM snapshot.
Desktop and application installation must run from a local TTY before the first graphical login.
No desktop manager, authentication agent or locker is added. Kitty is the default terminal for both profiles.

## AUR application management and the LazyVim starter

ArchCrafted bootstraps `yay-bin` from the current AUR recipe if Yay is absent
(or reuses a working `yay`/`yay-bin` installation). Brave uses the current
`brave-bin` recipe; Yay resolves dependencies from the synchronized official
repositories and AUR. No per-application commit pins are required. The installer
runs Yay as the normal user, shows the complete helper bootstrap recipe if
needed and requests all downloaded AUR recipe diffs via Yay's native menu.
Approve only after review; source verification and Pacman signature policy
remain enabled. Community recipes and their dependencies can execute arbitrary
code as the user and install privileged files. This review is not a sandbox.
See [AUR maintenance](MAINTENANCE.md#2-aur-applications-and-yay) and
[Yay upstream](https://github.com/Jguer/yay).

The LazyVim starter uses `sources/lazyvim-starter.commit` and new installs also
require the maintainer-reviewed `sources/lazyvim-lock.json`. Locked lazy.nvim
and LazyVim commits are fetched before startup, followed by a lock restore
and verification of installed plugin commits. See [LazyVim lock maintenance](LAZYVIM.md)
for capturing the baseline, testing it and refreshing versions. Mason and
Tree-sitter tools still need separate review. Strata requires a separate reviewed signed release lock; see [Strata](STRATA.md).

## Brave managed policy

Fresh installations provision the reviewed ArchCrafted policy; existing local
policy is not overwritten. Routine package updates only report drift.
See [Brave policy maintenance](MAINTENANCE.md#brave-managed-policy-check-and-explicit-migration)
for the read-only check and intentional backed-up migration. Verify effective
policy at `brave://policy`; a matching JSON file is not proof of enforcement.

## Installation (fresh VM only)

```bash
bash tests/run.sh
bash install.sh --plan
bash install.sh --check
bash install.sh --install-desktop
bash install.sh --install-apps
sudo reboot
```

Application installation deliberately refuses to overwrite existing app configurations. On a
partial failure restore the VM snapshot rather than deleting files blindly.
Standard XDG paths are required. Standalone application installation uses a full
pacman upgrade with base, desktop and application manifests; the combined
workflow instead verifies packages installed by its earlier transaction. Build
prerequisites (`base-devel`) are included; some dependencies are substantial. GVFS SMB and MTP backends are installed; RAW support remains optional. Signed
Strata stable archive is verified against the pinned upstream key,
exact reviewed manifest digest, source commit and asset; no moving latest or checksum-only fallback. It is installed per-user, including its launcher and FileManager1
service. Native file chooser setup uses the installed signed binary after sudo
authorization is invalidated, targeting Hyprland even from the text console.
Existing portal preferences are retained by upstream setup; the previous backend
remains a preference fallback, not live crash failover. A managed Bash PATH block and systemd user environment file add
`~/.local/bin`; existing shell preferences are preserved. Log out and back in
(or reboot) before testing. Launch with `strata`, `strata .`, or the application menu.
The browser retains its binaries, sandbox, Shields, updates and Safe Browsing.
Sponsored new-tab content lacks a confirmed dedicated policy in the current policy;
check the new-tab settings manually. `brave://policy` will display managed status.

## Personal package preferences

The personal official manifest includes GNU Stow, CMake, GCC Fortran, ShellCheck
and zram-generator. Stow is installed but no external dotfiles are applied
automatically. The generator package is installed without changing existing swap
settings; configure swap during the base Arch installation as appropriate.
Maple Mono NF remains the desktop monospace font; FiraCode Nerd Font is no longer
an explicit target. Existing installed fonts are not removed. R libraries and
project-specific environments are maintained separately from ArchCrafted.
The optional standalone R system dependency helper is not run by the combined
installer. Use `bash scripts/r-system-dependencies.sh --plan` to inspect its
additional native compilation dependencies, `--check` to identify missing
packages, and `--install` only if needed (interactive full Arch upgrade).

## Acceptance

- Log in through Noctalia Greeter. Test lock, logout and native Polkit prompt.
- Vanilla: Super+Q opens Kitty; Super+E opens Strata; Super+B opens Brave.
  Personal: Super+Return opens Kitty; Super+Shift+F opens Strata;
  Super+Shift+B opens Brave.
- `xdg-mime query default inode/directory` returns `io.github.lgse.Strata.desktop`.
- `xdg-mime query default x-scheme-handler/https` returns `brave-browser.desktop`.
- Use Brave's downloaded-file “Show in folder” and check Strata opens and selects the file.
- Test Brave upload, Save As and cancellation in the Strata chooser. Check
  `~/.config/xdg-desktop-portal/hyprland-portals.conf` and the portal journal.
- Verify screen sharing still works through the Hyprland portal. Check
  `systemctl status rtkit-daemon.service` and confirm no RealtimeKit portal warnings.
- Inspect `brave://policy` and confirm every managed setting is recognized and OK.
- Confirm Brave sandbox status at `brave://sandbox`; do not bypass it.
- Run `nvim` and `:LazyHealth`, verify installed plugins and parser support.
- Review private installer log. No runtime or Arch install is validated by fixture tests.

## Existing installations: Strata integration

Do not rerun the fresh-system installer. From the repository, as the normal user:

```bash
sudo pacman -Syu --needed rtkit gvfs-smb gvfs-mtp
python3 scripts/setup-user-path.py
```

Reboot after the full upgrade. Check `command -v strata`, `xdg-open "$HOME"`,
`systemctl --user show-environment`, and `journalctl --user -b -u xdg-desktop-portal`.
The PATH file affects systemd-launched services, while the Bash block affects
interactive Bash terminals; the existing launchers retain absolute paths.
Test `smb://server/share` in Strata, a removable drive, and an unlocked MTP phone
if available. MTP package installation alone does not prove Strata UI support.
Fresh installs now configure the native chooser automatically. On existing
installations only, if not already configured, close open file dialogs and run
`strata --install-portal` as the normal user in Hyprland. The matching
`strata --uninstall-portal` restores the previous chooser preferences. Keep the
GTK and Hyprland portal packages installed. Strata's chooser handles local
files only; apps that bypass XDG portals may use their own dialogs.
See https://github.com/lgse/strata/blob/v1.3.1/docs/portal-file-chooser.md.

## Theme and updates

Fresh installs seed `mode = "theme"`, `theme = "noctalia"`, and stable update
checks before launching Strata. Existing `settings.toml` is never overwritten by
the seed helper; other preferences retain upstream defaults on a fresh install.
Both profiles enable the Strata community template by default. The personal
profile keeps its additional template selections. Noctalia must fetch the
community template on first graphical login (network access required). Check
Settings > Templates if the generated `~/.config/strata/themes/noctalia.toml`
is missing. If needed, select Noctalia in Strata Settings > Appearance after
the theme is generated. Switch Theme Mode between light and dark and test both
the browser and the file chooser. Existing installations can set Auto-Sync
Greeter off in Noctalia Settings > Security > Noctalia Greeter. Manual Sync Now
remains available; authentication policies and login security are unchanged.

Use Strata Settings > Updates as the normal user for stable in-app updates.
The upstream updater verifies signed release manifests and archive hashes;
never bypass verification or run a downloaded installer script. Do not use
sudo to update the per-user binary. Record `strata --version` before and after
updating, and retest file reveal and Open/Save dialogs. The repo installer
uses its pinned upstream key plus `sources/strata-release.json` for fresh installs;
review key rotations and promote an explicitly tested release before changing the lock. `install.sh --update`
does not update Strata. Native updater behavior is not covered by fixture tests.
See [Strata reproducibility, update review and recovery](STRATA.md).

### Terminal-required applications

Kitty is selected by `~/.config/xdg-terminals.list` and the official `xdg-terminal-exec` package. The personal profile manages this file with backup and rollback. For existing installs, install `xdg-terminal-exec`, apply the personal profile, and log back in. Test `xdg-terminal-exec -- nvim` and open a text file in Strata. If Strata still fails, inspect its Terminal preference and the default MIME application (`xdg-mime query default text/plain`); do not change unrelated file associations.
