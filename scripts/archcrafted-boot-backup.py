#!/usr/bin/python3
"""Copy the verified, mounted EFI partition into the root snapshot's data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time

BASE = Path("/.archcrafted-boot-backup")
BOOT = Path("/boot")
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def run(*args, capture=True):
    return subprocess.run(
        ["/usr/bin/" + args[0], *map(str, args[1:])], check=True,
        text=True, stdout=subprocess.PIPE if capture else None, env=ENV,
    ).stdout


def mount_info(path, exact=True):
    data = json.loads(run("findmnt", "--json", "--list", "--output",
                          "TARGET,SOURCE,FSTYPE,FSROOT,UUID,OPTIONS",
                          "--mountpoint" if exact else "--target", path))
    entries = data["filesystems"]
    if len(entries) != 1:
        raise ValueError(f"Ambiguous mount: {path}")
    return entries[0]


def require_private_dir(path):
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_gid != 0
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise ValueError(f"Unsafe backup directory: {path}")


def require_regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError(f"Unsafe file: {path}")


def validate_mounts(root, snapshots, boot, destination, expected):
    if (root["target"] != "/" or root["fstype"] != "btrfs"
            or root["fsroot"] != "/@" or not root["uuid"]
            or "rw" not in root["options"].split(",")):
        raise ValueError("Expected writable Btrfs root subvolume @")
    if (snapshots["target"] != "/.snapshots" or snapshots["fstype"] != "btrfs"
            or snapshots["fsroot"] != "/@snapshots" or snapshots["uuid"] != root["uuid"]
            or "rw" not in snapshots["options"].split(",")):
        raise ValueError("Expected mounted writable @snapshots on the root filesystem")
    if (not expected or boot["target"] != "/boot" or boot["fstype"] != "vfat"
            or boot["uuid"] != expected or "rw" not in boot["options"].split(",")):
        raise ValueError("Expected matching mounted FAT32 /boot")
    if destination["target"] != "/" or destination["uuid"] != root["uuid"]:
        raise ValueError("Boot backup must be in the root subvolume")


def check_nested_mounts():
    mounts = json.loads(run("findmnt", "--json", "--list", "--output", "TARGET"))
    for entry in mounts["filesystems"]:
        path = entry["target"]
        if path.startswith(str(BOOT) + "/") or path.startswith(str(BASE) + "/"):
            raise ValueError(f"Unexpected nested mount: {path}")


def inventory(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"Unexpected non-regular EFI backup file: {path}")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        result[str(path.relative_to(directory))] = digest.hexdigest()
    if not result:
        raise ValueError("Empty EFI backup")
    return result


def write_marker(base, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=base, prefix=".complete-", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, base / "complete.json")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def verify(base):
    require_private_dir(base)
    require_private_dir(base / "boot")
    require_regular(base / "complete.json")
    require_regular(base / "expected-uuid")
    data = json.loads((base / "complete.json").read_text())
    if (data["version"] != 1 or data["phase"] not in ("pre", "post", "baseline")
            or data["boot_uuid"] != (base / "expected-uuid").read_text().strip()
            or data["files"] != inventory(base / "boot")):
        raise ValueError("Boot backup manifest or contents do not match")
    return data


def backup(phase):
    require_private_dir(BASE)
    require_private_dir(BASE / "boot")
    require_regular(BASE / "expected-uuid")
    # Invalidate the old marker before attempting a new copy, even if a
    # source-mount check fails. No valid marker means no supported restore.
    (BASE / "complete.json").unlink(missing_ok=True)
    expected = (BASE / "expected-uuid").read_text().strip()
    validate_mounts(mount_info("/"), mount_info("/.snapshots"),
                    mount_info("/boot"), mount_info(BASE, exact=False), expected)
    check_nested_mounts()
    if not (BOOT / "EFI").is_dir() or not (BOOT / "loader").is_dir():
        raise ValueError("Expected systemd-boot EFI and loader directories")
    # FAT timestamps are coarse, so compare checksums. Deletion is confined
    # to this dedicated managed copy, NEVER the actual EFI partition.
    run("rsync", "-rt", "--checksum", "--delete", "--one-file-system", "--",
        str(BOOT) + "/", str(BASE / "boot") + "/", capture=False)
    files = inventory(BASE / "boot")
    write_marker(BASE, {"version": 1, "phase": phase, "boot_uuid": expected,
                        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "files": files})
    print(f"Verified EFI backup with {len(files)} files: {BASE / 'boot'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, metavar="BACKUP_DIRECTORY",
                        help="read-only verification of a snapshot's boot backup")
    parser.add_argument("--phase", choices=("pre", "post", "baseline"))
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Run as root")
    if bool(args.verify) == bool(args.phase):
        parser.error("Specify either --verify or --phase")
    try:
        if args.verify:
            data = verify(args.verify)
            print(f"PASS: {data['phase']} backup, {len(data['files'])} files, EFI UUID {data['boot_uuid']}, {data['created_utc']}")
        else:
            backup(args.phase)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"ERROR: Boot backup unavailable or invalid: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
