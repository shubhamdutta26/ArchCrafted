-- Run in a clean Neovim instance: no plugins, user config, or persistent state.
local root = vim.fn.getcwd() .. '/profiles/personal/nvim/lua/config/'
vim.env.ARCHCRAFTED_AUTHOR = 'Example: "quoted"'
vim.env.QUARTO_TYPE = nil
dofile(root .. 'options.lua')
dofile(root .. 'keymaps.lua')
dofile(root .. 'autocmds.lua')
dofile(root .. 'autocmds.lua') -- the augroup must not duplicate templates
assert(vim.opt.wrap:get() and vim.opt.linebreak:get() and vim.opt.breakindent:get())
assert(not vim.opt.relativenumber:get() and vim.opt.textwidth:get() == 0)
assert(vim.g.autoformat == false)
assert(vim.fn.maparg('jj', 'i') == '<Esc>')
local function template(name, kind)
  vim.env.QUARTO_TYPE = kind
  vim.cmd('enew!')
  vim.api.nvim_buf_set_name(0, name)
  vim.api.nvim_exec_autocmds('BufNewFile', { buffer = 0 })
  return table.concat(vim.api.nvim_buf_get_lines(0, 0, -1, false), '\n')
end
local md = template('sample-title.md')
assert(md:find('title: "Sample title"', 1, true))
assert(md:find('author: "Example: \\"quoted\\""', 1, true))
assert(md:find('tags: []', 1, true))
assert(template('typst.qmd'):find('typst: default', 1, true))
local slide = template('slides.qmd', 'revealjs')
assert(slide:find('width: 1920', 1, true) and slide:find('subtitle:', 1, true))
assert(slide:find('plot_font', 1, true))
vim.env.ARCHCRAFTED_AUTHOR = nil
assert(not template('anonymous.md'):find('author:', 1, true))
vim.api.nvim_buf_set_lines(0, 0, -1, false, { 'existing content' })
vim.api.nvim_exec_autocmds('BufNewFile', { buffer = 0 })
assert(vim.api.nvim_get_current_line() == 'existing content')
print('PASS: native Neovim personal writing templates and options')
