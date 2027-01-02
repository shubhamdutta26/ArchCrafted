# Native installation and acceptance testing

Test the exact installer revision on a disposable Arch VM. Passing
source tests is not equivalent to passing a native installation. Record the
Git commit, date, hypervisor, GPU, kernel and result of each test. Keep personal
logs local and redact identifying data before sharing. No result is assumed.

For the installed updater CLI, GitHub notifications and default widget, also
complete the [smart updater acceptance checklist](SMART-UPDATER.md#final-acceptance-checklist-test-pc).

Test `archcrafted-packages` after login. On a disposable VM, select a reviewed
uninstalled package and check interactive approval and successful installation.
Repeat the geometry check on a second monitor if available.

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
`git`, `curl`, `sudo`, `networkmanager`, `shellcheck` as needed. Choose the VM's
virtual disk only; the base installation erases selected partitions. Do not
select a desktop profile, greeter, alternate network service, or audio setup.
ShellCheck is a development testing dependency, not a desktop requirement.

Reboot the guest, detach the ISO, and log in on its local text console.

```bash
systemctl is-active NetworkManager
nmcli device status
sudo -v
pacman -Q linux git curl sudo networkmanager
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
not yet done. Yay uses the current AUR recipes without a commit freshness gate;
review and accept that trust model before installation.

Run once, from a local TTY as the ordinary user:

```bash
bash install.sh --install
```

Record the exit status immediately (`echo $?`), prompt count and elapsed time.
The expected result is a complete installation record. Additional sudo
authentication and AUR recipe/transaction prompts are intentional: no cached
sudo ticket should be maintained during AUR builds. A hung headless LazyVim
bootstrap is a defect to investigate, not a reason to weaken sudo. Do not reboot or continue if installation fails. Preserve the log,
then restore the clean VM snapshot; never remove the lock and retry blindly.

On success only:

```bash
sudo reboot
```

## 4. Post-reboot checks

Log in to Umbriel through Noctalia Greeter. Open Kitty with Super+Return, then:

```bash
cd ~/Projects/ArchCrafted
bash tests/acceptance.sh
umbriel config validate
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
| Umbriel | No config errors; default layout, theme and animations | Pending |
| Noctalia | Bar, launcher, notifications, wallpaper, clipboard work | Pending |
| Lock and unlock | Noctalia locks; wrong password rejected; correct password unlocks | Pending |
| Logout | Session menu logs out to Noctalia Greeter; login again | Pending |
| Native Polkit | `pkexec /usr/bin/true` as desktop user opens Noctalia's agent; cancel then retry/authenticate | Pending |
| Kitty | Super+Return opens default terminal | Pending |
| Strata | Open the home directory; file operations and removable storage work | Pending |
| gThumb | Open JPEG, PNG and WebP from Strata; crop, rotate, save a copy; check light/dark appearance | Pending |
| Celluloid | Open MP4 from Strata; verify playback and GTK theme after palette and light/dark switches; reopen if required | Pending |
| Baobab | Scan a disposable folder; verify GTK appearance after palette and light/dark switches | Pending |
| btop | First login generates noctalia.theme and fresh btop uses it; verify after switching palettes, reopen if required | Pending |
| Strata theme | Noctalia light/dark updates Strata and chooser; no automatic greeter authentication | Pending |
| Personal first graphical login | With no cached community themes, Strata and a newly opened LazyVim use the selected Noctalia palette during the first session; Proton VPN GUI launches once if installed. Repeat with delayed Wi-Fi; no second reboot required | Pending |
| Strata updates | Stable channel, signed in-app update workflow; reveal and chooser still work after update | Pending |
| Strata chooser | Brave upload, Save As, cancellation and downloaded-file reveal; Umbriel screen sharing remains functional | Pending |
| RealtimeKit | D-Bus activation and no portal startup warnings | Pending |
| Brave | Open stable Brave; HTTPS navigation works | Pending |
| Brave policies | `brave://policy` shows intended policies applied, no unknown/error entries; features absent | Pending |
| Brave sandbox | `brave://sandbox` shows sandbox protections active; no disabling flags at `brave://version` | Pending |
| Brave graphics | `brave://gpu` reports expected acceleration or documented VM fallback | Pending |
| LazyVim | `nvim` starts without errors; `:Lazy` and `:checkhealth` reviewed; edit/save a disposable file | Pending |
| Networking | Normal DNS and HTTPS; VM DHCP reconnect after reboot | Pending |
| Firewall | Inspect live rules; verify an intentionally opened disposable test service cannot be reached from an isolated peer with a working route; test IPv4/IPv6 if available | Pending |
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
installation record is complete and no manual intervention beyond the expected
sudo authentication and AUR review prompts was needed. Preserve any failure log. Do not rerun the combined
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

- If the installation record reports `official-fallback`, verify ordinary graphical login and confirm automatic greeter sync is off. Skip the custom-only appearance and handoff checks below until the reviewed recipe and authorization have been restored. Record the official package version and fallback reason.
- If an update reports a failed custom build followed by verified official recovery, check the updater log for continued Yay/Brave/personal AUR processing and verify ordinary graphical login after reboot on the test PC. The read-only acceptance helper recognizes the matching official package and skips custom-only checks; that is not acceptance of the custom greeter. Confirm that a subsequent reviewed build restores the custom features before signing off.
- On the actual login screen, select Nord, Gruvbox and Catppuccin. Confirm square corners, 100% scale and immediate mapped wallpaper changes. Log in after each selection and verify the desktop palette and wallpaper match. Test Synced (retain desktop appearance), an unmapped scheme (retain desktop wallpaper), and ordinary login. Restart Noctalia after a manual desktop theme change and verify the login choice is not reapplied. Test an explicit nonzero greeter corner radius and restore zero afterward. Record the custom package version and `sudo pacman -Qkk noctalia-greeter` output.
- A clean spare physical PC or disposable drive is an acceptable alternative to a clean VM for native installation testing; keep independent backups or a disk image for recovery. Do not run the combined installer over a working desktop.

- Native `noctalia config validate` and `umbriel config validate`.
- Capture preview immediately after first login reports no unexpected changes;
  investigate GUI defaults or version differences rather than silently committing.
- Preview and apply again from a local TTY; check repeatability. Save a known
  configuration change, then exercise rollback with the recorded backup ID
  on a disposable installed snapshot. Verify existing screenshots survive.

The screenshot directory is not a backup target and rollback never deletes it.
Record results; do not mark the release stable until the relevant native gates
pass.

### Personal LocalSend firewall

On the personal profile, verify `sudo nft list table inet arch_desktop` includes
only the intended LocalSend TCP/UDP 53317 exception. Test two-way file transfers
with a peer on a private IPv4 LAN; verify other inbound ports remain blocked.
Vanilla must not contain the LocalSend chain. Private addressing is not proof
of network trust; keep the application closed on untrusted Wi-Fi.
