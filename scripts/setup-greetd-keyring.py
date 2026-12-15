#!/usr/bin/env python3
"""Add only optional GNOME Keyring PAM hooks to the standard greetd stack."""
import os
from pathlib import Path
import stat
import sys
import tempfile

AUTH = 'auth optional pam_gnome_keyring.so'
SESSION = 'session optional pam_gnome_keyring.so auto_start'


def render(text):
    lines = text.splitlines(keepends=True)
    rules = [line.split('#', 1)[0].split() for line in lines]
    if any('pam_gnome_keyring.so' in rule for rule in rules):
        if (sum(rule == AUTH.split() for rule in rules) == 1
                and sum(rule == SESSION.split() for rule in rules) == 1
                and sum('pam_gnome_keyring.so' in rule for rule in rules) == 2):
            return text
        raise ValueError('Existing nonstandard keyring PAM rules; review manually.')
    # Only modify the conventional Arch greetd stack, not custom include graphs.
    for kind in ('auth', 'session'):
        if [rule for rule in rules if rule[:1] == [kind] and len(rule) > 1
                and rule[1] in ('include', 'substack')] != [[kind, 'include', 'system-local-login']]:
            raise ValueError('Nonstandard greetd PAM include stack; review manually.')
    additions = [(max(i for i, rule in enumerate(rules) if rule[:1] == [kind]), entry)
                 for kind, entry in (('session', SESSION), ('auth', AUTH))]
    for index, entry in sorted(additions, reverse=True):
        if not lines[index].endswith('\n'):
            lines[index] += '\n'
        lines.insert(index + 1, entry + '\n')
    return ''.join(lines)


def checked(path, directory=False, uid=0):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or info.st_uid != uid or info.st_mode & 0o022:
        raise ValueError(f'Unsafe path: {path}')
    return info


def apply(path, backups, uid=0):
    checked(path.parent, directory=True, uid=uid)
    info = checked(path, uid=uid)
    old = path.read_bytes()
    new = render(old.decode('utf-8')).encode('utf-8')
    if old == new:
        print('greetd keyring PAM already configured.')
        return
    checked(backups.parent, directory=True, uid=uid)
    backups.mkdir(mode=0o755, exist_ok=True)
    checked(backups, directory=True, uid=uid)
    backup = Path(tempfile.mkdtemp(prefix='arch-desktop-greetd-pam.', dir=backups)) / 'greetd'
    with backup.open('xb') as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(old)
        out.flush()
        os.fsync(out.fileno())
    fd, temp = tempfile.mkstemp(prefix='.archcrafted-pam-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            os.fchmod(out.fileno(), stat.S_IMODE(info.st_mode))
            if os.geteuid() == 0:
                os.fchown(out.fileno(), info.st_uid, info.st_gid)
            out.write(new)
            out.flush()
            os.fsync(out.fileno())
        now = checked(path, uid=uid)
        if ((now.st_ino, now.st_mode, now.st_uid, now.st_gid)
                != (info.st_ino, info.st_mode, info.st_uid, info.st_gid) or path.read_bytes() != old):
            raise ValueError('PAM configuration changed during setup.')
        os.replace(temp, path)
        print(f'greetd keyring PAM enabled. Backup: {backup}')
    finally:
        Path(temp).unlink(missing_ok=True)


def main():
    if len(sys.argv) != 1 or os.geteuid() != 0:
        raise ValueError('Run this helper as root without arguments.')
    if not Path('/usr/lib/security/pam_gnome_keyring.so').is_file():
        print('GNOME Keyring PAM not installed; skipping optional integration.')
        return
    # Do not duplicate a keyring hook inherited from Arch's standard includes.
    for name in ('system-local-login', 'system-login', 'system-auth'):
        path = Path('/etc/pam.d') / name
        checked(path)
        if any('pam_gnome_keyring.so' in line.split('#', 1)[0].split()
               for line in path.read_text().splitlines()):
            raise ValueError('Keyring PAM exists in included stack; review manually.')
    apply(Path('/etc/pam.d/greetd'), Path('/var/backups'))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f'Keyring setup skipped: {exc}')
