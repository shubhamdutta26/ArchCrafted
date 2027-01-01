-- Run the actual Lua registration code against a mock compositor. No commands run.
local root = assert(arg[1], 'Hyprland configuration directory required')
local dump = arg[2] == '--dump'
local bindings, rules = {}, {}
local function canonical(key)
    local parts = {}
    for part in key:gmatch('[^+]+') do
        parts[#parts + 1] = part:match('^%s*(.-)%s*$'):upper()
    end
    local last = table.remove(parts)
    table.sort(parts)
    parts[#parts + 1] = last
    return table.concat(parts, '+')
end
local function repr(value)
    if type(value) == 'function' then return 'function' end
    if type(value) ~= 'table' then return tostring(value) end
    local parts = {}
    for k, v in pairs(value) do parts[#parts + 1] = k .. '=' .. repr(v) end
    table.sort(parts)
    return '{' .. table.concat(parts, ',') .. '}'
end
local function dispatcher(name)
    return setmetatable({}, {
        __index = function(_, key) return dispatcher(name .. '.' .. key) end,
        __call = function(_, ...) return { action = name, args = {...} } end,
    })
end
local function noop() end
hl = {
    bind = function(key, action, opts)
        local k = canonical(key)
        assert(not bindings[k], 'duplicate chord: ' .. k)
        bindings[k] = { action = action, opts = opts or {} }
    end,
    unbind = function(key) bindings[canonical(key)] = nil end,
    dsp = dispatcher('dsp'),
    config = noop, env = noop, on = noop, layer_rule = noop,
    window_rule = function(rule)
        if not rule.name then return end
        assert(not rules[rule.name], "duplicate window rule")
        rules[rule.name] = rule
    end,
}
local function check_all()
    for key, binding in pairs(bindings) do
        assert(type(binding.opts.description) == 'string' and binding.opts.description ~= '',
            'missing description: ' .. key)
    end
    local help = assert(bindings['SUPER+K'], 'missing help binding')
    assert(help.action.action == 'dsp.exec_cmd')
    assert(help.opts.description == 'Show keyboard shortcuts')
    assert(help.action.args[1]:find('noctalia dmenu', 1, true))
    if arg[2] == '--picker' then
        io.write(help.action.args[1])
        os.exit(0)
    end
    local browser = assert(bindings['ALT+SUPER+P'], 'missing package browser binding')
    assert(browser.opts.description == 'Package Manager')
    assert(browser.action.action == 'dsp.exec_cmd')
    assert(browser.action.args[1]:find('kitty --class archcrafted-packages', 1, true))
    assert(browser.action.args[1]:find('$HOME/.local/share/archcrafted/package-browser.sh', 1, true))
    local rule = assert(rules['archcrafted-packages'])
    assert(rule.match.class == '^archcrafted-packages$' and rule.float and rule.center)
    assert(rule.size[1] == 'monitor_w*0.8' and rule.size[2] == 'monitor_h*0.75')
end
for _, module in ipairs({'integration', 'applications', 'services'}) do
    dofile(root .. '/arch-desktop/' .. module .. '.lua')
end
if not dump then check_all() end
assert(bindings['SUPER+B'].action.args[1] == 'brave')
dofile(root .. '/personal/keybindings.lua')
assert(bindings['SUPER+B'].action.args[1] == 'python3 "$HOME/.local/share/archcrafted-bookmarks/archcrafted-bookmarks.py"')
assert(bindings['SHIFT+SUPER+B'].action.args[1] == 'brave')
if dump then
    -- Used for comparing registration snapshots, independent of descriptions.
    for key, binding in pairs(bindings) do
        local desc = binding.opts.description or ''
        binding.opts.description = nil
        print(key .. '\t' .. repr(binding.action) .. '\t' .. repr(binding.opts) .. '\t' .. desc)
    end
else
    check_all()
    assert(bindings['SHIFT+SUPER+K'].action.args[1] == 'gtk-launch zettlr')
    assert(bindings['SUPER+0'].opts.description == 'Focus workspace 10')
    assert(bindings['XF86AUDIORAISEVOLUME'].opts.repeating and bindings['XF86AUDIORAISEVOLUME'].opts.locked)
    assert(bindings['SUPER+MOUSE:272'].opts.mouse)
    local ws, special, rule, message = { id = 6, tiled_layout = 'dwindle' }
    hl.get_active_workspace = function() return ws end
    hl.get_active_special_workspace = function() return special end
    hl.workspace_rule = function(value) rule = value end
    hl.dispatch = function(value)
        assert(value.action == 'dsp.layout')
        message = value.args[1]
    end
    local function press(key) bindings[canonical(key)].action() end
    local actions = {
        ['SUPER+CTRL+mouse_up'] = 'focus l', ['SUPER+CTRL+mouse_down'] = 'focus r',
        ['SUPER+ALT+bracketleft'] = 'colresize -conf',
        ['SUPER+ALT+bracketright'] = 'colresize +conf',
    }
    for key in pairs(actions) do press(key) end
    assert(message == nil)
    press('SUPER+L')
    assert(rule.workspace == '6' and rule.layout == 'scrolling' and not rule.monitor)
    ws.tiled_layout = rule.layout
    for key, expected in pairs(actions) do
        press(key)
        assert(message == expected, key)
    end
    press('SUPER+L')
    assert(rule.workspace == '6' and rule.layout == 'dwindle')
    special, rule, message = {}, nil, nil
    press('SUPER+L')
    for key in pairs(actions) do press(key) end
    assert(not rule and not message)
    assert(bindings['CTRL+SUPER+L'].action.args[1] == 'noctalia msg session lock')
    local n = 0
    for _ in pairs(bindings) do n = n + 1 end
    print('PASS: ' .. n .. ' personal shortcuts have native descriptions; shared help and flags verified')
end
