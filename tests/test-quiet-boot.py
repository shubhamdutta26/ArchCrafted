"""Exercise migration in a temporary filesystem with fake UKI builds."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import quiet_boot as q

CMD = 'cryptdevice=PARTUUID=abc:root root=/dev/mapper/root rw rootflags=subvol=@'
DESKTOP = '[Desktop Entry]\nName=Hyprland\n' + q.session.NORMAL + '\nType=Application\n'


def preset():
    return f"""# comment
ALL_kver="/boot/vmlinuz-linux"
PRESETS=('default')
default_uki="{q.UKI}"
{q.SPLASH}
#fallback_options="-S autodetect"
"""


class Quiet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for key in 'CONF PRESET CMD PLY THEME HOOK HELPER STATE MARK BOOT UKI RECOVERY TEST EXTRA'.split():
            self.enterContext(patch.object(q, key, root / getattr(q, key).relative_to('/')))
        self.enterContext(patch.object(q.session, 'SESSION', root / 'hyprland.desktop'))
        self.enterContext(patch.object(q, 'overrides', return_value=[]))
        self.enterContext(patch.object(q.subprocess, 'run'))
        self.enterContext(patch('builtins.print'))
        self.enterContext(patch.object(q, 'run', return_value='hooks/encrypt'))
        q.STATE.parent.mkdir(parents=True)
        for p, text in ((q.CONF, q.HOOKS), (q.PRESET, preset()), (q.CMD, CMD),
                        (q.PLY, 'Theme=quiet-lock'), (q.session.SESSION, DESKTOP),
                        (q.UKI, 'original'), (q.TEST, 'working test')):
            q.put(p, text.encode())
        q.put(q.EXTRA, q.OLD)

    def test_settings(self):
        for flags in ('', ' quiet', ' splash', ' quiet splash'):
            changed = q.settings(q.HOOKS, preset(), CMD + flags)
            self.assertEqual(changed[q.CMD].decode().split()[:4], CMD.split())
            for word in (b'quiet', b'splash'):
                self.assertEqual(changed[q.CMD].split().count(word), 1)
            self.assertIn(b'udev plymouth autodetect', changed[q.CONF])
            self.assertNotIn(b'--splash', changed[q.PRESET])

    def test_inactive_fallback_destination(self):
        fallback = 'fallback_uki="/boot/EFI/Linux/arch-linux-fallback.efi"'
        text = preset().replace('#fallback_options', fallback + '\n#fallback_options')
        for layout in (text, text.replace(q.SPLASH, '')):
            changed = q.settings(q.HOOKS, layout, CMD)
            self.assertEqual(changed[q.PRESET].decode(), layout.replace(q.SPLASH, 'default_options=""'))
        with self.assertRaises(ValueError):
            q.settings(q.HOOKS, text.replace("('default')", "('default' 'fallback')"), CMD)
        with self.assertRaises(ValueError):
            q.settings(q.HOOKS, text.replace('arch-linux-fallback.efi', 'other.efi'), CMD)

    def test_refuse_unknown_layouts(self):
        for c, p, k in [(q.HOOKS.replace('udev', 'systemd'), preset(), CMD),
                        (q.HOOKS, preset() + 'other=1', CMD), (q.HOOKS, preset(), 'rw')]:
            with self.assertRaises(ValueError):
                q.settings(c, p, k)

    def test_unmanaged(self):
        for p in (q.EXTRA, q.THEME / 'field.png', q.HELPER, q.session.SESSION):
            old = q.read(p)
            q.put(p, b'custom')
            with self.assertRaises(ValueError):
                q.plan()
            self.assertEqual(p.read_bytes(), b'custom')
            q.put(p, old)

    def test_recipe(self):
        q.session.repair()
        q.session.repair()
        self.assertEqual(q.session.SESSION.read_text().count('systemd-cat'), 1)
        self.assertEqual(q.session.transform(q.session.SESSION.read_text(), False), DESKTOP)
        self.assertIn('/usr/local/lib/archcrafted/quiet-session.py', (q.ASSETS / q.HOOK.name).read_text())

    def test_failed_build(self):
        with patch.object(q, 'build', side_effect=ValueError('mock')), self.assertRaises(ValueError):
            q.enable(q.plan())
        self.assertEqual(q.UKI.read_bytes(), b'original')
        self.assertEqual(q.CONF.read_text(), q.HOOKS)
        self.assertEqual(q.EXTRA.read_bytes(), q.OLD)
        self.assertFalse(q.STATE.exists())
        self.assertFalse(q.MARK.exists())
        self.assertFalse(q.HOOK.exists())

    def test_upgrade_and_rollback(self):
        with patch.object(q, 'build') as build:
            q.enable(q.plan())
            self.assertEqual(q.RECOVERY.read_bytes(), b'original')
            self.assertEqual(q.TEST.read_bytes(), b'working test')
            self.assertFalse(q.EXTRA.exists())
            self.assertEqual(q.status()[0], 'ok')
            q.session.SESSION.write_text(DESKTOP)
            self.assertEqual(q.status()[0], 'warn')
            q.session.repair()
            self.assertEqual(q.status()[0], 'ok')
            q.rollback()
            self.assertEqual(q.session.SESSION.read_text(), DESKTOP)
            self.assertEqual(q.EXTRA.read_bytes(), q.OLD)
            self.assertEqual(q.status()[0], 'info')
            build.assert_called_with(False)

    def test_staged_image(self):
        def fake(args, check):
            staged = Path(args[-1]).read_text().split('default_uki="')[1].split('"')[0]
            self.assertNotEqual(staged, str(q.UKI))
            Path(staged).write_bytes(b'new')
        q.subprocess.run.side_effect = fake
        with self.assertRaises(ValueError):
            q.build(True)
        self.assertEqual(q.UKI.read_bytes(), b'original')
        q.run.side_effect = ['\n'.join(['hooks/encrypt', 'hooks/plymouth'] +
                            [str(p)[1:] for p in q.assets() if p.parent == q.THEME]), 'quiet-lock']
        q.build(True)
        self.assertEqual(q.UKI.read_bytes(), b'new')


if __name__ == '__main__':
    unittest.main()
