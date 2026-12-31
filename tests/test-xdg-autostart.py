"""Offline login checks. Never contact the running desktop or user manager."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = (ROOT / 'dotfiles/hypr/.config/hypr/arch-desktop/services.lua').read_text()
COMMAND = re.search(r"hl\.exec_cmd\(\[\[(.*?)\]\]\)", LUA, re.S).group(1)
GENERATOR = Path('/usr/lib/systemd/user-generators/systemd-xdg-autostart-generator')
TARGET = 'archcrafted-autostart.target'


class Login(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = dict(HOME=temp.name, PATH=temp.name + ':/usr/bin:/bin',
                        WAYLAND_DISPLAY='wayland-test', XDG_CURRENT_DESKTOP='Hyprland',
                        XDG_CONFIG_HOME=temp.name, XDG_CONFIG_DIRS=temp.name,
                        XDG_RUNTIME_DIR=temp.name)
        for cmd, body in {
            'systemctl': 'echo "$*" >> "$HOME/log"',
            'sleep': ':',
            'logger': 'echo warning >> "$HOME/log"',
            'dbus-update-activation-environment': """
echo import >> "$HOME/log"
[ "$(grep -c import "$HOME/log")" -ge "${READY:-1}" ]""",
        }.items():
            script = self.home / cmd
            script.write_text('#!/bin/sh\n' + body + '\n')
            script.chmod(0o700)

    def login(self, status, **overrides):
        result = subprocess.run(['sh', '-c', COMMAND], env=self.env | overrides, timeout=10)
        self.assertEqual(result.returncode, status)
        return (self.home / 'log').read_text().splitlines()

    def test_order(self):
        self.assertIn('hl.on("hyprland.start"', LUA)
        self.assertEqual(self.login(0, READY='2'), [
            'import', 'import', '--user daemon-reload',
            '--user start --no-block ' + TARGET])

    def test_import_failure(self):
        self.assertEqual(self.login(1, READY='99'), ['import'] * 5 + ['warning'])

    def test_no_display(self):
        self.assertEqual(self.login(1, WAYLAND_DISPLAY=''), ['warning'])

    @unittest.skipUnless(GENERATOR.exists(), 'systemd XDG generator unavailable')
    def test_generator(self):
        entries = self.home / 'autostart'
        entries.mkdir()
        output = self.home / 'generated'
        output.mkdir()
        pika = 'org.gnome.World.PikaBackup.Monitor'
        for name, extra in [(pika, 'DBusActivatable=true\nNoDisplay=true'),
                            ('Example', ''), ('Disabled', 'Hidden=true')]:
            (entries / (name + '.desktop')).write_text(
                f'[Desktop Entry]\nType=Application\nName={name}\nExec=/usr/bin/true\n{extra}\n')
        subprocess.run([GENERATOR, output, output, output], env=self.env, check=True)
        wants = output / 'xdg-desktop-autostart.target.wants'
        names = [f'app-{name}@autostart.service' for name in (pika, 'Example')]
        self.assertEqual(sorted(p.name for p in wants.iterdir()), sorted(names))
        unit = (ROOT / 'systemd/user' / TARGET).read_text()
        self.assertIn('Wants=xdg-desktop-autostart.target', unit)
        self.assertIn('PartOf=graphical-session.target', unit)
        if shutil.which('systemd-analyze'):
            self.env['SYSTEMD_UNIT_PATH'] = f'{ROOT}/systemd/user:{output}:'
            subprocess.run(['systemd-analyze', '--user', 'verify', '--man=no', TARGET, *names],
                           env=self.env, check=True)


if __name__ == '__main__':
    unittest.main()
