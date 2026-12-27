#!/usr/bin/env python3
"""Install the pinned Bibata XCursor release without executing archive content."""
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile


VERSION = '2.0.7'
THEME = 'Bibata-Modern-Classic'
URL = f'https://github.com/ful1e5/Bibata_Cursor/releases/download/v{VERSION}/{THEME}.tar.xz'
SHA256 = '7d3495864e5bbef02f5e77de760b2905903b63c71495a78ef6306d19a3b556d8'
DEST = f'.local/share/icons/{THEME}'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def extract(archive, stage):
    if digest(archive) != SHA256:
        raise ValueError('Bibata archive SHA-256 mismatch.')
    with tarfile.open(archive, 'r:xz') as bundle:
        members = {}
        total = 0
        for member in bundle:
            path = PurePosixPath(member.name)
            parts = path.parts
            if (path.is_absolute() or '..' in parts or not parts or parts[0] != THEME
                    or path in members):
                raise ValueError('Unsafe or duplicate archive path.')
            allowed_dir = parts in ((THEME,), (THEME, 'cursors'))
            allowed_metadata = len(parts) == 2 and parts[1] in ('cursor.theme', 'index.theme')
            allowed_cursor = len(parts) == 3 and parts[1] == 'cursors'
            if not ((allowed_dir and member.isdir()) or (allowed_metadata and member.isfile())
                    or (allowed_cursor and (member.isfile() or member.issym()))):
                raise ValueError('Unexpected archive member.')
            total += member.size
            if len(members) >= 512 or member.size > 16 * 1024 * 1024 or total > 64 * 1024 * 1024:
                raise ValueError('Unexpected archive size.')
            members[path] = member
        for name in ('index.theme', 'cursor.theme', 'cursors/left_ptr'):
            if PurePosixPath(THEME, name) not in members:
                raise ValueError('Required theme member missing.')
        for path, member in members.items():
            if member.issym():
                link = PurePosixPath(member.linkname)
                target = members.get(path.parent / link)
                if len(link.parts) != 1 or link.is_absolute() or link.name in ('', '.', '..') or not target or not target.isfile():
                    raise ValueError('Unsafe cursor symbolic link.')
        (stage / 'cursors').mkdir()
        # Write regular files first, and only create reviewed relative aliases afterwards.
        for path, member in members.items():
            if member.isfile():
                out = stage.joinpath(*path.parts[1:])
                with bundle.extractfile(member) as src, out.open('xb') as dst:
                    if path.parent.name == 'cursors':
                        magic = src.read(4)
                        if magic != b'Xcur':
                            raise ValueError('Invalid XCursor file.')
                        dst.write(magic)
                    shutil.copyfileobj(src, dst)
        for path, member in members.items():
            if member.issym():
                stage.joinpath(*path.parts[1:]).symlink_to(member.linkname)


def inventory(directory):
    """Compare an existing theme without following any symbolic links."""
    result = {}
    for path in directory.rglob('*'):
        key = path.relative_to(directory).as_posix()
        if path.is_symlink():
            result[key] = ('link', os.readlink(path))
        elif path.is_file():
            result[key] = ('file', digest(path))
        elif path.is_dir():
            result[key] = ('dir', None)
        else:
            raise ValueError('Unexpected existing theme entry.')
    return result


def install(home, archive=None):
    from desktop_prompt import safe_path
    destination = safe_path(home, DEST)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.bibata-', dir=destination.parent) as tmp:
        work = Path(tmp)
        if archive is None:
            archive = work / f'{THEME}.tar.xz'
            subprocess.run(['curl', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                            '--retry', '2', '--connect-timeout', '15', '--max-time', '180',
                            '--output', str(archive), URL], check=True)
        stage = work / THEME
        stage.mkdir()
        extract(archive, stage)
        if destination.exists():
            if not destination.is_dir() or inventory(destination) != inventory(stage):
                raise ValueError(f'Existing cursor theme differs; back it up and review: {destination}')
            print(f'Verified existing cursor theme: {destination}')
        else:
            stage.rename(destination)
            print(f'Installed {THEME} ({VERSION} archive): {destination}')


def main():
    if os.getuid() == 0:
        print('Run as your normal user, not sudo.', file=sys.stderr)
        return 1
    if len(sys.argv) > 2:
        print(f'Usage: {sys.argv[0]} [reviewed cursor archive]', file=sys.stderr)
        return 2
    home = Path.home()
    if os.environ.get('XDG_DATA_HOME', str(home / '.local/share')) != str(home / '.local/share'):
        print('Standard XDG_DATA_HOME required.', file=sys.stderr)
        return 1
    try:
        install(home, Path(sys.argv[1]) if len(sys.argv) == 2 else None)
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as exc:
        print(f'Cursor installation failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
