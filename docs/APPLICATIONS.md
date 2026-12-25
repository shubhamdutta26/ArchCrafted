# Applications: installation and acceptance

Do not run mutating commands on a working desktop. Take a clean VM snapshot.
Desktop and application installation must run from a local TTY before the first graphical login.
No desktop manager, authentication agent or locker is added. Kitty is the default terminal for both profiles.

## AUR application management and the LazyVim starter

ArchCrafted bootstraps `yay-bin` from the current AUR recipe if Yay is absent
(or reuses a working `yay`/`yay-bin` installation). An unusable installed helper
triggers [interactive source recovery](SMART-UPDATER.md#yay-recovery-after-an-official-upgrade).
Brave uses the current
`brave-bin` recipe; Yay resolves dependencies from the synchronized official
repositories and AUR. No per-application commit pins are required. The installer
runs Yay as the normal user with interactive recipe and transaction review,
without disabling source verification or changing Pacman signature policy.
The trusted-phase sudo keepalive stops before building; per-command sudo
authentication does not refresh the timestamp under normal sudo policy.
Community recipes and dependencies can still execute arbitrary code as the
user and install privileged files. The previous isolated Brave/AUR build
accounts are no longer used, so review the current recipe and sources before
approving; see [Yay upstream](https://github.com/Jguer/yay).

The LazyVim starter still uses `sources/lazyvim-starter.commit`. Maintainers
must review its Lua and bootstrap chain before updating that pin. Plugins
and tools remain separate; the generated lockfile is not a reviewed lockfile.
Strata signed release verification is unchanged.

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
Strata stable archive is verified against a pinned upstream key; no checksum-only
fallback. It is installed per-user, including its launcher and FileManager1
service. Native file chooser setup uses the installed signed binary after sudo
authorization is invalidated, targeting Hyprland even from the text console.
Existing portal preferences are retained by upstream setup; the previous backend
remains a preference fallback, not live crash failover. A managed Bash PATH block and systemd user environment file add
`~/.local/bin`; existing shell preferences are preserved. Log out and back in
(or reboot) before testing. Launch with `strata`, `strata .`, or the application menu.
The browser retains its binaries, sandbox, Shields, updates and Safe Browsing.
Sponsored new-tab content lacks a confirmed dedicated policy in the current policy;
check the new-tab settings manually. `brave://policy` will display managed status.

## Everyday applications

Both fresh installation profiles include these official packages:

| Package | Purpose |
|---|---|
| `gthumb` | Photo viewer and basic editor (Thumbnails) |
| `celluloid` | Lightweight mpv-based video and audio player |
| `baobab` | Graphical disk usage analyzer |
| `btop` | Terminal CPU, RAM, disk, network and process monitor |

Common image and media file associations are set by
`config/defaults/mimeapps.list`. Noctalia generates the GTK and btop palettes;
btop receives a first-run theme selection. No gThumb-specific launcher or
theme workaround is installed. See [default applications](DEFAULT-APPLICATIONS.md#everyday-applications-and-theme-synchronization)
for testing and one-time setup on an existing machine.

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
- `xdg-mime query default image/png` and `image/jpeg` queries return
  `org.gnome.gthumb.desktop`. Open an image in Strata, crop and save a copy.
- Open a local MP4 in Celluloid and scan a folder in Baobab. Change Noctalia
  light/dark and palette, reopen the apps as needed, and verify btop uses the
  generated Noctalia theme. See [theme verification](DEFAULT-APPLICATIONS.md#theme-verification).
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
continues to use its independently pinned upstream key for fresh installs;
review key rotations before updating that trust store. `install.sh --update`
does not update Strata. Native updater behavior is not covered by fixture tests.
See https://github.com/lgse/strata/blob/v1.3.1/docs/signed-updates.md.

### Terminal-required applications

Kitty is selected by `~/.config/xdg-terminals.list` and the official `xdg-terminal-exec` package. The personal profile manages this file with backup and rollback. For existing installs, install `xdg-terminal-exec`, apply the personal profile, and log back in. Test `xdg-terminal-exec -- nvim` and open a text file in Strata. If Strata still fails, inspect its Terminal preference and the default MIME application (`xdg-mime query default text/plain`); do not change unrelated file associations.
