-- SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
--
-- SPDX-License-Identifier: GPL-3.0-or-later

local M = {}

---@alias granite.Highlights table<string, vim.api.keyset.highlight>

---@class granite.Config
---Leave out the background color to use the background of the terminal.
---@field transparent? boolean
---Highlight groups to add or replace. The groups given here replace the whole
---definition of the group.
---@field highlights? granite.Highlights | fun(colors: granite.Colors): granite.Highlights
local defaults = {
    transparent = false,
    highlights = {},
}

M.config = defaults

---The hex color codes of the palette by variant.
M.colors = require("granite.colors")

---Set the options. Call this before setting the color scheme.
---@param opts? granite.Config
function M.setup(opts)
    M.config = vim.tbl_extend("force", defaults, opts or {})
end

---@param variant? string The variant to use, or `nil` to follow 'background'.
function M.load(variant)
    -- This must be before setting 'background'. Otherwise, setting it reloads
    -- the previous color scheme.
    vim.cmd.highlight("clear")

    if variant then
        vim.o.background = variant
    end

    local highlights = require("granite.highlights")
    -- There might not be a variant for the current background.
    local name = highlights[vim.o.background] and vim.o.background or "dark"
    local colors = M.colors[name]
    local groups = highlights[name].groups(colors)

    if M.config.transparent then
        for _, group in ipairs(highlights[name].inherit_bg) do
            groups[group].bg = nil
            groups[group].ctermbg = nil
        end
    end

    local custom = M.config.highlights
    if type(custom) == "function" then
        custom = custom(colors)
    end

    for group, hl in pairs(vim.tbl_extend("force", groups, custom)) do
        vim.api.nvim_set_hl(0, group, hl)
    end

    vim.g.colors_name = variant and "granite-" .. variant or "granite"
end

return M
