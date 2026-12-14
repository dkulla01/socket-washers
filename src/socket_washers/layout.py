"""Pack washers into rows and beds, and build each row's shared support bar.

Bed coordinates: x along the bed width, y along its length, z up, origin at
the bed's front-left corner. A row's washers sit side by side along x with
their rails lined up, so one support bar along x fills the channel under all
of their plates.
"""

from __future__ import annotations

from dataclasses import dataclass

import trimesh

from socket_washers.dims import HOLE_Y, PLATE_BOTTOM, RAIL, WASHER_DEPTH

WASHER_GAP = 2.0  # between washers in a row (the support bar spans it)
ROW_GAP = 3.0  # between rows (and between support-test groups sharing a line)
BED_MARGIN = 5.0  # clear border around the bed's edge
XY_CLEARANCE = 0.4  # sideways gap between the support bar and the skirts
# --support-gap must be above 0 (or the bar fuses to the plate) and at most
# MAX_SUPPORT_GAP: beyond about five 0.2 mm layers the plate is no longer held up.
MAX_SUPPORT_GAP = 1.0
SKIRT_W = 5.0  # skirt width inboard of each rail (matches washer.scad)
# Widest bar that still clears both skirts: 36.95 - 2*(5 + 0.4) = 26.15
MAX_SUPPORT_WIDTH = round((HOLE_Y - SKIRT_W - XY_CLEARANCE) * 2, 3)


@dataclass
class Row:
    y: float  # bed y of the washers' outer rail edge (washer local y = -2)
    xs: list[float]  # bed x of each washer's left edge
    widths: list[float]
    indices: list[int]  # which input washers, in order


@dataclass
class Bed:
    rows: list[Row]


def _length(widths: list[float]) -> float:
    return sum(widths) + WASHER_GAP * (len(widths) - 1)


def fill_rows(widths: list[float], bed_width: float) -> list[list[int]]:
    """Split washers into rows that fit the bed width, keeping their order."""
    usable = bed_width - 2 * BED_MARGIN
    rows: list[list[int]] = []
    current: list[int] = []
    for i, w in enumerate(widths):
        if w > usable:
            raise ValueError(
                f"washer {i + 1} is {w:.1f} mm wide but only {usable:.1f} mm of bed width is usable"
            )
        if current and _length([widths[j] for j in current] + [w]) > usable:
            rows.append(current)
            current = []
        current.append(i)
    if current:
        rows.append(current)
    return rows


def stack_rows(
    groups: list[list[int]],
    widths: list[float],
    bed_width: float,
    bed_length: float,
    side_by_side: bool = False,
) -> list[Bed]:
    """Lay rows out front to back, starting a new bed when one fills up.

    side_by_side: short rows (the support test's groups) share a line left to right.
    """
    usable_w = bed_width - 2 * BED_MARGIN
    usable_l = bed_length - 2 * BED_MARGIN
    if WASHER_DEPTH > usable_l:
        raise ValueError(f"a row needs {WASHER_DEPTH} mm of bed length; only {usable_l:.1f} mm is usable")
    lines_per_bed = int((usable_l + ROW_GAP) // (WASHER_DEPTH + ROW_GAP))

    # lines: each a list of (group, x start)
    lines: list[list[tuple[list[int], float]]] = []
    for g in groups:
        length = _length([widths[i] for i in g])
        if length > usable_w:
            raise ValueError(f"a row is {length:.1f} mm long; only {usable_w:.1f} mm of bed width is usable")
        if side_by_side and lines:
            last_group, last_x = lines[-1][-1]
            x = last_x + _length([widths[i] for i in last_group]) + ROW_GAP
            if x + length <= BED_MARGIN + usable_w:
                lines[-1].append((g, x))
                continue
        lines.append([(g, BED_MARGIN)])

    beds: list[Bed] = []
    for n, line in enumerate(lines):
        k = n % lines_per_bed
        if k == 0:
            beds.append(Bed([]))
        y = BED_MARGIN + k * (WASHER_DEPTH + ROW_GAP)
        for g, x0 in line:
            xs, x = [], x0
            for i in g:
                xs.append(x)
                x += widths[i] + WASHER_GAP
            beds[-1].rows.append(Row(y, xs, [widths[i] for i in g], list(g)))
    return beds


def default_support_width(hole: float) -> float:
    return hole + 4  # a 2 mm ring of support around the hole


def check_support_width(w: float, hole: float) -> None:
    if not hole <= w <= MAX_SUPPORT_WIDTH:
        raise ValueError(
            f"--support-width must be between the hole diameter ({hole} mm) "
            f"and {MAX_SUPPORT_WIDTH} mm (the space between the skirts); got {w}"
        )


def check_support_gap(gap: float) -> None:
    if not 0 < gap <= MAX_SUPPORT_GAP:
        raise ValueError(
            f"--support-gap must be more than 0 and at most {MAX_SUPPORT_GAP} mm "
            f"(0.2 = one layer is usual); got {gap}"
        )


def support_bar(row: Row, width: float, gap: float) -> trimesh.Trimesh:
    """Solid bar under the row's plates, centred on the holes, `gap` below the plates."""
    x0 = row.xs[0]
    x1 = row.xs[-1] + row.widths[-1]
    yc = row.y + RAIL + HOLE_Y
    top = PLATE_BOTTOM - gap
    box = trimesh.creation.box(extents=[x1 - x0, width, top])
    box.apply_translation([(x0 + x1) / 2, yc, top / 2])
    return box


def washer_offset(row: Row, k: int) -> tuple[float, float]:
    """Translation from washer k's local frame to bed coordinates."""
    return row.xs[k], row.y + RAIL
