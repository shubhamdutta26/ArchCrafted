"""Explicit migration for the Arch Linux mkinitcpio + systemd-boot LUKS layout."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ASSETS = Path(__file__).resolve().parents[1] / 'config/quiet-boot'
spec = importlib.util.spec_from_file_location('quiet_session', ASSETS / 'session.py')
session = importlib.util.module_from_spec(spec)
spec.loader.exec_module(session)
CONF = Path('/etc/mkinitcpio.conf')
PRESET = Path('/etc/mkinitcpio.d/linux.preset')
CMD = Path('/etc/kernel/cmdline')
PLY = Path('/etc/plymouth/plymouthd.conf')
THEME = Path('/usr/share/plymouth/themes/quiet-lock')
HOOK = Path('/etc/pacman.d/hooks/95-archcrafted-session.hook')
HELPER = Path('/usr/local/lib/archcrafted/quiet-session.py')
STATE = Path('/var/lib/archcrafted-quiet-boot')
MARK = Path('/etc/archcrafted/quiet-boot.json')
BOOT = Path('/boot')
UKI = BOOT / 'EFI/Linux/arch-linux.efi'
RECOVERY = UKI.with_name('archcrafted-recovery.efi')
TEST = UKI.with_name('quiet-lock.efi')
EXTRA = session.SESSION.with_name('hyprland-quiet.desktop')
HOOKS = 'HOOKS=(base udev autodetect microcode modconf kms keyboard keymap consolefont block encrypt filesystems fsck)'
SPLASH = 'default_options="--splash /usr/share/systemd/bootctl/splash-arch.bmp"'
OLD = b"""[Desktop Entry]
Name=Hyprland (Quiet)
Comment=Hyprland with silent startup
Exec=/usr/bin/systemd-cat -t hyprland /usr/bin/start-hyprland
Type=Application
DesktopNames=Hyprland
Keywords=tiling;wayland;compositor;
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    require(not p.is_symlink() and p.resolve() == p, f'Unexpected link: {p}')
    return p.read_bytes() if p.exists() else None


def put(p, data, mode=0o644):
    if data is None:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    with tempfile.TemporaryDirectory(dir=p.parent) as d:
        tmp = Path(d) / 'new'
        with tmp.open('wb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        tmp.chmod(mode)
        os.replace(tmp, p)


def settings(conf, preset, cmd):
    active = [s.strip() for s in preset.splitlines() if s.strip() and not s.lstrip().startswith('#')]
    expected = ['ALL_kver="/boot/vmlinuz-linux"', "PRESETS=('default')", f'default_uki="{UKI}"']
    # PRESETS below must still select only default. Arch can leave this variable defined.
    if active[-1:] == ['fallback_uki="/boot/EFI/Linux/arch-linux-fallback.efi"']:
        active.pop()
    require(active in (expected, expected + [SPLASH]), 'Unsupported linux.preset, see docs/QUIET-BOOT.md')
    require([s.strip() for s in conf.splitlines() if re.match(r'^\s*HOOKS\+?=', s)] == [HOOKS],
            'Unsupported mkinitcpio hooks')
    words = cmd.strip().split()
    require(len(cmd.strip().splitlines()) == 1 and any(s.startswith('cryptdevice=') for s in words)
            and any(s.startswith('root=') for s in words) and not any(
                s.startswith(('plymouth.enable=0', 'disablehooks=', 'nosplash', '#')) for s in words),
            'Unexpected kernel command line')
    return {CONF: conf.replace(HOOKS, HOOKS.replace('udev ', 'udev plymouth ')).encode(),
            PRESET: preset.replace(SPLASH, 'default_options=""').encode(),
            CMD: (cmd.strip() + ''.join(' ' + s for s in ('quiet', 'splash') if s not in cmd.split()) + '\n').encode()}


def assets():
    files = {HOOK: (ASSETS / HOOK.name).read_bytes(), HELPER: (ASSETS / 'session.py').read_bytes()}
    for name in ('field.png', 'lock.png', 'dot.png', 'quiet-lock.script', 'quiet-lock.plymouth'):
        files[THEME / name] = (ASSETS / 'quiet-lock' / name).read_bytes()
    return files


def overrides():
    return list(Path('/etc/mkinitcpio.conf.d').glob('*.conf'))


def plan():
    require(not STATE.exists() and not RECOVERY.exists(), 'Existing backup found, inspect before retrying')
    require(shutil.disk_usage(BOOT).free > 2 * UKI.stat().st_size + 100 * 2**20, 'Insufficient ESP space')
    require('hooks/encrypt' in run('lsinitcpio', str(UKI)).splitlines(), 'Original UKI lacks encrypt')
    changes = settings(*(read(p).decode() for p in (CONF, PRESET, CMD)))
    require(not overrides(), 'Review mkinitcpio overrides first')
    for p, content in assets().items():
        old = read(p)
        require(old in (None, content) or (p == THEME / 'field.png' and digest(old) ==
                '508c0f1fcd1d65a9a0db65484586347bb568b2c149e7204ebba37f1417ce8083'),
                f'Unmanaged file: {p}')
        changes[p] = content
    require(read(EXTRA) in (None, OLD), 'Custom quiet session found')
    changes[EXTRA] = None
    changes[session.SESSION] = session.transform(read(session.SESSION).decode()).encode()
    return changes


def status(root=Path('/')):
    def loc(p):
        return root / p.relative_to('/')
    if not loc(MARK).exists():
        return 'info', 'Quiet Boot optional, unmanaged'
    data = json.loads(loc(MARK).read_text())
    bad = []
    for p, expected in {**assets(), **{k: None for k in (CONF, PRESET, CMD, PLY)}}.items():
        path = loc(p)
        if path.is_symlink() or not path.is_file():
            bad.append(p.name)
            continue
        try:
            actual = path.read_bytes()
        except PermissionError:
            if expected is not None:
                bad.append(p.name)
            continue
        if (actual != expected if expected is not None else digest(actual) != data[str(p)]):
            bad.append(p.name)
    path = loc(session.SESSION)
    if not path.is_file() or session.QUIET not in path.read_text().splitlines() or loc(EXTRA).exists():
        bad.append('Hyprland session')
    if (overrides() if root == Path('/') else list((root / 'etc/mkinitcpio.conf.d').glob('*.conf'))):
        bad.append('mkinitcpio overrides')
    if bad:
        return 'warn', 'Quiet Boot needs review: ' + ', '.join(bad)
    return 'ok', 'Quiet Boot readable settings match. EFI image requires privileged verification.'


def verify(image):
    files = set(run('lsinitcpio', str(image)).splitlines())
    required = {'hooks/plymouth', 'hooks/encrypt'} | {str(p)[1:] for p in assets() if p.parent == THEME}
    require(required <= files, f'Incomplete boot image: {sorted(required - files)}')
    require(run('plymouth-set-default-theme') == 'quiet-lock', 'Wrong Plymouth theme')


def check_host():
    require(not Path('/var/lib/pacman/db.lck').exists(), 'Pacman is busy')
    require(BOOT.is_mount() and run('findmnt', '-nro', 'FSTYPE', '-M', '/boot') == 'vfat'
            and UKI.is_file() and UKI.stat().st_size > 0, 'Expected mounted /boot ESP and Arch UKI')
    subprocess.run(['bootctl', '--quiet', 'is-installed'], check=True)
    entry = Path('/sys/firmware/efi/efivars/LoaderEntrySelected-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f')
    selected = entry.read_bytes()[4:].decode('utf-16-le').rstrip('\0')
    require(selected in (UKI.name, TEST.name, RECOVERY.name), 'Boot the intended systemd-boot entry first')
    secure = Path('/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c')
    require(secure.read_bytes()[4:] == b'\0', 'Secure Boot requires separate signing support')
    require(shutil.which('plymouth-set-default-theme') and shutil.which('systemd-cat'),
            'Install plymouth first with sudo pacman -S --needed plymouth')


def snapshot(paths):
    return {p: (read(p), p.stat().st_mode & 0o777 if p.exists() else 0o644) for p in paths}


def restore(saved):
    for p, (content, mode) in reversed(list(saved.items())):
        put(p, content, mode)


def build(enabled):
    # Use the real preset, including automatic config loading, with only the destination relocated.
    with tempfile.TemporaryDirectory(dir='/var/tmp') as d:
        image = Path(d) / UKI.name
        preset = Path(d) / 'linux.preset'
        preset.write_text(PRESET.read_text().replace(f'default_uki="{UKI}"', f'default_uki="{image}"'))
        subprocess.run(['mkinitcpio', '--nopost', '-p', str(preset)], check=True)
        require(image.stat().st_size > 0, 'Empty UKI')
        if enabled:
            verify(image)
        else:
            require('hooks/encrypt' in run('lsinitcpio', str(image)).splitlines(), 'No encryption hook')
        # The old image stays in place until the replacement is complete.
        put(UKI, image.read_bytes(), 0o600)


def enable(changes):
    original = snapshot([*changes, PLY])
    STATE.mkdir(mode=0o700)
    try:
        manifest = {}
        for i, (p, (content, mode)) in enumerate(original.items()):
            manifest[str(p)] = [str(i) if content is not None else None, mode]
            if content is not None:
                (STATE / str(i)).write_bytes(content)
        (STATE / 'backup.json').write_text(json.dumps(manifest))
        subprocess.run(['bootctl', 'set-default', UKI.name], check=True)
        put(RECOVERY, UKI.read_bytes(), 0o600)
        require(RECOVERY.read_bytes() == UKI.read_bytes(), 'Recovery copy mismatch')
        for p, content in changes.items():
            put(p, content, original[p][1] if p in (CONF, PRESET, CMD) else 0o644)
        subprocess.run(['plymouth-set-default-theme', 'quiet-lock'], check=True)
        record = {str(p): digest(p.read_bytes()) for p in (CONF, PRESET, CMD, PLY)}
        put(MARK, json.dumps(record).encode())
        build(True)
    except BaseException:
        restore(original)
        MARK.unlink(missing_ok=True)
        RECOVERY.unlink(missing_ok=True)
        shutil.rmtree(STATE)
        raise
    print('Quiet Boot installed. Reboot arch-linux.efi and select Hyprland. Keep recovery until verified.')


def rollback():
    require(not overrides(), 'Review mkinitcpio overrides before rollback')
    require(status()[0] == 'ok', 'Managed files changed. Compare with backups before rollback.')
    manifest = json.loads((STATE / 'backup.json').read_text())
    saved = {Path(p): ((STATE / name).read_bytes() if name else None, mode)
             for p, (name, mode) in manifest.items()}
    # Preserve any unrelated changes from newer Hyprland packages.
    saved[session.SESSION] = (session.transform(session.SESSION.read_text(), False).encode(), 0o644)
    current = snapshot(saved)
    try:
        restore(saved)
        build(False)
    except BaseException:
        restore(current)
        raise
    MARK.unlink()
    shutil.rmtree(STATE)
    print('Original settings restored. Reboot and verify before retiring the recovery copy.')


def main(action):
    require(action in ('status', 'enable', 'plan', 'verify', 'rollback'), 'Unknown action')
    if action == 'status':
        level, text = status()
        print(text)
        return int(level == 'warn')
    require(os.geteuid() == 0, 'Run through install.sh')
    os.environ.update(PATH='/usr/bin:/bin', LC_ALL='C', SYSTEMD_COLORS='0')
    os.umask(0o022)
    with open('/run/archcrafted-quiet-boot.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_host()
        require(not MARK.is_symlink() and MARK.resolve() == MARK and STATE.resolve() == STATE,
                'Unexpected Quiet Boot metadata link')
        if MARK.exists():
            if action == 'rollback':
                rollback()
            else:
                level, text = status()
                require(level == 'ok', text)
                verify(UKI)
                print('Quiet Boot configuration and UKI contents verified.')
        else:
            require(action in ('plan', 'enable'), 'Quiet Boot is not managed')
            changes = plan()
            if action == 'plan':
                print('Would configure Plymouth and quiet Hyprland, pin arch-linux.efi as default,')
                print('save archcrafted-recovery.efi and replace arch-linux.efi after validation.')
                print('Existing quiet-lock.efi stays available. No boot changes made.')
            else:
                enable(changes)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1]))
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, AttributeError) as error:
        sys.exit(f'Quiet Boot: {error}')
