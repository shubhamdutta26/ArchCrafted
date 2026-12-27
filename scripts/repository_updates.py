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
API = 'https://api.github.com/repos/shubhamdutta26/ArchCrafted'
UPSTREAM = 'shubhamdutta26/ArchCrafted:main'
SHA = re.compile(r'[0-9a-f]{40}')
VERSION = re.compile(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(dev|rc\.([1-9][0-9]*)))?')
MAX_RESPONSE = 4 * 1024 * 1024


def api_get(endpoint):
    request = Request(API + endpoint, headers={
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


def check(root, get=api_get):
    version = (root / 'VERSION').read_text().strip()
    local_key = version_key(version)
    if local_key is None:
        raise ValueError('Unsupported local VERSION format.')
    # An extracted release can even be inside an unrelated Git checkout.
    if not os.path.lexists(root / '.git'):
        release = latest_release(get('/releases?per_page=100'))
        return {'upstream': UPSTREAM, 'branch': None, 'dirty': None,
                'local_commit': None, 'remote_commit': None, 'relation': 'archive',
                'local_version': version, 'published_release': release,
                'release_update': release is not None and version_key(release) > local_key}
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
    return {'upstream': UPSTREAM, 'branch': branch or '(detached HEAD)', 'dirty': dirty,
            'local_commit': local, 'remote_commit': remote, 'relation': relation,
            'local_version': version, 'published_release': release,
            'release_update': release is not None and version_key(release) > local_key}


def display(result):
    print(f"Upstream: {result['upstream']}")
    if result['relation'] == 'archive':
        print('Archive installation. Only published releases are checked.')
    else:
        print(f"Local: {result['branch']} ({result['local_commit'][:12]})"
              f"; {'modified' if result['dirty'] else 'clean'}")
        print(f"Remote main: {result['remote_commit'][:12]}; local history: {result['relation']}")
    print(f"Local version: {result['local_version']}")
    print(f"Published release: {result['published_release'] or 'none found'}"
          + (' (newer version available)' if result['release_update'] else ''))
    if result['relation'] in ('behind', 'diverged', 'unknown') or result['dirty']:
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
    state = safe_path(home, state_base.relative_to(home) / 'arch-desktop/repository-notifications')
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
        if result['relation'] == 'archive':
            messages.append('Review the signed release manually. No files were installed.')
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
