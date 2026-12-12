#!/usr/bin/env python3
"""Provision first-login appearance on a fresh personal install, before plugins.

Run only with explicit administrator authority in the trusted installer checkout.
No login authentication or greetd service changes. Seed Sync only once.
"""
import importlib.util
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fonts = load('install-personal-fonts')
cursor = load('install-personal-cursor')
FONT_DIR = Path('/usr/local/share/fonts') / Path(fonts.DEST).name
CURSOR_DIR = Path('/usr/local/share/icons') / cursor.THEME
WALL_DIR = Path('/usr/local/share/arch-desktop/greeter')
CONFIG = Path('/var/lib/noctalia-greeter/greeter.toml')
SYNC = CONFIG.with_name('sync.toml')


def checked_path(path):
    """Refuse symlinks anywhere in the destination path."""
    for part in (*reversed(path.parents), path):
        if part.is_symlink():
            raise ValueError(f'Symlinked path: {part}')
    return path


def check_config(path, desired):
    checked_path(path)
    if path.exists():
        if not path.is_file():
            raise ValueError(f'Not a regular config: {path}')
        data = tomllib.loads(path.read_text())
        if data and data != tomllib.loads(desired):
            raise ValueError(f'Existing greeter preferences differ; preserve and review: {path}')


def split_seed(template):
    """Seed mutable appearance and mirror the static corner radius for first login."""
    data = tomllib.loads(template)
    appearance = data['appearance']
    prefix, remainder = template.split('[appearance.palette]\n', 1)
    appearance_tables, suffix = remainder.split('\n[cursor]\n', 1)
    mode_line = f'theme_mode = "{appearance["theme_mode"]}"\n'
    if mode_line not in prefix:
        raise ValueError('Missing seed theme mode.')
    static = prefix.replace(mode_line, '', 1) + '[cursor]\n' + suffix
    # The template has one comment immediately before the palette table.
    static = static.replace('# Initial Nord Dark colors; deployed to sync.toml, not greeter.toml.\n', '')
    # Mirror the corner radius in both files, including before the first Shell sync.
    radius_line = f'corner_radius_scale = {appearance["corner_radius_scale"]}\n'
    sync = '[appearance]\n' + mode_line + radius_line + '\n[appearance.palette]\n' + appearance_tables + '\n'
    expected = dict(data)
    expected['appearance'] = dict(appearance)
    mutable = {k: expected['appearance'].pop(k) for k in ('theme_mode', 'palette', 'wallpaper')}
    mutable['corner_radius_scale'] = appearance['corner_radius_scale']
    if tomllib.loads(static) != expected or tomllib.loads(sync) != {'appearance': mutable}:
        raise ValueError('Greeter seed split failed.')
    return static, sync


def sync_seed(path, seed):
    """Keep existing Sync bytes; seed only if no appearance has been saved."""
    checked_path(path)
    if path.exists() and not path.is_file():
        raise ValueError(f'Not a regular Sync file: {path}')
    old = path.read_text() if path.exists() else ''
    data = tomllib.loads(old)
    if 'appearance' in data:
        return None
    desired = old.rstrip() + '\n\n' + seed if old else seed
    expected = dict(data, **tomllib.loads(seed))
    if tomllib.loads(desired) != expected:
        raise ValueError('Sync seed merge failed.')
    return desired


def validate_wallpaper(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Tracked wallpapers/nord/astronaut.png required.')
    with path.open('rb') as stream:
        if stream.read(8) != b'\x89PNG\r\n\x1a\n':
            raise ValueError('Default wallpaper must be PNG.')


def scheme_wallpaper_sources(template, source):
    """Map static theme paths to tracked images; reject traversal and symlinks."""
    mapping = tomllib.loads(template)['appearance']['scheme_wallpapers']
    if not mapping:
        raise ValueError('No scheme wallpapers configured.')
    result = {}
    for scheme, target in mapping.items():
        if scheme == 'Synced' or not isinstance(target, str):
            raise ValueError(f'Invalid scheme mapping: {scheme}')
        relative = Path(target).relative_to(WALL_DIR)
        if not relative.parts or '..' in relative.parts or relative == Path('default.png'):
            raise ValueError(f'Unsafe scheme wallpaper: {target}')
        image = checked_path(source / relative)
        if not image.is_file() or image.stat().st_size == 0:
            raise ValueError(f'Missing scheme wallpaper: {image}')
        with image.open('rb') as stream:
            magic = stream.read(8)
        if not ((image.suffix.lower() == '.png' and magic == b'\x89PNG\r\n\x1a\n') or
                (image.suffix.lower() in ('.jpg', '.jpeg') and magic.startswith(b'\xff\xd8\xff'))):
            raise ValueError(f'Unsupported or invalid wallpaper: {image}')
        result[relative] = image
    return result


def download(url, path):
    subprocess.run(['curl', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                    '--retry', '2', '--connect-timeout', '15', '--max-time', '180',
                    '--output', str(path), url], check=True)


def check_tree(stage, destination):
    checked_path(destination)
    if destination.exists() and (not destination.is_dir() or
                                 cursor.inventory(destination) != cursor.inventory(stage)):
        raise ValueError(f'Existing system assets differ; refusing to overwrite: {destination}')


def check_system_path(destination):
    checked_path(destination)
    for parent in (*reversed(destination.parents), destination):
        if parent.exists() and (not parent.is_dir() or
                                parent.stat().st_uid != 0 or
                                parent.stat().st_mode & 0o022):
            raise ValueError(f'Unsafe system asset directory: {parent}')
    if destination.exists():
        for entry in destination.rglob('*'):
            info = entry.lstat()
            if info.st_uid != 0 or (not entry.is_symlink() and info.st_mode & 0o022):
                raise ValueError(f'Unsafe existing system asset: {entry}')


def publish_tree(stage, destination):
    check_tree(stage, destination)
    if destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    with tempfile.TemporaryDirectory(prefix='.greeter-assets-', dir=destination.parent) as tmp:
        target = Path(tmp) / destination.name
        shutil.copytree(stage, target, symlinks=True)
        for entry in (target, *target.rglob('*')):
            if not entry.is_symlink():
                entry.chmod(0o755 if entry.is_dir() else 0o644)
        target.rename(destination)


def publish_config(path, desired, uid, gid):
    check_config(path, desired)
    if path.exists() and tomllib.loads(path.read_text()) == tomllib.loads(desired):
        return
    write_config(path, desired, uid, gid)


def write_config(path, desired, uid, gid):
    checked_path(path)
    if not path.parent.is_dir():
        raise ValueError('Greeter state not initialized by --setup-system.')
    fd, name = tempfile.mkstemp(prefix='.greeter-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(desired)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o644)
            os.fchown(stream.fileno(), uid, gid)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def main():
    if os.geteuid() != 0 or len(sys.argv) != 1:
        print('Run only through the fresh personal installer as root.', file=sys.stderr)
        return 1
    # The full installer uses umask 077; greeter assets must be readable by
    # a different user, including newly created parent directories.
    os.umask(0o022)
    try:
        # Never touch a live login manager. The existing workflow is fresh-TTY-only.
        status = subprocess.run(['systemctl', 'is-active', 'greetd.service'], capture_output=True, text=True)
        if status.stdout.strip() != 'inactive':
            raise ValueError('greetd must be inactive.')
        greeter = pwd.getpwnam('greeter')
        template = (ROOT / 'profiles/personal/greeter/greeter.toml').read_text()
        desired, seed = split_seed(template)
        check_config(CONFIG, desired)
        sync_seed(SYNC, seed)  # preflight before publishing assets
        for destination in (FONT_DIR, CURSOR_DIR, WALL_DIR):
            check_system_path(destination)
        wallpaper = ROOT / 'wallpapers/nord/astronaut.png'
        validate_wallpaper(wallpaper)
        scheme_images = scheme_wallpaper_sources(template, ROOT / "wallpapers")
        with tempfile.TemporaryDirectory(prefix='arch-desktop-greeter-') as tmp:
            work = Path(tmp)
            f, c, w = (work / item for item in ('fonts', 'cursor', 'wallpaper'))
            for directory in (f, c, w):
                directory.mkdir()
            download(fonts.URL, work / 'fonts.zip')
            fonts.extract_fonts(work / 'fonts.zip', f)
            download(cursor.URL, work / 'cursor.tar.xz')
            cursor.extract(work / 'cursor.tar.xz', c)
            shutil.copyfile(wallpaper, w / 'default.png')
            for relative, image in scheme_images.items():
                target = w / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(image, target)
            trees = ((f, FONT_DIR), (c, CURSOR_DIR), (w, WALL_DIR))
            for stage, destination in trees:
                check_tree(stage, destination)
            for stage, destination in trees:
                publish_tree(stage, destination)
        subprocess.run(['fc-cache', '-f', str(FONT_DIR)], check=True)
        family = subprocess.check_output(['runuser', '-u', 'greeter', '--', 'fc-match',
                                          '-f', '%{family}', fonts.FAMILY], text=True)
        if fonts.FAMILY not in family.split(','):
            raise ValueError(f'Greeter font unavailable: {family}')
        for asset in (CURSOR_DIR / 'cursors/left_ptr', WALL_DIR / 'default.png',
                      *(WALL_DIR / relative for relative in scheme_images)):
            subprocess.run(['runuser', '-u', 'greeter', '--', 'test', '-r', str(asset)], check=True)
        # Config last: do not reference missing or inaccessible assets on failure.
        initial = sync_seed(SYNC, seed)
        if initial is not None:
            write_config(SYNC, initial, greeter.pw_uid, greeter.pw_gid)
        publish_config(CONFIG, desired, greeter.pw_uid, greeter.pw_gid)
        print('Personal greeter provisioned; existing Sync appearance preserved.')
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f'Greeter provisioning failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
