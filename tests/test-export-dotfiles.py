#!/usr/bin/env python3
"""Offline tests for the archive exporter: no live desktop or GitHub required."""
import importlib.util
import io
from pathlib import Path
from unittest import mock
import stat
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('export_dotfiles', ROOT / 'scripts/export-dotfiles.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ExportTests(unittest.TestCase):
    def fixture(self, *, missing=None, symlink=None):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.comment = b'1' * 40
            for name in module.FILES:
                if name == missing:
                    continue
                if name == symlink:
                    entry = zipfile.ZipInfo(name)
                    entry.create_system = 3
                    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                    archive.writestr(entry, '/private/file')
                else:
                    entry = zipfile.ZipInfo(name)
                    entry.create_system = 3
                    entry.external_attr = (stat.S_IFREG | 0o644) << 16
                    archive.writestr(entry, (ROOT / name).read_bytes())
            archive.writestr('profiles/personal/XCompose.local', 'private fixture')
            archive.writestr('dotfiles/hypr/.config/hypr/noctalia.lua', 'generated fixture')
        return zipfile.ZipFile(data)

    def test_exact_allowlist(self):
        with tempfile.TemporaryDirectory() as directory, self.fixture() as archive:
            output = Path(directory) / 'draft'
            self.assertEqual(module.export(archive, output), '1' * 40)
            expected = set(module.FILES.values()) | {'README.md', 'SOURCE-COMMIT'}
            self.assertEqual({str(p.relative_to(output)) for p in output.rglob('*') if p.is_file()}, expected)
            for src, dest in module.FILES.items():
                self.assertEqual((output / dest).read_bytes(), (ROOT / src).read_bytes())
            self.assertFalse((output / 'stow/noctalia').exists())
            with self.assertRaises(FileExistsError):
                module.export(archive, output)
            self.assertEqual((output / 'SOURCE-COMMIT').read_text(), '1' * 40 + '\n')

    def test_stage_uses_same_static_inputs_and_private_modes(self):
        stage = module.stage_profile(ROOT)
        self.addCleanup(module.shutil.rmtree, stage)
        self.assertEqual(stat.S_IMODE(stage.stat().st_mode), 0o700)
        self.assertEqual({str(p.relative_to(stage)) for p in stage.rglob('*') if p.is_file()},
                         set(module.STAGE_FILES.values()))
        for src, dest in module.STAGE_FILES.items():
            self.assertEqual((stage / dest).read_bytes(), (ROOT / src).read_bytes())
            self.assertEqual(stat.S_IMODE((stage / dest).stat().st_mode), 0o600)
        self.assertEqual(set(module.HYPR_STAGE.values()),
                         {name.removeprefix('.config/') for name in module.HYPR_FILES})
        self.assertFalse((stage / 'hypr/noctalia.lua').exists())
        self.assertFalse((stage / 'hypr/local.lua').exists())

    def test_stage_failure_removes_temporary_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stage = root / 'staged'
            stage.mkdir()
            with mock.patch.object(module.tempfile, 'mkdtemp', return_value=str(stage)):
                with self.assertRaises(ValueError):
                    module.stage_profile(root)
            self.assertFalse(stage.exists())

    def test_invalid_inputs_do_not_create_output(self):
        name = next(iter(module.FILES))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'draft'
            with self.fixture(missing=name) as archive, self.assertRaises(KeyError):
                module.export(archive, output)
            self.assertFalse(output.exists())
            with self.fixture(symlink=name) as archive, self.assertRaises(ValueError):
                module.export(archive, output)
            self.assertFalse(output.exists())
            with self.fixture() as archive, self.assertRaises(ValueError):
                archive.comment = b''
                module.export(archive, output)
            self.assertFalse(output.exists())

    def test_existing_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory() as directory, self.fixture() as archive:
            target = Path(directory) / 'real'
            target.mkdir()
            output = Path(directory) / 'draft'
            output.symlink_to(target, target_is_directory=True)
            with self.assertRaises(FileExistsError):
                module.export(archive, output)
            self.assertEqual(list(target.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
