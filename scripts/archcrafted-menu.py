#!/usr/bin/env python3
# ArchCrafted menu - repository version
import time, hashlib, json, os, shlex, shutil, subprocess as sp, sys, tempfile
from pathlib import Path

home = Path.home()
apps = Path(os.getenv("XDG_DATA_HOME") or home/".local/share")/"applications"
prefix = "archcrafted-menu-trial-"
runner = apps/("."+prefix+"v4.py")
v3 = apps/("."+prefix+"v3.py")
previous = apps/("."+prefix+"v2.py")
old = apps/("."+prefix+"run")
marker = "X-ArchCrafted-Menu-Trial=1"
os.environ["PATH"] = str(home/".local/bin")+":"+os.environ["PATH"]
find = shutil.which


def command(name):
    """Use the installed command or its sibling in this checkout."""
    return find(name) or find(str(Path(__file__).with_name(name + ".sh")))


def commands():
    result = {}
    doctor = command("archcrafted-doctor")
    updater = command("archcrafted-update")
    if doctor:
        result["doctor"] = ("Doctor", [doctor])
        result["issues"] = ("Doctor Issues", [doctor, "--issues"])
    for key, label, name in (("updates", "Check for Updates", "archcrafted-checkupdates"),
                             ("repo", "Check Repository", "archcrafted-checkrepo")):
        if path := command(name):
            result[key] = (label, [path])
    managed = home/".local/share/archcrafted/package-browser.sh"
    package = shutil.which(str(managed)) or command("archcrafted-packages")
    if package:
        result["packages"] = ("Package Browser",[package])
    if updater:
        result["plan"] = ("Preview Migrations",[updater,"--plan"])
        result["help"] = ("Updater Help",[updater,"--help"])
        result["update"] = ("Update System",[updater])
    return result

def launch(key):
    items = commands()
    if key not in items:
        input("Command unavailable. Press Enter to close.")
        return
    _, args = items[key]
    print(shlex.join(args),flush=True)
    if key=="update" and input("Run the standard system update? [y/N] ").lower() not in ("y","yes"):
        return
    try:
        code = sp.call(args,cwd=home)
        if key=="packages" and code in (0,130): return
        print("Exit code",code)
    except OSError as e:
        print(e)
    input("Press Enter to close ")


target = home / ".local/bin/archcrafted-menu"
config = Path(os.getenv("XDG_CONFIG_HOME") or home/".config")/"hypr/hyprland.lua"
title = "ArchCrafted tools"
block = '''-- BEGIN archcrafted-menu
hl.bind("SUPER + M", hl.dsp.exec_cmd('"$HOME/.local/bin/archcrafted-menu"'), { description = "ArchCrafted tools" })
-- END archcrafted-menu
'''


descriptions = {
    "doctor": "Run all desktop health checks",
    "issues": "Show only warnings and failures",
    "updates": "List available official and AUR updates",
    "repo": "Check ArchCrafted commits and releases",
    "packages": "Search, preview and install packages",
    "plan": "See pending changes without applying them",
    "help": "Show updater options and their uses",
    "update": "Confirm and run the system upgrade",
}


def menu():
    items = commands()
    # Noctalia displays a subtitle and returns the complete tab-separated row.
    choices = {f"{label}\t{descriptions[key]}": key for key, (label, _) in items.items()}
    if not choices:
        sys.exit("No ArchCrafted commands found.")
    result = sp.run(["noctalia", "dmenu", "-p", "ArchCrafted"],
                    input="\n".join(choices)+"\n", text=True, stdout=sp.PIPE)
    key = choices.get(result.stdout.rstrip("\n"))
    if result.returncode == 1 or not key:
        if result.returncode > 1:
            sys.exit("Noctalia dmenu failed.")
        return
    if result.returncode:
        return
    args = ["kitty", "--title", "ArchCrafted " + items[key][0]]
    if key == "packages":
        args.extend(["--class", "archcrafted-packages"])
    os.execvp("kitty", args+[sys.executable, "-I", "-B", str(Path(__file__).resolve()), "run", key])


def hypr(*args):
    return sp.check_output(["hyprctl", *args], text=True, timeout=6).strip()


def config_errors():
    messages = json.loads(hypr("-j", "configerrors"))
    if not isinstance(messages, list) or not all(isinstance(m, str) for m in messages):
        raise ValueError(f"Unexpected Hyprland configuration report: {messages!r}")
    return "\n".join(m.strip() for m in messages if m.strip())


def bindings():
    return [b for b in json.loads(hypr("-j", "binds"))
            if (b.get("modmask")==64 or b.get("ignoreMods") or b.get("ignore_mods"))
            and (str(b.get("key")).lower()=="m" or b.get("keycode")==58)]


def legacy_files():
    if not apps.is_absolute(): sys.exit("Use an absolute XDG_DATA_HOME")
    files = {apps/(prefix+k+".desktop"):None for k in
             ["doctor","status","updates","repo","update","help","menu","issues","plan","packages"]}
    files[v3]=None
    files[previous]=None
    files[old]=None
    files[runner]=None
    for p in files:
        if p.is_symlink(): sys.exit("Unexpected symlink "+str(p))
        if not p.exists(): continue
        if p==old:
            valid=hashlib.sha256(p.read_bytes()).hexdigest()=="6343ac2e8c940b7a3cfc1fdc2d089b85692d6d9e59b41b0889329d3664000659"
        elif p==runner:
            valid=p.read_text().startswith("#!/usr/bin/env python3\n# ArchCrafted menu trial v4\n")
        elif p==v3:
            valid=p.read_text().startswith("#!/usr/bin/env python3\n# ArchCrafted menu trial v3\n")
        elif p==previous:
            valid=p.read_text().startswith("#!/usr/bin/env python3\n# ArchCrafted menu trial v2\n")
        else:
            valid=marker in p.read_text().splitlines()
        if not valid: sys.exit("Unrecognized file "+str(p))
    return [p for p in files if p.exists()]


def write_file(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.chmod(tmp.name, mode)
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


standalone = "0a67a74c84170b9a9cad6170489dcc81e904f769dc4fecc35b76dbc89c582cdf"
launcher = Path(__file__).resolve().with_suffix(".sh")


def previous_command():
    if os.geteuid() == 0:
        sys.exit("Run as the desktop user, without sudo.")
    if any(p.is_symlink() for p in (home/".local", target.parent)):
        sys.exit(f"Preserving linked directory for {target}")
    if not os.access(launcher, os.X_OK) or launcher.is_symlink():
        sys.exit(f"Missing executable launcher: {launcher}")
    if target.is_symlink():
        if os.readlink(target) != str(launcher):
            sys.exit(f"Preserving unrelated symlink {target}")
    elif target.exists():
        if target.is_file() and target.stat().st_uid == os.getuid():
            data = target.read_bytes()
            if hashlib.sha256(data).hexdigest() == standalone:
                return data, target.stat().st_mode & 0o777
        sys.exit(f"Preserving custom command {target}. Review it before installing.")
    return None


def activate():
    """One-time adoption on a running personal desktop, including Stow."""
    keymap = config.parent/"personal/keybindings.lua"
    tracked = Path(__file__).resolve().parents[1]/"dotfiles/hypr/.config/hypr/personal/keybindings.lua"
    line = block.splitlines(keepends=True)[1].encode()
    if not config.is_absolute() or not config.is_file() or not keymap.is_file():
        sys.exit("Expected the ArchCrafted personal profile. See docs/ARCHCRAFTED-MENU.md.")
    cfg = config.resolve(strict=True)
    keys = keymap.resolve(strict=True)
    before = cfg.read_bytes()
    current = keys.read_bytes()
    expected = tracked.read_bytes()
    if expected.count(line)!=1 or current not in (expected, expected.replace(line,b"")):
        sys.exit("Personal keymap differs. Review your desktop migration first.")
    cleaned = before.replace(block.encode(),b"").replace(block.replace("SUPER + M","SUPER + A").encode(),b"")
    if b"archcrafted-menu" in cleaned:
        sys.exit("Review custom menu references in "+str(cfg))
    legacy = legacy_files()
    if not find("kitty") or not find("noctalia") or not commands():
        sys.exit("Need Kitty, Noctalia and at least one ArchCrafted command.")
    if errors := config_errors():
        sys.exit(errors)
    if any(b.get("description")!=title for b in bindings()):
        sys.exit("Super+M already in use. Review your shortcuts.")
    previous_file = previous_command()
    linked = False
    changes = [(p, old_data, new_data, p.stat().st_mode & 0o777)
               for p,old_data,new_data in ((cfg,before,cleaned),(keys,current,expected))
               if old_data!=new_data]
    if changes or previous_file:
        backup = home/".local/state/archcrafted-menu"/str(time.time_ns())
        backup.mkdir(parents=True,mode=0o700)
        for path,data,_,_ in changes:
            write_file(backup/path.name,data,0o600)
        if previous_file:
            write_file(backup/target.name,previous_file[0],0o600)
        print("Configuration backup:",backup)
    try:
        target.parent.mkdir(parents=True,exist_ok=True)
        if previous_file:
            if previous_command() != previous_file:
                raise RuntimeError("Command changed during setup")
            target.unlink()
        if not target.is_symlink():
            target.symlink_to(launcher)
            linked = True
        for path,data,new,mode in changes:
            if path.read_bytes()!=data:
                raise RuntimeError("Config changed during setup")
            write_file(path,new,mode)
        hypr("reload")
        for _ in range(20):
            time.sleep(0.15)
            active = bindings()
            errors = config_errors()
            if not errors and len(active)==1 and active[0].get("description")==title:
                break
        else:
            raise RuntimeError(errors or "Could not verify Super+M")
    except BaseException:
        if linked and target.is_symlink() and os.readlink(target)==str(launcher):
            target.unlink()
        if previous_file and not os.path.lexists(target):
            write_file(target,*previous_file)
        for path,data,new,mode in changes:
            if path.read_bytes()==new:
                write_file(path,data,mode)
        hypr("reload")
        raise
    for path in legacy:
        path.unlink(missing_ok=True)
    print("Super+M verified. Removed",len(legacy),"trial files.")


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if not args:
            menu()
        elif len(args)==2 and args[0]=="run":
            launch(args[1])
        elif args == ["--activate"]:
            activate()
        elif args in (["--help"],["-h"]):
            print("Usage: archcrafted-menu [--activate]")
        else:
            sys.exit("Run archcrafted-menu without arguments.")
    except (OSError, ValueError, RuntimeError, sp.SubprocessError) as error:
        sys.exit(str(error))
