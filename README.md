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

Install [`anttikivi/granite.nvim`](https://github.com/anttikivi/granite.nvim)
with your plugin manager. See its [README](neovim/README.md) for the
instructions and the configuration options.

That repository is generated from this one: every change to `main` is built and
pushed there by [a workflow](.github/workflows/neovim.yml), and pushing a tag
that starts with `v` tags the same build there. Don't make changes in it
directly.

To try out local changes, build the plugin and add it to the runtime path:

```sh
python3 build.py --neovim-only
```

```lua
vim.opt.rtp:prepend("~/path/to/granite/out/neovim")
vim.cmd.colorscheme("granite")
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
