-- Exercise the actual personal theme selector with a small, deterministic Vim mock.
local native_vim = vim
local profile = 'profiles/personal/nvim/'
local fallback = 'archcrafted_nord'
local queued, available, broken, applied, highlights
local function reset()
    queued, available, broken, applied, highlights = {}, false, false, {}, {}
    local cmd = setmetatable({}, { __call = function(_, value) assert(value == 'highlight clear') end })
    cmd.colorscheme = function(name)
        applied[#applied + 1] = name
        if name == 'noctalia' then
            assert(available and not broken, 'unavailable generated scheme')
            vim.g.colors_name = name
        elseif name == fallback then
            dofile(profile .. 'colors/archcrafted_nord.lua')
        else
            error('unexpected scheme ' .. name)
        end
    end
    _G.vim = {
        cmd = cmd, o = {}, g = {},
        fn = {
            stdpath = function(key) assert(key == 'config'); return '/fixture/nvim' end,
            filereadable = function(path)
                assert(path == '/fixture/nvim/colors/noctalia.lua'); return available and 1 or 0
            end,
            getfsize = function() return available and 100 or -1 end,
        },
        api = { nvim_set_hl = function(ns, group, opts) assert(ns == 0); highlights[group] = opts end },
        defer_fn = function(fn, delay) assert(delay == 2000); queued[#queued + 1] = fn end,
    }
end
local function start(choice)
    local spec = dofile(profile .. 'lua/plugins/zz_archcrafted_theme.lua')[1]
    assert(spec[1] == 'LazyVim/LazyVim')
    local opts = { colorscheme = choice }
    spec.opts(nil, opts)
    if type(opts.colorscheme) == 'function' then opts.colorscheme() end
    return opts.colorscheme
end
local function tick()
    local fn = table.remove(queued, 1)
    assert(fn, 'expected scheduled retry'); fn()
end
reset()
start('tokyonight')
assert(vim.g.colors_name == fallback and vim.o.background == 'dark')
assert(highlights.Normal.bg == '#2e3440' and highlights.String.fg == '#a3be8c')
tick(); assert(#applied == 1, 'do not redraw an unchanged fallback')
available = true; tick(); assert(vim.g.colors_name == 'noctalia' and #queued == 0)
reset(); available = true; start('noctalia'); assert(vim.g.colors_name == 'noctalia' and #queued == 0)
reset(); available = true; broken = true; start('noctalia'); assert(vim.g.colors_name == fallback)
tick(); assert(vim.g.colors_name == fallback); broken = false; tick(); assert(vim.g.colors_name == 'noctalia')
reset(); start(function() error('default theme should be replaced') end)
for _ = 1, 60 do tick() end
assert(#queued == 0 and #applied == 1)
reset(); start('tokyonight'); vim.g.colors_name = 'manual'; available = true; tick()
assert(vim.g.colors_name == 'manual' and #queued == 0)
reset(); assert(start('habamax') == 'habamax' and #applied == 0 and #queued == 0)
_G.vim = native_vim
if native_vim and native_vim.api then
    -- Also verify the actual highlight definitions when Neovim is available.
    dofile(profile .. 'colors/archcrafted_nord.lua')
    assert(vim.g.colors_name == fallback and vim.o.background == 'dark')
    assert(vim.api.nvim_get_hl(0, { name = 'Normal' }).bg == 0x2e3440)
end
print('Nord fallback, generated scheme adoption, and bounded retries: OK')
