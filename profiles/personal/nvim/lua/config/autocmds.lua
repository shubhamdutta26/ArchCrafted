-- Autocmds are automatically loaded on the VeryLazy event
-- Default autocmds that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/autocmds.lua
--
-- Add any additional autocmds here
-- with `vim.api.nvim_create_autocmd`
--
-- Or remove existing autocmds by their group name (which is prefixed with `lazyvim_` for the defaults)
-- e.g. vim.api.nvim_del_augroup_by_name("lazyvim_wrap_spell")

local group = vim.api.nvim_create_augroup("ArchCraftedWritingTemplates", { clear = true })

-- JSON double-quoted strings are valid YAML scalars for these titles and names.
local function yaml(value)
  return vim.json.encode(value)
end

local function author(lines, field)
  local name = vim.env.ARCHCRAFTED_AUTHOR
  if name and name ~= "" then
    table.insert(lines, 3, field .. ": " .. yaml(name))
  end
end

local function empty_buffer(buf)
  return vim.api.nvim_buf_line_count(buf) == 1 and vim.api.nvim_buf_get_lines(buf, 0, 1, false)[1] == ""
end

-- Add custom YAML header to Markdown files
vim.api.nvim_create_autocmd("BufNewFile", {
  group = group,
  pattern = "*.md",
  callback = function(event)
    if not empty_buffer(event.buf) then
      return
    end
    local date = os.date("%Y-%m-%d")

    -- Get filename without .md
    local filename = vim.fn.fnamemodify(vim.api.nvim_buf_get_name(event.buf), ":t:r")

    -- Convert hyphens/underscores to spaces
    local title = filename:gsub("[-_]", " ")

    -- Capitalize only the first character
    title = title:gsub("^%l", string.upper)

    local lines = {
      "---",
      "title: " .. yaml(title),
      "date: " .. date,
      "tags: []",
      "---",
      "",
    }

    author(lines, "author")
    vim.api.nvim_buf_set_lines(event.buf, 0, -1, false, lines)

    -- Put cursor on first line after YAML
    if vim.api.nvim_get_current_buf() == event.buf then
      vim.api.nvim_win_set_cursor(0, { #lines, 0 })
      vim.cmd("startinsert")
    end
  end,
})

-- Add custom YAML header to Quarto files
vim.api.nvim_create_autocmd("BufNewFile", {
  group = group,
  pattern = "*.qmd",
  callback = function(event)
    if not empty_buffer(event.buf) then
      return
    end
    -- Get filename without .qmd
    local filename = vim.fn.fnamemodify(vim.api.nvim_buf_get_name(event.buf), ":t:r")

    -- Convert hyphens/underscores to spaces
    local title = filename:gsub("[-_]", " ")

    -- Capitalize only the first character
    title = title:gsub("^%l", string.upper)

    -- Get requested Quarto type
    -- Default = typst
    local quarto_type = vim.env.QUARTO_TYPE or "typst"

    local lines

    if quarto_type == "revealjs" then
      -- RevealJS YAML
      lines = {
        "---",
        "title: " .. yaml(title),
        "date: today",
        "date-format: long",
        "format:",
        "  revealjs:",
        "    width: 1920",
        "    height: 1080",
        "    slide-number: true",
        "#   theme: [default, theme.scss]",
        "knitr:",
        "  opts_chunk:",
        "    dpi: 300",
        "    dev: 'ragg_png'",
        "editor:",
        "  markdown:",
        "    wrap: 72",
        "---",
        "",
        "## Some title",
        "",
        "```{r}",
        "#| label: setup",
        "",
        "library(here)",
        "library(readxl)",
        "library(readr)",
        "library(tidyr)",
        "library(dplyr)",
        "library(ggplot2)",
        "if (requireNamespace('tidyplate', quietly = TRUE)) library(tidyplate)",
        "library(ggtext)",
        "",
        "plot_font <- Sys.getenv('ARCHCRAFTED_R_FONT', unset = 'sans')",
        "",
        "theme_custom <- function(font_size = 20) {",
        "  theme_linedraw(",
        "    base_size = font_size,",
        "    base_family = plot_font",
        "  ) +",
        "  theme(",
        "    panel.grid.major.x = element_blank(),",
        "    panel.grid.minor = element_blank(),",
        "    strip.background.x = element_rect(fill = 'gray90'),",
        "    strip.background.y = element_rect(fill = 'lightblue1'),",
        "    strip.text.x = element_markdown(color = 'black'),",
        "    strip.text.y = element_markdown(color = 'black', size = 10)",
        "  )",
        "}",
        "",
        "sd_colors <- c(",
        "  '#00a5a6', '#e03d90', '#fc6538',",
        "  '#6a3ecb', '#0058dc', '#a75237'",
        ")",
        "```",
        "",
        "::: notes",
        "",
        ":::",
      }
    else
      -- Typst YAML
      lines = {
        "---",
        "title: " .. yaml(title),
        "date: today",
        "date-format: long",
        "format:",
        "  typst: default",
        "---",
        "",
        "",
      }
    end

    author(lines, quarto_type == "revealjs" and "subtitle" or "author")
    vim.api.nvim_buf_set_lines(event.buf, 0, -1, false, lines)

    -- Put cursor after YAML
    if vim.api.nvim_get_current_buf() == event.buf then
      vim.api.nvim_win_set_cursor(0, { #lines, 0 })
      vim.cmd("startinsert")
    end
  end,
})
