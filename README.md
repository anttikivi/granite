# Granite

A rock-solid color scheme for terminal, Vim, and Neovim.

## Building

The themes are generated from [`palette.json`](palette.json). Building them
requires Python and, for the Terminal.app profile, the Swift compiler from
Xcode:

```sh
make build
```

The themes are written to `out/`. There is a dark and a light variant of each of
them.

In the light variant, the ANSI colors from black to white are reversed: black is
close to the background and white is close to the foreground, just like in the
dark variant.

## Ghostty

Copy the themes from `out/ghostty` to `~/.config/ghostty/themes` and set both of
them to follow the system appearance:

```
theme = light:granite-light,dark:granite-dark
```

## Alacritty

Import either `out/alacritty/granite-dark.toml` or
`out/alacritty/granite-light.toml`. Alacritty does not follow the system
appearance by itself, so changing between them requires an external tool.

## Neovim

`out/neovim` is a complete Neovim plugin. Add it to the runtime path and set the
color scheme:

```lua
vim.opt.rtp:prepend("~/path/to/granite/out/neovim")
vim.cmd.colorscheme("granite")
```

There are two kinds of color schemes:

- `granite` follows the value of `background`.
- `granite-dark` and `granite-light` always use the given variant and set
  `background` to match.

Use `granite` to follow the system appearance. Neovim updates `background` when
the terminal reports that its colors have changed, as long as you don't set the
option yourself. If your terminal doesn't do that, use a plugin that sets
`background` instead.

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
local colors = require("granite").colors[vim.o.background]
```

## Vim

Add `out/vim` to the runtime path and set the color scheme:

```vim
set runtimepath^=~/path/to/granite/out/vim
let g:granite_transparent = 1 " optional
colorscheme granite
```

The color schemes are the same as for Neovim: `granite` follows the value of
`background`, and `granite-dark` and `granite-light` always use the given
variant. If you don't set `background` yourself, Vim tries to detect it from the
terminal on startup.

`g:granite_transparent` only affects the Vim color scheme. In Neovim, use the
`transparent` option instead.
