-- The personal profile defaults to Nord before the shell has a community cache.
-- Keep Noctalia's own generated files and plugin spec intact.
local fallback = 'archcrafted_nord'
local function use_noctalia()
    local file = vim.fn.stdpath('config') .. '/colors/noctalia.lua'
    if vim.fn.filereadable(file) ~= 1 or vim.fn.getfsize(file) <= 0 then
        return false, false
    end
    local ok = pcall(vim.cmd.colorscheme, 'noctalia')
    return ok and vim.g.colors_name == 'noctalia', true
end

return {
    {
        'LazyVim/LazyVim',
        opts = function(_, opts)
            -- Respect an explicitly selected different colorscheme.
            if type(opts.colorscheme) == 'string' and opts.colorscheme ~= 'noctalia'
                and opts.colorscheme ~= 'tokyonight' and opts.colorscheme ~= fallback then
                return
            end
            opts.colorscheme = function()
                if use_noctalia() then
                    return
                end
                vim.cmd.colorscheme(fallback)
                -- First-login generation can finish while this editor is open.
                -- Stop once it succeeds, after two minutes, or on a manual theme change.
                local attempts = 0
                local function retry()
                    if vim.g.colors_name ~= fallback then
                        return
                    end
                    attempts = attempts + 1
                    local ready, tried = use_noctalia()
                    if ready then
                        return
                    end
                    -- Only reset highlights if a broken scheme was actually attempted.
                    if tried then
                        vim.cmd.colorscheme(fallback)
                    end
                    if attempts < 60 then
                        vim.defer_fn(retry, 2000)
                    end
                end
                vim.defer_fn(retry, 2000)
            end
        end,
    },
}
