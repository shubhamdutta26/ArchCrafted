-- Options are automatically loaded before lazy.nvim startup.
-- Neovim's normal clipboard provider uses wl-copy/wl-paste on Wayland.
-- Keep a user-supplied remote clipboard module optional; do not mask its errors.
if vim.fn.filereadable(vim.fn.stdpath("config") .. "/lua/config/remote_clipboard.lua") == 1 then
  require("config.remote_clipboard").setup()
end

vim.opt.relativenumber = false
vim.g.autoformat = false
vim.opt.wrap = true
vim.opt.linebreak = true
vim.opt.breakindent = true
vim.opt.textwidth = 0
