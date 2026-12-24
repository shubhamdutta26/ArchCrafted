#!/usr/bin/python3
"""Opt-in Snapper setup for the reviewed @ + separate systemd-boot ESP layout."""
import argparse
import configparser
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("boot_backup", HERE / "archcrafted-boot-backup.py")
BOOT_BACKUP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BOOT_BACKUP)
run = BOOT_BACKUP.run
FSTAB = Path("/etc/fstab")
BACKUP = BOOT_BACKUP.BASE
SNAPSHOTS = Path("/.snapshots")
HELPER = Path("/usr/local/libexec/archcrafted-boot-backup.py")
HOOKS = Path("/etc/pacman.d/hooks")
PRE = HOOKS / "04-archcrafted-boot-backup.hook"
POST = HOOKS / "zy-archcrafted-boot-backup.hook"
INCOMPLETE = Path("/var/lib/archcrafted-snapshots.setup-incomplete")
PACKAGES = ("snapper", "snap-pac", "rsync")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exists(path):
    return path.exists() or path.is_symlink()


def options(entry):
    return entry["options"].split(",")


def fstab_entry(entries, target):
    matches = [entry for entry in entries if entry["target"] == target]
    require(len(matches) == 1, f"Expected exactly one fstab entry for {target}")
    return matches[0]


def validate_layout(root, boot, database, entries, cmdline):
    require(root["target"] == "/" and root["fstype"] == "btrfs"
            and root["fsroot"] == "/@" and "rw" in options(root),
            "This setup supports only writable Btrfs root subvolume @")
    require(re.fullmatch(r"[a-fA-F0-9-]{36}", root["uuid"] or "") is not None,
            "Cannot determine Btrfs UUID")
    require(database["target"] == "/" and database["uuid"] == root["uuid"],
            "/var/lib/pacman must be inside the root snapshot")
    require(boot["target"] == "/boot" and boot["fstype"] == "vfat"
            and "rw" in options(boot) and boot["uuid"],
            "Expected a mounted writable FAT32 /boot")
    require(re.fullmatch(r"[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}", boot["uuid"]) is not None,
            "Cannot determine FAT32 UUID")
    root_entry = fstab_entry(entries, "/")
    boot_entry = fstab_entry(entries, "/boot")
    require(root_entry["fstype"] == "btrfs" and
            any(x in options(root_entry) for x in ("subvol=@", "subvol=/@")) and
            not any(x.startswith("subvolid=") for x in options(root_entry)),
            "fstab root must select @ by name, not numeric subvolume ID")
    require(boot_entry["fstype"] == "vfat", "fstab must mount a FAT32 /boot")
    require(not any(entry["target"] == "/.snapshots" for entry in entries),
            "Existing /.snapshots fstab entry; do not overwrite")
    flags = [flag for word in cmdline.split() if word.startswith("rootflags=")
             for flag in word.removeprefix("rootflags=").split(",")]
    require(any(x in flags for x in ("subvol=@", "subvol=/@"))
            and not any(x.startswith("subvolid=") for x in flags),
            "Current kernel must select root @ by name; inspect boot entries manually")
    # An active or configured Btrfs swapfile in @ would prevent snapshots.
    for entry in entries:
        if entry["fstype"] == "swap" and entry["source"].startswith("/"):
            source = Path(entry["source"])
            if source.is_file():
                require(BOOT_BACKUP.mount_info(source, exact=False)["target"] != "/",
                        "Swapfile belongs to root subvolume; move it before using Snapper")


def fstab_data(original, uuid):
    return (original.rstrip(b"\n") + b"\n\n# ArchCrafted managed Snapper storage\n" +
            f"UUID={uuid} /.snapshots btrfs defaults,subvol=/@snapshots 0 0\n".encode("ascii"))


def hook_text(phase):
    require(phase in ("PreTransaction", "PostTransaction"), "Invalid hook phase")
    abort = "AbortOnFail\n" if phase == "PreTransaction" else ""
    backup_phase = "pre" if phase == "PreTransaction" else "post"
    return (
        "[Trigger]\nOperation = Install\nOperation = Upgrade\nOperation = Remove\n"
        "Type = Package\nTarget = *\n\n[Action]\n"
        f"Description = ArchCrafted: copy EFI files before {phase.lower()} snapshot\n"
        f"When = {phase}\nDepends = rsync\n{abort}"
        f"Exec = /usr/bin/python3 -I -B /usr/local/libexec/archcrafted-boot-backup.py --phase {backup_phase}\n"
    )


def trusted_directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
            f"Unsafe directory: {path}")


def require_no_existing():
    for path in (SNAPSHOTS, BACKUP, PRE, POST, HELPER, INCOMPLETE,
                 HOOKS / "05-snap-pac-pre.hook", HOOKS / "zz-snap-pac-post.hook"):
        require(not exists(path), f"Existing or incomplete setup: {path}; inspect manually")
    for path in (Path("/etc/snapper/configs"), Path("/var/backups"),
                 HELPER.parent, HOOKS):
        if exists(path):
            trusted_directory(path)
    if Path("/etc/snapper/configs").is_dir():
        require(not any(Path("/etc/snapper/configs").iterdir()),
                "Existing Snapper configurations; inspect manually")
    if exists(Path("/etc/snap-pac.ini")):
        BOOT_BACKUP.require_regular(Path("/etc/snap-pac.ini"))
        # The packaged example is commented. Empty headings are harmless;
        # refuse real settings rather than silently override them.
        config = configparser.ConfigParser(interpolation=None)
        config.read_string(Path("/etc/snap-pac.ini").read_text())
        require(not config.defaults() and not any(config[section] for section in config.sections()),
                "Existing active snap-pac configuration; inspect manually")
    require(not exists(Path("/var/lib/pacman/db.lck")), "Pacman database is locked")


def missing_packages():
    result = []
    for package in PACKAGES:
        proc = subprocess.run(["/usr/bin/pacman", "-Q", "--", package],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              env=BOOT_BACKUP.ENV, check=False)
        if proc.returncode:
            result.append(package)
    return result


def check():
    require(Path("/etc/arch-release").is_file(), "Run on Arch Linux")
    BOOT_BACKUP.require_regular(FSTAB)
    require_no_existing()
    root = BOOT_BACKUP.mount_info("/")
    boot = BOOT_BACKUP.mount_info("/boot")
    database = BOOT_BACKUP.mount_info("/var/lib/pacman", exact=False)
    entries = json.loads(run("findmnt", "--fstab", "--json", "--list", "--evaluate",
                             "--output", "TARGET,SOURCE,FSTYPE,OPTIONS"))["filesystems"]
    validate_layout(root, boot, database, entries, Path("/proc/cmdline").read_text())
    device = Path(root["source"].split("[", 1)[0])
    require(stat.S_ISBLK(device.stat().st_mode), "Expected Btrfs block device")
    for entry, actual in ((fstab_entry(entries, "/"), device),
                          (fstab_entry(entries, "/boot"), Path(boot["source"]))):
        require(Path(entry["source"].split("[", 1)[0]).resolve() == actual.resolve(), "fstab and live device differ")
    require(re.search(r"Total devices\s+1\b", run("btrfs", "filesystem", "show", "--raw", "/")),
            "Only a single-device Btrfs filesystem is supported")
    subvolumes = run("btrfs", "subvolume", "list", "/")
    require(not re.search(r"\bpath @snapshots(?:/|$)", subvolumes, re.MULTILINE),
            "Existing top-level @snapshots; inspect manually")
    for line in run("swapon", "--show", "--raw", "--noheadings", "--output", "NAME,TYPE").splitlines():
        source, kind = line.rsplit(maxsplit=1)
        if kind == "file":
            require(BOOT_BACKUP.mount_info(source, exact=False)["target"] != "/",
                    "Active swapfile inside root subvolume")
    require(shutil.disk_usage("/").free >= 4 * 1024**3, "Less than 4 GiB available")
    BOOT_BACKUP.check_nested_mounts()
    require(Path("/boot/EFI").is_dir() and Path("/boot/loader").is_dir(),
            "Expected systemd-boot on /boot")
    run("bootctl", "--esp-path=/boot", "is-installed")
    # Check the actual boot entry as root, even if /boot has fmask=0177.
    run("bootctl", "--esp-path=/boot", "--no-pager", "list", capture=False)
    hook_dirs = run("pacman-conf", "HookDir").splitlines()
    require(not any(x.rstrip("/") not in (str(HOOKS), "/usr/share/libalpm/hooks") for x in hook_dirs if x),
            "Unexpected custom Pacman hook directories")
    run("findmnt", "--verify", "--tab-file", FSTAB, capture=False)
    print(f"PASS: root @ on {device}, EFI UUID {boot['uuid']}; layout supported.")
    return root, boot, device


def check_package_hooks():
    for name in ("05-snap-pac-pre.hook", "zz-snap-pac-post.hook"):
        path = Path("/usr/share/libalpm/hooks") / name
        BOOT_BACKUP.require_regular(path)
        data = path.read_text()
        expected = "PreTransaction" if name.startswith("05") else "PostTransaction"
        require(re.search(r"^When\s*=\s*" + expected + r"\s*$", data, re.MULTILINE),
                f"Unreviewed snap-pac hook: {path}")
        if name.startswith("05"):
            require(re.search(r"^AbortOnFail\s*$", data, re.MULTILINE),
                    "snap-pac pre-hook must abort on snapshot failure")


def new_file(path, data, mode=0o644):
    # Refuse to overwrite an existing path (including a dangling symlink).
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def publish_fstab(original, candidate):
    require(FSTAB.read_bytes() == original, "fstab changed during setup")
    info = FSTAB.stat()
    with tempfile.NamedTemporaryFile(dir=FSTAB.parent, prefix=".fstab-archcrafted-", delete=False) as handle:
        temporary = Path(handle.name)
        os.fchmod(handle.fileno(), stat.S_IMODE(info.st_mode))
        os.fchown(handle.fileno(), info.st_uid, info.st_gid)
        handle.write(candidate)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        run("findmnt", "--verify", "--tab-file", temporary, capture=False)
        require(FSTAB.read_bytes() == original, "fstab changed during setup")
        os.replace(temporary, FSTAB)
    finally:
        temporary.unlink(missing_ok=True)


def apply(root, boot, device):
    check_package_hooks()
    original = FSTAB.read_bytes()
    candidate = fstab_data(original, root["uuid"])
    print("Adding sibling @snapshots and one fstab entry. No partition or bootloader changes.")
    print("Creating protected boot copies and enabling only the Snapper cleanup timer.")
    require(input("Confirmed independent backup and no concurrent package manager? Type YES: ") == "YES",
            "Setup declined")
    require_no_existing()
    require(FSTAB.read_bytes() == original, "fstab changed during confirmation")
    # Record old fstab before any edits. Preserve partial state for manual
    # inspection if anything fails; never remove a filesystem automatically.
    Path("/var/backups").mkdir(mode=0o755, exist_ok=True)
    trusted_directory(Path("/var/backups"))
    recovery = Path(tempfile.mkdtemp(prefix="archcrafted-snapshots-", dir="/var/backups"))
    new_file(recovery / "fstab.before", original, 0o600)
    new_file(INCOMPLETE, (str(recovery) + "\n").encode(), 0o600)
    print(f"Recovery record: {recovery}", flush=True)
    top = Path(tempfile.mkdtemp(prefix="archcrafted-btrfs-", dir="/run"))
    mounted = False
    try:
        run("mount", "-t", "btrfs", "-o", "subvolid=5", device, top, capture=False)
        mounted = True
        require(BOOT_BACKUP.mount_info(top)["fsroot"] == "/", "Top-level Btrfs mount not verified")
        require(not exists(top / "@snapshots"), "Top-level snapshot path already exists")
        require(not exists(top / "@" / ".snapshots"), "Nested snapshot path already exists")
        run("snapper", "-c", "root", "create-config", "/", capture=False)
        run("snapper", "-c", "root", "set-config", "TIMELINE_CREATE=no", "TIMELINE_CLEANUP=no",
            "NUMBER_CLEANUP=yes", "NUMBER_LIMIT=20", "NUMBER_LIMIT_IMPORTANT=10",
            "EMPTY_PRE_POST_CLEANUP=yes", capture=False)
        nested = top / "@" / ".snapshots"
        require(nested.is_dir() and not nested.is_symlink() and not any(nested.iterdir()),
                "New Snapper storage is not empty; inspect manually")
        # Snapper made this nested subvolume moments ago, and it is empty.
        # Use the documented sibling layout rather than deleting anything
        # from a pre-existing user configuration.
        run("btrfs", "subvolume", "show", SNAPSHOTS)
        run("btrfs", "subvolume", "create", top / "@snapshots", capture=False)
        run("btrfs", "subvolume", "delete", SNAPSHOTS, capture=False)
        SNAPSHOTS.mkdir(mode=0o750)
        run("mount", "-t", "btrfs", "-o", "subvol=/@snapshots", device, SNAPSHOTS, capture=False)
        snapshot_mount = BOOT_BACKUP.mount_info(SNAPSHOTS)
        require(snapshot_mount["fsroot"] == "/@snapshots" and snapshot_mount["uuid"] == root["uuid"],
                "New snapshot mount did not verify")
        SNAPSHOTS.chmod(0o750)
        publish_fstab(original, candidate)
        run("systemctl", "daemon-reload", capture=False)

        BACKUP.mkdir(mode=0o700)
        (BACKUP / "boot").mkdir(mode=0o700)
        new_file(BACKUP / "expected-uuid", (boot["uuid"] + "\n").encode("ascii"), 0o600)
        HELPER.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        trusted_directory(HELPER.parent)
        HOOKS.mkdir(mode=0o755, parents=True, exist_ok=True)
        trusted_directory(HOOKS)
        new_file(HELPER, (HERE / "archcrafted-boot-backup.py").read_bytes(), 0o755)
        run("python3", "-I", "-B", HELPER, "--phase", "baseline", capture=False)
        new_file(PRE, hook_text("PreTransaction").encode())
        new_file(POST, hook_text("PostTransaction").encode())
        run("snapper", "-c", "root", "create", "--description",
            "ArchCrafted initial verified boot backup", "--cleanup-algorithm", "number", capture=False)
        run("systemctl", "enable", "--now", "snapper-cleanup.timer", capture=False)
        # Snapper's interactive table needs TERM. The privileged subprocess
        # environment deliberately omits it; CSV is non-interactive.
        run("snapper", "--csvout", "-c", "root", "list", capture=False)
    finally:
        if mounted:
            run("umount", top, capture=False)
        top.rmdir()
    INCOMPLETE.unlink()
    print("Snapper setup complete. Native snapshot and recovery acceptance still required.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="read-only preflight (default)")
    mode.add_argument("--apply", action="store_true", help="explicit one-time setup")
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Run with sudo /usr/bin/python3 -I -B")
    if args.apply and not sys.stdin.isatty():
        parser.error("Apply only from an interactive terminal")
    os.umask(0o022)
    try:
        root, boot, device = check()
        missing = missing_packages()
        if missing:
            print("Required packages not installed:", " ".join(missing))
            print("After a successful full ArchCrafted upgrade, install them without refreshing databases.")
            if args.apply:
                raise ValueError("Install missing packages before applying setup")
        else:
            check_package_hooks()
            print("PASS: reviewed snap-pac hook names, phases and pre-snapshot abort guard.")
        if args.apply:
            apply(root, boot, device)
        else:
            print("Check only: no system files, services, mounts or packages changed.")
    except (OSError, ValueError, KeyError, configparser.Error, subprocess.SubprocessError, EOFError, KeyboardInterrupt) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if exists(INCOMPLETE):
            print("Setup incomplete. Do not rerun, reboot, or start package transactions until inspected.",
                  file=sys.stderr)
            print(f"See {INCOMPLETE} for the recovery record.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
