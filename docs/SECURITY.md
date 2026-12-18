# Security and privacy: configuration and acceptance

The installer security stage is for a clean x86_64 Arch installation from
a local TTY, before reboot. Do not rerun that stage on an existing desktop.
The read-only checks and explicit LocalSend switch below support an already
installed ArchCrafted _host_ firewall. Test changes on a disposable VM first;
do not use this as a router, container host, subnet router or VPN gateway
firewall. Do not change firewall rules over SSH.

## Scope

- Require trusted repository package signatures using effective `pacman-conf`
  settings, including repository overrides; allow only core, extra, multilib.
  Arch's optional database signatures are retained. Local AUR package signature
  policy is not altered: AUR recipes are trusted as current community code and source verification is recipe-defined.
- Install nftables; accept loopback, established/related traffic, ICMP/ICMPv6,
  DHCP client replies and outbound traffic. Drop unsolicited inbound and forwarded
  traffic. IPv6 stays enabled. No new inbound SSH, SMB server or casting
  allowances. Both fresh profiles close the LocalSend incoming port by default.
  The optional LocalSend policy permits TCP/UDP 53317 from private/link-local
  IPv4 peers on standard Ethernet/Wi-Fi interfaces only; this cannot detect
  a trusted network. Existing installations retain their current managed rules.
  Other VPNs, container networks and peer discovery need separate tested policies.
- Replace only the installer table in the provided ruleset; no global flush in
  the supplied config. The distribution service's stop/restart behavior is not
  changed. Reject existing live rules and known competing enabled/active services.
- Preserve packaged firewall config in a root-owned backup if replaced. Refuse
  modified or symlinked config, except exact installer-managed contents.
- Set dmesg and kernel pointer restrictions and protected hard/symbolic links.
  Do not restrict unprivileged user namespaces or change browser sandbox settings.
- Record enabled system services in the private installation log; never stop
  unrelated services or alter sudoers. Audit and remove unneeded services manually.

## Before reboot

```bash
bash tests/run.sh
bash install.sh --plan
bash install.sh --check
bash install.sh --install-security
sudo nft -c -f /etc/nftables.conf
systemctl is-enabled nftables.service
```

The install action uses a full package upgrade, validates and immediately loads
firewall rules, verifies the live input/forward/output policies, and enables
nftables at boot. It installs a NetworkManager drop-in requiring and ordering
startup after nftables. Sysctl changes remain deferred until reboot. Existing
package defaults are replaced only if `pacman -Qii` reports the firewall config
unmodified. This is startup enforcement, not continuous monitoring or protection
against a privileged administrator removing rules.

## After reboot

```bash
systemctl status nftables.service --no-pager
sudo nft list table inet arch_desktop
systemctl show NetworkManager -p Requires -p After
sysctl kernel.dmesg_restrict kernel.kptr_restrict fs.protected_hardlinks fs.protected_symlinks
pacman-conf SigLevel
pacman-conf --repo core SigLevel
pacman-conf --repo extra SigLevel
sudo -l
sudo ss -lntup
```

The nftables unit may report `inactive (dead)` after a successful oneshot
execution. This is normal without `RemainAfterExit=yes`. Check its exit status
and inspect the live kernel rules; service status alone does not prove filtering.

Review `sudo -l` for unexpected privileges; the installer neither enforces
nor rewrites the administrator's privilege policy. Inspect listeners locally
with `sudo ss -lntup`. Verify DHCP renewals, DNS, HTTPS, Noctalia Wi-Fi,
graphical Polkit prompts, login/lock/logout, and Brave's normal sandbox
(`brave://sandbox`). Do not disable browser sandbox flags.

### Read-only managed firewall check

From the project checkout, as your normal user in a local terminal:

```bash
bash scripts/localsend-firewall.sh --status
bash scripts/localsend-firewall.sh --check
```

`--status` identifies the exact saved root-owned rules without sudo; it
cannot establish live filtering. `--check` prompts for sudo and compares the
complete running ArchCrafted table with the expected rules rendered by nft
in a temporary, isolated network namespace. Changing counter values are
ignored. It also checks the managed boot dependency and enabled loader.
It does not change host rules, VPN state or systemd unit files. PASS confirms
our table only, not the policy of every other netfilter/legacy iptables owner.
Missing namespace support, unknown rules or a modified file cause refusal;
inspect manually rather than forcing a switch.

### LocalSend: opt in only on a trusted network

When you need incoming transfers/discovery on a trusted home/work LAN:

```bash
bash scripts/localsend-firewall.sh --enable
```

Close LocalSend and any active transfers; before leaving the trusted network:

```bash
bash scripts/localsend-firewall.sh --disable
bash scripts/localsend-firewall.sh --check
```

Both are explicit, persistent choices (survive reboot); the helper asks for
confirmation. The port is not automatically toggled when changing networks.
It affects new unsolicited connections only; already established/related
traffic can remain accepted, so close the application first. No new daemon,
Polkit rule, sudoers rule, package or autostart is added. Legacy personal
installs may initially show enabled; choose disable when appropriate.

The helper accepts only the two exact root-owned ArchCrafted config files.
It verifies the existing full live table before any switch, backs up the
previous config in a root-owned directory under `/var/backups`, validates
the staged rules, loads only our table transactionally, verifies it and
atomically publishes the saved file. It attempts to restore the old live
table on failure before publication. Do not run other firewall edits at
the same time. The helper never restarts/stops nftables or flushes unrelated
tables. If recovery is incomplete or power is lost between live and disk
updates, use a local console and the printed backup; reboot loads the saved
policy. The old `enable-localsend-firewall.sh` is a compatibility wrapper.

The IPv4 exception covers private/link-local addresses on `en*`, `eth*`,
and `wl*`. Other peers on a public Wi-Fi network could use those same address
ranges. Do not enable it merely because the network has a private IP; require
transfer approval, and do not change the router or turn off the firewall to
make discovery work. IPv6 and VPN interfaces do not get the exception.

### Native packet and VPN acceptance (disposable test VM)

Use a private isolated virtual LAN with a second VM or trusted test peer and
working direct routes, not a NAT-only setup or an internet-facing interface.
Record the actual peer outcomes; a static rules listing alone is not a
packet test.

1. Run `--check` in the closed mode. Confirm the peer can ping the test VM
   on IPv4 and IPv6 (if available), verifying a viable route.
2. In the test VM only, use a disposable empty directory and a nonprivileged
   HTTP test listener on an isolated interface; for example:

   ```bash
   work=$(mktemp -d)
   python3 -m http.server 18080 --bind 0.0.0.0 --directory "$work"
   ```

   In another terminal on the **same VM**, curl the VM's test IPv4 address
   at port 18080 to prove the service is running. On the isolated peer, use
   `curl --connect-timeout 3 --max-time 5 http://VM_TEST_IPV4:18080/` with
   the real VM test address. Expect connection failure/time-out while
   ping remains reachable. Repeat with `--bind ::` and an IPv6 address
   in brackets; if no IPv6 route is available, mark pending. Stop the
   listener with Ctrl+C and remove the empty directory with `rmdir "$work"`.
   Never run this listener on a public interface or production machine.
3. On the disposable personal VM, enable the LocalSend exception, check the
   table, verify discovery and a small approved transfer in both directions
   against a trusted IPv4 peer. The unrelated test TCP port still must be
   blocked. Close the app, disable the exception, relaunch and verify new
   incoming transfers/discovery fail; check both modes after reboot.
4. Repeat normal DNS/HTTPS, DHCP reconnect, audio/desktop and firewall
   checks after a full system update, reboot and suspend/resume. Check
   the intended VPN with and without its kill switch (if configured),
   Tailscale/Proton connect/disconnect and expected NAS/file access.
   This is a host/client policy, not approval to serve inbound tailnet
   connections, forward traffic or act as an exit node. Tailscale may own
   independent nftables or iptables rules, and another base chain can
   still drop traffic accepted by a VPN chain. Do not change netfilter
   modes, disable shields, or add a blanket tailscale0 allowance to
   bypass a failed test. Review the exact required flow separately.
5. Test failure recovery using a VM snapshot and local TTY, including
   saved-config/live-table mismatch and a failed loader. Do not sabotage
   the production machine or claim that the mocked test suite exercised
   actual IPv4/IPv6 filtering.

See [nftables chains and verdicts](https://wiki.nftables.org/wiki-nftables/index.php/Configuring_chains),
[LocalSend setup](https://github.com/localsend/localsend#setup) and
[Tailscale netfilter modes](https://tailscale.com/docs/reference/netfilter-modes).

## Recovery (local console)

If networking fails, prefer restoring the dedicated VM snapshot. On a real
machine, use a local TTY, not a remote shell. First inspect the loader and
NetworkManager, and validate the saved file:

```bash
sudo journalctl -b -u nftables.service -u NetworkManager.service --no-pager
sudo nft -c -f /etc/nftables.conf
sudo nft list table inet arch_desktop
systemctl show NetworkManager -p Requires -p After
```

If the saved file is broken, inspect the root-owned backup printed by the
installer/helper and verify it is the exact intended ArchCrafted rules.
Restore that known-good file from the backup, not an arbitrary external
ruleset. Check with `sudo nft -c -f /etc/nftables.conf` then load it with
`sudo nft -f /etc/nftables.conf` (the managed files replace only our table).
If the boot loader unit is failed/inactive, start it and then start
NetworkManager; do not restart/stop a running nftables service as a routine
repair. Check the effective table and required network/VPN behavior again.
Use a live USB or snapshot if local recovery is not possible.

The distro service's stop/restart behavior can flush foreign rules; do not
use a global ruleset flush or broadly disable the firewall to repair LocalSend,
Tailscale or Proton. Keep sysctl settings unless diagnosing a specific issue;
they are independent of firewall connectivity.

## Disk encryption and boot trust

ArchCrafted starts from a base Arch install. It does not repartition disks,
convert filesystems, enroll firmware keys or alter bootloader/initramfs.
Firewall protection is not encryption: a stolen powered-off unencrypted
machine can expose its data regardless of the network rules.

For laptops and machines holding private research or personal files, plan
LUKS2 during the base installation. Check the actual backing device for the
root and home filesystems, data disks, and disk-backed swap/hibernation:

```bash
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
findmnt --target /
findmnt --target "$HOME"
swapon --show
bootctl status
```

These are local inventory commands, not a complete encryption attestation.
A `crypt`/LUKS device in one branch does not prove every relevant filesystem
is protected; other encryption technologies, RAID/LVM nesting, zram and
separate boot partitions need their own review. Avoid pasting drive identifiers
or raw configuration into public issue reports. Secure Boot is complementary
boot-chain protection, not a substitute for LUKS. It depends on firmware,
bootloader, signing and kernel/initramfs choices; test boot and update paths,
including recovery media and vendor keys, before enabling it.

- Before changing the disk: verified external backups, restore test, bootable
  recovery media, documented storage layout, independently kept recovery
  passphrase and LUKS header backup (protect the latter as sensitive data).
- Prefer a planned encrypted base reinstall and verified data restore over
  improvised in-place conversion on a daily driver. Do not run LUKS format,
  reencryption, partitioning or key-enrollment commands from this guide.
- Retain recovery keys securely and independently of the encrypted computer.
  Verify root/home and swap protection and successful boot after a kernel
  update. Full disk encryption protects data at rest, not an already unlocked
  active session; lock the session and shut down when appropriate.
- Secure Boot is optional until a tested boot/recovery path is established;
  don't enroll new keys without hardware-specific instructions and backups.

See [Arch dm-crypt](https://wiki.archlinux.org/title/Dm-crypt),
[encrypted base installation](https://wiki.archlinux.org/title/Dm-crypt/Encrypting_an_entire_system)
and [Secure Boot](https://wiki.archlinux.org/title/Unified_Extensible_Firmware_Interface/Secure_Boot).

## Deferred

Disk/firmware provisioning remains outside this installer. Signed development bootstrap and isolated custom greeter builds are implemented;
Yay uses normal-user builds (not isolated accounts), with access to home and
the existing sudo session. Bootstrap requires explicit approval of a displayed
recipe revision; managed AUR transactions request Yay's native full recipe diff
review and interactive confirmation. This reduces unattended recipe execution
but does not sandbox builds, establish independent upstream authenticity, or
establish a trusted approved-revision database. Exact
package snapshots, reviewed LazyVim plugin locks, independent upstream binary
authentication and a complete security update strategy remain release requirements. Current Brave updates use Yay; prompt maintenance is still required. No claim of a fully
hardened or audited system is made by this baseline.
