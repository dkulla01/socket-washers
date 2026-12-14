"""Pack washers into rows, lines and beds, and build each row's shared support bar.

Bed coordinates: x along the bed width, y along its length, z up, origin at
the bed's front-left corner. A row's washers sit side by side along x with
their rails lined up, so one support bar along x fills the channel under all
of their plates. Rows are laid out in lines across the bed, front to back; a
line usually holds one row, but the support test's short rows share lines.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import trimesh

from socket_washers.dims import HOLE_Y, PLATE_BOTTOM, RAIL, WASHER_DEPTH
from socket_washers.washer import Washer

WASHER_GAP = 2.0  # between washers in a row (the support bar spans it)
ROW_GAP = 3.0  # between lines, and between rows sharing a line
BED_MARGIN = 5.0  # clear border around the bed's edge
XY_CLEARANCE = 0.4  # sideways gap between the support bar and the skirts
# --support-gap must be above 0 (or the bar fuses to the plate) and at most
# MAX_SUPPORT_GAP: beyond about five 0.2 mm layers the plate is no longer held up.
MAX_SUPPORT_GAP = 1.0
SKIRT_W = 5.0  # skirt width inboard of each rail (matches washer.scad)
# Widest bar that still clears both skirts: 36.95 - 2*(5 + 0.4) = 26.15
MAX_SUPPORT_WIDTH = round((HOLE_Y - SKIRT_W - XY_CLEARANCE) * 2, 3)


@dataclass(frozen=True)
class Item:
    """One washer in a row."""

    washer: Washer
    x: float  # bed x of the washer's left edge


@dataclass(frozen=True)
class Row:
    """Washers side by side, left to right, sharing one support bar."""

    items: list[Item]

    @property
    def x0(self) -> float:
        return self.items[0].x

    @property
    def x1(self) -> float:
        last = self.items[-1]
        return last.x + last.washer.width

    def moved_to(self, x0: float) -> Row:
        """The same row, starting at bed x `x0`."""
        dx = x0 - self.x0
        return Row([Item(i.washer, i.x + dx) for i in self.items])


@dataclass
class Line:
    """One strip across the bed. Its rows sit side by side at the same y."""

    y: float  # bed y of the washers' outer rail edge (washer local y = -2)
    rows: list[Row] = field(default_factory=list)


@dataclass
class Bed:
    lines: list[Line] = field(default_factory=list)

    @property
    def rows(self) -> list[Row]:
        """Every row on the bed: front line first, left to right within a line."""
        return [row for line in self.lines for row in line.rows]


def _usable_width(bed_width: float) -> float:
    return bed_width - 2 * BED_MARGIN


def _row(washers: list[Washer], x0: float = BED_MARGIN) -> Row:
    """Washers side by side from bed x `x0`, WASHER_GAP apart."""
    items, x = [], x0
    for w in washers:
        items.append(Item(w, x))
        x += w.width + WASHER_GAP
    return Row(items)


def fill_rows(washers: list[Washer], bed_width: float) -> list[Row]:
    """Split washers into rows as long as the bed width allows, keeping their order."""
    usable = _usable_width(bed_width)
    groups: list[list[Washer]] = []
    for i, w in enumerate(washers, start=1):
        if w.width > usable:
            raise ValueError(
                f"washer {i} is {w.width:.1f} mm wide but only {usable:.1f} mm "
                "of bed width is usable"
            )
        if groups and _row([*groups[-1], w]).x1 - BED_MARGIN <= usable:
            groups[-1].append(w)
        else:
            groups.append([w])
    return [_row(g) for g in groups]


def split_rows(washers: list[Washer], per_row: int) -> list[Row]:
    """Consecutive washers in rows of `per_row` (the last row may be shorter)."""
    return [_row(washers[i : i + per_row]) for i in range(0, len(washers), per_row)]


def _check_row_fits(row: Row, bed_width: float) -> None:
    length, usable = row.x1 - row.x0, _usable_width(bed_width)
    if length > usable:
        raise ValueError(
            f"a row is {length:.1f} mm long; "
            f"only {usable:.1f} mm of bed width is usable"
        )


def _lines(bed_length: float) -> Iterator[tuple[bool, Line]]:
    """Empty lines front to back, each with whether it starts a new bed."""
    usable = bed_length - 2 * BED_MARGIN
    if WASHER_DEPTH > usable:
        raise ValueError(
            f"a row needs {WASHER_DEPTH} mm of bed length; "
            f"only {usable:.1f} mm is usable"
        )
    per_bed = int((usable + ROW_GAP) // (WASHER_DEPTH + ROW_GAP))
    k = 0
    while True:
        yield k == 0, Line(BED_MARGIN + k * (WASHER_DEPTH + ROW_GAP))
        k = (k + 1) % per_bed


def _next_line(beds: list[Bed], lines: Iterator[tuple[bool, Line]]) -> Line:
    """Add the next line, on a new bed if the current one is full."""
    new_bed, line = next(lines)
    if new_bed:
        beds.append(Bed())
    beds[-1].lines.append(line)
    return line


def stack_rows(rows: list[Row], bed_width: float, bed_length: float) -> list[Bed]:
    """Each row on its own line, front to back, starting a new bed when one fills up."""
    lines = _lines(bed_length)
    beds: list[Bed] = []
    for row in rows:
        _check_row_fits(row, bed_width)
        _next_line(beds, lines).rows.append(row)
    return beds


def stack_rows_side_by_side(
    rows: list[Row], bed_width: float, bed_length: float
) -> list[Bed]:
    """Like stack_rows, but short rows share a line, left to right, ROW_GAP apart."""
    lines = _lines(bed_length)
    beds: list[Bed] = []
    line: Line | None = None
    for row in rows:
        _check_row_fits(row, bed_width)
        if line is not None:
            moved = row.moved_to(line.rows[-1].x1 + ROW_GAP)
            if moved.x1 <= bed_width - BED_MARGIN:
                line.rows.append(moved)
                continue
        line = _next_line(beds, lines)
        line.rows.append(row.moved_to(BED_MARGIN))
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


def support_bar(row: Row, line_y: float, width: float, gap: float) -> trimesh.Trimesh:
    """Solid bar under the row's plates, centred on the holes, `gap` below the plates.

    line_y: the y of the line the row is on (Line.y).
    """
    top = PLATE_BOTTOM - gap
    yc = line_y + RAIL + HOLE_Y
    box = trimesh.creation.box(extents=[row.x1 - row.x0, width, top])
    box.apply_translation([(row.x0 + row.x1) / 2, yc, top / 2])
    return box


def washer_offset(item: Item, line_y: float) -> tuple[float, float]:
    """Translation from the item's washer's local frame to bed coordinates."""
    return item.x, line_y + RAIL
