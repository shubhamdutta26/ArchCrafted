# Installation, updates, reproducibility and recovery

For both repositories, follow the [fresh and existing PC walkthrough](PC-SETUP.md).

Development only. Full native and hardware acceptance is not complete. Do not
install on your existing workstation. Take a snapshot of a fresh x86-64 Arch
VM with the standard kernel, working NetworkManager, a normal sudo user and
local TTY. On physical hardware, Btrfs and systemd-boot are acceptable base-install
choices; the installer does not modify the bootloader or partition layout.
For a separate, explicit physical-PC snapshot setup after a successful
installation, see [Snapper and recovery](SNAPSHOTS.md).
Do not use an SSH session. Use standard XDG paths. The component
acceptance guides remain relevant. LUKS2/Secure Boot belong to base install.

## Combined installation

For a first installation, use the [step-by-step guide](START-HERE.md#2-first-installation-fresh-test-pc-only).
On a fresh test PC, preview the intended profile and check prerequisites
before selecting one installation command. Run [source tests](RELEASE.md#local-verification)
on the development machine with the test tools installed.

| Profile | Preview | Install after a successful `bash install.sh --check` |
| --- | --- | --- |
| Vanilla | `bash install.sh --plan` | `bash install.sh --install` |
| Personal | `bash install.sh --plan --profile personal` | `bash install.sh --install --profile personal` |

Read the result before rebooting. See [installation status](#check-installation-status)
if the installer stopped or reported optional failures.

`--install` runs desktop, apps, integration, security, LazyVim and user setup
(Starship and Git defaults). To install the tracked personal appearance as well,
use `--install --profile personal` **instead** of `--install`. The profile
is validated and restored after the base components, before the completion
marker and first login. Preview with `--plan --profile personal`. No other
action accepts `--profile`. Never run the combined installer again on an
existing desktop. Use [the migration workflow](MIGRATIONS.md) for maintenance.
The installer reuses the normal sudo timestamp during trusted official package
and system setup stages only, without changing sudoers. Before each AUR phase
it stops the background refresh and invalidates cached authorization. Yay and
makepkg request authorization interactively for privileged operations without
refreshing the timestamp. Review recipes and transaction prompts; multiple
sudo prompts (password or fingerprint where configured) are expected, not a
defect. The installer also invalidates its timestamp before configuring Strata
and executing LazyVim plugins. No automatic reboot.
Fingerprint packages are included in both profiles; enrollment is manual.
The dedicated sudo/Polkit PAM configuration is installed after privileged setup,
without changing login or LUKS. See [SECURITY.md](SECURITY.md#fingerprint-authentication)
for the administrative authentication risk, tests and removal.
The first boot and login are still manual. For a full personal install, the
profile apply step requires the two offline LazyVim fallback files after the
base editor bootstrap, even before LazyVim creates `lazyvim.json`. The files
are verified before the required workflow is declared complete.

The combined path prepares downloads with `pacman -Syu --downloadonly --needed`
(up to three attempts), then performs one full `pacman -Su --needed` write
transaction for the base, desktop, application dependencies, security and detected
hardware targets. A failed package write is never retried automatically.
The personal profile adds `desktop-required.txt` to that transaction. Greeter
build tools are downloaded/installed separately only for a reviewed compatible
version, using the same synchronized databases. Later configuration stages verify
required packages rather than refreshing repositories again. Optional official personal applications are
installed from the same synchronized databases, and AUR applications are
installed separately through Yay. The standalone component commands still perform a full
upgrade; they do not assume a combined transaction has taken place. Pacman
uses the live terminal for progress and warnings; the private installer log
records commands and exit statuses, and Pacman keeps its own transaction log
(normally `/var/log/pacman.log`). Save terminal diagnostics if a download or
transaction fails. Do not run another package manager concurrently with
installation or maintenance.
After the full upgrade, the personal workflow verifies that the installed
Noctalia Greeter matches the synchronized official package version. An unreviewed
version or unavailable custom build dependencies triggers a warning and retains
the official greeter. It skips custom appearance provisioning and authorization,
and disables automatic greeter sync in the applied personal profile. The record
contains `greeter-mode` (`official`, `custom` or `official-fallback`).

Before mutation the combined path checks existing configs/services, the reviewed
LazyVim starter pin, official repository policy, the standard kernel and
NetworkManager. It automatically installs `yay-bin` using the upstream project's
AUR bootstrap method, or reuses an existing working `yay`/`yay-bin`. Brave is a
required Yay target. No stale application commit pins can block the install.

Yay runs as the normal user, with standard source verification, temporary
configuration/build directories and interactive recipe-diff and transaction
menus. Fresh Yay bootstrap displays its PKGBUILD and asks for explicit
approval. Current community recipes and dependencies are not vetted by
ArchCrafted: review them before approval, including additional recipe files.
This prevents ArchCrafted from deliberately maintaining cached authorization
during builds but does not isolate builds from the user's home or protect
against malicious installed packages, passwordless sudo policies or other
concurrent authorization. Pacman repository signature policy and custom
greeter isolation/signature verification are unchanged.

## Personal applications and command-line tools

The combined personal profile also installs `profiles/personal/packages/official.txt`
(research and writing tools, fonts, backup and messaging clients, VPN clients,
disk utilities, selected TeX Live collections and everyday command-line tools)
from trusted Arch repositories. Core tools already listed in the common manifests
are not repeated. Node.js is installed as `nodejs`, with `npm` separately; no global npm packages are configured. GNOME Keyring is explicitly selected
for Proton VPN secret storage rather than allowing pacman to select ChiPass.

The personal profile also initializes Bash completion, fzf and zoxide and
uses Eza for interactive `ls`, `ls -l`, `ll`, `ls -la` and `la`, plus
aliases for Bat and Fastfetch. Zoxide provides `cd`/`cdi` and `z`/`zi` unless
existing custom navigation is configured. Starship remains
managed by the existing prompt setup. See `profiles/personal/README.md`.
For an existing personal installation, run `python3 scripts/personal_shell.py`
as your normal user, then open a new Bash terminal. Removing a package from
a manifest does not uninstall it from an existing system.
Vanilla remains unchanged. The extra fonts do not change desktop font settings.
Tailscale is installed only; the installer does not enable tailscaled, enroll a
device or change firewall policy for it. VPN accounts and backup configuration
remain manual. To add these to an existing Arch desktop without reapplying its
configuration, run as the normal user:

```bash
bash install.sh --install-personal-packages
```

This first completes a full Arch package upgrade, then installs optional personal
packages from the same synchronized databases (no partial upgrades). Downloads
are retried up to three times (5 and 10 second pauses), retaining the cache and
normal signature policy. Only a failed download/dependency-resolution phase
can fall back to individual missing packages, after a database consistency check.
A failed mutating official package transaction aborts even when the
local database is consistent. Yay failures for optional applications are
reported after a package database/lock check, without automatically replaying the
failed command. Yay does not distinguish all build failures from transaction
failures via exit status; consistency checks cannot prove filesystem or hook
success. Review the log before retrying. Failures are
reported at the end, including missing
packages and skipped AUR recipes; on a combined install the report is saved as
`personal-package-failures.txt` in the installation record. Core desktop,
system upgrade, security and database failures still abort. A completed desktop
may therefore have missing optional packages; acceptance checks still detect
those. Exit status `2` means the required desktop (or update) completed but
personal package failures remain; it is not a fully successful personal
installation. The combined installation keeps its `complete` marker so that
`--update` remains usable. Run the standalone command again after correcting
the reported problems. Exit status `1` (or another nonzero status other than
`2`) indicates a fatal error; for a failed combined install restore the clean
snapshot. The standalone command also returns `2` for reported optional failures.
This is not full installation resume support.
Review Arch news and take a backup first. This transaction may
upgrade the greeter or other desktop packages; it does not reapply the custom
greeter patch. Prefer testing on a disposable VM. It does not restore
application settings or R libraries. Adding a name to `official.txt` makes it
part of future personal installations; removing one does not uninstall it.
`--update` also installs newly listed personal packages on a completed personal
profile installation. The standalone command is available for other existing systems.

Quarto (`quarto-cli-bin`), RStudio (`rstudio-desktop-bin`), Positron
(`positron-ide-bin`), LocalSend (`localsend-bin`) and Air (`r-air-bin`) are installed
from the personal AUR manifest `aur.txt` through Yay. Recipe dependencies are
resolved by Yay instead of separate pinned dependency manifests. The current
upstream recipes determine package versions and packaging details. Verify the
application launchers, Positron sandbox ownership and runtime behavior, and
`r-air --version` on native Arch. Do not disable application sandboxing.
System R and Python are already in the personal and base package selections;
additional language environments remain manual. In RStudio, use the external
formatter command `/usr/bin/r-air format` if appropriate.
Do not add arbitrary AUR names without reviewing their dependencies and extending
the explicit supported-package list. The personal profile automatically configures the nftables
firewall for LocalSend immediately and at boot, even if the optional package needs a later
retry. It permits TCP and UDP port 53317 from private/link-local IPv4 addresses
on standard Ethernet/Wi-Fi interface names (`en*`, `eth*`, `wl*`); other inbound
ports, forwarding and IPv6 inbound policy remain protected; the vanilla
profile does not receive the LocalSend exception. Both profiles require the
firewall loader at NetworkManager startup. This is not
trusted-network detection: other private-address peers on public Wi-Fi can
also reach this port. Keep LocalSend closed on untrusted networks and require
transfer approval. VPN, bridge or nonstandard interface names and IPv6 are not
covered by the exception. No service autostart is added. Existing personal
installations can migrate the exact managed firewall using
`bash scripts/enable-localsend-firewall.sh`, then reboot. The script validates
the rules and refuses unmanaged files. Before replacing the managed rules, it
checks that `/var/backups` is a root-owned directory, is not a symlink and
does not allow group or other users to write. It saves the original rules
in a private `/var/backups/arch-desktop-localsend.*` directory. Once sudo
authentication starts, the script clears the terminal's cached sudo authorization
on exit, including after an error. Your next sudo command may prompt again.

Verify discovery and sending/receiving on the intended LAN; client isolation may prevent it.

## Inventory and recovery

The combined installer keeps a private record under
`~/.local/state/arch-desktop/`. The file `install.lock/run` points to the
installation directory. Keep the lock even after a successful install.
It prevents a second full installation and identifies the record used by
the updater.

### Check installation status

If the installer is still running, let it finish. If it stopped, use your
normal account in the trusted checkout to inspect the record without
starting another installation. With Python available, run

```bash
bash scripts/archcrafted-doctor.sh --system
```

This works before the launcher is installed. If Python is unavailable,
use the record and diagnostic log paths printed by the installer.
To list the records and logs from a local TTY, run

```bash
ls -lt ~/.local/state/arch-desktop/
```

| Result | What to do |
|---|---|
| Desktop complete | Keep the record. Use `archcrafted-update` for future upgrades. |
| Desktop complete with optional failures (exit 2) | Review `personal-package-failures.txt` in the record. This report captures the original install. If packages are still missing, resolve the reported errors and run `bash install.sh --install-personal-packages`. |
| Incomplete installation | Save the record and diagnostic log before restoring the pre-install VM snapshot or verified physical backup. Do not remove the lock or retry on the partial installation. |
| Invalid record | Check the account, state directory and backup before taking action. Keep the lock and avoid running the installer or updater until the record is understood. |

The `complete` marker appears only after all required steps succeed.
`last-stage` identifies the last stage entered. It cannot establish which
command failed or whether a package transaction finished. Read the log
named in `log-path` and, for package failures, review `/var/log/pacman.log`.
Older installations and failures before stage 1 may have no stage recorded.

The record also stores the profile, installer version, reviewed pins,
package inventories and LazyVim lockfile as setup progresses. It cannot
restore files or resume an interrupted install. Take an independent verified
backup before installation and avoid blind package downgrades.

## Updates

See [Smart updater](SMART-UPDATER.md) for native launcher setup, fresh-install
Noctalia plugin defaults, GitHub notifications and installed-system acceptance tests.
The fresh personal bar also includes Tailscale and Home Assistant; credentials
and service authentication remain local and are never copied into the profile.

On a completed installation, run `archcrafted-update` from a terminal.
For a newer project revision, follow the [existing-PC guide](START-HERE.md#bring-an-older-pc-up-to-date).
Use `archcrafted-update --plan` for a local migration preview. If requested,
review pending desktop changes with `archcrafted-update --finish` from a
logged-out local TTY. The equivalent full update from a trusted checkout is
`bash install.sh --update`. Choose one update entry point.

This performs a full official Arch upgrade, then updates the managed Yay
helper and Brave and, for the personal profile, the five optional AUR apps.
Yay is called with explicit targets, not a blanket foreign-package upgrade;
the custom greeter is handled separately by the reviewed build path within
`--update` for the personal profile. An unusable helper after an ABI change is rebuilt from its
current recipe. A required helper or Brave failure means the update is not
complete; official updates may already have succeeded. Read the logs before
retrying. No application recipe pins need manual refresh.
Review Arch news before upgrades and reboot for kernel/security updates as
appropriate. Updates to Strata and LazyVim are not automated by this command;
use Strata Settings > Updates for signed stable releases (see [Applications](APPLICATIONS.md#theme-and-updates)), and review LazyVim updates separately. Record revisions.
No automatic unattended rolling system updates are enabled.

### Personal greeter package maintenance

The personal installer builds `packages/custom/noctalia-greeter/PKGBUILD`
(baseline 1.7.3-1.2; derived from ordinary integer Arch pkgrel bumps) after the official package transactions, under a temporary
non-login build account with an isolated home. The three reviewed patches keep
square corners, add immediate per-scheme wallpapers, and pass explicit built-in
login selections to the desktop. Noctalia’s started hook applies the selected
dark palette and mapped wallpaper as the desktop user; Synced leaves desktop
appearance unchanged. Upstream signed tag
and SHA256 checks remain mandatory; the signer key is imported into the
isolated keyring, not the user's keyring. The package runs upstream tests.
The vanilla profile continues to use the official package.

A fresh personal installation retains the official greeter if its version is
outside the reviewed upstream tag and ordinary integer Arch pkgrel policy,
or the reviewed build dependencies cannot be downloaded/resolved. For example,
official 1.7.3-2 builds custom 1.7.3-2.2 from the same pinned signed source
and patches. New tags, epochs and fractional releases require manual review.
The full personal desktop still installs. Failed package writes, invalid version
metadata and custom build/provisioning failures remain fatal. On fallback the
user profile is applied with `--no-greeter-sync`; use that flag if manually
reapplying the profile until greeter provisioning and authorization are completed.
On `--update`, normal Arch upgrades take priority. If the official version is
still reviewed, the custom greeter is rebuilt only when the reviewed version,
PKGBUILD or patches, compiled inputs, installed executables, linkage checks or
package integrity change; when the trusted record is missing or invalid; or
when explicitly requested with `archcrafted-update --rebuild-greeter`.

Fingerprint v3 tracks exact versions of `nlohmann-json`, `stb`,
`tomlplusplus` and `wayland-protocols` because the build uses their headers
or generated code. The updater checks the installed runtime tree with
`pactree` and Pacman. Routine runtime package revisions alone no longer
trigger a rebuild. After verifying package integrity and matching the trusted
record, the updater runs `ldd -r` in a clean environment on the greeter,
compositor and appearance helper. Missing libraries, unresolved symbols and
failed probes trigger rebuilding. Failure after installation stops the update
before recording a fingerprint. Inspect the log before logging out.
This check cannot detect every ABI change, including changed structure layouts
or libraries loaded dynamically at runtime. Use `archcrafted-update --rebuild-greeter`
for a known incompatibility that passes the linkage checks.

Updating build-only
tools such as Meson, Ninja, Git, GnuPG or `base-devel` alone does not trigger a
rebuild. Those tools are still installed and checked when a build is actually
required. Keep `GREETER_COMPILED_INPUTS` in `modules/greeter.sh` aligned with
the relevant recipe inputs when reviewing a new upstream version. Bump the
fingerprint schema when changes to the build procedure alter compilation
inputs not represented by the PKGBUILD or patches.

A successful verified build atomically records a root-owned fingerprint and
its input snapshot at `/var/lib/archcrafted-greeter.fingerprint`. The first
update with the new fingerprint format (including existing installations)
rebuilds once; unchanged subsequent updates skip compilation, including after
a reboot. The updater logs the reason for a rebuild and, for changed tracked
inputs, a before/after diff of the previous verified and current inputs.
A missing or incomplete dependency inventory never authorizes a skip, and
the updater does not fall back to fingerprinting unrelated installed packages.
Source signatures, checksums, installed-executable hashing, package integrity
and downgrade protection remain required. Builds still use synchronized
databases for missing tools (no second refresh).

If a custom rebuild fails during an update (dependency downloads, the isolated
build, or validation of its output before installation), the updater checks
the package database, clears the old fingerprint, and reinstalls the signed
official `noctalia-greeter` from the already synchronized repositories. The
only permitted downgrade is the reviewed custom release to its matching
official base release. If the official version and package integrity verify,
the updater warns that custom appearance may be unavailable and continues
with Yay, Brave and personal AUR updates. Later updates retry the reviewed
custom build. Failed package writes, invalid versions, explicitly interrupted
builds, unsafe build state or a failed official recovery stop the updater instead.
No desktop preferences, login services or authentication settings are changed
by this fallback; the original clean-install record is not rewritten.

On an existing installation, recent updater logs are stored under
`${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop/check.*.log`. To inspect
the current record without starting another package transaction, run from the
reviewed checkout:

```bash
sudo -v
(
    ROOT="$PWD"
    source modules/common.sh
    source modules/greeter.sh
    inputs=$(greeter_build_inputs) || exit 1
    record=$(greeter_installed_record "$inputs") || exit 1
    greeter_package_intact && greeter_fingerprint_matches "$record" && greeter_runtime_compatible
)
```

A successful check exits zero. For mismatches, the diagnostic explains the
reason without rebuilding or writing to the package database.
Otherwise, when the official version is unreviewed, the official upgrade
is retained and a warning reports that custom appearance features may be
unavailable. Do not use IgnorePkg or downgrade to preserve visual effects.
Review and rebase the recipe promptly using the
[package maintenance guide](PACKAGE-MAINTENANCE.md#3-custom-noctalia-greeter).
A later successful custom build does not automatically re-provision an earlier
fallback installation or update its original mode record; verify that transition
separately before enabling custom sync. A manual `pacman -Syu` can also replace
the customized package when the official version increases.

**Manual recovery if the graphical login fails:** press **Ctrl+Alt+F2** to
open a text console (TTY) and log in with your normal username and password.
After confirming that no other package manager is running and the local
databases and libraries are consistent with a completed full upgrade, run:

```bash
sudo pacman -S noctalia-greeter
pacman -Q noctalia-greeter
sudo pacman -Qkk noctalia-greeter
```

Review any downgrade prompt (from the custom release to its matching official
release). Reboot manually only after a successful recovery. If the upgrade
was interrupted, or reinstalling/verifying the package fails, stop and
inspect the package manager log rather than rebooting or refreshing the
database alone. Restore a snapshot if consistency cannot be established.
For the originally tested version, a cached signed official package can be
restored with `sudo pacman -U /var/cache/pacman/pkg/noctalia-greeter-1.7.3-1-x86_64.pkg.tar.zst`
only when compatible with installed libraries. Keep a VM snapshot. No login
manager restart or authentication change is performed by the custom build.
Record full acceptance on the final revision using a clean Arch VM or a spare physical PC with independent backups. A successful login alone does not complete the native acceptance matrix.

## Reproducibility

The source pins and version inventory enable auditing, not byte-identical
reproduction. Arch repos remain rolling; Strata uses current signed stable
metadata. The LazyVim starter is pinned, but its plugin graph and lazy.nvim
bootstrap are moving until reviewed. The development installer records the
created `lazy-lock.json`; maintainers can review its plugin revisions and add
`sources/lazyvim-lock.json` to request LazyVim restore rather than sync. The
lockfile alone does not pin lazy.nvim's initial bootstrap or every downloaded
parser/tool. Native lock restore needs testing. Full lock enforcement,
Strata release pinning and an Arch snapshot strategy are release blockers.

## Signed development release mechanism

Maintainer: first complete the [licensing review](LICENSING.md) and release
acceptance appropriate to the candidate. Do not publish unresolved third-party
assets. Choose a signing key independently (never store private keys in Git).
Review the tree and create a committed tag matching VERSION. For example:

```bash
git tag -a v0.8.0-rc.1 -m 'First release candidate'
bash scripts/sign-release.sh v0.8.0-rc.1 YOUR_40_HEX_SIGNING_FINGERPRINT
```

Upload `build/archcrafted-v0.8.0-rc.1.tar.gz` and its detached `.sig` file to the
matching GitHub Release. Stable signing is deliberately blocked in this script
until release acceptance. Do not publish development releases as stable.
For consumers, distribute the public keyring and the bootstrap script through
an independently trusted channel, and verify their provenance. The keyring
must contain only trusted release keys. From a local trusted copy:

```bash
bash bootstrap.sh OWNER/REPO v0.8.0-rc.1 /absolute/path/to/trusted-release-keyring.gpg
```

New releases use the `archcrafted/` archive root. For an older release whose
assets and archive root use `arch-desktop`, append `--legacy-layout` to the
bootstrap command. Old trusted bootstrap copies must be updated for new assets.
Do not replace already published assets under the same tag. See [rebrand compatibility](REBRAND.md).

The bootstrap downloads the exact versioned release archive and detached
signature over HTTPS, verifies with gpgv before extraction, checks VERSION and
runs the combined installer. No remote script is piped to Bash. The repository is public; an independently trusted release key and bootstrap
distribution have not been verified. A signed archive does not establish that code is safe or current.

## Release acceptance checklist

- Native Arch run of combined install, reboot, graphical login, Polkit, apps,
  services, nftables and sandbox verification; confirm sudo prompt count.
- Test Yay bootstrap/reuse, current AUR target updates, optional failure reporting and custom greeter build cleanup.
- Review and lock LazyVim bootstrap/plugins/tools and Strata release; confirm
  package availability, recovery and release verification with real keys.
- Test installer failure and snapshot restoration, then repeat clean install.
- Test update path on a disposable installed VM, including AUR download/build failures.

## Optional quiet boot

After the first successful boot, see [Quiet Boot](QUIET-BOOT.md) for the
square LUKS prompt, quiet Hyprland login, compatibility checks and recovery.
The normal installer and ordinary updates leave unenrolled installations alone.
