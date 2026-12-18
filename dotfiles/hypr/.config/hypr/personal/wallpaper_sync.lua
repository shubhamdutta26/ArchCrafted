-- Use Noctalia's global wallpaper when displays are enabled or reconnected.
-- Select ALL in the Noctalia wallpaper picker when changing images.
if ARCH_DESKTOP_SYNC_WALLPAPER == false or os.getenv("ARCH_DESKTOP_VERIFY_CONFIG") == "1" then return end
local monitor_api = require("personal.monitors")

-- A short-lived worker queries live outputs AFTER acquiring the session
-- lock, never operating on a topology captured by an earlier config load.
-- Python is already a required ArchCrafted application prerequisite.
local worker = [[
import json
import os
import re
import subprocess
import time

def query(*args):
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                text=True, timeout=2, check=True)
        return result.stdout.rstrip("\r\n")
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None

def outputs():
    text = query("hyprctl", "-j", "monitors")
    if text is None:
        return ()
    try:
        data = json.loads(text)
        if not isinstance(data, list):
            return ()
        return tuple(sorted({
            m["name"] for m in data
            if isinstance(m, dict) and isinstance(m.get("name"), str)
            and m["name"] and m["name"] != "FALLBACK" and not m["name"].startswith("HEADLESS")
            and not m.get("disabled", False) and m.get("mirrorOf") in (None, "", "none")
        }))
    except (ValueError, TypeError):
        return ()

def valid_wallpaper(value):
    return bool(value and "\n" not in value and (
        re.fullmatch(r"color:#[a-fA-F0-9]{6}([a-fA-F0-9]{2})?", value)
        or (value.startswith("/") and os.path.isfile(value))
    ))

def sync_once():
    names = outputs()
    wallpaper = query("noctalia", "msg", "wallpaper-get")
    if not names or not valid_wallpaper(wallpaper):
        return False
    current = [query("noctalia", "msg", "wallpaper-get", name) for name in names]
    if not all(current):
        return False
    if all(value == wallpaper for value in current):
        return True
    # Avoid applying a stale wallpaper or topology after a rapid hotplug.
    if outputs() != names or query("noctalia", "msg", "wallpaper-get") != wallpaper:
        return False
    return query("noctalia", "msg", "wallpaper-set", wallpaper) is not None

def run():
    for attempt in range(6):
        time.sleep(1)
        if sync_once():
            return True
    return False

if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
]]

-- Two advisory locks in the private per-user runtime directory allow one
-- active worker and at most one waiting worker. A waiting worker queries
-- the latest topology after obtaining the lock; rapid events/reloads are
-- coalesced rather than accumulating concurrent or stale jobs.
local launcher = [[
set -eu
runtime=${XDG_RUNTIME_DIR:-}
session=${HYPRLAND_INSTANCE_SIGNATURE:-}
case "$session" in ''|*[!a-zA-Z0-9_.-]*) exit 0 ;; esac
[ -n "$runtime" ] && [ -d "$runtime" ] && [ ! -L "$runtime" ] || exit 0
[ "$(stat -c '%u:%a' -- "$runtime")" = "$(id -u):700" ] || exit 0
umask 077
base="$runtime/archcrafted-wallpaper-$session"
for lock in "$base.queue" "$base.worker"; do
    [ ! -L "$lock" ] && { [ ! -e "$lock" ] || [ -f "$lock" ]; } || exit 0
done
exec 9>>"$base.queue"
flock -n 9 || exit 0
exec 8>>"$base.worker"
flock -w 20 8 || exit 0
flock -u 9
exec 9>&-
# Inherit fd 8 until the bounded worker (including any child IPC) exits.
exec timeout -k 2s 15s python3 -I -c "$1"
]]

local previous
local function quote(value)
    return "'" .. value:gsub("'", "'\\''") .. "'"
end

local function sync()
    local names = {}
    for _, monitor in ipairs(monitor_api.active_outputs()) do
        names[#names + 1] = monitor.name
    end
    table.sort(names)
    if #names == 0 then previous = nil; return end
    local signature = table.concat(names, "\n")
    if signature == previous then return end
    previous = signature
    hl.exec_cmd("sh -c " .. quote(launcher) .. " sh " .. quote(worker))
end

hl.on("monitor.layout_changed", sync)
hl.on("hyprland.start", sync)
hl.on("config.reloaded", sync)
