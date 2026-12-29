# Quiet Boot

This optional setup uses Plymouth to display a plain square field and a lock
beside it. It keeps the existing LUKS passphrase, root device and keyboard hooks.
The normal Hyprland session sends its startup messages to the journal.

## Check before applying

Use the same procedure after a new ArchCrafted installation or on an existing
desktop. Boot the working system first. Have a live USB and a current backup.
Run these commands from the reviewed checkout as your normal user.

The supported layout is x86-64 systemd-boot, Secure Boot off, a FAT ESP mounted at
`/boot`, one active linux preset writing `/boot/EFI/Linux/arch-linux.efi`,
`/boot/vmlinuz-linux`, and `/etc/kernel/cmdline` with cryptdevice and root.
The preset may include the standard Arch splash bitmap. The expected hook order is

```bash
HOOKS=(base udev autodetect microcode modconf kms keyboard keymap consolefont block encrypt filesystems fsck)
```

Custom presets, different hook lists, additional mkinitcpio configuration files
and signed boot setups need separate review. Keep your working configuration if
the preview refuses the layout. Do not change encryption hooks to force a match.

If Plymouth is missing, install it from Arch on an up-to-date system.

```bash
sudo pacman -S --needed plymouth
bash install.sh --quiet-boot-plan
```

The preview uses sudo to inspect protected boot files. It does not rebuild the
UKI. If the proposed changes match your setup, run

```bash
bash install.sh --quiet-boot
sudo bootctl list --no-pager
```

The command pins `arch-linux.efi` as the default. It copies the original to
`archcrafted-recovery.efi`, saves settings under
`/var/lib/archcrafted-quiet-boot`, configures Plymouth before encrypt, adds
`quiet splash` to the persistent kernel parameters, removes the preset's Arch
bitmap and stages a new UKI. It checks the encryption hook and theme files before
replacement. The existing test image `quiet-lock.efi` is preserved if present.
The original preset destination remains in use for future kernel updates.

The installer changes the Exec line in the package-owned Hyprland desktop entry.
This can appear in pacman integrity checks. A pacman post-transaction hook reapplies
the reviewed command after a Hyprland package upgrade. A different upstream command
stops automatic repair. Only the exact experimental Hyprland (Quiet) entry is
removed. Other sessions stay available.

## Verify before cleanup

Check that the original filename is the default and the recovery image appears
in the menu. Reboot into `arch-linux.efi` and choose **Hyprland** in Noctalia.
Confirm that the square prompt unlocks the drive, the console logo stays hidden
and the desktop works. Repeat while docked if applicable.

```bash
sudo bootctl status --no-pager
cat /proc/cmdline
journalctl -b -t hyprland --no-pager | head
archcrafted-doctor --issues
bash install.sh --quiet-boot-plan
```

Expect the current entry to be `arch-linux.efi`, the parameters to contain
`quiet splash`, and the banner to be logged. On an enrolled machine the preview
checks the installed UKI. The doctor and updater preview inspect readable settings.
The normal updater also checks the installed UKI after official package upgrades.
Investigate warnings before rebooting. Avoid editing managed settings during
enrollment. Review any pacnew files before merging them.

Only after successful verification, retire the old experimental image if you
created it during the trial. Never delete the current or default entry.

```bash
sudo rm -i -- /boot/EFI/Linux/quiet-lock.efi
```

The recovery copy is a point-in-time fallback. It can become incompatible as
kernel modules change. Keep an independent backup. After verifying normal boot
and recovery arrangements, retire that copy before the next kernel upgrade.

```bash
sudo rm -i -- /boot/EFI/Linux/archcrafted-recovery.efi
```

## Recovery

If the new boot fails, choose the recovery image from the systemd-boot menu
or the working trial image while it is available. Use a local TTY if login
fails. From the checkout, restore the previous settings with

```bash
bash install.sh --quiet-boot-rollback
sudo bootctl list --no-pager
```

Rollback rebuilds the original preset with the installed kernel, restores the
pre-migration session and theme files, and leaves Plymouth installed. If the
trial session existed, rollback restores it too. The default remains
`arch-linux.efi`. Reboot to verify and retire the recovery copy before another
enrollment. If managed files drift or an interrupted operation leaves a backup
directory, inspect the saved backup.json and numbered originals before repairing
anything. Avoid running the updater during recovery.
