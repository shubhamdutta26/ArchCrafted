# Optional Btrfs snapshots and physical-PC recovery

This is a separate one-time setup, not part of the default ArchCrafted
installer or updater. It does not repartition, format, change LUKS settings,
change the bootloader, change TRIM, or create a snapshot boot menu. Retain an
independent verified external backup and a working Arch live USB. A local
snapshot is not a backup against device loss. Pika Backup (already installed
by the personal profile) can protect personal files on an external drive;
test an actual file restore and keep encryption recovery information safe.

**Native acceptance is required on a disposable VM with this layout before
applying to a production workstation.** Offline fixtures do not perform real
Btrfs mounts, Pacman hooks or rollback. Keep the existing systemd-boot layout.

## Supported layout

- Single-device Btrfs, writable root mounted as `subvol=/@`; the installed
  kernel command line and fstab select the root subvolume by name, not numeric ID.
- A separate mounted FAT32 EFI system partition at `/boot`, with systemd-boot
  installed, and a matching fstab entry. No nested mounts below /boot.
- Pacman's installed package database (`/var/lib/pacman`) resides inside @.
- Separate existing `@home`, `@log` and `@pkg` remain untouched. Nested Btrfs
  subvolumes (including systemd machines/portables) are also not recursively
  snapshotted. An active swapfile in @ is unsupported; zram is fine.
- No existing Snapper configuration, /.snapshots, @snapshots, conflicting hooks,
  custom Pacman hook directories or managed copy. Existing configurations
  require manual review instead of automatic migration.
- The original EFI partition remains FAT32. The setup creates **one sibling
  subvolume** `@snapshots`, mounted at `/.snapshots` with one fstab entry.
  No pre-existing subvolume is deleted. Snapper's newly created, empty nested
  storage is replaced by the sibling storage following the ArchWiki layout.

## One-time setup

Start from a clean, recently updated and rebooted system with no other
package manager running or work pending. Review the trusted checkout first.

```bash
cd ~/Projects/ArchCrafted
sudo /usr/bin/python3 -I -B scripts/setup-snapshots.py --check
```

The check reports the actual mounted root, boot entry list as root, fstab
validity and missing packages. Stop if it reports an unsupported layout.
It deliberately does not install packages or mount anything.

If the check is successful, finish a normal `archcrafted-update` first if
you have not already done so. Reboot if a kernel update requires it. Then
install the snapshot tools from the already synchronized repositories (no
separate database refresh and no partial upgrade):

```bash
sudo pacman -S --needed snapper snap-pac rsync
sudo /usr/bin/python3 -I -B scripts/setup-snapshots.py --check
```

Only after both checks, backup verification, and successful VM testing:

```bash
sudo /usr/bin/python3 -I -B scripts/setup-snapshots.py --apply
```

Type `YES` at the explicit confirmation. The setup records the original
fstab at `/var/backups/archcrafted-snapshots-*/fstab.before`. It mounts and
verifies the new sibling subvolume before atomically publishing a verified
fstab, configures root Snapper, copies boot files, installs two Pacman hooks,
takes an initial snapshot, and enables `snapper-cleanup.timer`.
Timeline/periodic snapshots are disabled for this configuration; number-based
cleanup targets 20 ordinary snapshots and 10 separately marked important
snapshots, subject to Snapper's cleanup and minimum-age rules. A transaction
can produce two snapshots, so 20 snapshots is not 20 complete system updates.

If setup fails after mutation, do not rerun it, reboot, or run package
transactions until reviewed. The incomplete record at
`/var/lib/archcrafted-snapshots.setup-incomplete` tells you where the original
fstab was saved. Existing files and subvolumes are preserved rather than
automatically deleted. The script is intentionally not an existing-config
migration or an automated uninstall tool. If an older setup script failed
only at the final Snapper listing with `TERM environment variable not set`,
the earlier operations may already have completed. Do not reapply the script.
Inspect the original recovery record, live mounts and fstab, installed hooks,
cleanup timer, initial snapshot and its EFI backup (see Native acceptance).
Clear the incomplete marker only after the existing setup has been verified.

## What happens during package transactions

Snap-pac's packaged `05-snap-pac-pre.hook` and `zz-snap-pac-post.hook` create
root snapshots around Pacman writes, including those made by Yay. ArchCrafted
adds `04-archcrafted-boot-backup.hook` before the pre-snapshot and
`zy-archcrafted-boot-backup.hook` before the post-snapshot, after ordinary
numbered kernel/initramfs hooks. The setup checks the reviewed hook names and
pre-snapshot abort behavior. Custom late hooks or changes to upstream hook
ordering must be reviewed before relying on this integration.

The helper copies only the contents of the verified mounted ESP to
`/.archcrafted-boot-backup/boot/` on @. It verifies the expected ESP UUID and
the expected snapshot mount, compares files by checksum with rsync, and
writes a phase-specific checksum manifest after a successful copy. Rsync
deletes stale files only in the dedicated backup copy, not in /boot. If a
pre-copy fails, the Pacman pre-hook aborts the transaction. A post-copy error
cannot undo package writes; the incomplete marker is removed before copying
and the corresponding snapshot must not be used for supported recovery.
Check the transaction log, matching marker phase and actual boot files.
The manifest verifies the copy, not the bootability of the kernel, a failed
initramfs hook, or the integrity of the entire operating system.

The copy is incremental across transactions; files unchanged by rsync are
not recopied. Checksum scanning the ESP adds some time to every actual package
transaction, and old versions use disk space in snapshots. There is no new
background daemon beyond the packaged Snapper timer/service. Don't remove
snapper, snap-pac or rsync or disable their hooks independently while using
this setup; review removal and preserve snapshots before dismantling it.

## Native acceptance

After setup (and again after a reboot), check:

```bash
findmnt -M /.snapshots
sudo btrfs subvolume list /
sudo snapper -c root get-config
sudo snapper -c root list
systemctl is-enabled snapper-cleanup.timer
systemctl list-timers snapper-cleanup.timer
```

Confirm /.snapshots is @snapshots on the same Btrfs device, the root config
has timeline creation disabled and number cleanup enabled, and the initial
snapshot exists. Verify its EFI copy (replace N with its actual snapshot ID):

```bash
sudo /usr/bin/python3 -I -B /usr/local/libexec/archcrafted-boot-backup.py \
  --verify /.snapshots/N/snapshot/.archcrafted-boot-backup
```

It should say `baseline backup` and show the EFI UUID and file count. On a
disposable VM only, install a harmless package not already installed using
Pacman, confirm log order (boot copy → pre-snapshot → package writes →
post-copy → post-snapshot), then verify the two new backups in the same way.
The pre-snapshot must report phase `pre`, and the post-snapshot phase
`post`. An unmatched phase or missing marker is a failed acceptance test.
Reboot and manually verify login. Test full recovery on the VM, not by
deliberately breaking your daily-use PC. Test real missing-ESP failure on
the VM only and show the transaction stopped before package changes.
Do not claim rollback readiness if any native recovery step has not passed.

## Recovery principles (live Arch USB)

Use the matching **pre-transaction** snapshot before the failed update (or
the verified initial baseline). Never blindly use `snapper rollback` on an
explicitly mounted @ layout: changing the default subvolume will not replace
the named root that the boot entry selects. Do not use `undochange` to
reverse a whole live kernel/library update. The [Snapper restore guide](
https://wiki.archlinux.org/title/Snapper#Restoring_/_to_its_previous_snapshot)
and [snap-pac manual](https://man.archlinux.org/man/snap-pac.8) explain these
constraints.

On a supported installation the expected procedure is:

1. Boot the Arch live USB, confirm the device identities with `lsblk -f`,
   unlock the correct LUKS container using its recovery passphrase, and
   mount the Btrfs top level (subvolid=5) at a new, empty directory such as
   /mnt. Do not format or open an unknown device. Inspect @, @home, @pkg,
   @log and @snapshots before making any change. Identify the correct ESP
   by its UUID. Do not mount a different disk's EFI partition.
2. Locate the desired numeric snapshot under /mnt/@snapshots, inspect its
   info.xml date/type, and verify its copy before proceeding. For example,
   with the chosen numeric snapshot ID substituted for N, run from the live
   environment (Python 3 required):

   ```bash
   /usr/bin/python3 -I -B \
     /mnt/@snapshots/N/snapshot/usr/local/libexec/archcrafted-boot-backup.py \
     --verify /mnt/@snapshots/N/snapshot/.archcrafted-boot-backup
   ```

   Use only trusted snapshots made after successful setup. Confirm its phase
   matches the snapshot type and recorded EFI UUID matches the real ESP.
   Missing files, wrong phase, a mismatched hash, or a missing backup are
   reasons to stop and recover by another method. Check whether the failed
   transaction and subsequent writes can be safely lost.
3. Make an independent copy of the current ESP on external storage before
   changing any boot files. Save current important data too. At the live
   top-level mount, retain the current @ by renaming it to a unique recovery
   name (do not delete it), and create a writable Btrfs snapshot of the
   chosen read-only snapshot as the new @. The essential operations, after
   confirming the mount and replacing N with a real verified number, are:

   ```bash
   # LIVE USB ONLY, with /mnt verified as Btrfs subvolid=5.
   # Pick a unique name and confirm it does not exist.
   mv -T /mnt/@ /mnt/@before-recovery-YYYYMMDD-HHMMSS
   btrfs subvolume snapshot /mnt/@snapshots/N/snapshot /mnt/@
   ```

   If creating the writable snapshot fails, do not reboot. Inspect the
   state and restore the original name if no new @ exists. Never mount
   a writable replacement over the old @ without first retaining it.
4. Mount the new @ and the confirmed ESP separately in the live environment,
   and verify the restored /etc/fstab still refers to @ and @snapshots by
   name. Use the EFI backup stored in the selected snapshot to restore only
   the matching Arch kernel, initramfs, any separately referenced microcode
   and required Arch loader entry files. Inspect the backed-up entries in
   boot/loader/entries and their `linux` and `initrd` references; for a
   Type #2 entry verify and restore its corresponding UKI. Compare files and
   confirm the path of each selection before copying. Do not blindly
   rsync --delete a copy over the live ESP: it can erase other OS files,
   firmware utilities, newer EFI entries or Secure Boot material. Preserve
   unrelated bootloaders. Do not restore an older EFI executable without
   reviewing Secure Boot/security implications. A missing referenced image
   or unclear boot entry requires manual repair before rebooting.
5. Verify the restored kernel/initramfs/entry files, root flags and mounts.
   Pacman's lock file may be captured by the pre-hook; only remove a stale
   `/var/lib/pacman/db.lck` **from the offline restored root** once you know
   no Pacman transaction owns it. The package database may contain newer sync
   metadata than the restored packages. Do not install individual packages
   against it; after resolving the original problem, complete a normal full
   upgrade. Review the greeter and other ABI-sensitive foreign packages.
6. Unmount cleanly and reboot manually into the restored Arch entry only
   once all of these checks pass. Verify login, package consistency, kernel,
   /.snapshots mount and normal operation. Keep the pre-recovery @ and the
   external EFI backup until recovery has proven successful; remove them
   deliberately later only after verifying they are no longer needed.

If you cannot confidently identify the devices and boot files, stop. Restore
an independent tested backup or get assistance. Exact device paths and
loader entries vary across machines; these instructions deliberately do not
automatically overwrite the EFI partition or delete the old root.
