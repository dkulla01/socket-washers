"""Where the two labels go on a washer, and how big they are.

Coordinates are the washer's local frame (see dims.py). Label 1 reads along +x
near the y = 0 rail; label 2 is rotated 180 degrees near the other rail, so the
washer reads correctly from either side of the organizer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from socket_washers.dims import HOLE_Y, PLATE_DEPTH, RAIL

LABEL_SIZE = 6.0  # OpenSCAD text size, same as the original generator
FLAT_INSET = 1.0  # the top-edge rounding (r = 1) takes this much off every outer edge
EDGE_GAP = 0.2  # keep labels this far inside the flat part of the top
MARGIN = FLAT_INSET + EDGE_GAP  # 1.2: closest a label may come to any outer edge


@dataclass(frozen=True)
class LabelPlacement:
    size: float  # OpenSCAD text size actually used (LABEL_SIZE or smaller)
    x1: float  # centre of label 1
    y1: float
    x2: float  # centre of label 2 (rotated 180 degrees)
    y2: float


def place_labels(width: float, text_w: float, text_h: float, socket_od: float | None) -> LabelPlacement:
    """Shrink the label to fit the washer, put it near each rail, and slide it
    toward a corner if the socket would hide it from above.

    text_w, text_h: the label's ink size at LABEL_SIZE (fonts.text_extent).
    socket_od: estimated socket diameter (dims.socket_od), None for no socket.
    """
    s = min(1.0, (width - 2 * MARGIN) / text_w)
    w, h = text_w * s, text_h * s

    y1 = -RAIL + MARGIN + h / 2
    y2 = PLATE_DEPTH + RAIL - MARGIN - h / 2

    cx = width / 2
    x1 = cx
    if socket_od is not None:
        r = socket_od / 2
        dy = HOLE_Y - (y1 + h / 2)  # from the label's inner edge to the hole centre
        if dy < r:
            c = math.sqrt(r * r - dy * dy)  # half-width of the socket circle at that edge
            x1 = min(cx, cx - c - w / 2)  # label's right edge clears the circle
            x1 = max(x1, MARGIN + w / 2)  # but never leaves the flat top
    return LabelPlacement(LABEL_SIZE * s, x1, y1, width - x1, y2)
