"""Pack washers into rows, lines and beds, and build each row's shared support bar.

Bed coordinates: x along the bed width, y along its length, z up, origin at
the bed's front-left corner. A row's washers sit side by side along x with
their rails lined up, so one support bar along x fills the channel under all
of their plates. Rows are laid out in lines across the bed, front to back; a
line usually holds one row, but the support test's short rows share lines (see
support_test_layout.py).
"""

from __future__ import annotations

import math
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
# Depth (y) PrusaSlicer's purge tower takes, brim included, with one colour
# change per layer. Measured by slicing a bed of washers. Used to say whether
# the tower fits in the empty strip behind the washers.
PURGE_TOWER_DEPTH = 20.0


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


def _printable_width(layout_width: float) -> float:
    """The width washers may actually cover: the layout width less BED_MARGIN on
    each side."""
    return layout_width - 2 * BED_MARGIN


class RowBuilder:
    """Builds one Row: washers side by side from bed x `x0`, WASHER_GAP apart,
    keeping a running total of where the next washer would go."""

    def __init__(self, max_length: float = math.inf, x0: float = BED_MARGIN):
        self._max_length = max_length  # longest the row may be, in mm
        self._x0 = x0
        self._next_x = x0  # bed x of the next washer's left edge
        self._items: list[Item] = []

    @property
    def is_empty(self) -> bool:
        return not self._items

    def fits(self, washer: Washer) -> bool:
        """Whether `washer` fits on the end of the row."""
        return self._next_x + washer.width - self._x0 <= self._max_length

    def add(self, washer: Washer) -> None:
        self._items.append(Item(washer, self._next_x))
        self._next_x += washer.width + WASHER_GAP

    def build(self) -> Row:
        return Row(list(self._items))


def fill_rows(washers: list[Washer], layout_width: float) -> list[Row]:
    """Split washers into rows as long as the bed width allows, keeping their order."""
    usable = _printable_width(layout_width)
    rows: list[Row] = []
    builder = RowBuilder(usable)
    for i, w in enumerate(washers, start=1):
        if w.width > usable:
            raise ValueError(
                f"washer {i} is {w.width:.1f} mm wide but only {usable:.1f} mm "
                "of bed width is usable"
            )
        if not builder.fits(w):
            rows.append(builder.build())
            builder = RowBuilder(usable)
        builder.add(w)
    if not builder.is_empty:
        rows.append(builder.build())
    return rows


def _lines_per_bed(bed_length: float) -> int:
    """How many lines fit front to back on one bed."""
    usable = bed_length - 2 * BED_MARGIN
    if WASHER_DEPTH > usable:
        raise ValueError(
            f"a row needs {WASHER_DEPTH} mm of bed length; "
            f"only {usable:.1f} mm is usable"
        )
    return int((usable + ROW_GAP) // (WASHER_DEPTH + ROW_GAP))


class BedsBuilder:
    """Builds beds front to back: each new line goes behind the last one, on a new
    bed when the current bed is full.

    layout_width: the part of the bed's width given to washers, from x = 0 (the
    bed less any --purge-width strip; BED_MARGIN is taken off both sides of it).
    """

    def __init__(self, layout_width: float, bed_length: float):
        self._layout_width = layout_width
        self._lines_per_bed = _lines_per_bed(bed_length)  # raises if none fit
        self._beds: list[Bed] = []

    def add_line(self, row: Row) -> None:
        """Start a new line holding `row`, at the left edge."""
        length, usable = row.x1 - row.x0, _printable_width(self._layout_width)
        if length > usable:
            raise ValueError(
                f"a row is {length:.1f} mm long; "
                f"only {usable:.1f} mm of bed width is usable"
            )
        if not self._beds or not self._bed_has_room(self._beds[-1]):
            self._beds.append(Bed())
        bed = self._beds[-1]
        y = BED_MARGIN + len(bed.lines) * (WASHER_DEPTH + ROW_GAP)
        bed.lines.append(Line(y, [row.moved_to(BED_MARGIN)]))

    def fits_on_last_line(self, row: Row) -> bool:
        """Whether `row` fits to the right of the last line's rows, ROW_GAP after
        them. False if there are no lines yet."""
        if not self._beds:
            return False
        length = row.x1 - row.x0
        last_row = self._beds[-1].lines[-1].rows[-1]
        return last_row.x1 + ROW_GAP + length <= self._layout_width - BED_MARGIN

    def add_to_last_line(self, row: Row) -> None:
        """Put `row` to the right of the last line's rows, ROW_GAP after them."""
        line = self._beds[-1].lines[-1]
        line.rows.append(row.moved_to(line.rows[-1].x1 + ROW_GAP))

    def build(self) -> list[Bed]:
        return self._beds

    def _bed_has_room(self, bed: Bed) -> bool:
        """Whether another line fits behind the bed's lines."""
        return len(bed.lines) < self._lines_per_bed


def stack_rows(rows: list[Row], layout_width: float, bed_length: float) -> list[Bed]:
    """Each row on its own line, front to back, starting a new bed when one fills up."""
    builder = BedsBuilder(layout_width, bed_length)
    for row in rows:
        builder.add_line(row)
    return builder.build()


def back_strip(beds: list[Bed], bed_length: float) -> tuple[float, float]:
    """(y0, y1): the strip across the back of every bed that no washer reaches,
    from ROW_GAP behind the deepest line to BED_MARGIN from the back edge. The
    fullest bed decides it, since every bed starts its lines at the same y."""
    line_ys = [line.y for bed in beds for line in bed.lines]
    y0 = max(line_ys) + WASHER_DEPTH + ROW_GAP if line_ys else BED_MARGIN
    return y0, bed_length - BED_MARGIN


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
