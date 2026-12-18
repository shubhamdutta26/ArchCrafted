#!/usr/bin/env python3
"""Offline lock validation and actual Git checkout fixtures."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("lazyvim_lock", ROOT / "scripts/lazyvim-lock.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LockTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "reviewed.json"
        self.live = self.root / "live.json"
        self.plugins = self.root / "lazy"
        self.plugins.mkdir()
        self.lock = {}
        for name in ("lazy.nvim", "LazyVim", "example.nvim"):
            directory = self.plugins / name
            directory.mkdir()
            self.git(directory, "init", "-q", "-b", "main")
            (directory / "plugin.lua").write_text("-- fixture\n")
            self.git(directory, "add", ".")
            self.git(directory, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
            self.lock[name] = {"branch": "main", "commit": self.git(directory, "rev-parse", "HEAD")}
        self.write_locks()

    @staticmethod
    def git(directory, *args):
        return subprocess.run(["git", "-C", str(directory), *args], check=True,
                              text=True, capture_output=True).stdout.strip()

    def write_locks(self):
        self.source.write_text(json.dumps(self.lock))
        self.live.write_text(json.dumps(self.lock, indent=2))

    def verify(self):
        MODULE.verify(MODULE.read_lock(self.source), self.live, self.plugins)

    def test_exact_set_and_heads(self):
        self.verify()

    def test_missing_unexpected_and_drift(self):
        directory = self.plugins / "example.nvim"
        moved = self.root / "example"
        directory.rename(moved)
        with self.assertRaisesRegex(ValueError, "missing"):
            self.verify()
        moved.rename(directory)
        (self.plugins / "unexpected").mkdir()
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.verify()
        (self.plugins / "unexpected").rmdir()
        (directory / "plugin.lua").write_text("-- changed\n")
        self.git(directory, "add", ".")
        self.git(directory, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "changed")
        with self.assertRaisesRegex(ValueError, "commit mismatch"):
            self.verify()

    def test_local_lock_change(self):
        self.live.write_text(json.dumps({**self.lock, "example.nvim": {"branch": "main", "commit": "1" * 40}}))
        with self.assertRaisesRegex(ValueError, "differs"):
            self.verify()

    def test_invalid_names_branches_commits_and_missing_core(self):
        original = self.lock
        for invalid in (
            {},
            {key: value for key, value in original.items() if key != "lazy.nvim"},
            {**original, "../escape": original["LazyVim"]},
            {**original, "bad": {"branch": "main", "commit": "1" * 39}},
            {**original, "bad": {"branch": "-c", "commit": "1" * 40}},
            {**original, "bad": {"branch": "refs/../x", "commit": "1" * 40}},
            {**original, "bad": {"branch": "main", "commit": "1" * 40, "extra": True}},
        ):
            with self.subTest(invalid=invalid):
                self.source.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    MODULE.read_lock(self.source)

    def test_duplicate_and_symlink(self):
        entry = json.dumps(self.lock["lazy.nvim"])
        self.source.write_text('{"lazy.nvim":' + entry + ',"lazy.nvim":' + entry + '}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            MODULE.read_lock(self.source)
        self.source.unlink()
        self.source.symlink_to(self.live)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            MODULE.read_lock(self.source)

    def test_symlink_plugin_checkout(self):
        directory = self.plugins / "example.nvim"
        moved = self.root / "example"
        directory.rename(moved)
        directory.symlink_to(moved)
        with self.assertRaisesRegex(ValueError, "ordinary Git checkout"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
