-- SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
--
-- SPDX-License-Identifier: GPL-3.0-or-later

-- Check that the built plugin loads. Run with `nvim --clean -l neovim-test.lua`.

vim.opt.rtp:prepend(vim.fn.getcwd() .. "/out/neovim")

local function check(scheme, variant)
    vim.cmd.colorscheme(scheme)
    assert(vim.g.colors_name == scheme, scheme .. " did not load")
    assert(vim.o.background == variant, scheme .. " has a wrong background")

    local expected = require("granite").colors[variant].bg
    local actual = vim.api.nvim_get_hl(0, { name = "Normal" }).bg
    assert(
        actual and ("#%06x"):format(actual) == expected,
        scheme .. " has wrong colors for " .. variant
    )
end

check("granite-dark", "dark")
check("granite-light", "light")

for _, variant in ipairs({ "dark", "light" }) do
    vim.o.background = variant
    check("granite", variant)
end
