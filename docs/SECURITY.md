# Security and privacy: configuration and acceptance

Clean x86_64 Arch VM only, from a local TTY after desktop, applications and integration and before reboot.
Take a VM snapshot before running any mutating command. Do not run this on an
existing desktop, remote SSH session, router, container host or VPN gateway.

## Scope

- Require trusted repository package signatures using effective `pacman-conf`
  settings, including repository overrides; allow only core, extra, multilib.
  Arch's optional database signatures are retained. Local AUR package signature
  policy is not altered: AUR recipes are trusted as current community code and source verification is recipe-defined.
- Install nftables; accept loopback, established/related traffic, ICMP/ICMPv6,
  DHCP client replies and outbound traffic. Drop unsolicited inbound and forwarded
  traffic. IPv6 stays enabled. No inbound SSH, SMB server or casting allowances. The personal profile
  permits LocalSend TCP/UDP 53317 from private/link-local IPv4 peers on standard
  Ethernet/Wi-Fi interfaces; this is not trusted-network detection. Other VPNs,
  container networks and peer discovery need separate tested policies. Do not use this as a router firewall.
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

Review `sudo -l` for NOPASSWD or other unexpected privileges (the installer
neither enforces nor rewrites the administrator's privilege policy). From a
second test VM verify that a temporary listener is unreachable over both IPv4
and IPv6; remove the listener afterward. Verify DHCP renewals, DNS, HTTPS,
Noctalia Wi-Fi/Bluetooth, graphical Polkit prompts, login/lock/logout, Brave
`brave://policy` and normal browser sandboxing. Check service logs for failures.
Test a VM snapshot restore. Verify nftables syntax on native Arch; static tests
are not a substitute for these checks.

## Recovery (local console)

If connectivity fails, prefer restoring the VM snapshot. Alternatively on the
clean dedicated VM use a local console to disable the new firewall:

```bash
sudo rm -f /etc/systemd/system/NetworkManager.service.d/10-arch-desktop-firewall.conf
sudo systemctl daemon-reload
sudo systemctl disable --now nftables.service
sudo rm -f /etc/sysctl.d/90-arch-desktop.conf
```

Stopping the stock nftables service may flush the entire live ruleset; do not
run that command on a system with other firewall owners. Restore the exact
`nftables.conf` from the backup path printed by the installer if present, and
reboot. Restore the managed NetworkManager dependency and re-enable protection after
the rules have been corrected, before returning the machine to normal use. Removing
sysctl config does not immediately restore previous live values; reboot.

## Deferred

LUKS2, Secure Boot, firmware trust and base installation are outside this
installer. Signed development bootstrap and isolated custom greeter builds are implemented;
Yay uses normal-user builds (not isolated accounts), with access to home and
the existing sudo session. Unattended AUR installs accept moving recipes. Exact
package snapshots, reviewed LazyVim plugin locks, independent upstream binary
authentication and a complete security update strategy remain release requirements. Current Brave updates use Yay; prompt maintenance is still required. No claim of a fully
hardened or audited system is made by this baseline.
