# Granite for Neovim

A rock-solid color scheme for Neovim, with a dark and a light variant.

This repository is generated from
[`anttikivi/granite`](https://github.com/anttikivi/granite), which also has the
theme for Vim and terminals. Please open issues and pull requests there: changes
made here are overwritten.

## Installation

With [lazy.nvim](https://github.com/folke/lazy.nvim):

```lua
{
    "anttikivi/granite.nvim",
    lazy = false,
    priority = 1000,
    config = function()
        vim.cmd.colorscheme("granite")
    end,
}
```

With `vim.pack` in Neovim 0.12 or later:

```lua
vim.pack.add({ "https://github.com/anttikivi/granite.nvim" })
vim.cmd.colorscheme("granite")
```

## Usage

There are two kinds of color schemes:

- `granite` follows the value of `background`.
- `granite-dark` and `granite-light` always use the given variant and set
  `background` to match.

Use `granite` to follow the system appearance. Neovim updates `background` when
the terminal reports that its colors have changed, as long as you don't set the
option yourself. If your terminal doesn't do that, use a plugin that sets
`background` instead.

## Configuration

Calling `setup` is only needed for changing the default options. Call it before
setting the color scheme.

```lua
require("granite").setup({
    -- Leave out the background color to use the background of the terminal.
    transparent = false,

    -- Highlight groups to add or replace, either as a table or as a function
    -- that receives the colors of the current variant.
    highlights = function(colors)
        return {
            Comment = { fg = colors.gray, italic = true },
        }
    end,
})
```

The groups in `highlights` take the same values as `vim.api.nvim_set_hl()` and
replace the whole definition of the group instead of being merged with it.

The palette is also available as hex color codes:

```lua
local colors = require("granite").colors[vim.o.background]
```
