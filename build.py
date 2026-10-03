#!/usr/bin/env python3

# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import math
import subprocess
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


def srgb_decode(value: float) -> float:
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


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


def rgb_to_oklab(value: RGB8) -> Oklab:
    r, g, b = (srgb_decode(x / 255.0) for x in value)

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l, m, s = (x ** (1.0 / 3.0) for x in (l, m, s))

    return Oklab(
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def palette_256color() -> Mapping[int, RGB8]:
    result = {}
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
            f"unknown color target {current!r} referenced by {name!r}"
        )
    return current


def nearest_indexed256(value: Oklab) -> int:
    return min(
        COLOR256_SEARCH_ENTRIES,
        key=lambda entry: sum((x - y) ** 2 for x, y in zip(value, entry[1]))
    )[0]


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
        nearest256 = nearest_indexed256(rgb_to_oklab(rgb))
        indexed256 = spec.get("indexed256", nearest256)
        if (
            isinstance(indexed256, bool)
            or not isinstance(indexed256, int)
            or not 0 <= indexed256 <= 255
        ):
            raise ValueError(
                f"indexed256 for {name!r} must be an integer between 0 and 255")

        result[name] = {
            "oklch": OKLCH(*list(spec["oklch"])),
            "oklab": Oklab(*list(lab)),
            "rgb": RGB8(*list(rgb)),
            "hex": rgb_as_hex(rgb),
            "indexed256": indexed256,
        }

    for name, value in palette.items():
        if isinstance(value, str):
            target = resolve_name(palette, value)
            result[name] = result[target]

    return result


def export_alacritty(palette: dict, term_colors: dict) -> str:
    """Export one, given variant of the color theme as an Alacritty theme."""
    result = []

    result.append("[colors.primary]")
    result.append("background = \"{}\"".format(
        palette[term_colors["bg"]]["hex"]))
    result.append("foreground = \"{}\"".format(
        palette[term_colors["fg"]]["hex"]))
    result.append("")
    result.append("[colors.cursor]")
    result.append("text = \"{}\"".format(
        palette[term_colors["cursor_fg"]]["hex"]))
    result.append("cursor = \"{}\"".format(
        palette[term_colors["cursor_bg"]]["hex"]))
    result.append("")
    result.append("[colors.selection]")
    result.append("text = \"{}\"".format(
        palette[term_colors["selection_fg"]]["hex"]))
    result.append("background = \"{}\"".format(
        palette[term_colors["selection_bg"]]["hex"]))
    result.append("")
    result.append("[colors.normal]")

    for i in range(8):
        name = ANSI_NAMES[i]
        result.append("{} = \"{}\"".format(name, palette[name]["hex"]))

    result.append("")
    result.append("[colors.bright]")

    for i in range(8):
        name = ANSI_NAMES[i]
        result.append(
            "{} = \"{}\"".format(
                name,
                palette[f"bright_{name}"]["hex"]))

    return "\n".join(result) + "\n"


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


def terminal_profile_color(value: dict) -> dict[str, float]:
    c = value["rgb"]
    return {
        "r": c.r / 255,
        "g": c.g / 255,
        "b": c.b / 255,
    }


def export_terminal_profile(
        path: Path,
        name: str,
        palette: dict,
        term_colors: dict) -> None:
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

    subprocess.run(
        ["xcrun", "swift", "terminal-profile.swift"],
        input=json.dumps({
            "name": name,
            "output": str(path),
            "colors": colors,
        }),
        encoding="utf-8",
        check=True,
    )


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
    hl("FoldColumn", link="SignColumn")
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


def write_output(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(data)


def vim_indexed_color(
        palette: dict,
        color_name: str | None,
        override: Mapping | None = None) -> str:
    if color_name is None:
        if override is not None:
            raise ValueError("cannot adjust unspecified color")
        return "NONE"

    color = palette[color_name]

    if override is None:
        return str(color["indexed256"])

    allowed = {
        "lightness_offset",
        "chroma_offset",
        "hue_offset",
        "background",
        "min_lightness_gap",
    }
    unknown = set(override) - allowed
    if unknown:
        raise ValueError(f"unknown Vim color override fields: {unknown}")

    def number(key: str, default: float) -> float:
        value = override.get(key, default)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{key} must be a finite number")

        return float(value)

    source = color["oklch"]
    lightness = source.l + number("lightness_offset", 0.0)
    chroma = source.c + number("chroma_offset", 0.0)
    hue = source.h + number("hue_offset", 0.0)

    if "min_lightness_gap" in override:
        gap = number("min_lightness_gap", 0.0)
        if not 0.0 <= gap <= 1.0:
            raise ValueError("min_lightness_gap must be between 0 and 1")

        background_name = override.get("background", "bg")
        if not isinstance(background_name, str):
            raise ValueError("background must be a palette color name")

        background = palette[background_name]["oklch"]
        lightness = max(lightness, background.l + gap)
    elif "background" in override:
        raise ValueError("background requires min_lightness_gap")

    adjusted = OKLCH(
        min(1.0, max(0.0, lightness)),
        max(0.0, chroma),
        hue % 360.0,
    )

    lab = oklch_to_oklab(adjusted)
    rgb = oklab_to_rgb(lab)

    return str(nearest_indexed256(rgb_to_oklab(rgb)))


def write_vim(
    path: Path,
    src: dict,
    palettes: dict,
    highlight_groups: Mapping[str, Mapping[str, Highlight]],
) -> None:
    for variant, palette in palettes.items():
        groups = highlight_groups[variant]

        overrides = (
            src.get("vim", {})
            .get(variant, {})
            .get("cterm_overrides", {})
        )

        unknown_groups = set(overrides) - set(groups)
        if unknown_groups:
            raise ValueError(f"unknown highlight overrides: {unknown_groups}")

        lines = []
        lines.append("\" This is a generated file. Do not edit manually.")
        lines.append("")
        lines.append(
            f"let s:transparent = get(g:, '{src['name']}_transparent', 0)")
        lines.append("")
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
        lines.append(f"let g:colors_name = '{src['name']}-{variant}'")
        lines.append("")

        for group, hl in groups.items():
            if hl.link is not None:
                lines.append(f"highlight! link {group} {hl.link}")
            else:
                override = overrides.get(group, {})

                unknown_fields = set(override) - {"fg", "bg"}
                if unknown_fields:
                    raise ValueError(
                        f"unknown fields for {group}: {unknown_fields}")

                attrs = ",".join(hl.attrs) or "NONE"
                ctermfg = vim_indexed_color(palette, hl.fg, override.get("fg"))
                ctermbg = vim_indexed_color(palette, hl.bg, override.get("bg"))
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
                attrs = ",".join(
                    attr for attr in hl.attrs if attr != "italic") or "NONE"
                lines.append(f"  highlight {group} term={attrs} cterm={attrs}")
        lines.append("endif")

        lines.append("")
        lines.append("if s:transparent")

        for group, hl in groups.items():
            if hl.inherit_bg:
                lines.append(f"  highlight {group} ctermbg=NONE guibg=NONE")

        lines.append("endif")
        lines.append("")
        lines.append("unlet s:transparent")

        write_output(
            path / "colors" / "{}-{}.vim".format(src["name"], variant),
            "\n".join(lines) + "\n"
        )


def build(src: dict) -> None:
    print(src)

    palettes = {}
    highlight_groups = {}

    variants = src["variants"]
    for variant in variants:
        palette = compile_palette(src["palette"][variant])

        print("palette:")
        print(palette)

        palettes[variant] = palette
        highlight_groups[variant] = default_highlights()

    print(palettes)

    out_dir = Path(OUTPUT_DIR)
    for variant, palette in palettes.items():
        name = f"{src['name']}-{variant}"
        alacritty = export_alacritty(palette, src["terminal"])
        write_output(out_dir / "alacritty" / f"{name}.toml", alacritty)
        ghostty = export_ghostty(palette, src["terminal"])
        write_output(out_dir / "ghostty" / name, ghostty)
        export_terminal_profile(
            out_dir /
            "terminal-app" /
            f"{name}.terminal",
            name,
            palette,
            src["terminal"])

    write_vim(out_dir / "vim", src, palettes, highlight_groups)


def main() -> None:
    src = json.loads(Path(SOURCE_FILE).read_text(encoding="utf-8"))
    build(src)


if __name__ == "__main__":
    main()
