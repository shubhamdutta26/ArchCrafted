#!/usr/bin/env python3
"""Test dock detection and actual Linux-PAM control flow in a private fixture."""
import ctypes as C
import importlib.util
from pathlib import Path
import tempfile
import socket

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


available = load('fingerprint-available').fingerprint_available
fp = load('setup-fingerprint')

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    lid = root / 'proc/acpi/button/lid/LID/state'

    def state(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def display(name, status):
        state(root / 'sys/class/drm' / name / 'status', status + '\n')

    display('card0-DP-3', 'connected')
    assert available(root)  # Desktop, no ACPI lid.
    state(lid, 'state:      open\n')
    assert available(root)
    state(lid, 'state:      closed\n')
    display('card1-eDP-1', 'connected')
    assert not available(root)
    display('card0-DP-3', 'disconnected')
    assert available(root)  # An eDP panel is not an external display.
    display('card2-HDMI-A-1', 'connected')
    assert not available(root)
    display('card2-HDMI-A-1', 'disconnected')
    display('card7-DP-1-2', 'connected')
    assert not available(root)
    state(lid, 'state: open\n')
    assert available(root)
    state(lid, 'state: closed\n')
    display('card7-DP-1-2', 'disconnected')
    display('card1-LVDS-1', 'connected')
    display('card1-DSI-1', 'connected')
    display('card3-Virtual-1', 'connected')
    assert available(root)
    state(lid, 'state: unknown\n')
    assert not available(root)
    lid.unlink()
    lid.mkdir()  # unreadable-as-file hardware state
    assert not available(root)
    lid.rmdir()
    state(lid, 'state: closed\n')
    bad = root / 'sys/class/drm/card3-DP-4/status'
    bad.mkdir(parents=True)
    assert not available(root)

# Check the exact control fields and jump destinations even on build hosts
# that cannot run Linux-PAM (for example, audit-restricted containers).
stack = fp.rules(fp.PAM)
assert stack[0] == ['auth', 'requisite', 'pam_faillock.so', 'preauth']
assert stack[1][:4] == ['auth', '[success=ignore', 'default=3]', 'pam_exec.so']
assert stack[1][4:] == ['quiet', 'quiet_log', '/usr/bin/python3', '-I', '-B', '/' + fp.HELPER_REL]
assert stack[2][:4] == ['auth', '[success=ok', 'default=2]', 'pam_fprintd.so']
assert stack[3] == ['auth', 'required', 'pam_env.so']
assert stack[4] == ['auth', '[success=done', 'default=die]', 'pam_faillock.so', 'authsucc']
assert stack[5] == ['auth', 'include', 'system-auth']
assert len(stack) == 6
print('PASS: dock detection, fail-to-password policy and exact PAM control fields')

# Test actual Linux-PAM numeric jumps using mock permit/deny modules and a
# temporary confdir, not any host login configuration.
try:
    with socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 9):  # NETLINK_AUDIT
        pass
except PermissionError:
    print('SKIP: Linux-PAM runtime fixture (audit socket prohibited by environment)')
    raise SystemExit(0)
except OSError:
    pass  # A kernel without audit support is allowed by Linux-PAM.

pam = C.CDLL('libpam.so.0', mode=C.RTLD_GLOBAL)
CONV = C.CFUNCTYPE(C.c_int, C.c_int, C.c_void_p, C.c_void_p, C.c_void_p)


@CONV
def no_conversation(*_):
    return 19  # PAM_CONV_ERR; mock modules require no credentials.


class Conv(C.Structure):
    _fields_ = [('conv', CONV), ('appdata_ptr', C.c_void_p)]


pam.pam_start_confdir.argtypes = [
    C.c_char_p, C.c_char_p, C.POINTER(Conv), C.c_char_p, C.POINTER(C.c_void_p)]
pam.pam_start_confdir.restype = C.c_int
pam.pam_authenticate.argtypes = [C.c_void_p, C.c_int]
pam.pam_authenticate.restype = C.c_int
pam.pam_end.argtypes = [C.c_void_p, C.c_int]
pam.pam_end.restype = C.c_int


def mock_module(ok):
    return 'pam_permit.so' if ok else 'pam_deny.so'


def authenticate(gate, fingerprint, password, lockout_ok=True, authsucc_ok=True):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        lines = []
        for line in fp.PAM.splitlines():
            if 'pam_exec.so' in line:
                line = line.split('pam_exec.so')[0] + 'pam_exec.so quiet quiet_log ' + gate
            elif 'pam_fprintd.so' in line:
                line = line.split('pam_fprintd.so')[0] + mock_module(fingerprint)
            elif 'pam_faillock.so preauth' in line:
                line = line.split('pam_faillock.so')[0] + mock_module(lockout_ok)
            elif 'pam_faillock.so authsucc' in line:
                line = line.split('pam_faillock.so')[0] + mock_module(authsucc_ok)
            elif 'pam_env.so' in line:
                line = line.replace('pam_env.so', 'pam_permit.so')
            lines.append(line)
        (root / 'archcrafted-fingerprint').write_text('\n'.join(lines) + '\n')
        (root / 'system-auth').write_text('auth required ' + mock_module(password) + '\n')
        (root / 'archcrafted-test').write_text('auth include archcrafted-fingerprint\n')
        (root / 'other').write_text('auth required pam_deny.so\n')
        handle = C.c_void_p()
        conv = Conv(no_conversation, None)
        assert pam.pam_start_confdir(b'archcrafted-test', b'fixture', C.byref(conv),
                                     str(root).encode(), C.byref(handle)) == 0
        result = pam.pam_authenticate(handle, 0)
        assert pam.pam_end(handle, result) == 0
        return result == 0


assert authenticate('/usr/bin/true', True, False)
assert not authenticate('/usr/bin/true', False, False)
assert authenticate('/usr/bin/true', False, True)
assert not authenticate('/usr/bin/false', True, False)  # docked cannot use fingerprint
assert authenticate('/usr/bin/false', False, True)  # docked password fallback
assert not authenticate('/usr/bin/false', False, False)
assert not authenticate('/nonexistent-fingerprint-helper', True, False)
assert authenticate('/nonexistent-fingerprint-helper', False, True)
assert not authenticate('/usr/bin/true', True, True, lockout_ok=False)
assert not authenticate('/usr/bin/false', True, True, lockout_ok=False)
assert not authenticate('/usr/bin/true', True, True, authsucc_ok=False)
print('PASS: actual Linux-PAM routing preserves password and lockout checks')
