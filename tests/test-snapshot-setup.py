#!/usr/bin/env python3
"""Offline guards and recovery-copy verification; no real mounts or writes to /etc."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("snapshot_setup", ROOT / "scripts/setup-snapshots.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)
backup = setup.BOOT_BACKUP
ROOT_UUID = "00aabbcc-1111-2222-3333-445566778899"
BOOT_UUID = "ABCD-1234"


def mount(target, fstype, fsroot, uuid, options="rw,relatime"):
    return {"target": target, "fstype": fstype, "fsroot": fsroot, "uuid": uuid,
            "options": options, "source": "/dev/mock"}


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.root = mount("/", "btrfs", "/@", ROOT_UUID)
        self.boot = mount("/boot", "vfat", "/", BOOT_UUID)
        self.database = self.root.copy()
        self.snapshots = mount("/.snapshots", "btrfs", "/@snapshots", ROOT_UUID)
        self.entries = [
            {"target": "/", "source": f"UUID={ROOT_UUID}", "fstype": "btrfs",
             "options": "rw,compress=zstd:3,subvol=/@"},
            {"target": "/boot", "source": f"UUID={BOOT_UUID}", "fstype": "vfat", "options": "rw"},
            {"target": "/home", "source": f"UUID={ROOT_UUID}", "fstype": "btrfs", "options": "subvol=/@home"},
        ]
        self.cmdline = "root=/dev/mapper/root rootflags=subvol=@ rw"

    def validate(self):
        setup.validate_layout(self.root, self.boot, self.database, self.entries, self.cmdline)

    def test_current_layout(self):
        self.validate()
        backup.validate_mounts(self.root, self.snapshots, self.boot, self.root, BOOT_UUID)

    def test_wrong_root_and_database(self):
        for key, invalid in (("fstype", "ext4"), ("fsroot", "/"), ("options", "ro"), ("uuid", "")):
            with self.subTest(key=key):
                old = self.root[key]
                self.root[key] = invalid
                with self.assertRaises(ValueError):
                    self.validate()
                self.root[key] = old
        self.database["target"] = "/var/lib/pacman"
        with self.assertRaises(ValueError):
            self.validate()

    def test_explicit_root_name_required(self):
        for flag in ("rootflags=subvolid=256", "rootflags=subvol=@,subvolid=256", ""):
            self.cmdline = flag
            with self.assertRaises(ValueError):
                self.validate()
        self.cmdline = "rootflags=subvol=/@"
        self.entries[0]["options"] += ",subvolid=256"
        with self.assertRaises(ValueError):
            self.validate()

    def test_no_fstab_overwrite(self):
        self.entries.append({"target": "/.snapshots", "source": "UUID=x",
                             "fstype": "btrfs", "options": "subvol=@old"})
        with self.assertRaises(ValueError):
            self.validate()

    def test_backup_rejects_wrong_mounts(self):
        for which, key, value in (
            (1, "target", "/"), (1, "fsroot", "/@other"), (1, "uuid", BOOT_UUID),
            (2, "target", "/"), (2, "fstype", "btrfs"), (2, "uuid", "9999-8888"),
            (3, "target", "/other"), (2, "options", "ro"),
        ):
            mounts = copy.deepcopy([self.root, self.snapshots, self.boot, self.root])
            mounts[which][key] = value
            with self.subTest(which=which, key=key):
                with self.assertRaises(ValueError):
                    backup.validate_mounts(*mounts, BOOT_UUID)

    def test_fstab_addition_and_hook_order(self):
        old = b"# Existing configuration\nUUID=example / btrfs defaults,subvol=@ 0 0\n"
        new = setup.fstab_data(old, ROOT_UUID)
        self.assertTrue(new.startswith(old))
        self.assertIn(f"UUID={ROOT_UUID} /.snapshots btrfs defaults,subvol=/@snapshots 0 0".encode(), new)
        self.assertLess(setup.PRE.name, "05-snap-pac-pre.hook")
        self.assertLess("90-mkinitcpio-install.hook", setup.POST.name)
        self.assertLess(setup.POST.name, "zz-snap-pac-post.hook")
        pre = setup.hook_text("PreTransaction")
        post = setup.hook_text("PostTransaction")
        self.assertIn("AbortOnFail\n", pre)
        self.assertNotIn("AbortOnFail", post)
        self.assertIn("Target = *", pre)
        self.assertIn("Target = *", post)
        self.assertIn("/usr/bin/python3 -I -B /usr/local/libexec/archcrafted-boot-backup.py", pre)


class CopyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name) / "backup"
        self.base.mkdir(mode=0o700)
        (self.base / "boot").mkdir(mode=0o700)
        (self.base / "expected-uuid").write_text(BOOT_UUID + "\n")
        (self.base / "boot" / "vmlinuz-linux").write_bytes(b"example kernel")
        self.marker = self.base / "complete.json"
        # Tests exercise filesystem bytes in the temporary fixture. Root
        # ownership checks are separate from file-content checks.
        self.private = patch.object(backup, "require_private_dir")
        self.regular = patch.object(backup, "require_regular")
        self.private.start()
        self.regular.start()
        self.addCleanup(self.private.stop)
        self.addCleanup(self.regular.stop)

    def write_marker(self):
        backup.write_marker(self.base, {"version": 1, "phase": "pre", "boot_uuid": BOOT_UUID,
                                          "created_utc": "test",
                                          "files": backup.inventory(self.base / "boot")})

    def test_manifest_detects_modified_added_deleted_files(self):
        self.write_marker()
        self.assertEqual(backup.verify(self.base)["boot_uuid"], BOOT_UUID)
        file = self.base / "boot" / "vmlinuz-linux"
        file.write_bytes(b"changed content")
        with self.assertRaises(ValueError):
            backup.verify(self.base)
        file.write_bytes(b"example kernel")
        extra = self.base / "boot" / "extra"
        extra.touch()
        with self.assertRaises(ValueError):
            backup.verify(self.base)
        extra.unlink()
        file.unlink()
        with self.assertRaises(ValueError):
            backup.verify(self.base)

    def test_marker_not_trusted_for_wrong_uuid(self):
        self.write_marker()
        (self.base / "expected-uuid").write_text("FFFF-0000\n")
        with self.assertRaises(ValueError):
            backup.verify(self.base)

    def test_inventory_rejects_symlinks(self):
        (self.base / "boot" / "link").symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):
            backup.inventory(self.base / "boot")

    def test_failed_mount_or_copy_invalidates_old_marker(self):
        for mounting_failure in (True, False):
            self.write_marker()
            source = self.base.parent / "mock-esp"
            source.mkdir(exist_ok=True)
            (source / "EFI").mkdir(exist_ok=True)
            (source / "loader").mkdir(exist_ok=True)
            with patch.object(backup, "BASE", self.base), patch.object(backup, "BOOT", source), \
                 patch.object(backup, "mount_info", return_value={}), \
                 patch.object(backup, "validate_mounts", side_effect=ValueError("bad mount") if mounting_failure else None), \
                 patch.object(backup, "check_nested_mounts"), \
                 patch.object(backup, "run", side_effect=subprocess.CalledProcessError(1, "rsync")) as rsync:
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    backup.backup("pre")
                if mounting_failure:
                    rsync.assert_not_called()
                else:
                    args = rsync.call_args.args
                    self.assertEqual(args[-1], str(self.base / "boot") + "/")
                    self.assertIn("--delete", args)
                self.assertFalse(self.marker.exists())

    def test_successful_copy_writes_verified_marker(self):
        source = self.base.parent / "mock-esp"
        source.mkdir()
        (source / "EFI").mkdir()
        (source / "loader").mkdir()
        with patch.object(backup, "BASE", self.base), patch.object(backup, "BOOT", source), \
             patch.object(backup, "mount_info", return_value={}), \
             patch.object(backup, "validate_mounts"), patch.object(backup, "check_nested_mounts"), \
             patch.object(backup, "run"):
            backup.backup("post")
        self.assertTrue(self.marker.is_file())
        self.assertEqual(backup.verify(self.base)["boot_uuid"], BOOT_UUID)

    def test_new_file_refuses_existing_path(self):
        path = self.base / "new"
        setup.new_file(path, b"original", 0o600)
        with self.assertRaises(FileExistsError):
            setup.new_file(path, b"overwrite")
        self.assertEqual(path.read_bytes(), b"original")
        link = self.base / "link"
        link.symlink_to(path)
        with self.assertRaises(FileExistsError):
            setup.new_file(link, b"overwrite")

    def test_fstab_validator_failure_preserves_original(self):
        fstab = self.base / "fstab"
        original = b"# original\n"
        fstab.write_bytes(original)
        candidate = setup.fstab_data(original, ROOT_UUID)
        with patch.object(setup, "FSTAB", fstab), \
             patch.object(setup, "run", side_effect=subprocess.CalledProcessError(1, "findmnt")):
            with self.assertRaises(subprocess.CalledProcessError):
                setup.publish_fstab(original, candidate)
        self.assertEqual(fstab.read_bytes(), original)
        self.assertFalse(list(self.base.glob(".fstab-archcrafted-*")))

    def test_fstab_changed_since_check_is_not_overwritten(self):
        fstab = self.base / "fstab"
        fstab.write_bytes(b"# changed elsewhere\n")
        with patch.object(setup, "FSTAB", fstab), patch.object(setup, "run") as run:
            with self.assertRaises(ValueError):
                setup.publish_fstab(b"# original\n", b"# candidate\n")
            run.assert_not_called()
        self.assertEqual(fstab.read_bytes(), b"# changed elsewhere\n")

    def test_fstab_publish_preserves_mode_and_verifies_candidate(self):
        fstab = self.base / "fstab"
        original = b"# original\n"
        fstab.write_bytes(original)
        fstab.chmod(0o644)
        candidate = setup.fstab_data(original, ROOT_UUID)
        def inspect(*args, **_kwargs):
            self.assertEqual(args[:3], ("findmnt", "--verify", "--tab-file"))
            self.assertEqual(Path(args[3]).read_bytes(), candidate)
            self.assertEqual(fstab.read_bytes(), original)
        with patch.object(setup, "FSTAB", fstab), patch.object(setup, "run", side_effect=inspect):
            setup.publish_fstab(original, candidate)
        self.assertEqual(fstab.read_bytes(), candidate)
        self.assertEqual(fstab.stat().st_mode & 0o777, 0o644)


if __name__ == "__main__":
    unittest.main()
