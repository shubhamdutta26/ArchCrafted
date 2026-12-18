#!/usr/bin/env python3
"""Authenticate Strata manifests, enforce the reviewed release lock and extract safely."""
import argparse
import gzip
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

# Retain the existing embedded trust anchor. Rotation is an
# explicit code + lock review, never an automatic download of a new key.
KEY = bytes.fromhex("1589903225a2dd3c1bc87125884801552b07fd0a09855cfdbde3b84601cebf3c")
REPOSITORY = "lgse/strata"
TARGET = "x86_64-unknown-linux-gnu"
TARGETS = {TARGET, "aarch64-unknown-linux-gnu"}
SUFFIX = "-" + TARGET + ".tar.gz"
FILES = ("strata", "io.github.lgse.Strata.desktop", "io.github.lgse.Strata.svg",
         "io.github.lgse.Strata.FileManager1.service", "SOURCE_COMMIT")
MAX_ARCHIVE = 128 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
MAX_MEMBERS = 2048
TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
LOCK = pathlib.Path(__file__).resolve().parents[1] / "sources/strata-release.json"


def hex_match(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def regular_bytes(path, maximum):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("missing, unsafe or oversized metadata")
    with path.open("rb") as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("oversized metadata")
    return data


def unique_json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique)


def artifact_ok(entry, tag):
    if (not isinstance(entry, dict) or set(entry) != {"name", "target", "size", "sha256"}
            or not isinstance(entry["target"], str) or entry["target"] not in TARGETS
            or entry["name"] != f"strata-{tag[1:]}-{entry['target']}.tar.gz"
            or type(entry["size"]) is not int or not 0 < entry["size"] <= MAX_ARCHIVE
            or not hex_match(SHA256, entry["sha256"])):
        raise ValueError("invalid signed archive identity, size or hash")


def validate_lock(lock, key=KEY):
    if (not isinstance(lock, dict) or set(lock) != {
            "format", "repository", "tag", "source_commit", "manifest_sha256", "key_id", "artifact"}
            or type(lock["format"]) is not int or lock["format"] != 1
            or lock["repository"] != REPOSITORY or not hex_match(TAG, lock["tag"])
            or not hex_match(COMMIT, lock["source_commit"])
            or not hex_match(SHA256, lock["manifest_sha256"])
            or lock["key_id"] != hashlib.sha256(key).hexdigest()):
        raise ValueError("invalid reviewed Strata release lock or trusted key")
    artifact_ok(lock["artifact"], lock["tag"])
    if lock["artifact"]["target"] != TARGET:
        raise ValueError("reviewed lock must target x86_64")
    return lock


def load_lock(path=LOCK, key=KEY):
    return validate_lock(unique_json(regular_bytes(path, 8192)), key)


def signed_release(work, expected_tag, key=KEY):
    """Verify the exact raw manifest before interpreting its content."""
    if not hex_match(TAG, expected_tag):
        raise ValueError("expected an explicit stable release tag")
    manifest = regular_bytes(work / "manifest.json", 32768)
    signatures = unique_json(regular_bytes(work / "signatures.json", 8192))
    if (not isinstance(signatures, dict) or set(signatures) != {"schema", "signatures"}
            or type(signatures["schema"]) is not int or signatures["schema"] != 1
            or not isinstance(signatures["signatures"], list)
            or not 1 <= len(signatures["signatures"]) <= 8):
        raise ValueError("invalid signature envelope")
    key_id = hashlib.sha256(key).hexdigest()
    seen = set()
    trusted = None
    for entry in signatures["signatures"]:
        if (not isinstance(entry, dict) or set(entry) != {"key_id", "signature"}
                or not hex_match(SHA256, entry["key_id"])
                or not hex_match(re.compile(r"[0-9a-f]{128}\Z"), entry["signature"])
                or entry["key_id"] in seen):
            raise ValueError("invalid or duplicate signature entry")
        seen.add(entry["key_id"])
        if entry["key_id"] == key_id:
            trusted = bytes.fromhex(entry["signature"])
    if trusted is None:
        raise ValueError("missing signature from the pinned trusted key")
    # No predictable files in the download folder and no new key downloaded
    # as part of verification. The input is the original unmodified bytes.
    with tempfile.TemporaryDirectory(prefix=".strata-signature-", dir=work) as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "key.der").write_bytes(bytes.fromhex("302a300506032b6570032100") + key)
        (tmp / "signature").write_bytes(trusted)
        (tmp / "message").write_bytes(b"strata-update-manifest-v1\0" + manifest)
        subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                        "-inkey", str(tmp / "key.der"), "-sigfile", str(tmp / "signature"),
                        "-in", str(tmp / "message")], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=10)
    data = unique_json(manifest)
    if (not isinstance(data, dict) or set(data) != {"schema", "repository", "tag", "source_commit", "artifacts"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or data["repository"] != REPOSITORY or data["tag"] != expected_tag
            or not hex_match(COMMIT, data["source_commit"]) or not isinstance(data["artifacts"], list)
            or len(data["artifacts"]) != len(TARGETS)):
        raise ValueError("signed manifest identity or schema does not match requested release")
    entries = {}
    for entry in data["artifacts"]:
        artifact_ok(entry, expected_tag)
        if entry["target"] in entries:
            raise ValueError("duplicate artifact target")
        entries[entry["target"]] = entry
    if set(entries) != TARGETS:
        raise ValueError("missing expected architecture")
    return validate_lock({"format": 1, "repository": REPOSITORY, "tag": expected_tag,
                          "source_commit": data["source_commit"],
                          "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
                          "key_id": key_id, "artifact": entries[TARGET]}, key)


def require_release(work, lock, key=KEY):
    validate_lock(lock, key)
    actual = signed_release(work, lock["tag"], key)
    if actual != lock:
        raise ValueError("signed release differs from the reviewed lock; review before updating")
    return actual


def safe_member(member, top):
    name = member.name
    path = pathlib.PurePosixPath(name)
    if (not name or path.is_absolute() or ".." in path.parts or "\\" in name
            or any(ord(char) < 32 for char in name) or path.as_posix() != name
            or not path.parts or path.parts[0] != top
            or not (member.isdir() or member.isreg())):
        raise ValueError("unsafe archive member")
    return path


class BoundedArchive:
    """Cap actual decompressed bytes, including tar headers and padding."""
    def __init__(self, stream, maximum):
        self.stream = stream
        self.remaining = maximum

    def read(self, size):
        if size < 0:
            raise ValueError("unbounded archive read")
        chunk = self.stream.read(min(size, self.remaining + 1))
        self.remaining -= len(chunk)
        if self.remaining < 0:
            raise ValueError("expanded archive exceeds size limit")
        return chunk


def extract_verified(work, lock):
    """Hash the signed asset, stream only fixed files into a private stage."""
    entry = lock["artifact"]
    archive = work / entry["name"]
    output = work / "files"
    if output.exists() or output.is_symlink() or archive.is_symlink() or not archive.is_file():
        raise ValueError("unsafe archive or extraction destination")
    top = entry["name"].removesuffix(".tar.gz")
    with archive.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != entry["size"]:
            raise ValueError("archive size mismatch")
        if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
            raise ValueError("archive hash mismatch")
        stream.seek(0)
        with tempfile.TemporaryDirectory(prefix=".strata-extract-", dir=work) as temp:
            stage = pathlib.Path(temp) / "files"
            stage.mkdir(mode=0o700)
            found = set()
            names = set()
            expanded = 0
            with gzip.GzipFile(fileobj=stream, mode="rb") as decompressed, \
                    tarfile.open(fileobj=BoundedArchive(decompressed, MAX_EXPANDED), mode="r|") as tf:
                for member in tf:
                    path = safe_member(member, top)
                    expanded += member.size + 512
                    if (member.size < 0 or member.size > MAX_ARCHIVE or expanded > MAX_EXPANDED
                            or len(names) >= MAX_MEMBERS or path in names):
                        raise ValueError("duplicate or oversized archive member")
                    names.add(path)
                    if len(path.parts) != 2 or path.name not in FILES:
                        continue
                    name = path.name
                    if not member.isreg() or member.size == 0 or (name == "SOURCE_COMMIT" and member.size > 128):
                        raise ValueError("unsafe required archive member")
                    with tf.extractfile(member) as source, (stage / name).open("xb") as dest:
                        shutil.copyfileobj(source, dest, length=1024 * 1024)
                    if (stage / name).stat().st_size != member.size:
                        raise ValueError("incomplete archive member")
                    found.add(name)
            if found != set(FILES):
                raise ValueError("required archive members missing")
            if regular_bytes(stage / "SOURCE_COMMIT", 128).decode("ascii").strip() != lock["source_commit"]:
                raise ValueError("archive SOURCE_COMMIT differs from signed release")
            if output.exists() or output.is_symlink():
                raise ValueError("extraction destination appeared")
            stage.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    tag = subs.add_parser("tag", help="validate reviewed lock and print exact stable tag")
    tag.add_argument("--lock", type=pathlib.Path, default=LOCK)
    for command in ("name", "asset", "extract"):
        sub = subs.add_parser(command)
        sub.add_argument("work", type=pathlib.Path)
        sub.add_argument("--lock", type=pathlib.Path, default=LOCK)
    capture = subs.add_parser("candidate", help="verify signed metadata and print candidate lock for review")
    capture.add_argument("work", type=pathlib.Path)
    capture.add_argument("tag")
    args = parser.parse_args()
    try:
        if args.mode == "candidate":
            print(json.dumps(signed_release(args.work, args.tag), sort_keys=True, indent=2))
            return
        lock = load_lock(args.lock)
        if args.mode == "tag":
            print(lock["tag"])
            return
        require_release(args.work, lock)
        if args.mode == "name":
            print(lock["artifact"]["name"])
        elif args.mode == "asset":
            print(lock["artifact"]["name"], lock["artifact"]["size"])
        else:
            extract_verified(args.work, lock)
    except (OSError, ValueError, TypeError, KeyError, EOFError, tarfile.TarError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Strata verification failed: {exc}") from None


if __name__ == "__main__":
    main()
