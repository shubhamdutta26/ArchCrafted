#!/usr/bin/env python3
"""Read-only upstream metadata checks and opt-in, deduplicated desktop notices."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from desktop_prompt import atomic_file, locked_state, read_file, safe_path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'shubhamdutta26/ArchCrafted'
UPSTREAM = REPOSITORY + ':main'
API = 'https://api.github.com/repos/'
RELEASE_MARKER = '.archcrafted-release'
REPO_NAME = re.compile(r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+')
SHA = re.compile(r'[0-9a-f]{40}')
VERSION = re.compile(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(dev|rc\.([1-9][0-9]*)))?')
MAX_RESPONSE = 4 * 1024 * 1024


def api_get(endpoint, repo=REPOSITORY):
    request = Request(API + repo + endpoint, headers={
        'Accept': 'application/vnd.github+json', 'User-Agent': 'ArchCrafted-update-check',
        'X-GitHub-Api-Version': '2022-11-28'})
    with urlopen(request, timeout=12) as response:
        data = response.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError('GitHub response exceeds size limit.')
    return json.loads(data)


def git(root, *args, allowed=(0,)):
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1',
               GIT_TERMINAL_PROMPT='0', LC_ALL='C')
    result = subprocess.run(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
                             '-C', str(root), *args], env=env, capture_output=True,
                            text=True, timeout=10, check=False)
    if result.returncode not in allowed:
        raise ValueError(f'Local Git check failed: {args[0]} (exit {result.returncode}).')
    return result


def version_key(version):
    match = VERSION.fullmatch(version) if isinstance(version, str) else None
    if not match:
        return None
    major, minor, patch, stage, rc = match.groups()
    return int(major), int(minor), int(patch), {None: 2, 'dev': 0}.get(stage, 1), int(rc or 0)


def latest_release(releases):
    if not isinstance(releases, list):
        raise ValueError('Invalid GitHub releases response.')
    versions = []
    for item in releases:
        if not isinstance(item, dict) or not isinstance(item.get('draft'), bool):
            raise ValueError('Invalid GitHub release metadata.')
        if item['draft']:
            continue
        tag = item.get('tag_name')
        key = version_key(tag)
        if key is not None:
            versions.append((key, tag))
    return max(versions)[1] if versions else None


def relationship(root, local, remote, get):
    if local == remote:
        return 'current'
    # No fetch: use only existing objects; shallow history is not authoritative.
    shallow = git(root, 'rev-parse', '--is-shallow-repository').stdout.strip()
    exists = git(root, 'cat-file', '-e', remote + '^{commit}', allowed=(0, 1, 128))
    if shallow == 'false' and exists.returncode == 0:
        if git(root, 'merge-base', '--is-ancestor', local, remote, allowed=(0, 1)).returncode == 0:
            return 'behind'
        if git(root, 'merge-base', '--is-ancestor', remote, local, allowed=(0, 1)).returncode == 0:
            return 'ahead'
        return 'diverged'
    # Compare published commits via metadata only. An unpublished local commit
    # or unrelated history may be unknown to GitHub; do not assume it is behind.
    try:
        data = get(f'/compare/{local}...{remote}?per_page=1')
    except HTTPError as exc:
        if exc.code in (404, 409, 422):
            return 'unknown'
        raise
    status = data.get('status') if isinstance(data, dict) else None
    if status not in ('ahead', 'behind', 'diverged', 'identical'):
        raise ValueError('Invalid GitHub compare response.')
    # GitHub describes the head (remote) relative to the base (local).
    return {'ahead': 'behind', 'behind': 'ahead', 'diverged': 'diverged',
            'identical': 'current'}[status]


def release_repository(root, version):
    """Read the local bootstrap marker; never treat it as signature proof."""
    marker = root / RELEASE_MARKER
    if not marker.exists() and not marker.is_symlink():
        return None
    if (marker.is_symlink() or not marker.is_file() or marker.stat().st_size > 512
            or (root / '.git').exists() or (root / '.git').is_symlink()):
        raise ValueError('Invalid release source marker.')
    lines = marker.read_text(encoding='ascii').splitlines()
    if (len(lines) != 2 or not REPO_NAME.fullmatch(lines[0])
            or lines[0].split('/')[1] in ('.', '..') or lines[1] != 'v' + version):
        raise ValueError('Invalid release source marker.')
    return lines[0]


def check(root, get=None):
    version = (root / 'VERSION').read_text().strip()
    local_key = version_key(version)
    if local_key is None:
        raise ValueError('Unsupported local VERSION format.')
    repo = release_repository(root, version)
    if repo is not None:
        # A verified archive has no Git history. Check only releases in the
        # same OWNER/REPO recorded by bootstrap; never infer a branch/commit.
        releases = get('/releases?per_page=100') if get else api_get('/releases?per_page=100', repo)
        release = latest_release(releases)
        return {'source': 'release', 'upstream': repo, 'branch': None, 'dirty': None,
                'local_commit': None, 'remote_commit': None, 'relation': 'not-applicable',
                'local_version': version, 'published_release': release,
                'release_update': release is not None and version_key(release) > local_key}
    if get is None:
        get = api_get
    local = git(root, 'rev-parse', '--verify', 'HEAD').stdout.strip()
    if not SHA.fullmatch(local):
        raise ValueError('Invalid local Git commit.')
    branch = git(root, 'symbolic-ref', '--quiet', '--short', 'HEAD', allowed=(0, 1)).stdout.strip()
    dirty = bool(git(root, 'status', '--porcelain=v1', '--untracked-files=normal',
                     '--ignore-submodules=all').stdout.strip())
    ref = get('/git/ref/heads/main')
    commit = ref.get('object') if isinstance(ref, dict) else None
    remote = commit.get('sha') if isinstance(commit, dict) and commit.get('type') == 'commit' else None
    if not isinstance(remote, str) or not SHA.fullmatch(remote):
        raise ValueError('Invalid GitHub main commit response.')
    relation = relationship(root, local, remote, get)
    release = latest_release(get('/releases?per_page=100'))
    return {'source': 'git', 'upstream': UPSTREAM, 'branch': branch or '(detached HEAD)', 'dirty': dirty,
            'local_commit': local, 'remote_commit': remote, 'relation': relation,
            'local_version': version, 'published_release': release,
            'release_update': release is not None and version_key(release) > local_key}


def display(result):
    print(f"Upstream: {result['upstream']}")
    if result.get('source') == 'release':
        print('Local: retained release archive; Git history is not applicable.')
    else:
        print(f"Local: {result['branch']} ({result['local_commit'][:12]})"
              f"; {'modified' if result['dirty'] else 'clean'}")
        print(f"Remote main: {result['remote_commit'][:12]}; local history: {result['relation']}")
    print(f"Local version: {result['local_version']}")
    print(f"Published release: {result['published_release'] or 'none found'}"
          + (' (newer version available)' if result['release_update'] else ''))
    if result.get('source') == 'release':
        print('Release metadata only; verify any newer signed archive independently.')
    elif result['relation'] in ('behind', 'diverged', 'unknown') or result['dirty']:
        print('Review the trusted checkout manually; no Git changes were made.')


def desktop_notice(body):
    # GLib's gdbus is already part of the desktop stack. No sudo or extra package.
    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.Notifications',
                    '--object-path', '/org/freedesktop/Notifications', '--method',
                    'org.freedesktop.Notifications.Notify', 'ArchCrafted', '0',
                    'system-software-update', 'ArchCrafted upstream update', body,
                    '[]', '{}', '10000'], check=True, timeout=15, stdout=subprocess.DEVNULL)


def notify(result, home, send=desktop_notice):
    # Use the existing project state directory convention, with a user-private
    # subdirectory and lock. Never follow a state symlink or replace other files.
    state_base = Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state')
    relative = state_base.relative_to(home) / 'arch-desktop/repository-notifications'
    archive = result.get('source') == 'release'
    if archive:
        # Separate deduplication from Git notices and from other repositories.
        repo = result['upstream']
        if not REPO_NAME.fullmatch(repo) or repo.split('/')[1] in ('.', '..'):
            raise ValueError('Invalid release notification repository.')
        relative = relative / 'releases' / repo
    state = safe_path(home, relative)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    with locked_state(home, state):
        path = safe_path(home, state.relative_to(home) / 'notified.json')
        previous = read_file(path)
        old = json.loads(previous[0]) if previous else {}
        if not isinstance(old, dict) or any(k not in ('commit', 'release') or not isinstance(v, str)
                                           for k, v in old.items()):
            raise ValueError('Invalid repository notification state; review notified.json.')
        new = dict(old)
        messages = []
        if result['relation'] in ('behind', 'diverged', 'unknown') and old.get('commit') != result['remote_commit']:
            messages.append(f"Upstream main: {result['remote_commit'][:12]} (local history: {result['relation']}).")
            new['commit'] = result['remote_commit']
        if result['release_update'] and old.get('release') != result['published_release']:
            messages.append(f"New published release: {result['published_release']}.")
            new['release'] = result['published_release']
        if not messages:
            return False
        if archive:
            messages.append('Review and independently verify the signed release. No installer changes were made.')
        else:
            messages.append('Review the repository manually. No checkout changes were made.')
            if result['dirty']:
                messages.append('Your checkout has local changes.')
        send('\n'.join(messages))
        atomic_file(path, (json.dumps(new, sort_keys=True).encode() + b'\n', 0o600))
        return True


def main():
    parser = argparse.ArgumentParser(prog='archcrafted-checkrepo', description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--json', action='store_true', help='machine-readable repository status')
    mode.add_argument('--notify', action='store_true', help='send a desktop notice for new upstream changes')
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.exit(1, 'Run as your normal user.\n')
    try:
        result = check(ROOT)
        if args.json:
            print(json.dumps(result, sort_keys=True))
        else:
            display(result)
            if args.notify:
                notify(result, Path.home())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'ArchCrafted repository check failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
