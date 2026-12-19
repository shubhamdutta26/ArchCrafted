# Installation, updates, reproducibility and recovery

Development only. Full native and hardware acceptance is not complete. Do not
install on your existing workstation. Take a snapshot of a fresh x86-64 Arch
VM with the standard kernel, working NetworkManager, a normal sudo user and
local TTY. On physical hardware, Btrfs and systemd-boot are acceptable base-install
choices; the installer does not modify the bootloader or partition layout.
Do not use an SSH session. Use standard XDG paths. The component
acceptance guides remain relevant. LUKS2/Secure Boot belong to base install.

## Combined installation

```bash
bash tests/run.sh
bash install.sh --plan
bash install.sh --check
bash install.sh --install
sudo reboot
```

`--install` runs desktop, apps, integration, security, LazyVim and user setup
(Starship and Git defaults). To install the tracked personal appearance as well,
use `--install --profile personal` **instead** of `--install`. The profile
is validated and restored after the base components, before the completion
marker and first login. Preview with `--plan --profile personal`. No other
action accepts `--profile`. Never run the combined installer again on an
existing desktop; use the standalone profile and Git setup scripts instead.
The normal sudo timestamp is reused and refreshed during privileged stages;
no sudoers changes. Under Arch's normal sudo timestamp policy initial sudo
authentication should suffice, but a local custom policy can require another
prompt or cause a noninteractive operation to fail. The installer invalidates
its sudo timestamp before configuring the Strata file chooser and executing LazyVim plugins. No automatic reboot.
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
upgrade; they do not assume a combined transaction has taken place. Do not run
another package manager concurrently with installation or maintenance.
After the full upgrade, the personal workflow verifies that the installed
Noctalia Greeter matches the synchronized official package version. An unreviewed
version or unavailable custom build dependencies triggers a warning and retains
the official greeter. It skips custom appearance provisioning and authorization,
and disables automatic greeter sync in the applied personal profile. The record
contains `greeter-mode` (`official`, `custom` or `official-fallback`).

Before mutation the combined path checks existing configs/services, the reviewed
LazyVim starter pin and plugin lock, Strata release lock, official repository policy, the standard kernel and
NetworkManager. It automatically installs `yay-bin` using the upstream project's
AUR bootstrap method, or reuses an existing working `yay`/`yay-bin`. Brave is a
required Yay target. No stale application commit pins can block the install.

Yay runs as the normal user, with standard source verification and a temporary
configuration/build directory. If bootstrapping Yay, the installer shows the
entire downloaded recipe and commit; type `yes` only after reviewing it.
Managed AUR transactions request all downloaded recipe diffs in Yay, including
AUR dependencies, and retain interactive confirmation. Reject missing or
unexpected review output; read [AUR maintenance](MAINTENANCE.md#2-aur-applications-and-yay).
Recipes execute with access to the user's files and may use the existing sudo
session; this is a review step, not an isolated build environment. Pacman
repository signature policy and custom greeter isolation/signature verification
are unchanged.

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
the explicit supported-package list. Both fresh profiles start with unsolicited inbound traffic
and the LocalSend port blocked. Existing systems retain their firewall.
To opt in on a trusted IPv4 LAN, run
`bash scripts/localsend-firewall.sh --enable`; close LocalSend and run
`bash scripts/localsend-firewall.sh --disable` before switching to untrusted
Wi-Fi. The exact managed rules are backed up, verified, and changed only
after confirmation; the setting persists across reboot. Both profiles
require the firewall loader at NetworkManager startup. See
[Security](SECURITY.md#localsend-opt-in-only-on-a-trusted-network) for scope,
risk, testing and recovery.

## Inventory and recovery

Private state under `~/.local/state/arch-desktop/` records the package inventory
before and after installation, the installer version and reviewed pins, the
resulting LazyVim lockfile, selected desktop profile and the log location. A persistent `install.lock`
prevents repeated/concurrent combined installs and points at the installation
record. This persistent first-install marker is distinct from the advisory
`package-workflow.lock`: the latter coordinates all package-writing installer
commands and the R system dependency helper for this user/state directory,
and is automatically released when the holders exit. Do not delete either
file to bypass the safeguards. A `complete` file is written only after required stages succeed; optional
package failures are recorded separately and yield status `2`. It is not
an automatic rollback mechanism or a backup of your files. For arbitrary failures,
restore the pre-install VM snapshot rather than deleting the lock or rerunning
against a half-installed system. The narrow original Strata download case
has the guarded retry below. On real hardware take an independent verified
backup before any installation; consult the component recovery guides for
local console access. Do not blindly downgrade Arch packages.

### Retry only the original Strata download failure

The original AC-13 installer could stop in Stage 3 with
`ERROR: Pinned Strata metadata download failed.` or
`ERROR: Pinned Strata archive download failed.` after Stage 2 completed,
but before any application installation. Do not reboot into that partially
configured desktop, delete the first-install marker, or create a completion
file manually.

If the original clean snapshot is available, restoring it is preferred.
On the same unchanged local TTY, the narrowly guarded recovery path is:

```bash
bash install.sh --retry-strata-download
```

It checks the original incomplete run, final logged error, profile, version,
pins, desktop config and existing guards, authenticates the exact archive
before any writes, preserves the original record/lock, and starts a new
guarded workflow using the previous profile. It refuses unrelated failures,
completed installs, changed configs or pre-existing application files.
The new record links to the old one. It is NOT generic resume/rollback.
If it refuses, retain the logs and use a verified independent backup or
clean test install. For inaccessible release CDN, transfer the verified
candidate archive as documented in [Strata](STRATA.md).

## Updates

See [Smart updater](SMART-UPDATER.md) for native launcher setup, fresh-install
Noctalia plugin defaults (see [reviewed plugins and fallback](NOCTALIA-PLUGINS.md)), GitHub notifications and installed-system acceptance tests.
Tailscale is a reviewed opt-in personal widget. Home Assistant 2.1.0 is held
from fresh installs pending safer credential metadata; existing installations
are not changed. Credentials and service authentication remain local.

From a trusted, reviewed installer checkout on a system successfully installed
with `--install`:

```bash
bash install.sh --update
```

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
(1.7.3-1.2) after the official package transactions, under a temporary
non-login build account with an isolated home. The three reviewed patches keep
square corners, add immediate per-scheme wallpapers, and pass explicit built-in
login selections to the desktop. Noctalia’s started hook applies the selected
dark palette and mapped wallpaper as the desktop user; Synced leaves desktop
appearance unchanged. Upstream signed tag
and SHA256 checks remain mandatory; the signer key is imported into the
isolated keyring, not the user's keyring. The package runs upstream tests.
The vanilla profile continues to use the official package.

A fresh personal installation retains the official greeter if its version is
not 1.7.3-1 or the reviewed build dependencies cannot be downloaded/resolved.
The full personal desktop still installs. Failed package writes, invalid version
metadata and custom build/provisioning failures remain fatal. On fallback the
user profile is applied with `--no-greeter-sync`; use that flag if manually
reapplying the profile until greeter provisioning and authorization are completed.
On `--update`, normal Arch
upgrades take priority: if the official version is still reviewed, the custom
package is rebuilt when the recipe, dependency versions, installed executables
or package integrity change, or when no trusted build fingerprint exists. A
successful verified build records a root-owned fingerprint at
`/var/lib/archcrafted-greeter.fingerprint`. The first update of an existing
installation without that record builds once; unchanged subsequent updates skip
compilation. If `pactree` (from `pacman-contrib`) is already installed, the updater
tracks the installed greeter and build-tool dependency trees; otherwise it
conservatively tracks all installed package versions, so unrelated upgrades can
also trigger a rebuild. A failed fingerprint check never authorizes a skip.
Builds still use synchronized databases for missing tools (no second refresh).
Otherwise, when the official version is unreviewed, the official upgrade
is retained and a warning reports that custom appearance features may be
unavailable. Do not use IgnorePkg or downgrade to preserve visual effects.
Review and rebase the recipe promptly using the
[package maintenance guide](PACKAGE-MAINTENANCE.md#3-custom-noctalia-greeter).
A later successful custom build does not automatically re-provision an earlier
fallback installation or update its original mode record; verify that transition
separately before enabling custom sync. A manual `pacman -Syu` can also replace
the customized package when the official version increases.

From a TTY, after confirming the local package databases and installed libraries
are consistent with a completed full upgrade, the matching signed official
package can be reinstalled with `sudo pacman -S extra/noctalia-greeter`
(review any downgrade prompt). Do not refresh the database alone or install an
incompatible version. Restore a snapshot if consistency cannot be established.
For the originally tested version, a cached signed official package can be
restored with `sudo pacman -U /var/cache/pacman/pkg/noctalia-greeter-1.7.3-1-x86_64.pkg.tar.zst`
only when compatible with installed libraries. Keep a VM snapshot. No login
manager restart or authentication change is performed by the custom build.
Record full acceptance on the final revision using a clean Arch VM or a spare physical PC with independent backups. A successful login alone does not complete the native acceptance matrix.

## Reproducibility

The source pins and version inventory enable auditing, not byte-identical
reproduction. Arch repos remain rolling; Strata uses an exact reviewed signed stable
release from `sources/strata-release.json`. See [Strata review](STRATA.md). Fresh combined/application installs require the reviewed starter
and `sources/lazyvim-lock.json`. The installer pins the initial lazy.nvim and
LazyVim checkouts, restores the lock, and verifies the actual plugin commits.
If the lock is unavailable, new installs stop before package changes; existing
updates are unaffected. The test PC's recorded base lock is included and
validated by the offline suite; confirm its starter provenance, review the
plugin revisions and pass native restore acceptance. Mason,
Tree-sitter parser and other tool versions are not fully pinned. See
[LazyVim lock maintenance](LAZYVIM.md). Independent Strata key provenance, verified native installation/updater
acceptance and an Arch snapshot strategy remain release gates.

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
signature over HTTPS, verifies with gpgv before extraction, and checks VERSION.
The verified source is staged and atomically moved to
`~/.local/share/archcrafted/releases/<tag>` (for example,
`~/.local/share/archcrafted/releases/v0.8.0-rc.1`) before the combined installer
runs. This uses the standard XDG data path, refuses symlinked or unsafe
directories, and never overwrites an existing version directory. The download
and staging trees are removed; the versioned source is retained even on an
installation failure because launchers may refer to it. Check the reported
exit code and installation log; do not rerun the combined installer on a
partially installed machine.

Keep that directory while using its updater launchers. The local
`.archcrafted-release` marker records OWNER/REPO and the exact tag for
release-only notifications; it is not a signature or a live integrity check.
Use both the corrected, independently trusted bootstrap and an archive
containing the corrected updater. The legacy flag changes only the archive
layout, not the contents of an older release. Source upgrades are explicit:
review a newer release or trusted Git checkout and deliberately relink the
updater as described in [Maintenance](MAINTENANCE.md#native-updater-commands);
do not run the full installer to update a working desktop.

No remote script is piped to Bash. The repository is public; independently
trusted release key and bootstrap distribution have not been verified.
A signed archive does not establish that code is safe or current. Native
signed-bootstrap acceptance on a disposable system is still required.

## Release acceptance checklist

- Native Arch run of combined install, reboot, graphical login, Polkit, apps,
  services, nftables and sandbox verification; confirm sudo prompt count.
- Test Yay bootstrap/reuse, current AUR target updates, optional failure reporting and custom greeter build cleanup.
- Review and lock LazyVim bootstrap/plugins/tools and Strata release; confirm
  package availability, recovery and release verification with real keys.
- Test installer failure and snapshot restoration, then repeat clean install.
- Test update path on a disposable installed VM, including AUR download/build failures.
