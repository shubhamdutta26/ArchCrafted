#!/usr/bin/python3
"""Return success only when administrative fingerprint authentication is suitable.

Installed as a root-owned, read-only-for-users helper. PAM interprets any
nonzero exit as a request for the existing password authentication path.
"""
from pathlib import Path
import re

# Internal (eDP, LVDS, DSI), virtual and unknown connectors are excluded.
EXTERNAL = re.compile(r"card\d+-(?:DP|HDMI-A|HDMI-B|DVI-I|DVI-D|DVI-A|VGA|USB)(?:-\d+)+")


def fingerprint_available(root=Path('/')):
    try:
        lid_paths = list((root / 'proc/acpi/button/lid').glob('*/state'))
        if not lid_paths:
            return True  # Desktops and machines with no ACPI lid interface.
        states = [p.read_text(encoding='ascii').split() for p in lid_paths]
        if any(s not in (['state:', 'open'], ['state:', 'closed']) for s in states):
            return False  # Indeterminate lid state: require a password.
        if any(s == ['state:', 'open'] for s in states):
            return True
        for status in (root / 'sys/class/drm').glob('card*-*/status'):
            if EXTERNAL.fullmatch(status.parent.name):
                if status.read_text(encoding='ascii').strip() == 'connected':
                    return False
        return True  # Closed lid without a detected external monitor.
    except (OSError, UnicodeError):
        # An actual read failure must never skip the password stack.
        return False


if __name__ == '__main__':
    # No PAM environment variables, command-line arguments or password input.
    raise SystemExit(0 if fingerprint_available() else 1)
