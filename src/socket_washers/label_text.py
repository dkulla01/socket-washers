"""Where the label text goes on a washer, and how big it is.

The text is printed twice. Coordinates are the washer's local frame (see
dims.py). Text 1 reads along +x near the y = 0 rail; text 2 is rotated 180
degrees near the other rail, so the washer reads correctly from either side of
the organizer.
"""

from __future__ import annotations

from dataclasses import dataclass

from socket_washers.dims import PLATE_DEPTH, RAIL

# OpenSCAD text size, before any shrinking to fit a narrow washer. The original
# generator used 6; Arial Rounded MT Bold at 8 has been printed and is clearly
# legible, and the corners have room for it on all but the largest sockets
# (whose sockets cover part of the text at any size).
TEXT_SIZE = 8.0
FLAT_INSET = 1.0  # the top-edge rounding (r = 1) takes this much off every outer edge
EDGE_GAP = 0.2  # keep the text this far inside the flat part of the top
MARGIN = FLAT_INSET + EDGE_GAP  # 1.2: closest the text may come to any outer edge


@dataclass(frozen=True)
class TextPlacement:
    size: float  # OpenSCAD text size actually used (TEXT_SIZE or smaller)
    x1: float  # centre of text 1
    y1: float
    x2: float  # centre of text 2 (rotated 180 degrees)
    y2: float


def place_text(width: float, text_w: float, text_h: float) -> TextPlacement:
    """Shrink the text to fit the washer if needed, and put one copy in each
    corner: text 1 at the left end of the y = 0 rail, text 2 (rotated 180
    degrees) at the right end of the other rail. In the corners the text stays
    out from under the socket as far as the washer allows, and every washer in
    a set has its text in the same place.

    text_w, text_h: the text's ink size at TEXT_SIZE (fonts.text_extent).
    """
    s = min(1.0, (width - 2 * MARGIN) / text_w)
    w, h = text_w * s, text_h * s
    x1 = MARGIN + w / 2
    y1 = -RAIL + MARGIN + h / 2
    y2 = PLATE_DEPTH + RAIL - MARGIN - h / 2
    return TextPlacement(TEXT_SIZE * s, x1, y1, width - x1, y2)
