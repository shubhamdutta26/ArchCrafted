#!/usr/bin/env python3
"""Manage only the reviewed sudo/Polkit PAM services and enrollment policy."""
import os
from pathlib import Path
import stat
import sys
import tempfile

PAM_V1 = """#%PAM-1.0

auth requisite pam_faillock.so preauth
auth [success=ok default=2] pam_fprintd.so max-tries=3 timeout=10
auth required pam_env.so
auth [success=done default=die] pam_faillock.so authsucc
auth include system-auth
"""
HELPER_REL = 'usr/local/lib/archcrafted-fingerprint-available.py'
HELPER = Path(__file__).with_name('fingerprint-available.py').read_text()
# The gate is NOT authentication: success is ignored, and any other result
# jumps over exactly the three fingerprint-only lines to system-auth.
PAM = PAM_V1.replace(
    'auth [success=ok default=2]',
    f'auth [success=ignore default=3] pam_exec.so quiet quiet_log /usr/bin/python3 -I -B /{HELPER_REL}\n'
    'auth [success=ok default=2]', 1)
RULE = """polkit.addRule(function(action, subject) {
    if (action.id == "net.reactivated.fprint.device.enroll") {
        return subject.user == "root"
            ? polkit.Result.YES
            : polkit.Result.NO;
    }
});
"""
SUDO = """#%PAM-1.0
auth       include      system-auth
account    include      system-auth
session    include      system-auth
session    optional     pam_systemd.so class=none
"""
POLKIT = """#%PAM-1.0

auth       include      system-auth
account    include      system-auth
password   include      system-auth
session    include      system-auth
"""
# Only the auth include is changed; account/session/password checks stay intact.
def managed(text):
    return text.replace("auth       include      system-auth",
                        "auth       include      archcrafted-fingerprint")


def rules(text):
    return [line.partition('#')[0].split() for line in text.splitlines()
            if line.partition('#')[0].strip()]


def checked(path, uid, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid != uid
            or info.st_mode & 0o022 or (not directory and info.st_nlink != 1)):
        raise ValueError(f'Unsafe path: {path}')
    return info


def read(path, uid):
    try:
        checked(path, uid)
    except FileNotFoundError:
        return None
    return path.read_text()


def write(path, text, uid):
    checked(path.parent, uid, directory=True)
    fd, name = tempfile.mkstemp(prefix='.archcrafted-fingerprint-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as out:
            os.fchmod(out.fileno(), 0o644)
            if os.geteuid() == 0:
                os.fchown(out.fileno(), uid, 0)
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def apply(root=Path('/'), uid=0, remove=False):
    etc = root / 'etc/pam.d'
    vendor = root / 'usr/lib/pam.d'
    polrules = root / 'etc/polkit-1/rules.d'
    helper = root / HELPER_REL
    # Check every directory on the installed helper's path, not only its
    # immediate parent. Never execute a helper from the user checkout in PAM.
    for directory in (etc, vendor, polrules, root / 'usr',
                      root / 'usr/local', helper.parent):
        checked(directory, uid, directory=True)
    sudo, polkit = etc / 'sudo', etc / 'polkit-1'
    shared = etc / 'archcrafted-fingerprint'
    rule = polrules / '00-archcrafted-fingerprint-enroll.rules'
    old = {p: read(p, uid) for p in (sudo, polkit, shared, rule, helper)}
    vendor_text = read(vendor / 'polkit-1', uid)
    if vendor_text is None or rules(vendor_text) != rules(POLKIT):
        raise ValueError('Unreviewed vendor Polkit PAM stack; review manually.')
    if old[sudo] is None or rules(old[sudo]) not in (rules(SUDO), rules(managed(SUDO))):
        raise ValueError('Unreviewed sudo PAM stack; review manually.')
    if old[polkit] is not None and rules(old[polkit]) != rules(managed(POLKIT)):
        raise ValueError('Existing unmanaged Polkit PAM override; review manually.')
    if old[shared] is not None and rules(old[shared]) not in (rules(PAM_V1), rules(PAM)):
        raise ValueError('Existing unmanaged fingerprint PAM stack; review manually.')
    if old[rule] is not None and old[rule].split() != RULE.split():
        raise ValueError('Existing unmanaged fingerprint enrollment rule; review manually.')
    if old[helper] is not None and old[helper] != HELPER:
        raise ValueError('Existing unmanaged fingerprint availability helper; review manually.')
    if not remove:
        checked(root / 'usr/lib/security/pam_fprintd.so', uid)
        # Do not silently enable biometric login through shared/login PAM stacks.
        for name in ('greetd', 'login', 'system-local-login', 'system-login', 'system-auth'):
            path = etc / name
            data = read(path, uid)
            if data is None:
                data = read(vendor / name, uid)
            if data is None:
                raise ValueError(f'Missing login PAM service: {name}')
            if any('pam_fprintd.so' in row or 'archcrafted-fingerprint' in row
                   for row in rules(data)):
                raise ValueError(f'Existing biometric login PAM rule: {name}')
        auth = rules(read(etc / 'system-auth', uid) or '')
        for required in (['auth', 'required', 'pam_faillock.so', 'preauth'],
                         ['auth', 'required', 'pam_env.so'],
                         ['auth', 'required', 'pam_faillock.so', 'authsucc']):
            if required not in auth:
                raise ValueError('Unreviewed system-auth lockout/environment rules.')
        # Install the helper and enrollment restriction before enabling the new stack.
        targets = {rule: RULE, helper: HELPER, shared: PAM,
                   polkit: managed(POLKIT), sudo: managed(SUDO)}
    else:
        # Detach consumers first; never leave a PAM include pointing at a removed file.
        targets = {sudo: SUDO, polkit: None, shared: None, helper: None, rule: None}

    changed = []
    try:
        for path, content in targets.items():
            before = old[path]
            # Preserve original formatting for reviewed semantically identical files.
            if before == content or (path != helper and before is not None and content is not None
                    and (before.split() == content.split() if path == rule
                         else rules(before) == rules(content))):
                continue
            if read(path, uid) != before:
                raise ValueError(f'Configuration changed during setup: {path}')
            if content is None:
                path.unlink()
            else:
                write(path, content, uid)
            changed.append(path)
    except (OSError, ValueError):
        # Reverse order keeps the shared include available while restoring consumers.
        for path in reversed(changed):
            if old[path] is None:
                path.unlink(missing_ok=True)
            else:
                write(path, old[path], uid)
        raise
    print('Fingerprint PAM removed.' if remove else 'Fingerprint PAM configured (sudo and Polkit only).')


if __name__ == '__main__':
    try:
        if os.geteuid() != 0 or sys.argv[1:] not in ([], ['--remove']):
            raise ValueError('Run as root: setup-fingerprint.py [--remove]')
        apply(remove=sys.argv[1:] == ['--remove'])
    except (OSError, ValueError) as exc:
        sys.exit(f'Fingerprint setup refused: {exc}')
