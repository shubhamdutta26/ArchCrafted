"""Post-transaction repair for the exact reviewed Hyprland launch command."""
from pathlib import Path
import os
import tempfile

SESSION = Path('/usr/share/wayland-sessions/hyprland.desktop')
NORMAL = 'Exec=/usr/bin/start-hyprland'
QUIET = 'Exec=/usr/bin/systemd-cat -t hyprland /usr/bin/start-hyprland'


def transform(text, enable=True):
    lines = text.splitlines()
    entries = [x for x in lines if x.lstrip().startswith('Exec=')]
    if lines[:1] != ['[Desktop Entry]'] or entries not in ([NORMAL], [QUIET]):
        raise ValueError('Unrecognized Hyprland launch command, retaining existing session')
    return text.replace(entries[0], QUIET if enable else NORMAL, 1)


def repair():
    if SESSION.is_symlink() or not SESSION.is_file():
        raise ValueError('Expected a regular Hyprland session file')
    old = SESSION.read_text()
    new = transform(old)
    if old != new:
        with tempfile.TemporaryDirectory(dir=SESSION.parent) as d:
            tmp = Path(d) / SESSION.name
            tmp.write_text(new)
            tmp.chmod(0o644)
            os.replace(tmp, SESSION)


if __name__ == '__main__':
    repair()
