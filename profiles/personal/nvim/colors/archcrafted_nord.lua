-- Offline Nord Dark fallback; never overwrite Noctalia's generated colorscheme.
vim.g.colors_name = nil
vim.o.background = 'dark'
vim.cmd('highlight clear')
vim.g.colors_name = 'archcrafted_nord'
local p = {
    bg = '#2e3440', panel = '#3b4252', selection = '#434c5e', muted = '#616e88',
    fg = '#d8dee9', bright = '#eceff4', teal = '#8fbcbb', cyan = '#88c0d0',
    blue = '#81a1c1', deep = '#5e81ac', red = '#bf616a', orange = '#d08770',
    yellow = '#ebcb8b', green = '#a3be8c', purple = '#b48ead',
}
local groups = {
    Normal = { fg = p.fg, bg = p.bg }, NormalFloat = { fg = p.fg, bg = p.panel },
    FloatBorder = { fg = p.muted, bg = p.panel }, NormalNC = { link = 'Normal' },
    CursorLine = { bg = p.panel }, CursorColumn = { link = 'CursorLine' },
    ColorColumn = { link = 'CursorLine' }, Visual = { bg = p.selection },
    LineNr = { fg = p.muted }, CursorLineNr = { fg = p.yellow, bold = true },
    SignColumn = { bg = p.bg }, VertSplit = { fg = p.selection }, WinSeparator = { link = 'VertSplit' },
    StatusLine = { fg = p.fg, bg = p.selection }, StatusLineNC = { fg = p.muted, bg = p.panel },
    Pmenu = { fg = p.fg, bg = p.panel }, PmenuSel = { fg = p.bright, bg = p.selection, bold = true },
    Search = { fg = p.bg, bg = p.yellow }, IncSearch = { fg = p.bg, bg = p.cyan },
    MatchParen = { fg = p.cyan, bold = true, underline = true },
    Comment = { fg = p.muted, italic = true }, Constant = { fg = p.purple },
    String = { fg = p.green }, Character = { link = 'String' }, Number = { fg = p.purple },
    Boolean = { fg = p.blue }, Identifier = { fg = p.fg }, Function = { fg = p.cyan },
    Statement = { fg = p.blue }, Keyword = { link = 'Statement' }, Operator = { fg = p.blue },
    PreProc = { fg = p.blue }, Type = { fg = p.teal }, Special = { fg = p.orange },
    Delimiter = { fg = p.fg }, Todo = { fg = p.yellow, bold = true },
    Title = { fg = p.cyan, bold = true }, Directory = { fg = p.cyan },
    Error = { fg = p.red }, ErrorMsg = { fg = p.red }, WarningMsg = { fg = p.yellow },
    DiagnosticError = { fg = p.red }, DiagnosticWarn = { fg = p.yellow },
    DiagnosticInfo = { fg = p.cyan }, DiagnosticHint = { fg = p.teal }, DiagnosticOk = { fg = p.green },
    DiffAdd = { fg = p.green, bg = p.panel }, DiffChange = { fg = p.yellow, bg = p.panel },
    DiffDelete = { fg = p.red, bg = p.panel }, DiffText = { fg = p.cyan, bg = p.selection },
    Added = { fg = p.green }, Changed = { fg = p.yellow }, Removed = { fg = p.red },
    GitSignsAdd = { link = 'Added' }, GitSignsChange = { link = 'Changed' }, GitSignsDelete = { link = 'Removed' },
    ['@variable'] = { fg = p.fg }, ['@variable.builtin'] = { fg = p.blue },
    ['@property'] = { fg = p.teal }, ['@function'] = { link = 'Function' },
    ['@keyword'] = { link = 'Keyword' }, ['@type'] = { link = 'Type' },
    ['@string'] = { link = 'String' }, ['@comment'] = { link = 'Comment' },
    ['@number'] = { link = 'Number' }, ['@constant'] = { link = 'Constant' },
    ['@markup.heading'] = { link = 'Title' }, ['@markup.link'] = { fg = p.cyan, underline = true },
}
for group, opts in pairs(groups) do
    vim.api.nvim_set_hl(0, group, opts)
end
