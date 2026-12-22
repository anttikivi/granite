# Granite

A rock-solid color scheme for terminal, Vim, and Neovim.

## Building

The themes are generated from [`palette.json`](palette.json). Building them
requires Python and, for the Terminal.app profile, the Swift compiler from
Xcode:

```sh
make build
```

The themes are written to `out/`.

## Neovim

`out/neovim` is a complete Neovim plugin. Add it to the runtime path and set the
color scheme:

```lua
vim.opt.rtp:prepend("~/path/to/granite/out/neovim")
vim.cmd.colorscheme("granite")
```

There are two kinds of color schemes:

- `granite` follows the value of `background`. There is only a dark variant right
  now, so it is used for the light background, too.
- `granite-dark` always uses the dark variant and sets `background` to match.

If you change `background` while Neovim is running, for example with a plugin
that follows the system appearance, use `granite`.

### Configuration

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
local colors = require("granite").colors.dark
```

## Vim

Add `out/vim` to the runtime path and set the color scheme:

```vim
set runtimepath^=~/path/to/granite/out/vim
let g:granite_transparent = 1 " optional
colorscheme granite-dark
```

`g:granite_transparent` only affects the Vim color scheme. In Neovim, use the
`transparent` option instead.
