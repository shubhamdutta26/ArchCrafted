#!/usr/bin/env python3
"""Capture known-good Noctalia plugin bytes and restore reviewed Git revisions."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile

from desktop_prompt import safe_path
from desktop_preferences import dump_toml

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'sources/noctalia-plugin-lock.json'
SOURCES = {name: f'https://github.com/noctalia-dev/{name}-plugins'
           for name in ('community', 'official')}
CORE = ('yuuto/arch-updater', 'noctalia/world_clock', 'kenn/keybind-cheatsheet')
OPTIONAL = ('davemhammer/tailscale', 'pozzoo/hassio')
ALLOWED = {plugin: ('official' if plugin == 'noctalia/world_clock' else 'community',
                    plugin.split('/')[1]) for plugin in CORE + OPTIONAL}
STATE = '.local/state/noctalia/plugins'
DEST = '.local/share/archcrafted/noctalia-plugins'
HEX40 = re.compile(r'[0-9a-f]{40}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
MAX_BYTES = 32 * 1024 * 1024
MAX_FILES = 2000


def git(*args, cwd=None, timeout=90):
    # No user Git hooks, credential helper, local transport, or redirection.
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null',
               GIT_TERMINAL_PROMPT='0', GIT_NO_LAZY_FETCH='1',
               GIT_ALLOW_PROTOCOL='https' if args[0] == 'fetch' else '')
    return subprocess.run(['git', '-c', 'core.hooksPath=/dev/null',
                           '-c', 'credential.helper=', '-c', 'http.followRedirects=false',
                           *args], cwd=cwd, env=env, check=True, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def shell_version():
    result = subprocess.run(['pacman', '-Q', '--', 'noctalia'], check=True,
                            capture_output=True, text=True, timeout=15).stdout.split()
    if len(result) != 2 or result[0] != 'noctalia':
        raise ValueError('Cannot determine installed Noctalia package version.')
    return result[1]


def validate_lock(data):
    if not isinstance(data, dict) or set(data) != {'format', 'noctalia_version', 'plugins'}:
        raise ValueError('Invalid plugin lock schema.')
    version, plugins = data['noctalia_version'], data['plugins']
    if (type(data['format']) is not int or data['format'] != 1
            or not isinstance(version, str) or not re.fullmatch(r'[0-9A-Za-z._+:-]+', version)
            or not isinstance(plugins, dict) or not set(CORE) <= plugins.keys() <= ALLOWED.keys()):
        raise ValueError('Invalid shell version or plugin allowlist.')
    for plugin, entry in plugins.items():
        if not isinstance(entry, dict) or set(entry) != {'revision', 'sha256', 'version', 'plugin_api'}:
            raise ValueError(f'Invalid lock entry: {plugin}')
        if (not isinstance(entry['revision'], str) or not HEX40.fullmatch(entry['revision'])
                or not isinstance(entry['sha256'], str) or not HEX64.fullmatch(entry['sha256'])
                or not isinstance(entry['version'], str)
                or not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', entry['version'])
                or type(entry['plugin_api']) is not int or entry['plugin_api'] < 1):
            raise ValueError(f'Invalid revision, digest or manifest metadata: {plugin}')
    return data


def load_lock(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError('Expected a small regular reviewed plugin lock.')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key in plugin lock.')
            result[key] = value
        return result
    return validate_lock(json.loads(path.read_text(), object_pairs_hook=unique))


def checked_name(name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or '..' in path.parts or '.' in path.parts
            or '\\' in name or any(ord(c) < 32 for c in name)
            or any(part == '.git' for part in path.parts) or path.as_posix() != name):
        raise ValueError('Unsafe plugin file name.')
    return name


def add_file(files, name, content, executable=False):
    checked_name(name)
    if name in files or len(files) >= MAX_FILES:
        raise ValueError('Duplicate or oversized plugin tree.')
    if len(content) + sum(len(value[0]) for value in files.values()) > MAX_BYTES:
        raise ValueError('Plugin tree exceeds size limit.')
    files[name] = (content, executable)


def directory_tree(root):
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Materialized plugin directory missing or unsafe.')
    files = {}
    for parent, dirs, names in os.walk(root, followlinks=False):
        for directory in dirs:
            if (Path(parent) / directory).is_symlink():
                raise ValueError('Symlinked plugin directory.')
        for name in names:
            path = Path(parent) / name
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError('Unsafe or oversized plugin file.')
            add_file(files, path.relative_to(root).as_posix(), path.read_bytes(),
                     bool(info.st_mode & 0o111))
    return files


def archive_tree(repo, revision, slug):
    if not HEX40.fullmatch(revision):
        raise ValueError('Expected an exact Git commit.')
    raw = git('archive', '--format=tar', revision, '--', slug, cwd=repo)
    if len(raw) > MAX_BYTES + 4 * 1024 * 1024:
        raise ValueError('Oversized plugin archive.')
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
        for member in archive:
            path = PurePosixPath(checked_name(member.name))
            if not path.parts or path.parts[0] != slug:
                raise ValueError('Unexpected plugin archive path.')
            if member.isdir():
                continue
            if not member.isfile() or member.size > MAX_BYTES or len(path.parts) < 2:
                raise ValueError('Plugin archive contains a nonregular or oversized file.')
            add_file(files, path.relative_to(slug).as_posix(), archive.extractfile(member).read(),
                     bool(member.mode & 0o111))
    return files


def fingerprint(files):
    # Content identity, independent of source-cache umask/file modes.
    hashes = [[name, hashlib.sha256(files[name][0]).hexdigest()] for name in sorted(files)]
    return hashlib.sha256(json.dumps(hashes, separators=(',', ':')).encode()).hexdigest()


def manifest(files, plugin):
    data = tomllib.loads(files['plugin.toml'][0].decode())
    if (data.get('id') != plugin or not isinstance(data.get('name'), str)
            or not isinstance(data.get('version'), str)
            or type(data.get('plugin_api')) is not int or data['plugin_api'] < 1):
        raise ValueError(f'Unexpected plugin manifest: {plugin}')
    return data


def cache_repo(home, source):
    # Noctalia owns the cache; read only. Accept the two known repo layouts,
    # never walk unrelated Git repositories or read plugin data/settings.
    for suffix in ('', '/repo'):
        path = safe_path(home, f'{STATE}/sources/{source}{suffix}')
        if not path.is_dir():
            continue
        try:
            gitdir = Path(git('rev-parse', '--absolute-git-dir', cwd=path).decode().strip())
            if not gitdir.resolve().is_relative_to(path.resolve()):
                continue
            url = git('config', '--local', '--no-includes', '--get', 'remote.origin.url',
                      cwd=path).decode().strip()
            if url in (SOURCES[source], SOURCES[source] + '.git'):
                return path
        except subprocess.SubprocessError:
            continue
    raise ValueError(f'Cannot identify the {source} Git cache with the expected origin.')


def capture(home, include_integrations=False):
    entries = {}
    repos = {}
    for plugin in CORE + (OPTIONAL if include_integrations else ()):
        source, slug = ALLOWED[plugin]
        root = safe_path(home, f'{STATE}/materialized/{source}/{slug}')
        if plugin in OPTIONAL and not root.exists():
            print(f'Optional plugin not materialized; skipped: {plugin}', file=sys.stderr)
            continue
        actual = directory_tree(root)
        meta = manifest(actual, plugin)
        digest = fingerprint(actual)
        if source not in repos:
            repos[source] = cache_repo(home, source)
        repo = repos[source]
        head = git('rev-parse', 'HEAD', cwd=repo).decode().strip()
        history = git('log', '--all', '--max-count=64', '--format=%H', '--', slug,
                      cwd=repo).decode().splitlines()
        # API compatibility can leave an older exported copy. Do not label
        # a repo HEAD as tested unless the materialized content matches.
        for revision in dict.fromkeys([head, *history]):
            try:
                tree = archive_tree(repo, revision, slug)
            except subprocess.SubprocessError:
                continue
            if fingerprint(tree) == digest:
                if fingerprint(directory_tree(root)) != digest:
                    raise ValueError(f'Plugin changed during capture: {plugin}')
                entries[plugin] = {'revision': revision, 'sha256': digest,
                                   'version': meta['version'], 'plugin_api': meta['plugin_api']}
                break
        else:
            raise ValueError(f'No matching cached revision for {plugin}; do not guess a pin.')
    return validate_lock({'format': 1, 'noctalia_version': shell_version(), 'plugins': entries})


def check_credential_policy(meta, plugin):
    # Capture is descriptive, not approval. Never stage Home Assistant
    # revisions whose token can slip into a nominally redacted config export.
    if plugin == 'pozzoo/hassio':
        settings = meta.get('setting', [])
        token = [setting for setting in settings if isinstance(setting, dict)
                 and setting.get('key') == 'ha_token'] if isinstance(settings, list) else []
        if (meta['plugin_api'] < 47 or len(token) != 1
                or token[0].get('type') != 'string'
                or token[0].get('secret') is not True or token[0].get('default') != ''):
            raise ValueError('Home Assistant requires a reviewed secret-marked token setting (API 47+).')


def catalog_entry(meta):
    keys = ('id', 'name', 'version', 'plugin_api', 'author', 'license', 'icon',
            'description', 'deprecated', 'tags', 'dependencies')
    return {k: meta[k] for k in keys if k in meta}


def read_review_archive(path, selected):
    """Read the explicit source-only review ZIP; never extract arbitrary names."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES * len(ALLOWED):
        raise ValueError('Expected a bounded regular plugin review ZIP.')
    by_location = {location: plugin for plugin, location in ALLOWED.items()}
    trees = {plugin: {} for plugin in selected}
    seen = set()
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if (len(infos) > MAX_FILES * len(ALLOWED)
                or sum(i.file_size for i in infos) > MAX_BYTES * len(ALLOWED)):
            raise ValueError('Oversized plugin review ZIP.')
        for info in infos:
            name = checked_name(info.filename)
            parts = name.split('/', 2)
            mode = info.external_attr >> 16
            if (info.orig_filename != info.filename or len(parts) != 3
                    or tuple(parts[:2]) not in by_location or name in seen
                    or info.is_dir() or info.flag_bits & 1 or info.file_size > MAX_BYTES
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG)):
                raise ValueError('Unexpected or unsafe plugin review ZIP member.')
            seen.add(name)
            plugin = by_location[tuple(parts[:2])]
            if plugin not in trees:
                continue  # e.g. held Home Assistant; no materialization or execution
            # The source-only review ZIP does not authenticate executable modes.
            add_file(trees[plugin], parts[2], archive.read(info))
    if any(not tree for tree in trees.values()):
        raise ValueError('Review ZIP is missing a selected plugin.')
    return trees


def prepare(home, lock, profile, *, installed_version=None, offline=False, archive_path=None):
    """Restore reviewed bytes from explicit ZIP, verified-origin cache or HTTPS.
    No config or Noctalia-owned caches are changed. Offline forbids fetches.
    """
    validate_lock(lock)
    if profile not in ('personal', 'vanilla'):
        raise ValueError('Unknown profile.')
    if (installed_version or shell_version()) != lock['noctalia_version']:
        raise ValueError('Noctalia package version differs from the reviewed lock; test a new lock.')
    selected = CORE + tuple(p for p in OPTIONAL if profile == 'personal' and p in lock['plugins'])
    lockid = hashlib.sha256(json.dumps(lock, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    parent = safe_path(home, DEST)
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if parent.stat().st_mode & 0o077:
        raise ValueError('Reviewed plugin source parent must be private.')
    destination = safe_path(home, f'{DEST}/{lockid}-{profile}')
    # Validate previously staged source, never silently replace a modified tree.
    def verify(path):
        catalog = []
        for plugin in selected:
            _, slug = ALLOWED[plugin]
            files = directory_tree(path / slug)
            meta = manifest(files, plugin)
            check_credential_policy(meta, plugin)
            entry = lock['plugins'][plugin]
            if fingerprint(files) != entry['sha256'] or (meta['version'], meta['plugin_api']) != (
                    entry['version'], entry['plugin_api']):
                raise ValueError(f'Reviewed plugin content mismatch: {plugin}')
            catalog.append(catalog_entry(meta))
        expected = {'catalog.toml', *(ALLOWED[p][1] for p in selected)}
        if {p.name for p in path.iterdir()} != expected:
            raise ValueError('Unexpected files in reviewed plugin source.')
        cat = path / 'catalog.toml'
        if cat.is_symlink() or not cat.is_file() or tomllib.loads(cat.read_text()) != {'plugin': catalog}:
            raise ValueError('Reviewed plugin catalog mismatch.')
    if destination.exists():
        if not destination.is_dir() or destination.stat().st_mode & 0o077:
            raise ValueError('Unsafe plugin source destination.')
        verify(destination)
        return destination, selected
    archive_files = read_review_archive(archive_path, selected) if archive_path is not None else None
    with tempfile.TemporaryDirectory(prefix='.prepare-', dir=parent) as work:
        work = Path(work)
        stage = work / 'source'
        stage.mkdir(mode=0o700)
        fetched = {}
        cached = {}
        catalog = []
        for plugin in selected:
            source, slug = ALLOWED[plugin]
            entry = lock['plugins'][plugin]
            revision = entry['revision']
            key = (source, revision)
            if archive_files is not None:
                files = archive_files[plugin]
                print(f'Using explicit review ZIP for {plugin}.', file=sys.stderr)
            else:
                if source not in cached:
                    try:
                        cached[source] = cache_repo(home, source)
                    except (OSError, ValueError, subprocess.SubprocessError):
                        cached[source] = None
                files = None
                if cached[source] is not None:
                    try:
                        files = archive_tree(cached[source], revision, slug)
                    except subprocess.SubprocessError:
                        # A shallow/partial cache may lack the pinned objects.
                        # Never fetch through the native cache or read its worktree.
                        pass
                if files is not None:
                    print(f'Using local Git cache for {plugin}.', file=sys.stderr)
                else:
                    if offline:
                        raise ValueError(f'Offline: exact revision unavailable in verified-origin cache: {plugin}')
                    if key not in fetched:
                        repo = work / f'{source}-{revision}'
                        repo.mkdir()
                        git('init', '--bare', cwd=repo)
                        print(f'Fetching reviewed commit for {plugin} (no local copy).', file=sys.stderr)
                        git('fetch', '--no-tags', '--depth=1', SOURCES[source], revision, cwd=repo)
                        if git('rev-parse', 'FETCH_HEAD', cwd=repo).decode().strip() != revision:
                            raise ValueError('Fetched revision does not match the reviewed commit.')
                        fetched[key] = repo
                    files = archive_tree(fetched[key], revision, slug)
            meta = manifest(files, plugin)
            check_credential_policy(meta, plugin)
            if fingerprint(files) != entry['sha256'] or (meta['version'], meta['plugin_api']) != (
                    entry['version'], entry['plugin_api']):
                raise ValueError(f'Restored plugin content mismatch: {plugin}')
            for name, (content, executable) in files.items():
                dest = stage / slug / name
                dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                dest.write_bytes(content)
                dest.chmod(0o700 if executable else 0o600)
            catalog.append(catalog_entry(meta))
        (stage / 'catalog.toml').write_bytes(dump_toml({'plugin': catalog}))
        (stage / 'catalog.toml').chmod(0o600)
        verify(stage)
        if destination.exists() or destination.is_symlink():
            raise ValueError('Plugin destination appeared during preparation.')
        os.rename(stage, destination)
    return destination, selected


def source_config(reviewed=None):
    records = [{'name': name, 'kind': 'git', 'location': url, 'enabled': False}
               for name, url in SOURCES.items()]
    if reviewed:
        records.append({'name': 'archcrafted-reviewed', 'kind': 'path',
                        'location': str(reviewed), 'enabled': True})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='action', required=True)
    capture_args = subs.add_parser('capture', help='read native caches; output candidate lock JSON only')
    capture_args.add_argument('--include-integrations', action='store_true')
    validate_args = subs.add_parser('validate')
    validate_args.add_argument('lock', type=Path)
    prepare_args = subs.add_parser('prepare', help='restore reviewed sources; no activation or config edits')
    prepare_args.add_argument('--lock', type=Path, default=LOCK)
    prepare_args.add_argument('--profile', choices=('personal','vanilla'), default='personal')
    prepare_args.add_argument('--offline', action='store_true',
                              help='reuse verified staged sources or matching local Git cache; never fetch')
    prepare_args.add_argument('--archive', type=Path,
                              help='explicit local source-only review ZIP; verify all selected bytes; never fetch')
    args = parser.parse_args()
    try:
        if args.action == 'validate':
            lock = load_lock(args.lock)
            print(f"Validated {len(lock['plugins'])} plugin lock entries.")
            return
        if os.getuid() == 0:
            raise ValueError('Run as normal user.')
        home = Path.home()
        if (home.is_symlink() or not home.is_dir() or any(os.environ.get(key) for key in
                ('NOCTALIA_CONFIG_HOME','NOCTALIA_STATE_HOME','NOCTALIA_DATA_HOME'))
                or any(os.environ.get(key) and Path(os.environ[key]) != home / value for key, value in
                       (('XDG_STATE_HOME','.local/state'),('XDG_DATA_HOME','.local/share')))):
            raise ValueError('Standard Noctalia state/data paths required.')
        if args.action == 'capture':
            print(json.dumps(capture(home, args.include_integrations), indent=2, sort_keys=True))
        else:
            path, selected = prepare(home, load_lock(args.lock), args.profile,
                                     offline=args.offline, archive_path=args.archive)
            print(f"Prepared reviewed source: {path}\nAvailable plugins: {', '.join(selected)}")
            print('No plugins enabled or existing settings changed.')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile, NotImplementedError) as exc:
        raise SystemExit(f'Plugin lock operation failed: {exc}') from None


if __name__ == '__main__':
    main()
