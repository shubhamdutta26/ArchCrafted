#!/usr/bin/env python3
"""Validate the reviewed base LazyVim lock and verify actual Git checkouts.

No Neovim execution, network access, or package changes.
"""
import json
from pathlib import Path
import re
import subprocess
import sys


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate lock key: {key!r}")
        result[key] = value
    return result


def read_lock(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 512 * 1024:
        raise ValueError(f"Missing, unsafe or oversized lockfile: {path}")
    lock = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(lock, dict) or not 2 <= len(lock) <= 512:
        raise ValueError("Expected a nonempty plugin lock object")
    if not {"lazy.nvim", "LazyVim"} <= lock.keys():
        raise ValueError("Lock must contain lazy.nvim and LazyVim")
    for name, entry in lock.items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise ValueError(f"Unsafe plugin name: {name!r}")
        if not isinstance(entry, dict) or set(entry) != {"branch", "commit"}:
            raise ValueError(f"Invalid lock entry: {name}")
        branch, commit = entry["branch"], entry["commit"]
        if not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch):
            raise ValueError(f"Invalid branch: {name}")
        if subprocess.run(["git", "check-ref-format", f"refs/heads/{branch}"],
                          capture_output=True, check=False).returncode:
            raise ValueError(f"Invalid Git branch: {name}")
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError(f"Invalid commit: {name}")
    return lock


def git_text(directory, *args):
    return subprocess.run(["git", "-C", str(directory), *args], text=True,
                          capture_output=True, check=True).stdout.strip()


def verify(lock, local_lock, root):
    if lock != read_lock(local_lock):
        raise ValueError("Local LazyVim lock differs from the reviewed lock")
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Missing or unsafe plugin directory: {root}")
    installed = {entry.name for entry in root.iterdir() if entry.is_dir() or entry.is_symlink()}
    if installed != lock.keys():
        raise ValueError(f"Plugin set mismatch: missing={sorted(lock.keys() - installed)}, "
                         f"unexpected={sorted(installed - lock.keys())}")
    for name, entry in sorted(lock.items()):
        directory = root / name
        if directory.is_symlink() or (directory / ".git").is_symlink() or not (directory / ".git").is_dir():
            raise ValueError(f"Plugin is not an ordinary Git checkout: {name}")
        if git_text(directory, "rev-parse", "--show-toplevel") != str(directory.resolve()):
            raise ValueError(f"Unexpected Git worktree: {name}")
        actual = git_text(directory, "rev-parse", "--verify", "HEAD")
        if actual != entry["commit"]:
            raise ValueError(f"Plugin commit mismatch: {name}: {actual} != {entry['commit']}")
    print(f"Verified {len(lock)} locked LazyVim plugin checkouts.")


def main(argv):
    if len(argv) not in (3, 4, 5):
        raise ValueError("Usage: lazyvim-lock.py validate LOCK | pin LOCK PLUGIN | verify LOCK LOCAL_LOCK PLUGIN_DIR")
    action = argv[1]
    lock = read_lock(argv[2])
    if action == "validate" and len(argv) == 3:
        print(f"Validated {len(lock)} LazyVim lock entries.")
    elif action == "pin" and len(argv) == 4:
        plugin = lock[argv[3]]
        print(plugin["branch"], plugin["commit"])
    elif action == "verify" and len(argv) == 5:
        verify(lock, argv[3], argv[4])
    else:
        raise ValueError("Invalid lock command or arguments")


if __name__ == "__main__":
    try:
        main(sys.argv)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f"LazyVim lock: {error}", file=sys.stderr)
        sys.exit(1)
