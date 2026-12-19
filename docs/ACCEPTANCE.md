# Native installation and acceptance testing

Test the exact installer revision on a disposable Arch VM. Passing
source tests is not equivalent to passing a native installation. Record the
Git commit, date, hypervisor, GPU, kernel and result of each test. Keep personal
logs local and redact identifying data before sharing. No result is assumed.

For the installed updater CLI, GitHub notifications and default widget, also
complete the [smart updater acceptance checklist](SMART-UPDATER.md#final-acceptance-checklist-test-pc).

## 1. Prepare a clean VM

Suggested QEMU/KVM VM: 4 virtual CPUs, 8 GiB RAM, 50 GiB virtual disk, UEFI,
NAT networking, and virtio graphics with 3D acceleration if available on your
trusted host. Keep host personal directories, credentials and devices detached.
3D acceleration increases guest access to the host graphics stack; do not use
this VM for untrusted workloads. Use a fresh VM, not the current workstation.

Boot an official, verified Arch installation ISO; consult
https://wiki.archlinux.org/title/Installation_guide and
https://wiki.archlinux.org/title/archinstall. On the guest, run `archinstall`.
Select minimal/no desktop, standard `linux` kernel, a suitable bootloader,
NetworkManager, and a normal sudo-enabled user. Install `linux-firmware`,
`git`, `curl`, `sudo`, `python`, `openssl`, `networkmanager`, `shellcheck` as needed. Choose the VM's
virtual disk only; the base installation erases selected partitions. Do not
select a desktop profile, greeter, alternate network service, or audio setup.
ShellCheck is a development testing dependency, not a desktop requirement.

Reboot the guest, detach the ISO, and log in on its local text console.

```bash
systemctl is-active NetworkManager
nmcli device status
sudo -v
pacman -Q linux git curl sudo python openssl networkmanager
curl -fsSI https://archlinux.org/ >/dev/null
```

If NetworkManager is installed but inactive, enable it in the guest with
`sudo systemctl enable --now NetworkManager` only after confirming there is no
conflicting network service. Do not proceed until networking works. Do not run
from SSH or another desktop. Take a powered-off VM snapshot **clean-arch**
(after preparing the source as described below, if convenient).

## 2. Transfer the committed source

On the development workstation, from the reviewed repository checkout:

```bash
git status --short
git rev-parse HEAD
git archive --format=tar.gz --prefix=ArchCrafted/ \
    -o "$HOME/Downloads/archcrafted-source.tar.gz" HEAD
sha256sum "$HOME/Downloads/archcrafted-source.tar.gz"
```

Transfer the archive into the guest using your hypervisor or a read-only
virtual disk/ISO. No personal files or credentials need to be transferred.
In the guest, compare the digest with the one recorded on the host, then:

```bash
mkdir -p ~/Projects
tar -xzf ~/archcrafted-source.tar.gz -C ~/Projects
cd ~/Projects/ArchCrafted
bash tests/run.sh
bash install.sh --version
bash install.sh --plan
bash install.sh --check
```

The archive path assumes you copied it into the guest's home. This transfer
is for local development, not public release verification.

## 3. Check Arch news, then install

Read https://archlinux.org/news/ before upgrades. Take the clean snapshot if
not yet done. Yay uses current AUR recipes; verify that the installer displays
the entire helper bootstrap recipe, requires explicit approval before building,
and presents the managed target/dependency diffs and confirmation via Yay.
On a disposable snapshot, reject a review and check that the build is not
started; repeat with approval. Record the prompt output and observed revisions
in the private log. Confirm the same-version optimization skips Yay on a routine
unchanged update. Recipe review is not build isolation.

Run once, from a local TTY as the ordinary user:

```bash
bash install.sh --install
```

Record the exit status immediately (`echo $?`), prompt count and elapsed time.
The expected result is a complete installation record, with at most the initial
sudo authentication under ordinary Arch sudo policy. Additional prompts or a
hung headless LazyVim bootstrap are defects to investigate, not reasons to
weaken sudo. Do not reboot or continue if installation fails. Preserve the log,
then restore the clean VM snapshot; never remove the lock and retry blindly.

On success only:

```bash
sudo reboot
```

## 4. Post-reboot checks

Log in through Noctalia Greeter. Open Kitty (vanilla Super+Q, personal Super+Return), then:

```bash
cd ~/Projects/ArchCrafted
bash tests/acceptance.sh
hyprctl configerrors
systemctl --failed --no-pager
systemctl --user --failed --no-pager
```

The acceptance script checks package presence, running desktop, enabled
services, defaults and installed security settings. It does not authenticate
via Polkit, verify live nft rules, or inspect the browser sandbox. Investigate
all failures; skip Bluetooth only when no virtual controller exists.

Perform the following read-only privileged checks separately in the VM:

```bash
sudo nft -c -f /etc/nftables.conf
sudo nft list table inet arch_desktop
sudo nft list ruleset
sudo -l
sudo stat -c '%U:%G %a %n' /opt/brave-bin/chrome-sandbox
yay --version
pacman-conf SigLevel
pacman-conf --repo-list
```

Expect active IPv4/IPv6 input and forward drop policies, outbound accept,
only expected rules, trusted official repository package signatures, normal
sudo authentication, sandbox file root-owned with mode 4755 as specified in
the current recipe, and a functioning Yay helper. Inspect
per-repo effective SigLevel (`pacman-conf --repo core SigLevel` and `extra`,
plus `multilib` if enabled). File mode alone does not prove the sandbox works.

## 5. Manual desktop acceptance matrix

Mark PASS, FAIL, or N/A with a reason; never mark an unperformed test PASS.

| Test | Expected behavior | Result |
|---|---|---|
| Boot/greeter | Noctalia Greeter only; password required; no auto-login | Pending |
| Hyprland | No config errors; default layout, theme and animations | Pending |
| Noctalia | Bar, launcher, notifications, wallpaper, clipboard work | Pending |
| Lock and unlock | Vanilla Super+L / personal Super+Ctrl+L locks; wrong password rejected; correct password unlocks | Pending |
| Logout | Session menu logs out to Noctalia Greeter; login again | Pending |
| Native Polkit | `pkexec /usr/bin/true` as desktop user opens Noctalia's agent; cancel then retry/authenticate | Pending |
| Kitty | Vanilla Super+Q / personal Super+Return opens default terminal | Pending |
| Strata | Vanilla Super+E / personal Super+Shift+F opens home; file operations and removable storage work | Pending |
| Strata theme | Noctalia light/dark updates Strata and chooser; no automatic greeter authentication | Pending |
| Personal first graphical login | With no cached community themes, Strata and a newly opened LazyVim use the selected Noctalia palette during the first session; Proton VPN GUI launches once if installed. Repeat with delayed Wi-Fi; no second reboot required | Pending |
| Strata updates | Stable channel, signed in-app update workflow; reveal and chooser still work after update | Pending |
| Strata chooser | Brave upload, Save As, cancellation and downloaded-file reveal; Hyprland screen sharing remains functional | Pending |
| RealtimeKit | D-Bus activation and no portal startup warnings | Pending |
| Brave | Vanilla Super+B / personal Super+Shift+B opens stable Brave; HTTPS navigation works | Pending |
| Brave policies | `brave://policy` shows intended policies applied, no unknown/error entries; features absent | Pending |
| Brave policy drift | On a disposable installation, change one reviewed policy; package update completes, policy remains unchanged, status shows drift; preview/cancel and explicitly migrate with backup; verify effective policy | Pending |
| Brave sandbox | `brave://sandbox` shows sandbox protections active; no disabling flags at `brave://version` | Pending |
| Brave graphics | `brave://gpu` reports expected acceleration or documented VM fallback | Pending |
| LazyVim | [Locked restore smoke test](LAZYVIM.md#native-restore-smoke-test-without-touching-your-normal-editor); actual plugin HEADs match the reviewed lock, nvim starts without errors online and offline; `:Lazy` and `:checkhealth` reviewed; edit/save a disposable file | Pending |
| Networking | Normal DNS and HTTPS; VM DHCP reconnect after reboot | Pending |
| Firewall | Run the [managed-table and packet/VPN checks](SECURITY.md#native-packet-and-vpn-acceptance-disposable-test-vm); test IPv4/IPv6 and document unavailable routes | Pending |
| Audio | `wpctl status`; play audio, test microphone if available | Pending |
| Bluetooth | Pair/unpair a test device (physical hardware if VM has none) | Pending |
| Power | `powerprofilesctl list`; switch supported profile and restore it | Pending |
| Portals | Browser file picker and consent-based screen sharing work | Pending |
| Screenshots/clipboard | `grim -g "$(slurp)" /tmp/arch-desktop-test.png`; copy/paste test text | Pending |
| Reboot | Second boot returns to functional desktop | Pending |

A native authentication prompt proves more than the `polkitd` service state.
For `pkexec /usr/bin/true`, a cancelled authentication should fail; a successful
one should exit 0 (the privileged command has no side effect). Do not change
Polkit rules to force a successful test. Check Noctalia config if no dialog.
A firewall test through NAT without an actual peer route is not evidence that
firewall filtering works. Do not expose the test service to the internet.

## 6. Update, negative and recovery tests

After the GUI tests, take another VM snapshot **installed-working**. Retain
clean-arch. Perform the following on disposable clones/snapshots, not the host.

- Fresh install repeat: restore clean-arch and install the same reviewed source
  again; compare results and inventories. Different rolling package versions
  must be recorded, not silently interpreted as byte-identical reproduction.
- Second install rejection: from a local TTY (after logging out), a repeated
  combined install must fail without replacing application data. Record the
  reason; existing greeter/config guards may fire before the lock guard.
- AUR failure: on a disposable clone, test unavailable AUR recipes/network,
  verify optional failures are recorded and required Brave failures are fatal.
- Update: from an installed snapshot run `bash install.sh --update`; verify
  official packages, the Yay helper and managed AUR applications, reboot and
  rerun smoke/browser tests. Do not treat a failed required update as success.
- Concurrency: hold the private package workflow lock with `flock` and verify
  a second ArchCrafted update or package-writing command refuses before sudo.
  Release the holder; verify the same lock file still exists and a new run can
  acquire it. Read-only `archcrafted-update --status` remains usable.
- Update recovery: on disposable snapshots exercise canceled downloads and
  failed/interrupted official, greeter and AUR stages. Inspect the private
  `stages.tsv`, before/after inventories and original status; optional failure
  must be exit 2 only after required stages succeed. Verify that a prior failed
  or interrupted record requires explicit retry approval and a fresh record
  is written. Restore a working snapshot and verify the system boots.
- Failure/recovery: on a disposable guest interrupt a running install and
  confirm no completion marker was written; capture the log and restore the
  clean snapshot. Verify base networking/TTY and repeat a clean install.
- Signed artifact verification: generate a disposable signing key, sign a
  versioned committed development artifact per INSTALLATION.md, verify with a keyring
  containing only that key, and reject a tampered archive with the original
  signature. Never use the test key for public stable releases.

Capture diagnostics before restoring a failed snapshot: installer log path,
failed command, versions and relevant redacted journal entries. Do not share
full raw logs or private keys. See component guides for recovery commands.

## 7. Physical-hardware and release gates

VM results do not establish physical hardware compatibility. On a dedicated
spare machine or disposable drive with independent backups, repeat the full
install and test GPU acceleration, Wi-Fi reconnect, Bluetooth, suspend/resume,
external displays and audio. Intel, AMD and NVIDIA require separate evidence;
Nouveau is the only initial NVIDIA path and may not work for every GPU.

Do not mark acceptance complete, tag stable or publish an unattended public install
command until the native acceptance matrix, recovery and update tests pass and
remaining installation and reproducibility blockers are resolved: reviewed LazyVim bootstrap and
plugin/tool dependency locks, Strata version pin and update strategy, package
reproducibility scope, public release key trust and tested bootstrap distribution.
The maintainer must explicitly approve any reduced support scope.

## Native regression retest (0.6.1-dev)

The first physical installation required manual creation of `/var/backups` and
installation of `xdg-utils` before MIME registration. Both fixes are now in
the installer. For the next clean test, do not pre-create `/var/backups` or
preinstall `xdg-utils` solely to work around these bugs. From the normal user
TTY run `bash install.sh --install` once. After it returns success, reboot and
run `bash tests/acceptance.sh` from the graphical session. Check that the
installation record is complete and no manual intervention beyond normal sudo
authentication was needed. Preserve any failure log. Do not rerun the combined
installer on the manually recovered first test system. A subsequent fresh personal installation has been reported working. Record
full native results for the exact release revision; the earlier successful
graphical login alone did not prove unattended installation.

## Personal desktop acceptance before stable release

Capture the intended live profile, review its diff, and commit it before
exporting the tested revision. Run the full existing acceptance matrix on
two independent clean snapshots: one with `bash install.sh --install`, and
one with `bash install.sh --install --profile personal`. Do not run the
second mode on top of the first. In both, verify `~/Pictures/Screenshots`
exists, `starship --version`, `gh --version`, Git defaults and Bash startup.
On the personal installation additionally check:

- **AC-07 native release gate (disposable test system only):** verify
  ordinary user TTY login and sudo before a greeter update; record the
  installed/repository version, package file check and update checkpoint.
  Exercise a successful reviewed custom rebuild and an unchanged skip.
  When a real newer official release becomes available, test the transition
  without pinning the old package; verify `official-fallback`, ordinary
  login, lock/unlock, logout, keyring and Polkit. Test optional passwordless
  appearance sync status/disable/re-enable only with the constrained
  packaged helper. Test a deliberately failed build on a disposable snapshot
  and demonstrate TTY recovery to a supported official package following
  [greeter recovery](MAINTENANCE.md#greeter-recovery-from-a-local-tty).
  Do not induce a package write failure on a daily driver. Record
  test date, versions, journal, recovery steps, and pass/fail. Mocked
  package-write failure fixtures are not native evidence.
- If the installation record reports `official-fallback`, verify ordinary graphical login and confirm automatic greeter sync is off. Skip the custom-only appearance and handoff checks below until the reviewed recipe and authorization have been restored. Record the official package version and fallback reason.
- On the actual login screen, select Nord, Gruvbox and Catppuccin. Confirm square corners, 100% scale and immediate mapped wallpaper changes. Log in after each selection and verify the desktop palette and wallpaper match. Test Synced (retain desktop appearance), an unmapped scheme (retain desktop wallpaper), and ordinary login. Restart Noctalia after a manual desktop theme change and verify the login choice is not reapplied. Test an explicit nonzero greeter corner radius and restore zero afterward. Record the custom package version and `sudo pacman -Qkk noctalia-greeter` output.
- A clean spare physical PC or disposable drive is an acceptable alternative to a clean VM for native installation testing; keep independent backups or a disk image for recovery. Do not run the combined installer over a working desktop.

- Window gaps, corner rounding, keybindings, bar layout, global panel radius,
  workspace indicators and active-window widget against the captured profile.
- Test every phase 2.1 binding in the [personal keymap](KEYBINDINGS.md#essential-shortcuts-and-applications). Verify that each triggers exactly one action, including lock/unlock, private browsing and close-window on a disposable window.
- Test [phase 2.2a window and workspace bindings](KEYBINDINGS.md#windows-and-workspaces) with multiple disposable windows and populated workspaces. Verify silent moves do not switch focus to the destination; test multi-monitor behavior separately.
- Test [phase 2.2b resizing, groups and scratchpad](KEYBINDINGS.md#resizing-groups-and-scratchpad) with disposable windows; verify the old scratchpad move shortcut is retired and group tab selection works.
- Test [phase 2.3 Noctalia panels](KEYBINDINGS.md#system-panels): open each tab from a closed panel, verify the expected tab and close it again; record unavailable hardware or services separately. Verify Super+T still toggles floating.
- Test [phase 2.4 clipboard shortcuts](KEYBINDINGS.md#clipboard) with Brave, disposable Strata files and Kitty. Verify terminal Super+C does not interrupt a running command, Super+A/X do nothing, normal Ctrl+C still interrupts, and Noctalia history opens.
- Test [phase 2.5 hardware and media keys](KEYBINDINGS.md#hardware-and-media): verify normal and fine increments, mute, brightness presets, media playback and player cycling; test locked-session volume and record unavailable hardware or MPRIS features as N/A.
- Test [phase 2.6 capture and notification shortcuts](KEYBINDINGS.md#screenshots-and-notifications): region, fullscreen and window capture (if supported), annotation, saved output and clipboard, and color picker. Generate disposable test notifications, dismiss active toasts without deleting history, open history with Super+comma, verify Super+Ctrl+comma is unbound, confirm Super+Shift+Alt+comma is unbound, and toggle DND twice. Verify Super+T and the calendar shortcut still work.
- Test [phase 2.7 appearance controls](KEYBINDINGS.md#appearance-and-toggles): open theme settings and wallpaper picker; toggle focused-window transparency twice, toggle bar and gaps twice, test combined hide/restore, and toggle caffeine twice (leave idle inhibition off). Verify Super+T remains functional.
- Test [phase 2.8 optional shortcuts](KEYBINDINGS.md#calculator-and-activity-monitor): open calculator mode, enter `2+3` and verify the result; test the physical Calculator key if present; open the system/activity panel and verify CPU/memory information. Verify Super+Q and Super+T still perform their original window actions.
- Test [phase 2.2c.1 multiple monitor management](KEYBINDINGS.md#multiple-monitor-management) with two or more enabled non-mirrored displays: move a disposable window and follow, move a workspace with multiple disposable windows, cycle focus both ways, and verify Super+T still toggles floating. Skip directions without neighboring displays. Disconnect external displays and verify ordinary window shortcuts still work.
- Verify the live keymap has no duplicate chords (including modifier-order aliases), and deferred layout/scaling/zoom shortcuts and the disabled notification action are not registered. Inspect any local overrides separately.
- Test [screen zoom and scaling](KEYBINDINGS.md#screen-zoom-and-scaling): zoom and reset, cycle focused scale both ways on a single output and a horizontal row, check monitor geometry and lid management, then reload to restore defaults.
- On a docked laptop, close the lid and verify the internal panel disappears from `hyprctl monitors`, reopen it and verify restoration, and reload with the lid closed. With the lid open, disconnect external monitors and verify the internal panel stays usable. Test undocked suspend separately; the lid manager does not alter logind policy. During repeated lid changes and external-display hotplug, check that the Hyprland mascot and splash text do not flash, that Noctalia wallpaper returns, and that windows remain accessible. A brief neutral background or physical modeset flicker may still occur.
- Verify personal window opening and closing with disposable Kitty and Strata windows: subtle scale/fade, no bounce, and responsive border color changes when switching focus. Verify centered Super+T floating, smooth resizing, and Super+S scratchpad transitions remain intact. Actual timing and compositor rendering require graphical testing.
- AC-08: save a private copy of local.lua if present, then on the test
  laptop set `ARCH_DESKTOP_AUTO_LID = false` with a deliberate manual panel
  rule and reload while closed with an external monitor. Verify the
  controller does not override the rule. Restore automatic mode, register
  a valid custom internal panel position/scale using
  [set_panel_rule](DOTFILES.md#machine-local-monitor-and-lid-policy), and test
  close/open, last-dock removal, reconnect, and reload already closed. Verify
  scale/position are restored and the external layouts are not rewritten.
  Restore the original local.lua after the test. Do not intentionally leave
  all usable monitors disabled. Verify ordinary desktop and no-lid behavior
  and `hyprctl configerrors`; log native results.
- AC-09: test a desktop with two DP/HDMI outputs and a laptop with
  two external displays plus the internal panel. Verify the documented
  5/5 and 4/3/3 IDs and an explicit machine-local external primary
  (including unplugging that preferred display). Test rapid hotplug,
  empty and occupied overflow workspaces, closed-lid reload and wallpaper
  changes from each display. Check both mouse focus and the active
  workspace on both displays; no unexplained workspace 12 or redundant
  wallpaper changes. Record results and monitor topology; if external
  displays are unavailable, mark native acceptance pending rather than
  passing on fixtures alone.
- Verify normal workspace transitions in both directions using Super+number and Super+Tab / Super+Shift+Tab, including an empty workspace, quick repeated switches and the Noctalia workspace widget. Check that the scratchpad still slides vertically, other monitors retain their workspaces during local switching, and window animations remain unchanged.
- Verify launcher, Control Center, clipboard, calendar, notification history/toasts and brightness/volume OSD transitions; confirm no double-animation artifacts or input lag. Verify that ordinary window, scratchpad and workspace transitions remain intact. The personal profile defaults to Noctalia animation speed 1.2 and short compositor layer fades; GUI overrides can change the shell speed. Capture and restore the shell animation preferences.
- Native `noctalia config validate` and `hyprctl configerrors`.
- Capture preview immediately after first login reports no unexpected changes;
  investigate GUI defaults or version differences rather than silently committing.
- Preview and apply again from a local TTY; check repeatability. Save a known
  configuration change, then exercise rollback with the recorded backup ID
  on a disposable installed snapshot. Verify existing screenshots survive.

The screenshot directory is not a backup target and rollback never deletes it.
Record results; do not mark the release stable until the relevant native gates
pass.

### Personal LocalSend firewall

On a fresh installation verify the default mode is closed using
`bash scripts/localsend-firewall.sh --check`. On a disposable personal VM
use the explicit reversible switch and exercise both modes, including after
reboot; follow the [native packet test](SECURITY.md#native-packet-and-vpn-acceptance-disposable-test-vm).
The default vanilla and personal policies must not have a LocalSend chain.
Legacy personal installs may have the opt-in configuration; no automatic
changes are made. Record actual outcomes for IPv4/IPv6 and VPN clients;
a private address is not proof of network trust.
