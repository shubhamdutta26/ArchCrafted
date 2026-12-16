-- Use Noctalia's global wallpaper when displays are enabled or reconnected.
-- Select ALL in the Noctalia wallpaper picker when changing images.
local enabled = true
if not enabled or os.getenv("ARCH_DESKTOP_VERIFY_CONFIG") == "1" then return end

local previous = nil
local function quote(value)
    return "'" .. value:gsub("'", "'\\''") .. "'"
end

local function sync()
    local names = {}
    for _, monitor in ipairs(hl.get_monitors()) do
        if monitor.enabled and not monitor.is_mirror and monitor.name ~= "FALLBACK" then
            names[#names + 1] = monitor.name
        end
    end
    table.sort(names)
    local signature = table.concat(names, "\n")
    if #names == 0 or signature == previous then return end
    previous = signature

    local args = {}
    for _, name in ipairs(names) do args[#args + 1] = quote(name) end
    -- Let Noctalia discover the new Wayland outputs before querying them.
    -- Retry briefly at login; no persistent process or polling timer.
    local script = [[
sleep 1
for attempt in 1 2 3 4 5 6; do
    wallpaper=$(noctalia msg wallpaper-get 2>/dev/null) || wallpaper=
    case "$wallpaper" in
        color:#*) ;;
        /*) [ -f "$wallpaper" ] || wallpaper= ;;
        *) wallpaper= ;;
    esac
    if [ -n "$wallpaper" ]; then
        mismatch=0
        ready=1
        for output do
            current=$(noctalia msg wallpaper-get "$output" 2>/dev/null) || ready=0
            [ -n "$current" ] || ready=0
            [ "$current" = "$wallpaper" ] || mismatch=1
        done
        if [ "$ready" = 1 ]; then
            [ "$mismatch" = 0 ] && exit 0
            noctalia msg wallpaper-set "$wallpaper" >/dev/null 2>&1 && exit 0
        fi
    fi
    sleep 1
done
]]
    hl.exec_cmd("sh -c " .. quote(script) .. " sh " .. table.concat(args, " "))
end

hl.on("monitor.layout_changed", sync)
hl.on("hyprland.start", sync)
hl.on("config.reloaded", sync)
