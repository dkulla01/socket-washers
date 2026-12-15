"""Pick the label font and measure label text the way OpenSCAD will draw it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

BUNDLED_FONT = Path(__file__).parent / "fonts" / "MPLUSRounded1c-Bold.ttf"

# Where Arial Rounded MT Bold lives when the OS (or MS Office) installed it.
SYSTEM_FONTS: list[Path] = [
    Path("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"),  # macOS
    Path.home() / "Library/Fonts/Arial Rounded Bold.ttf",  # macOS, per-user install
    Path(r"C:\Windows\Fonts\ARLRDBD.TTF"),  # Windows, comes with MS Office
]

FONT_SUFFIXES = {".ttf", ".otf"}

# OpenSCAD's text(size=s) draws the font's em square s / OPENSCAD_SIZE_PER_EM mm
# tall (size is roughly the height of a capital letter, not the em).
# Measured by rendering text with OpenSCAD 2025.12 and comparing the outline's
# bounding box with the font's own units; see tests/test_fonts.py.
OPENSCAD_SIZE_PER_EM = 0.72


@dataclass(frozen=True)
class FontChoice:
    path: Path
    family: str
    style: str
    source: str  # "--font", "fonts/ folder", "system" or "bundled"


def _names(path: Path) -> tuple[str, str]:
    """(family, style) as fontconfig / OpenSCAD see them."""
    try:
        name = TTFont(path, lazy=True)["name"]
    except Exception as e:  # fontTools raises several types for non-font files
        raise ValueError(f"not a usable font file: {path} ({e})") from None
    family = name.getDebugName(16) or name.getDebugName(1)
    style = name.getDebugName(17) or name.getDebugName(2)
    if family is None or style is None:
        raise ValueError(f"font has no family or style name: {path}")
    return family, style


def _choice(path: Path, source: str) -> FontChoice:
    family, style = _names(path)
    return FontChoice(path, family, style, source)


def find_font(
    explicit: Path | None,
    project_fonts_dir: Path,
    system_candidates: Sequence[Path] = SYSTEM_FONTS,
) -> FontChoice:
    """First match wins: --font, the project's fonts/ folder, the system, then the
    bundled font."""
    if explicit is not None:
        if not explicit.is_file():
            raise FileNotFoundError(f"font not found: {explicit}")
        return _choice(explicit, "--font")
    if project_fonts_dir.is_dir():
        for p in sorted(project_fonts_dir.iterdir()):
            if p.suffix.lower() in FONT_SUFFIXES:
                return _choice(p, "fonts/ folder")
    for p in system_candidates:
        if p.is_file():
            return _choice(p, "system")
    return _choice(BUNDLED_FONT, "bundled")


def openscad_font_name(f: FontChoice) -> str:
    return f"{f.family}:style={f.style}"


def text_extent(font_path: Path, text: str, size: float) -> tuple[float, float]:
    """(width, height) in mm of the ink of `text` drawn by OpenSCAD's text(size=size).

    Lays glyphs out by their advance widths (kerning ignored; the fit margin
    absorbs it) and takes the bounding box of the glyph outlines.
    """
    font = TTFont(font_path, lazy=True)
    cmap = font.getBestCmap()
    if cmap is None:
        raise ValueError(f"font has no Unicode character map: {font_path}")
    glyphs = font.getGlyphSet()
    hmtx = font["hmtx"]
    # fontTools sets the head table's fields when it parses the table, so type
    # checkers can't see them
    units_per_em = font["head"].unitsPerEm  # pyright: ignore[reportAttributeAccessIssue]
    scale = size / OPENSCAD_SIZE_PER_EM / units_per_em

    x = 0.0
    xmin = ymin = float("inf")
    xmax = ymax = float("-inf")
    for ch in text:
        gname = cmap.get(ord(ch), ".notdef")
        pen = BoundsPen(glyphs)
        glyphs[gname].draw(pen)
        if pen.bounds is not None:
            bx0, by0, bx1, by1 = pen.bounds
            xmin, xmax = min(xmin, x + bx0), max(xmax, x + bx1)
            ymin, ymax = min(ymin, by0), max(ymax, by1)
        x += hmtx[gname][0]
    if xmin == float("inf"):
        return 0.0, 0.0
    return (xmax - xmin) * scale, (ymax - ymin) * scale
