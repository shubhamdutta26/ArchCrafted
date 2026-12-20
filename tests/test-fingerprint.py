#!/usr/bin/env python3
"""Fixture-only tests; never edit host PAM or require fingerprint hardware."""
import importlib.util
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('fingerprint', ROOT / 'scripts/setup-fingerprint.py')
fp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fp)
uid = os.getuid()

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    etc = root / 'etc/pam.d'
    vendor = root / 'usr/lib/pam.d'
    polrules = root / 'etc/polkit-1/rules.d'
    for directory in (etc, vendor, polrules, root / 'usr/lib/security'):
        directory.mkdir(parents=True)
    (etc / 'sudo').write_text(fp.SUDO)
    (vendor / 'polkit-1').write_text(fp.POLKIT)
    (root / 'usr/lib/security/pam_fprintd.so').touch()
    for name in ('greetd', 'login', 'system-local-login', 'system-login'):
        (etc / name).write_text('auth include system-auth\n')
    (etc / 'system-auth').write_text(
        'auth required pam_faillock.so preauth\n'
        'auth required pam_env.so\n'
        'auth required pam_faillock.so authsucc\n')
    login = {p: p.read_bytes() for p in etc.iterdir() if p.name != 'sudo'}

    fp.apply(root, uid)
    assert (etc / 'sudo').read_text() == fp.managed(fp.SUDO)
    assert (etc / 'polkit-1').read_text() == fp.managed(fp.POLKIT)
    assert (etc / 'archcrafted-fingerprint').read_text() == fp.PAM
    rule = polrules / '00-archcrafted-fingerprint-enroll.rules'
    assert rule.read_text() == fp.RULE
    assert 'max-tries=3 timeout=10' in fp.PAM
    assert fp.PAM.endswith('auth include system-auth\n')
    assert (vendor / 'polkit-1').read_text() == fp.POLKIT
    assert all(p.read_bytes() == content for p, content in login.items())
    inodes = {p: p.stat().st_ino for p in (etc / 'sudo', etc / 'polkit-1', rule)}
    fp.apply(root, uid)
    assert all(p.stat().st_ino == ino for p, ino in inodes.items())
    fp.apply(root, uid, remove=True)
    assert (etc / 'sudo').read_text() == fp.SUDO
    assert not (etc / 'polkit-1').exists()
    assert not (etc / 'archcrafted-fingerprint').exists()
    assert not rule.exists()
    fp.apply(root, uid, remove=True)
    assert all(p.read_bytes() == content for p, content in login.items())

    def refused():
        try:
            fp.apply(root, uid)
        except (OSError, ValueError):
            pass
        else:
            raise AssertionError('Unsafe configuration accepted')
        assert (etc / 'sudo').read_text() == fp.SUDO
        assert not (etc / 'archcrafted-fingerprint').exists()
        assert not rule.exists()

    (etc / 'polkit-1').write_text('auth required pam_unix.so\n')
    refused()
    (etc / 'polkit-1').unlink()
    (etc / 'polkit-1').symlink_to(vendor / 'polkit-1')
    refused()
    (etc / 'polkit-1').unlink()
    (etc / 'greetd').write_text('auth sufficient pam_fprintd.so\n')
    refused()
    (etc / 'greetd').write_bytes(login[etc / 'greetd'])
    original_write = fp.write

    def broken_write(path, text, owner):
        if path == etc / 'sudo':
            raise OSError('simulated write failure')
        original_write(path, text, owner)

    fp.write = broken_write
    refused()
    assert not (etc / 'polkit-1').exists()
    fp.write = original_write
    fp.apply(root, uid)
    fp.apply(root, uid, remove=True)

assert 'fprintd' in (ROOT / 'packages/security.txt').read_text().splitlines()
print('Fingerprint fixture tests passed.')
