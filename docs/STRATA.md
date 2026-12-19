# Strata release lock and maintenance

Strata is installed per-user from a specific upstream stable release. The
ArchCrafted system updater does not update, downgrade, replace, or reinstall
it. Existing desktop configuration and file associations are unchanged by
the release lock. Upstream Settings > Updates remains the supported normal
update interface; use it intentionally as your normal user.

## Trust and reproducibility

The reviewed release is identified by `sources/strata-release.json`:

- stable release tag and repository;
- signed build source commit;
- SHA-256 of the original manifest bytes and key ID;
- exact x86_64 archive filename, size and SHA-256.

The initial trust anchor is the existing embedded Ed25519 public key
in `modules/strata_verify.py`. Its key ID (SHA-256 of raw public-key bytes) is:

```text
69826741d2ffd2e48b0b4bd21ce9d700bdd376431b2fd1c887b392ab9a56be88
```

Fresh applications/combined installation requires a reviewed lock. It
uses the original signed metadata committed alongside the lock, checks the
raw manifest signature with the embedded key, validates repository/tag/target/schema
and exactly matches the lock **before** downloading the asset. It then checks
the exact archive length/hash, extracts only the fixed integration files and
`SOURCE_COMMIT` into a private staging directory, and confirms that source
commit equals the signed one. Duplicate, unsafe and oversized entries fail
closed. No moving `latest` URL, unchecked checksum, downloaded installer,
automatically imported trust key, or substituted release is permitted.
The install record retains the selected lock. A missing or invalid lock
blocks fresh installation; do not substitute an invented lock. On minimal Arch, install Python and OpenSSL with the base system
(`archinstall` additional packages: `git curl sudo python openssl`).
The combined installer downloads, authenticates and stages the exact archive
before creating the persistent installation marker or requesting sudo.
A network refusal at this step leaves the system unchanged, except for the
private diagnostic log and advisory lock file. Retry normally when online.
The archive and extracted files are temporary; no permanent binary cache
or background service is added.

If GitHub's release CDN is unreachable on the test PC, retrieve the exact
locked archive from the official release on another computer and transfer it
privately. Supply the absolute path when running the installer:

```bash
ARCHCRAFTED_STRATA_ARCHIVE="$HOME/Downloads/strata-1.4.0-x86_64-unknown-linux-gnu.tar.gz" \
    bash install.sh --install --profile personal
```

The same signature, exact length, SHA-256 and SOURCE_COMMIT checks apply;
there is no unverified fallback. Substitute the exact locked archive name
on a future release. Other installers may still need Internet access.
For the original AC-13 metadata-download failure, see
[installation recovery](INSTALLATION.md#retry-only-the-original-strata-download-failure).

The lock identifies the reviewed application asset, not a frozen Arch
environment or proof of safety. A valid signature establishes authenticity
under the embedded key. It is not a guarantee of code quality, build
reproducibility, security of the signing infrastructure, or compatibility
with your currently installed shared libraries.

The initial candidate is Strata **1.4.0**. Its original manifest,
signature envelope and tag key list are retained in
`sources/strata-release-evidence/` (public metadata only). The signature
validates under the existing embedded key and the signed asset hashes
match the upstream published release metadata. The supplied tag key list
matches the embedded key but is not independent maintainer confirmation.
The actual archive, installed executable, independent key provenance and
native compatibility/recovery remain acceptance gates before a stable
ArchCrafted release. This initial pin permits candidate installations on
the test PC; it does not mark Strata 1.4.0 as production-certified.

See the upstream [signed-update protocol](https://github.com/lgse/strata/blob/v1.4.0/docs/signed-updates.md)
and [release page](https://github.com/lgse/strata/releases/tag/v1.4.0).

## Review a new release, not every package update

Keep the fresh-install lock current when important bug/security fixes arrive
or a new stable version has passed acceptance on a test PC. Do not keep an
old pin forever, and do not automatically replace it with the newest release.

1. Review the upstream changes and release notes; check dependency,
   file-operation, preview sandbox, portal and updater changes. Independently
   compare the release-key provenance against the project's trusted source
   and maintainer confirmation/history. Do not use a key downloaded from
   the same mutable endpoint as a trust-on-first-use mechanism.
2. On a test PC, note `strata --version`, make a private recovery backup
   (below), then use Settings > Updates to install the desired stable version.
   Close active file transfers/dialogs first. Never bypass upstream
   verification or run the application with sudo.
3. Exercise the native acceptance checklist below. Generate authenticated
   candidate evidence for the **exact tested tag**:

   ```bash
   cd ~/Projects/ArchCrafted
   bash scripts/strata-review.sh v1.4.0 \
       "$HOME/Downloads/archcrafted-strata-review-1.4.0.zip"
   ```

   Substitute the intended stable version and a new output path for
   subsequent reviews. This downloads the signed release into a private
   temporary directory, checks it using the existing embedded key, verifies
   the exact archive and SOURCE_COMMIT, and compares the archive executable
   to the regular per-user installed executable when present. It executes
   no downloaded binary, installs nothing, and exports only public metadata,
   a copy of the candidate lock, the source revision's public key list and
   executable digests. The public key list is corroborating evidence only;
   it is never imported by the verifier. A mismatch or unavailable installed
   executable is not evidence that the reviewed bytes are the running build.
4. Inspect the resulting candidate lock and signature evidence, compare the
   release's public key list with the embedded key, and independently verify
   source/asset metadata. Only after review and successful native acceptance
   promote `candidate-lock.json` to `sources/strata-release.json` in a
   reviewed commit. Refresh `sources/strata-release-evidence/manifest.json`,
   `signatures.json` (exact original bytes) and `update-keys.json` from
   the reviewed capture (`upstream-update-keys.json` in the ZIP) alongside
   the lock. Do not commit executables, personal settings, authentication
   data, or private backups.
5. Run offline fixtures and perform a fresh install on the test PC. Preserve
   the last working release and its public signed metadata privately until
   the new candidate has passed acceptance. A failed locked download must stop
   installation, not trigger an unchecked alternate download.

For key rotation, stop on an unknown key or missing trusted signature.
Verify the new public key using an independent trusted maintainer channel
and the upstream rotation record. Review the verifier's embedded key and
the signed release lock together; retain historical evidence, check a real
signature under the approved key, and test a clean installation. Never
accept a new key solely because a download requests it. Existing in-app
updater keys are maintained separately by upstream.

## Existing installations: safe update and recovery

A signed in-app update is independent of ArchCrafted's fresh-install pin.
An existing installation may intentionally be newer than the lock. Never
downgrade it just to match the installer. Before updating, close file
operations and dialogs and record:

```bash
strata --version
xdg-mime query default inode/directory
xdg-mime query default x-scheme-handler/https
xdg-settings get default-web-browser
```

Keep an independent tested snapshot/backup. At minimum, preserve the
known-good per-user Strata binary, its desktop entry/icon/FileManager1
service, Strata preferences and custom themes, and the chooser integration
files below (if present). Keep these copies private; settings may contain
personal paths or server details. Do not copy an arbitrary filesystem or
share a raw settings directory publicly.

For a **standard per-user install** using ordinary files and directories,
the following creates a private, uniquely named backup with the original
relative paths, without changing Strata. Inspect custom or symlinked
configurations manually instead of using the copy blindly.

```bash
(
    set -e
    umask 077
    backup=$(mktemp -d "$HOME/.local/state/strata-before-update.XXXXXXXX")
    cd "$HOME"
    for path in .local/bin/strata \
        .local/share/applications/io.github.lgse.Strata.desktop \
        .local/share/icons/hicolor/scalable/apps/io.github.lgse.Strata.svg \
        .local/share/dbus-1/services/io.github.lgse.Strata.FileManager1.service \
        .local/share/dbus-1/services/org.freedesktop.impl.portal.desktop.strata.service \
        .local/share/xdg-desktop-portal/portals/strata.portal \
        .config/xdg-desktop-portal/hyprland-portals.conf \
        .config/strata .config/mimeapps.list; do
        if [ -e "$path" ] || [ -L "$path" ]; then
            cp -a --parents -- "$path" "$backup/" || exit
        fi
    done
    printf 'Private backup: %s\n' "$backup"
)
```

Review that the backup succeeded before you update. A file copy is not a
substitute for a tested whole-system rollback or an independent data backup.

If update verification refuses an asset, do not override the refusal.
Retain the existing installation and inspect the upstream message. If the
new file manager or chooser fails after installation:

- Close Strata windows/transfers and file dialogs. Keep a working terminal
  and local TTY available.
- Use the trusted, known-good recovery copy or snapshot rather than another
  downloaded installer. Restore the per-user binary and matching metadata
  together only when compatible with the current libraries; do not downgrade
  unrelated Arch packages. Preserve post-backup user settings and compare
  them instead of blindly replacing the whole config directory.
- If the new binary works enough to run its CLI, use
  `strata --uninstall-portal` as your normal user to restore its previous
  chooser preferences. If it cannot run, restore the backed-up chooser
  configuration or edit only the `org.freedesktop.impl.portal.FileChooser`
  preference to `gtk;` in
  `~/.config/xdg-desktop-portal/hyprland-portals.conf`. Keep the default
  Hyprland and GTK portal packages and other portal preferences intact. If
  the machine uses a custom portal layout, inspect its active config first.
- After closing dialogs, log out/in to reload user D-Bus and portal state.
  If file associations do not match the recorded values, restore only the
  affected entry after reviewing the MIME config. Do not globally reset
  associations, disable browser sandboxing or change file permissions to
  work around a failed upgrade.
- Test the GTK file chooser, browser launch and local file browsing before
  attempting a new Strata update. Do not use Strata's installer integration
  as an automatic repair script on an existing desktop.

## Native acceptance

Perform on a test machine with independent backups before approving a pin:

- Record exact installed version and compare the executable against the
  verified archive. Check `ldd ~/.local/bin/strata` for missing libraries.
- Launch from the menu and shortcut; browse, create, rename and remove
  disposable test files, network/removable locations as used; test previews
  and confirm the normal preview sandbox is not bypassed for convenience.
- Verify Noctalia theme integration (light/dark), folder MIME association,
  default browser, and Brave Download > Show in folder selecting the file.
- Test Open, Save As and cancel from Brave or another portal-aware app.
  Screen sharing should still use the appropriate Hyprland portal.
- Verify Settings > Updates uses the stable channel and handles unavailable
  network/verification failure without replacing a working installation.
  Then test a successful reviewed update, re-login and repeat these checks.
- Exercise the recovery path on the test PC, including GTK chooser fallback
  and restoring the known-good binary/config where compatible. No automatic
  rollback of system libraries is promised.

The automated suite exercises real fixture signatures, version and source
binding, exact downloads, archive hashing and safe extraction. It cannot
prove the authentic upstream package launches on Arch or validate upstream's
in-app update and rollback behavior. Record native results, not just a
passing fixture suite, before a stable release.
