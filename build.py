#!/usr/bin/env python3

# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

import argparse
import json
import math
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple, TypedDict, cast

SOURCE_FILE = "palette.json"
OUTPUT_DIR = "out"
NEOVIM_DIR = "neovim"
LICENSE_FILE = "LICENSE"

ANSI_NAMES = (
    "black",
    "red",
    "green",
    "yellow",
    "blue",
    "magenta",
    "cyan",
    "white",
    "bright_black",
    "bright_red",
    "bright_green",
    "bright_yellow",
    "bright_blue",
    "bright_magenta",
    "bright_cyan",
    "bright_white",
)

TERMINAL_PROFILE_COLOR_NAMES = {
    "black": "ANSIBlackColor",
    "red": "ANSIRedColor",
    "green": "ANSIGreenColor",
    "yellow": "ANSIYellowColor",
    "blue": "ANSIBlueColor",
    "magenta": "ANSIMagentaColor",
    "cyan": "ANSICyanColor",
    "white": "ANSIWhiteColor",
    "bright_black": "ANSIBrightBlackColor",
    "bright_red": "ANSIBrightRedColor",
    "bright_green": "ANSIBrightGreenColor",
    "bright_yellow": "ANSIBrightYellowColor",
    "bright_blue": "ANSIBrightBlueColor",
    "bright_magenta": "ANSIBrightMagentaColor",
    "bright_cyan": "ANSIBrightCyanColor",
    "bright_white": "ANSIBrightWhiteColor",
}


class OKLCH(NamedTuple):
    l: float
    c: float
    h: float


class Oklab(NamedTuple):
    l: float
    a: float
    b: float


class SRGB(NamedTuple):
    r: float
    g: float
    b: float


class RGB8(NamedTuple):
    r: int
    g: int
    b: int


class Highlight(NamedTuple):
    name: str
    link: str | None = None
    fg: str | None = None
    bg: str | None = None
    attrs: Sequence[str] = ()
    inherit_bg: bool = False
    sp: str | None = None
    blend: int | None = None


class ColorSpec(NamedTuple):
    """A color as it is defined in the source file."""

    oklch: OKLCH
    indexed256: int | None = None


class Color(TypedDict):
    """A color compiled to all of the representations used by the exports."""

    oklch: OKLCH
    oklab: Oklab
    rgb: RGB8
    hex: str
    indexed256: int


class TerminalColors(TypedDict):
    """The names of the palette colors for the special terminal colors."""

    bg: str
    fg: str
    cursor_bg: str
    cursor_fg: str
    selection_bg: str
    selection_fg: str


class CtermAdjustment(NamedTuple):
    lightness_offset: float = 0.0
    chroma_offset: float = 0.0
    hue_offset: float = 0.0
    background: str = "bg"
    min_lightness_gap: float | None = None


class CtermOverride(NamedTuple):
    fg: CtermAdjustment | None = None
    bg: CtermAdjustment | None = None


class Source(NamedTuple):
    """The parsed contents of the source file."""

    name: str
    variants: Sequence[str]
    # Color definitions, or names of other colors for aliases, by variant.
    palette: Mapping[str, Mapping[str, ColorSpec | str]]
    terminal: TerminalColors
    # Overrides for the highlight groups by variant.
    cterm_overrides: Mapping[str, Mapping[str, CtermOverride]]


def parse_object(value: object, what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"{what} must be an object")
    # The keys of JSON objects are always strings.
    return cast("dict[str, object]", value)


def parse_list(value: object, what: str) -> list[object]:
    if not isinstance(value, list):
        raise TypeError(f"{what} must be a list")
    return cast("list[object]", value)


def parse_string(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{what} must be a string")
    return value


def parse_number(value: object, what: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{what} must be a finite number")
    return float(value)


def parse_color(value: object, name: str) -> ColorSpec | str:
    if isinstance(value, str):
        return value

    if isinstance(value, list):
        spec: dict[str, object] = {"oklch": cast("list[object]", value)}
    elif isinstance(value, dict):
        spec = parse_object(cast("object", value), name)
    else:
        raise TypeError(f"invalid color definition: {name!r}")

    # TODO: Reject unknown spec fields.

    components = parse_list(spec["oklch"], f"OKLCH color for {name!r}")
    if len(components) != 3:
        raise ValueError(f"OKLCH color for {name!r} must contain three numbers")

    l, c, h = (parse_number(x, f"OKLCH component for {name!r}") for x in components)
    oklch = OKLCH(l, c, h)

    if "indexed256" not in spec:
        return ColorSpec(oklch)

    indexed256 = spec["indexed256"]
    if (
        isinstance(indexed256, bool)
        or not isinstance(indexed256, int)
        or not 0 <= indexed256 <= 255
    ):
        raise ValueError(
            f"indexed256 for {name!r} must be an integer between 0 and 255"
        )

    return ColorSpec(oklch, indexed256)


def parse_terminal_colors(value: object) -> TerminalColors:
    fields = parse_object(value, "terminal")

    def color(key: str) -> str:
        return parse_string(fields[key], f"terminal color {key!r}")

    return {
        "bg": color("bg"),
        "fg": color("fg"),
        "cursor_bg": color("cursor_bg"),
        "cursor_fg": color("cursor_fg"),
        "selection_bg": color("selection_bg"),
        "selection_fg": color("selection_fg"),
    }


def parse_cterm_adjustment(value: object, what: str) -> CtermAdjustment:
    fields = parse_object(value, what)

    unknown = set(fields) - set(CtermAdjustment._fields)
    if unknown:
        raise ValueError(f"unknown Vim color override fields: {unknown}")

    def number(key: str) -> float:
        return parse_number(fields.get(key, 0.0), key)

    gap = None
    if "min_lightness_gap" in fields:
        gap = number("min_lightness_gap")
        if not 0.0 <= gap <= 1.0:
            raise ValueError("min_lightness_gap must be between 0 and 1")
    elif "background" in fields:
        raise ValueError("background requires min_lightness_gap")

    return CtermAdjustment(
        lightness_offset=number("lightness_offset"),
        chroma_offset=number("chroma_offset"),
        hue_offset=number("hue_offset"),
        background=parse_string(fields.get("background", "bg"), "background"),
        min_lightness_gap=gap,
    )


def parse_cterm_override(value: object, group: str) -> CtermOverride:
    fields = parse_object(value, f"highlight override for {group}")

    unknown = set(fields) - set(CtermOverride._fields)
    if unknown:
        raise ValueError(f"unknown fields for {group}: {unknown}")

    def adjustment(key: str) -> CtermAdjustment | None:
        field = fields.get(key)
        if field is None:
            return None
        return parse_cterm_adjustment(field, f"{key} override for {group}")

    return CtermOverride(adjustment("fg"), adjustment("bg"))


def parse_source(value: object) -> Source:
    src = parse_object(value, "source")
    variants = [
        parse_string(variant, "variant")
        for variant in parse_list(src["variants"], "variants")
    ]
    palettes = parse_object(src["palette"], "palette")
    vim = parse_object(src.get("vim", {}), "vim")

    palette: dict[str, Mapping[str, ColorSpec | str]] = {}
    cterm_overrides: dict[str, Mapping[str, CtermOverride]] = {}

    for variant in variants:
        colors = parse_object(palettes[variant], f"palette for {variant!r}")
        palette[variant] = {
            name: parse_color(color, name) for name, color in colors.items()
        }

        vim_variant = parse_object(vim.get(variant, {}), f"vim for {variant!r}")
        overrides = parse_object(
            vim_variant.get("cterm_overrides", {}), "cterm_overrides"
        )
        cterm_overrides[variant] = {
            group: parse_cterm_override(override, group)
            for group, override in overrides.items()
        }

    return Source(
        name=parse_string(src["name"], "name"),
        variants=variants,
        palette=palette,
        terminal=parse_terminal_colors(src["terminal"]),
        cterm_overrides=cterm_overrides,
    )


def oklch_to_oklab(value: OKLCH) -> Oklab:
    if not all(math.isfinite(x) for x in value):
        raise ValueError("OKLCH color components must be finite")

    l, c, h = value

    if not 0.0 <= l <= 1.0:
        raise ValueError("expected 0 <= L <= 1 in OKLCH")

    if c < 0.0:
        raise ValueError("expected C >= 0 in OKLCH")

    rad = math.radians(h % 360.0)

    return Oklab(l, c * math.cos(rad), c * math.sin(rad))


def oklab_to_linear_srgb(value: Oklab) -> SRGB:
    l, a, b = value

    # https://bottosson.github.io/posts/oklab/
    l2 = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (l - 0.0894841775 * a - 1.2914855480 * b) ** 3

    return SRGB(
        +4.0767416621 * l2 - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l2 + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l2 - 0.7034186147 * m + 1.7076147010 * s,
    )


def in_srgb_gamut(value: SRGB) -> bool:
    epsilon = 1e-7
    return all(-epsilon <= x <= 1.0 + epsilon for x in value)


def srgb_encode(value: float) -> float:
    """
    Encode the given RGB color value as a non-linear sRGB color for 8-bit
    representation.
    """
    if value <= 0.0031308:
        return 12.92 * value
    return 1.055 * math.pow(value, 1.0 / 2.4) - 0.055


def srgb_decode(value: float) -> float:
    if value <= 0.04045:
        return value / 12.92
    return math.pow((value + 0.055) / 1.055, 2.4)


def oklab_to_rgb(value: Oklab) -> RGB8:
    # TODO: Assert that these are valid, too.
    l, a, b = value

    if l == 0.0:
        return RGB8(0, 0, 0)
    if l == 1.0:
        return RGB8(255, 255, 255)

    rgb = oklab_to_linear_srgb(value)

    if not in_srgb_gamut(rgb):
        low, high = 0.0, 1.0
        for _ in range(32):
            scale = (low + high) / 2.0
            candidate = oklab_to_linear_srgb(Oklab(l, a * scale, b * scale))
            if in_srgb_gamut(candidate):
                low = scale
            else:
                high = scale
        rgb = oklab_to_linear_srgb(Oklab(l, a * low, b * low))

    return RGB8(*(round(255.0 * srgb_encode(min(1.0, max(0.0, x)))) for x in rgb))


def rgb_to_oklab(value: RGB8) -> Oklab:
    r, g, b = (srgb_decode(x / 255.0) for x in value)

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l, m, s = (math.pow(x, 1.0 / 3.0) for x in (l, m, s))

    return Oklab(
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def palette_256color() -> Mapping[int, RGB8]:
    result: dict[int, RGB8] = {}
    levels = (0, 95, 135, 175, 215, 255)

    for r in range(6):
        for g in range(6):
            for b in range(6):
                index = 16 + 36 * r + 6 * g + b
                result[index] = RGB8(levels[r], levels[g], levels[b])

    for i in range(24):
        gray = 8 + 10 * i
        result[232 + i] = RGB8(gray, gray, gray)

    return result


COLOR256_SEARCH_ENTRIES = tuple(
    (i, rgb_to_oklab(rgb)) for i, rgb in sorted(palette_256color().items())
)


def rgb_as_hex(value: RGB8) -> str:
    return "#{:02x}{:02x}{:02x}".format(*value)


def resolve_name(palette: Mapping[str, ColorSpec | str], name: str) -> str:
    seen: set[str] = set()
    current = name
    while isinstance(target := palette.get(current), str):
        if current in seen:
            raise ValueError(f"color alias cycle detected at {current!r}")
        seen.add(current)
        current = target
    if current not in palette:
        raise KeyError(f"unknown color target {current!r} referenced by {name!r}")
    return current


def nearest_indexed256(value: Oklab) -> int:
    return min(
        COLOR256_SEARCH_ENTRIES,
        key=lambda entry: sum((x - y) ** 2 for x, y in zip(value, entry[1])),
    )[0]


def compile_palette(palette: Mapping[str, ColorSpec | str]) -> dict[str, Color]:
    result: dict[str, Color] = {}

    for name, value in palette.items():
        if isinstance(value, str):
            continue

        lab = oklch_to_oklab(value.oklch)
        rgb = oklab_to_rgb(lab)
        indexed256 = value.indexed256
        if indexed256 is None:
            indexed256 = nearest_indexed256(rgb_to_oklab(rgb))

        result[name] = {
            "oklch": value.oklch,
            "oklab": lab,
            "rgb": rgb,
            "hex": rgb_as_hex(rgb),
            "indexed256": indexed256,
        }

    for name, value in palette.items():
        if isinstance(value, str):
            target = resolve_name(palette, value)
            result[name] = result[target]

    return result


def export_alacritty(palette: Mapping[str, Color], term_colors: TerminalColors) -> str:
    """Export one, given variant of the color theme as an Alacritty theme."""
    result: list[str] = []

    result.append("[colors.primary]")
    result.append('background = "{}"'.format(palette[term_colors["bg"]]["hex"]))
    result.append('foreground = "{}"'.format(palette[term_colors["fg"]]["hex"]))
    result.append("")
    result.append("[colors.cursor]")
    result.append('text = "{}"'.format(palette[term_colors["cursor_fg"]]["hex"]))
    result.append('cursor = "{}"'.format(palette[term_colors["cursor_bg"]]["hex"]))
    result.append("")
    result.append("[colors.selection]")
    result.append('text = "{}"'.format(palette[term_colors["selection_fg"]]["hex"]))
    result.append(
        'background = "{}"'.format(palette[term_colors["selection_bg"]]["hex"])
    )
    result.append("")
    result.append("[colors.normal]")

    for i in range(8):
        name = ANSI_NAMES[i]
        result.append('{} = "{}"'.format(name, palette[name]["hex"]))

    result.append("")
    result.append("[colors.bright]")

    for i in range(8):
        name = ANSI_NAMES[i]
        result.append('{} = "{}"'.format(name, palette[f"bright_{name}"]["hex"]))

    return "\n".join(result) + "\n"


def export_ghostty(palette: Mapping[str, Color], term_colors: TerminalColors) -> str:
    """Export one, given variant of the color theme as a Ghostty theme."""
    result: list[str] = []

    result.append("background = {}".format(palette[term_colors["bg"]]["hex"]))
    result.append("foreground = {}".format(palette[term_colors["fg"]]["hex"]))
    result.append("cursor-color = {}".format(palette[term_colors["cursor_bg"]]["hex"]))
    result.append("cursor-text = {}".format(palette[term_colors["cursor_fg"]]["hex"]))
    result.append(
        "selection-background = {}".format(palette[term_colors["selection_bg"]]["hex"])
    )
    result.append(
        "selection-foreground = {}".format(palette[term_colors["selection_fg"]]["hex"])
    )

    for i, name in enumerate(ANSI_NAMES):
        result.append("palette = {}={}".format(i, palette[name]["hex"]))

    return "\n".join(result) + "\n"


def terminal_profile_color(value: Color) -> dict[str, float]:
    c = value["rgb"]
    return {
        "r": c.r / 255,
        "g": c.g / 255,
        "b": c.b / 255,
    }


def export_terminal_profile(
    path: Path,
    name: str,
    palette: Mapping[str, Color],
    term_colors: TerminalColors,
) -> None:
    colors = {
        "BackgroundColor": terminal_profile_color(palette[term_colors["bg"]]),
        "TextColor": terminal_profile_color(palette[term_colors["fg"]]),
        "TextBoldColor": terminal_profile_color(palette[term_colors["fg"]]),
        "CursorColor": terminal_profile_color(palette[term_colors["cursor_bg"]]),
        "SelectionColor": terminal_profile_color(palette[term_colors["selection_bg"]]),
    }

    for color_name, profile_key in TERMINAL_PROFILE_COLOR_NAMES.items():
        colors[profile_key] = terminal_profile_color(palette[color_name])

    path.parent.mkdir(parents=True, exist_ok=True)

    _ = subprocess.run(
        ["xcrun", "swift", "terminal-profile.swift"],
        input=json.dumps(
            {
                "name": name,
                "output": str(path),
                "colors": colors,
            }
        ),
        encoding="utf-8",
        check=True,
    )


def default_highlights() -> Mapping[str, Highlight]:
    """Export the highlights for the given variant of the color scheme."""
    result: dict[str, Highlight] = {}

    def hl(
        name: str,
        fg: str | None = None,
        bg: str | None = None,
        attrs: Sequence[str] = (),
        inherit_bg: bool = False,
        link: None | str = None,
    ) -> None:
        result[name] = Highlight(
            name,
            link,
            fg,
            bg,
            list(attrs),
            inherit_bg,
        )

    # :help highlight-groups

    hl("Normal", "fg", "bg", inherit_bg=True)
    hl("NonText", "bg_hint", inherit_bg=True)
    hl("EndOfBuffer", link="NonText")

    hl("Directory", "fg")
    hl("ErrorMsg", "red")
    hl("ModeMsg", "fg_hint")
    hl("MoreMsg", "fg_hint")
    hl("Question", "green")
    hl("SpecialKey", link="NonText")
    hl("Title", attrs=("bold",))
    hl("WarningMsg", "yellow")

    hl("Pmenu", "fg", "black")
    hl("PmenuSel", "black", "gray")
    hl("PmenuSbar", bg="bg_hint")
    hl("PmenuThumb", bg="fg")
    hl("WildMenu", link="PmenuSel")

    hl("Cursor", "bg", "fg")
    hl("lCursor", "bg", "fg")
    hl("CursorIM", link="Cursor")
    hl("IncSearch", "black", "gray")
    hl("MatchParen", bg="bg_hint", attrs=("bold",))
    hl("QuickFixLine", link="Search")
    hl("Search", "base", "yellow")
    hl("Visual", bg="bg_hint")
    hl("VisualNOS", link="Visual")

    hl("ColorColumn", bg="black")
    hl("Conceal", fg="gray")
    hl("CursorColumn", bg="black")
    hl("CursorLine", bg="black")
    hl("CursorLineNr", "fg", "bg", inherit_bg=True)
    hl("FoldColumn", link="SignColumn")
    hl("Folded", "black", "fg_hint")
    hl("LineNr", "bright_gray", "bg", inherit_bg=True)
    hl("LineNrAbove", link="LineNr")
    hl("LineNrBelow", link="LineNr")
    hl("SignColumn", "fg_hint", "bg", inherit_bg=True)
    hl("StatusLine", bg="bg_hint")
    hl("StatusLineNC", "fg_hint", "bg")
    hl("StatusLineTerm", link="StatusLine")
    hl("StatusLineTermNC", link="StatusLineNC")
    hl("TabLine", "fg_hint", "bg_hint")
    hl("TabLineFill", link="TabLine")
    hl("TabLineSel", "fg", "bright_black", ("bold",))
    hl("VertSplit", bg="bright_black")

    hl("DiffAdd", "green")
    hl("DiffChange", "yellow")
    hl("DiffDelete", "red")
    hl("DiffText", "black", "blue", ("bold",))

    hl("SpellBad", "red", attrs=("underline",))
    hl("SpellCap", "yellow", attrs=("underline",))
    hl("SpellLocal", "cyan", attrs=("underline",))
    hl("SpellRare", "magenta", attrs=("underline",))

    # Syntax highlighting
    # :help group-name

    hl("Comment", "bright_gray", attrs=("italic",))

    hl("Constant", "blue")
    hl("String", "green")

    hl("Identifier", link="Normal")

    # hl("Statement", link="Normal")
    hl("Statement", "fg_hint")

    hl("PreProc", "fg_hint")

    hl("Type", "yellow")

    hl("Special", "fg_hint")

    hl("Underlined", attrs=("underline",))

    hl("Ignore", "bg_hint")

    hl("Error", "base", "red")

    hl("Todo", "base", "yellow")

    return result


def neovim_highlights() -> Mapping[str, Highlight]:
    """
    Export the highlights for Neovim: the shared groups and the ones that only
    exist in Neovim or that need a different definition there. Groups that
    Neovim links to one of these by default, like most of the Tree-sitter
    captures and the LSP semantic tokens, are left out on purpose.
    """
    groups = (
        # A link to "Normal" would also bring its background with it, which
        # shows inside floating windows as they use "NormalFloat".
        Highlight("Identifier", fg="fg"),
        Highlight("Function", fg="fg"),
        Highlight("Operator", fg="fg_hint"),
        Highlight("Delimiter", fg="fg_hint"),
        # :help highlight-groups
        Highlight("CurSearch", link="IncSearch"),
        Highlight("NormalFloat", fg="fg", bg="black"),
        Highlight("FloatShadow", bg="black", blend=80),
        Highlight("FloatShadowThrough", bg="black", blend=100),
        Highlight("OkMsg", fg="green"),
        Highlight("PreInsert", fg="fg_hint"),
        Highlight("WinBar", fg="fg", attrs=("bold",)),
        Highlight("WinBarNC", fg="fg_hint"),
        Highlight("WinSeparator", fg="bright_black"),
        Highlight("SpellBad", sp="red", attrs=("undercurl",)),
        Highlight("SpellCap", sp="yellow", attrs=("undercurl",)),
        Highlight("SpellLocal", sp="cyan", attrs=("undercurl",)),
        Highlight("SpellRare", sp="magenta", attrs=("undercurl",)),
        Highlight("Added", fg="green"),
        Highlight("Changed", fg="yellow"),
        Highlight("Removed", fg="red"),
        # :help diagnostic-highlights
        Highlight("DiagnosticError", fg="red"),
        Highlight("DiagnosticWarn", fg="yellow"),
        Highlight("DiagnosticInfo", fg="blue"),
        Highlight("DiagnosticHint", fg="cyan"),
        Highlight("DiagnosticOk", fg="green"),
        Highlight("DiagnosticUnderlineError", sp="red", attrs=("undercurl",)),
        Highlight("DiagnosticUnderlineWarn", sp="yellow", attrs=("undercurl",)),
        Highlight("DiagnosticUnderlineInfo", sp="blue", attrs=("undercurl",)),
        Highlight("DiagnosticUnderlineHint", sp="cyan", attrs=("undercurl",)),
        Highlight("DiagnosticUnderlineOk", sp="green", attrs=("undercurl",)),
        Highlight("DiagnosticDeprecated", sp="red", attrs=("strikethrough",)),
        # :help treesitter-highlight-groups
        Highlight("@variable", fg="fg"),
    )

    return {**default_highlights(), **{group.name: group for group in groups}}


def write_output(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        _ = file.write(data)


def vim_indexed_color(
    palette: Mapping[str, Color],
    color_name: str | None,
    override: CtermAdjustment | None = None,
) -> str:
    if color_name is None:
        if override is not None:
            raise ValueError("cannot adjust unspecified color")
        return "NONE"

    color = palette[color_name]

    if override is None:
        return str(color["indexed256"])

    source = color["oklch"]
    lightness = source.l + override.lightness_offset
    chroma = source.c + override.chroma_offset
    hue = source.h + override.hue_offset

    if override.min_lightness_gap is not None:
        background = palette[override.background]["oklch"]
        # Move away from the background: lighter in dark variants and darker in
        # light variants.
        if source.l >= background.l:
            lightness = max(lightness, background.l + override.min_lightness_gap)
        else:
            lightness = min(lightness, background.l - override.min_lightness_gap)

    adjusted = OKLCH(
        min(1.0, max(0.0, lightness)),
        max(0.0, chroma),
        hue % 360.0,
    )

    lab = oklch_to_oklab(adjusted)
    rgb = oklab_to_rgb(lab)

    return str(nearest_indexed256(rgb_to_oklab(rgb)))


def vim_highlights(
    palette: Mapping[str, Color],
    groups: Mapping[str, Highlight],
    overrides: Mapping[str, CtermOverride],
) -> list[str]:
    """Format the highlight groups of one variant as Vim script lines."""
    unknown_groups = set(overrides) - set(groups)
    if unknown_groups:
        raise ValueError(f"unknown highlight overrides: {unknown_groups}")

    lines: list[str] = []

    for group, hl in groups.items():
        if hl.link is not None:
            lines.append(f"highlight! link {group} {hl.link}")
        else:
            override = overrides.get(group, CtermOverride())

            attrs = ",".join(hl.attrs) or "NONE"
            ctermfg = vim_indexed_color(palette, hl.fg, override.fg)
            ctermbg = vim_indexed_color(palette, hl.bg, override.bg)
            guifg = palette[hl.fg]["hex"] if hl.fg else "NONE"
            guibg = palette[hl.bg]["hex"] if hl.bg else "NONE"

            line = [
                "highlight",
                group,
                f"term={attrs}",
                f"cterm={attrs}",
                f"gui={attrs}",
                f"ctermfg={ctermfg}",
                f"ctermbg={ctermbg}",
                f"guifg={guifg}",
                f"guibg={guibg}",
            ]
            lines.append(" ".join(line))

    lines.append("")
    lines.append("if !empty($STY)")
    for group, hl in groups.items():
        if hl.link is None and "italic" in hl.attrs:
            attrs = ",".join(attr for attr in hl.attrs if attr != "italic") or "NONE"
            lines.append(f"  highlight {group} term={attrs} cterm={attrs}")
    lines.append("endif")

    lines.append("")
    lines.append("if s:transparent")

    for group, hl in groups.items():
        if hl.inherit_bg:
            lines.append(f"  highlight {group} ctermbg=NONE guibg=NONE")

    lines.append("endif")

    return lines


def vim_color_scheme(
    src: Source, variant: str | None, highlights: Sequence[str]
) -> str:
    """
    Format a complete Vim color scheme. The variant is `None` for the color
    scheme that follows 'background'.
    """
    lines: list[str] = []
    lines.append('" This is a generated file. Do not edit manually.')
    lines.append("")
    lines.append(f"let s:transparent = get(g:, '{src.name}_transparent', 0)")
    lines.append("")
    if variant is not None:
        # TODO: More sophistication might be required if there are more
        # variants.
        lines.append(f"set background={variant}")
        lines.append("")
    lines.append("highlight clear")
    lines.append("")
    lines.append("if exists('syntax_on')")
    lines.append("  syntax reset")
    lines.append("endif")
    lines.append("")
    name = src.name if variant is None else f"{src.name}-{variant}"
    lines.append(f"let g:colors_name = '{name}'")
    lines.append("")
    lines.extend(highlights)
    lines.append("")
    lines.append("unlet s:transparent")

    return "\n".join(lines) + "\n"


def write_vim(
    path: Path,
    src: Source,
    palettes: Mapping[str, Mapping[str, Color]],
    highlight_groups: Mapping[str, Mapping[str, Highlight]],
) -> None:
    # The color scheme that follows 'background' must not set the option itself.
    # Otherwise, Vim no longer updates it to match the terminal.
    adaptive: list[str] = []

    for variant, palette in palettes.items():
        highlights = vim_highlights(
            palette, highlight_groups[variant], src.cterm_overrides[variant]
        )

        write_output(
            path / "colors" / f"{src.name}-{variant}.vim",
            vim_color_scheme(src, variant, highlights),
        )

        keyword = "elseif" if adaptive else "if"
        adaptive.append(f"{keyword} &background ==# '{variant}'")
        adaptive.extend(f"  {line}" if line else "" for line in highlights)

    adaptive.append("endif")

    write_output(
        path / "colors" / f"{src.name}.vim", vim_color_scheme(src, None, adaptive)
    )


def neovim_highlight(
    hl: Highlight, palette: Mapping[str, Color], override: CtermOverride
) -> str:
    """
    Format the highlight as a Lua table that takes its colors from the color
    table `c`.
    """
    if hl.link is not None:
        return f'{{ link = "{hl.link}" }}'

    fields: list[str] = []
    if hl.fg is not None:
        fields.append(f"fg = c.{hl.fg}")
        fields.append(f"ctermfg = {vim_indexed_color(palette, hl.fg, override.fg)}")
    if hl.bg is not None:
        fields.append(f"bg = c.{hl.bg}")
        fields.append(f"ctermbg = {vim_indexed_color(palette, hl.bg, override.bg)}")
    if hl.sp is not None:
        fields.append(f"sp = c.{hl.sp}")
    if hl.blend is not None:
        fields.append(f"blend = {hl.blend}")
    fields.extend(f"{attr} = true" for attr in hl.attrs)

    return f"{{ {', '.join(fields)} }}"


def write_neovim(
    path: Path,
    src: Source,
    palettes: Mapping[str, Mapping[str, Color]],
    highlight_groups: Mapping[str, Mapping[str, Highlight]],
) -> None:
    """
    Write the Neovim plugin: the hand-written runtime is copied as is, and the
    colors and the highlight groups are generated next to it.
    """
    if path.exists():
        shutil.rmtree(path)
    _ = shutil.copytree(NEOVIM_DIR, path)
    _ = shutil.copy(LICENSE_FILE, path)

    header = "-- This is a generated file. Do not edit manually."
    colors = [header, "", f"---@class {src.name}.Colors"]
    colors.extend(f"---@field {name} string" for name in palettes[src.variants[0]])
    colors.extend(["", f"---@type table<string, {src.name}.Colors>", "return {"])
    highlights = [header, "", "return {"]

    for variant, palette in palettes.items():
        groups = highlight_groups[variant]
        overrides = src.cterm_overrides[variant]

        colors.append(f"    {variant} = {{")
        for name, color in palette.items():
            colors.append(f'        {name} = "{color["hex"]}",')
        colors.append("    },")

        inherit_bg = ", ".join(
            f'"{hl.name}"' for hl in groups.values() if hl.inherit_bg
        )
        highlights.append(f"    {variant} = {{")
        highlights.append(f"        inherit_bg = {{ {inherit_bg} }},")
        highlights.append(f"        ---@param c {src.name}.Colors")
        highlights.append("        groups = function(c)")
        highlights.append("            return {")
        for group, hl in groups.items():
            value = neovim_highlight(hl, palette, overrides.get(group, CtermOverride()))
            highlights.append(f'                ["{group}"] = {value},')
        highlights.append("            }")
        highlights.append("        end,")
        highlights.append("    },")

        write_output(
            path / "colors" / f"{src.name}-{variant}.lua",
            f'{header}\n\nrequire("{src.name}").load("{variant}")\n',
        )

    colors.append("}")
    highlights.append("}")

    lua_dir = path / "lua" / src.name
    write_output(lua_dir / "colors.lua", "\n".join(colors) + "\n")
    write_output(lua_dir / "highlights.lua", "\n".join(highlights) + "\n")


def build(src: Source, *, neovim_only: bool) -> None:
    print(src)

    palettes: dict[str, dict[str, Color]] = {}
    highlight_groups: dict[str, Mapping[str, Highlight]] = {}

    for variant in src.variants:
        palette = compile_palette(src.palette[variant])

        print("palette:")
        print(palette)

        palettes[variant] = palette
        highlight_groups[variant] = default_highlights()

    print(palettes)

    out_dir = Path(OUTPUT_DIR)
    write_neovim(
        out_dir / "neovim",
        src,
        palettes,
        {variant: neovim_highlights() for variant in src.variants},
    )

    if neovim_only:
        return

    for variant, palette in palettes.items():
        name = f"{src.name}-{variant}"
        alacritty = export_alacritty(palette, src.terminal)
        write_output(out_dir / "alacritty" / f"{name}.toml", alacritty)
        ghostty = export_ghostty(palette, src.terminal)
        write_output(out_dir / "ghostty" / name, ghostty)
        export_terminal_profile(
            out_dir / "terminal-app" / f"{name}.terminal",
            name,
            palette,
            src.terminal,
        )

    write_vim(out_dir / "vim", src, palettes, highlight_groups)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Granite themes.")
    _ = parser.add_argument(
        "--neovim-only",
        action="store_true",
        help="build only the Neovim plugin, which doesn't require macOS",
    )
    args = parser.parse_args()

    data = Path(SOURCE_FILE).read_text(encoding="utf-8")
    build(
        parse_source(cast("object", json.loads(data))),
        neovim_only=cast("bool", args.neovim_only),
    )


if __name__ == "__main__":
    main()
