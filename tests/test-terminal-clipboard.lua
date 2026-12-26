-- Verify focused-window shortcut dispatch, without running a real terminal.
local file = assert(io.open(arg[1], 'r'))
local text = file:read('*a'); file:close()
local block = assert(text:match('(%-%- Phase 2%.4:.-)%-%- Phase 2%.1: application launching'))
local bindings, calls, active = {}, {}, nil
hl = {
    bind = function(key, fn) bindings[key] = fn end,
    get_active_window = function() return active end,
    dispatch = function(value) calls[#calls + 1] = value end,
    dsp = { send_shortcut = function(value) return value end,
            exec_cmd = function(value) return value end },
}
assert(load(block))()
local function run(class, key, mods)
    active = class and {class = class} or nil
    calls = {}
    bindings['SUPER + ' .. key]()
    if mods then
        assert(#calls == 1 and calls[1].key == key and calls[1].mods == mods)
    else
        assert(#calls == 0)
    end
end
for _, class in ipairs({'kitty', 'org.kovidgoyal.kitty', 'Kitty', 'archcrafted-packages'}) do
    run(class, 'C', 'CTRL + SHIFT'); run(class, 'V', 'CTRL + SHIFT')
    run(class, 'A'); run(class, 'X')
end
for _, key in ipairs({'A','C','X','V'}) do run('brave-browser', key, 'CTRL') end
run(nil, 'C'); run('', 'V')
print('PASS: Kitty-safe focused clipboard shortcuts and graphical application dispatch')
