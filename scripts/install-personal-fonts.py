#!/usr/bin/env python3
"""Install a reviewed Maple Mono NF archive for this user, never as root."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


VERSION = '7.9'
URL = f'https://github.com/subframe7536/maple-font/releases/download/v{VERSION}/MapleMono-NF.zip'
SHA256 = '59098b87c895d871635d37680e88000ae2b2b25b55428195b228ec589e35fb89'
DEST = f'.local/share/fonts/arch-desktop-maple-mono-nf-{VERSION}'
FAMILY = 'Maple Mono NF'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def extract_fonts(archive, stage):
    if digest(archive) != SHA256:
        raise ValueError('Maple archive SHA-256 mismatch; no fonts installed.')
    fonts = []
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            name = Path(member.filename).name
            if member.is_dir():
                continue
            if not name.lower().endswith('.ttf') and name.lower() not in ('ofl.txt', 'license.txt', 'license', 'license.md'):
                continue
            # Never extract archive-controlled paths; never replace duplicates.
            if member.file_size > 20 * 1024 * 1024:
                raise ValueError('Unexpectedly large font archive member.')
            target = stage / name
            with bundle.open(member) as src, target.open('xb') as dst:
                shutil.copyfileobj(src, dst)
            if name.lower().endswith('.ttf'):
                family = subprocess.check_output(['fc-scan', '--format=%{family}', str(target)], text=True)
                if FAMILY not in family.split(','):
                    raise ValueError(f'Unexpected font family: {family}')
                fonts.append(target)
    if not fonts:
        raise ValueError('No Maple Mono NF fonts in archive.')


def install(home, archive=None):
    from desktop_prompt import safe_path
    destination = safe_path(home, DEST)
    if destination.exists():
        if not destination.is_dir() or not any(destination.glob('*.ttf')):
            raise ValueError(f'Unexpected existing font directory: {destination}')
        # Do not overwrite local font files on a rerun.
        print(f'Using existing font directory: {destination}')
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.maple-', dir=destination.parent) as tmp:
            work = Path(tmp)
            if archive is None:
                archive = work / 'MapleMono-NF.zip'
                subprocess.run(['curl', '--fail', '--location', '--proto', '=https',
                                '--retry', '2', '--connect-timeout', '15', '--max-time', '180',
                                '--output', str(archive), URL], check=True)
            stage = work / 'fonts'
            stage.mkdir()
            extract_fonts(archive, stage)
            stage.rename(destination)
            print(f'Installed Maple Mono NF {VERSION}: {destination}')
    subprocess.run(['fc-cache', '-f', str(destination)], check=True)
    names = subprocess.check_output(['fc-list', '--format=%{family}\n', FAMILY], text=True)
    if not any(FAMILY in row.split(',') for row in names.splitlines()):
        raise ValueError('Fontconfig does not list Maple Mono NF; check local font paths.')


def main():
    if os.getuid() == 0:
        print('Run as your normal user, not sudo.', file=sys.stderr)
        return 1
    if len(sys.argv) > 2:
        print(f'Usage: {sys.argv[0]} [reviewed MapleMono-NF.zip]', file=sys.stderr)
        return 2
    if os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share')) != str(Path.home() / '.local/share'):
        print('Standard XDG_DATA_HOME required.', file=sys.stderr)
        return 1
    try:
        install(Path.home(), Path(sys.argv[1]) if len(sys.argv) == 2 else None)
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print(f'Font installation failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
