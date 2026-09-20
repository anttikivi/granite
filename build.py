#!/usr/bin/env python3

# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

SOURCE_FILE = "palette.json"
OUTPUT_DIR = "out"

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
    "bright_white"
)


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
    r: float
    g: float
    b: float


class Highlight(NamedTuple):
    name: str
    link: str | None = None
    fg: str | None = None
    bg: str | None = None
    attrs: Sequence[str] = ()
    inherit_bg: bool = False


def oklch_to_oklab(value: OKLCH) -> Oklab:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError("OKLCH color must contain three numbers")

    if any(isinstance(x, bool) or not isinstance(x, (int, float))
           for x in value):
        raise ValueError("OKLCH color components must be numbers")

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


def in_srgb_gamut(value: SRGB):
    epsilon = 1e-7
    return all(-epsilon <= x <= 1.0 + epsilon for x in value)


def srgb_encode(value: float) -> float:
    """
    Encode the given RGB color value as a non-linear sRGB color for 8-bit
    representation.
    """
    if value <= 0.0031308:
        return 12.92 * value
    return 1.055 * value ** (1.0 / 2.4) - 0.055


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
            candidate = oklab_to_linear_srgb((l, a * scale, b * scale))
            if in_srgb_gamut(candidate):
                low = scale
            else:
                high = scale
        rgb = oklab_to_linear_srgb((l, a * low, b * low))

    return RGB8(*(round(255.0 * srgb_encode(min(1.0, max(0.0, x))))
                for x in rgb))


def rgb_as_hex(value: RGB8) -> str:
    return "#{:02x}{:02x}{:02x}".format(*value)


def resolve_name(palette: dict, name: str) -> str:
    seen = set()
    current = name
    while isinstance(palette.get(current), str):
        if current in seen:
            raise ValueError(f"color alias cycle detected at {current!r}")
        seen.add(current)
        current = palette[current]
    if current not in palette:
        raise KeyError(
            f"unknown color target {current!r} referenced by {name!r}")
    return current


def compile_palette(palette: dict) -> dict:
    result = {}

    for name, value in palette.items():
        if isinstance(value, str):
            continue

        if isinstance(value, list):
            spec = {"oklch": value}
        elif isinstance(value, dict):
            spec = value
        else:
            raise TypeError(f"invalid color definition: {name!r}")

        # TODO: Check and validate the spec fields.

        lab = oklch_to_oklab(spec["oklch"])
        rgb = oklab_to_rgb(lab)

        result[name] = {
            "oklch": OKLCH(*list(spec["oklch"])),
            "oklab": Oklab(*list(lab)),
            "rgb": RGB8(*list(rgb)),
            "hex": rgb_as_hex(rgb),
        }

    for name, value in palette.items():
        if isinstance(value, str):
            target = resolve_name(palette, value)
            result[name] = result[target]

    return result


def export_ghostty(palette: dict, term_colors: dict) -> str:
    """Export one, given variant of the color theme as a Ghostty theme."""
    result = []

    result.append("background = {}".format(palette[term_colors["bg"]]["hex"]))
    result.append("foreground = {}".format(palette[term_colors["fg"]]["hex"]))
    result.append(
        "cursor-color = {}".format(palette[term_colors["cursor_bg"]]["hex"])
    )
    result.append(
        "cursor-text = {}".format(palette[term_colors["cursor_fg"]]["hex"])
    )
    result.append("selection-background = {}".format(
        palette[term_colors["selection_bg"]]["hex"]
    ))
    result.append("selection-foreground = {}".format(
        palette[term_colors["selection_fg"]]["hex"]
    ))

    for i, name in enumerate(ANSI_NAMES):
        result.append("palette = {}={}".format(i, palette[name]["hex"]))

    return "\n".join(result) + "\n"


def default_highlights() -> Mapping[str, Highlight]:
    """Export the highlights for the given variant of the color scheme."""
    result = {}

    def hl(
        name: str,
        fg: str | None = None,
        bg: str | None = None,
        attrs: Sequence[str] = (),
        inherit_bg: bool = False,
        link: None | str = None,
    ):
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
    hl("PmenuSel", "black", "bright_gray")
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
    hl("CursorLineNr", link="LineNr")
    hl("FoldColumn",  link="SignColumn")
    hl("Folded", "black", "fg_hint")
    hl("LineNr", "fg_hint", "bg", inherit_bg=True)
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

    hl("Comment", "bg_hint", attrs=("italic",))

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


def write_output(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(data)


def build(src: dict) -> None:
    print(src)

    colors = {}
    highlights = {}

    variants = src["variants"]
    for variant in variants:
        palette = compile_palette(src["palette"][variant])

        print("palette:")
        print(palette)

        colors[variant] = palette
        highlights[variant] = default_highlights()

    print(colors)

    out_dir = Path(OUTPUT_DIR)
    for variant, palette in colors.items():
        ghostty = export_ghostty(palette, src["terminal"])
        write_output(out_dir / "ghostty" /
                     "{}-{}".format(src["name"], variant), ghostty)


def main() -> None:
    src = json.loads(Path(SOURCE_FILE).read_text(encoding="utf-8"))
    build(src)


if __name__ == "__main__":
    main()
