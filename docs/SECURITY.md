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

## Fingerprint authentication

Both profiles install the official `fprintd` package (which pulls in
`libfprint`) unconditionally. No hardware probing, enrollment prompt, extra
screen locker or explicitly enabled background service is required during
installation. Noctalia handles the lock screen; its default fingerprint
support remains enabled. The installer configures only sudo and Polkit PAM,
using a shared three-attempt, ten-second timeout policy with password
fallback. Account, session, and password PAM checks are retained; the shared
fingerprint flow checks existing account lockout rules. It does not modify
greetd, TTY login, global system-auth or LUKS. No fingerprints are stored in
the repository.

**Docked laptop behavior:** on each sudo/Polkit authentication the shared
stack checks the ACPI lid state and DRM connector status. With the lid closed
and a connected DP/HDMI/DVI/VGA/USB display, it skips fingerprint verification
and immediately enters the existing password stack. Reopening the lid restores
fingerprint-first authentication automatically. Internal eDP/LVDS/DSI panels
and virtual outputs do not count as external displays. Desktop systems with
no ACPI lid interface retain the original behavior, as do closed laptops
without a detected external display. Actual hardware read errors or helper
failures fall back to the password stack. Existing cached authorizations
remain governed by sudo/Polkit. Noctalia's lock-screen fingerprint handling is
independent and unchanged.

The helper is installed as
`/usr/local/lib/archcrafted-fingerprint-available.py` (root-owned, mode 0644)
and invoked with the isolated system Python interpreter; it is not executed
from the user-writable checkout. It reads kernel state only, never receives
password tokens, and does not run a daemon or change PAM files when docking.
The pre-authentication lockout check and password path remain in place.

**Security trade-off:** fingerprint-only authorization for sudo/Polkit can
authorize an unintended concurrent request (fingerprint hijacking;
[CVE-2024-37408](https://wiki.archlinux.org/title/Fprint)).
Password fallback and root-only enrollment do not eliminate this risk.
Prefer password-only administrative authentication on security-sensitive
systems. Never scan a finger without a visible, understood request.
Enrollment/deletion is restricted to root; existing sudo authorization can
still authorize enrollment. Biometric data is local to fprintd.

After installation, enroll manually (only on supported hardware):

```bash
sudo fprintd-enroll -f right-index-finger "$USER"
fprintd-verify
```

Test Noctalia lock with fingerprint and password, including suspend/resume.
Test sudo with `sudo -k; sudo whoami` and Polkit with
`pkexec --disable-internal-agent /usr/bin/id -u`, both with successful
fingerprint and timeout/password fallback. A machine with no sensor or
enrollment must still authenticate with the password. Check logout/login
and any LUKS unlock remain passphrase-only. Verify the normal installed
desktop update flow and its noninteractive sudo calls. A failed fingerprint
authentication does not itself count as a failed password attempt.

For existing installations, do not rerun the full installer. Review the
security trade-off, ensure packages are present via a full upgrade if
needed, and run:

```bash
sudo pacman -Syu --needed fprintd
sudo /usr/bin/python3 -I -B scripts/setup-fingerprint.py
```

Routine updates do not automatically migrate an existing PAM configuration.
The setup helper accepts the reviewed stock Arch sudo/Polkit stack, the
previous unconditional fingerprint stack and the new dock-aware stack.
It installs the helper before switching the shared stack; local custom PAM
files, unknown helper contents and unsafe ownership/symlinks are refused.
No biometric re-enrollment is needed. Before migration, run
`python3 tests/test-fingerprint.py` and
`python3 tests/test-fingerprint-docked.py` without sudo. Keep a root recovery
shell open while applying the change. With the lid closed and an external
display connected, `sudo -k; sudo whoami` must request a password immediately.
Reopen the lid and repeat to verify fingerprint authentication, then verify
Polkit with `pkexec --disable-internal-agent /usr/bin/id -u` in each state.
If upstream changes the defaults, review them rather than forcing a write.

To restore password-only sudo and Polkit, keep a root recovery terminal
open and run from the repository:

```bash
sudo /usr/bin/python3 -I -B scripts/setup-fingerprint.py --remove
```

This restores the reviewed stock sudo auth include and removes the managed
Polkit override, fingerprint stack, availability helper and enrollment restriction. It leaves
the installed packages and enrolled fingerprints intact for screen unlocking.
If the standard PAM stack was customized after installation, the helper
refuses to overwrite it; restore the original configuration manually.
To remove enrolled fingerprints, use `sudo fprintd-delete "$USER"` before
removing the enrollment restriction, if desired. Keep the local recovery
terminal available until password authentication is verified.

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
Yay uses normal-user builds (not isolated accounts), with access to home.
The installer/updater stops cached sudo refresh before building and uses
interactive non-caching authentication, but malicious recipes can persist
code or processes and package installation may execute privileged hooks.
Review current community recipes before approval. Exact
package snapshots, reviewed LazyVim plugin locks, independent upstream binary
authentication and a complete security update strategy remain release requirements. Current Brave updates use Yay; prompt maintenance is still required. No claim of a fully
hardened or audited system is made by this baseline.
