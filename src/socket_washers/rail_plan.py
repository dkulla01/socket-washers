"""How many TrackTwist rails a set of washers needs, as a markdown file.

Sockets always go smallest to largest, left to right and front rail to back, and
each rail is filled before the next is started.

All lengths are millimetres unless they're called units (gridfinity units).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from socket_washers.run_record import RunRecord
from socket_washers.washer import Washer

PLAN_FILE = "rail-plan.md"  # its name in the run's folder

GRIDFINITY_UNIT = 42.0  # mm; the gridfinity grid pitch

# mm; every rail is this much shorter than its grid cells. Measured from the STLs.
RAIL_SHORTFALL = 0.5

# A choice, not a measurement: layouts that leave any rail with fewer sockets
# than this aren't worth showing, unless it's the layout with the fewest rails.
MIN_SOCKETS = 3

# mm; far below anything printable. Stops float rounding in a sum of widths
# from adding a rail.
TOLERANCE = 1e-6

# Which rail nut each drive size takes, as named by the nut STLs published with
# the model. 1/4" holders have a smaller boss and their own nut; the other three
# share one.
NUT_SIZES = {
    "1/4": '1/4"',
    "3/8": '3/4, 1/2 and 3/8"',
    "1/2": '3/4, 1/2 and 3/8"',
    "3/4": '3/4, 1/2 and 3/8"',
}


class Rail(Enum):
    """The rails published with the TrackTwist model, shortest first. Each value
    is the length in units, as in tracktwist-rail-for-all-sizes-1x4.stl."""

    UNITS_1 = 1
    UNITS_2 = 2
    UNITS_3 = 3
    UNITS_4 = 4
    UNITS_5 = 5
    UNITS_6 = 6
    UNITS_7 = 7
    UNITS_8 = 8

    @property
    def units(self) -> int:
        return self.value

    @property
    def length(self) -> float:
        """Usable length in mm."""
        return GRIDFINITY_UNIT * self.units - RAIL_SHORTFALL

    def fits(self, width: float) -> bool:
        """Whether washers this wide in total fit on one of this rail."""
        return width <= self.length + TOLERANCE


LONGEST_RAIL = Rail.UNITS_8

# The washers on one rail, left to right
type WasherRow = tuple[Washer, ...]


@dataclass(frozen=True)
class Layout:
    """A set laid out on identical rails, one row of washers on each."""

    rail: Rail  # which rail to print, one for each row
    rows: tuple[WasherRow, ...]  # front to back


def check_fits_a_rail(washers: Sequence[Washer]) -> None:
    """A washer wider than the longest rail can't be mounted at all."""
    for w in washers:
        if not LONGEST_RAIL.fits(w.width):
            raise ValueError(
                f"no rail plan: the {w.text} washer is {w.width:.1f} mm wide, longer "
                f"than the longest rail ({LONGEST_RAIL.length:g} mm)"
            )


def fill_rails(washers: Sequence[Washer], rail: Rail) -> Layout:
    """Put the washers, in the order given, on as few of this rail as
    will hold them. Every washer must fit on one.

    Dividing the total width by the rail length isn't enough: a washer can't
    straddle two rails, so there's usually some room left at the end of each.
    """
    rows: list[WasherRow] = []
    current_row: list[Washer] = []
    used_rail_length = 0.0  # mm; total width of the washers on the current rail
    for washer in washers:
        if current_row and not rail.fits(used_rail_length + washer.width):
            rows.append(tuple(current_row))
            current_row = []
            used_rail_length = 0.0
        current_row.append(washer)
        used_rail_length += washer.width
    rows.append(tuple(current_row))
    return Layout(rail, tuple(rows))


def layouts(washers: Sequence[Washer]) -> list[Layout]:
    """The layouts worth showing, fewest rails first."""
    check_fits_a_rail(washers)
    ordered = _by_size(washers)
    widest_washer = max(w.width for w in washers)

    # Several sizes can need the same number of rails. Going from longest to
    # shortest, each replaces the one before, which leaves the shortest. That's
    # also the least lopsided, having the least room to overfill the front rails.
    by_rail_count: dict[int, Layout] = {}
    for rail in reversed(Rail):
        if rail.fits(widest_washer):
            layout = fill_rails(ordered, rail)
            by_rail_count[len(layout.rows)] = layout

    fewest_rails, *others = by_rail_count.values()
    return [fewest_rails, *(x for x in others if not _has_nearly_empty_rail(x))]


def _by_size(washers: Sequence[Washer]) -> list[Washer]:
    return sorted(washers, key=lambda w: w.size_mm)


def _has_nearly_empty_rail(layout: Layout) -> bool:
    return any(len(row) < MIN_SOCKETS for row in layout.rows)


def rail_plan(record: RunRecord) -> str:
    """The rail plan for a run, as markdown."""
    ordered = _by_size(record.washers)
    count = len(ordered)
    s = "" if count == 1 else "s"
    width = sum(w.width for w in ordered)
    found = layouts(ordered)
    if len(found[0].rows) == 1:
        fit = f"fits on one {found[0].rail.units}-unit rail"
    else:
        fit = f"too long for one rail ({LONGEST_RAIL.units} units at most)"
    lines = [
        "# Rail plan",
        "",
        f"**Print:** {count} rail nut{s} ({NUT_SIZES[record.drive]} size), "
        f'{count} socket holder{s} ({record.drive}" drive)',
        "",
        f"**Total width:** {width:.1f} mm = {width / GRIDFINITY_UNIT:.2f} "
        f"gridfinity units, {fit}",
        "",
        "| Rails needed | Rail length (units) | Sockets (front to back) |",
        "|---|---|---|",
        *(_layout_row(x) for x in found),
        "",
        "| Socket | Washer width (mm) |",
        "|---|---|",
        *(f"| {w.text} | {w.width:.1f} |" for w in ordered),
    ]
    return "\n".join(lines) + "\n"


def _layout_row(layout: Layout) -> str:
    sockets = " / ".join(_socket_range(row) for row in layout.rows)
    return f"| {len(layout.rows)} | {layout.rail.units} | {sockets} |"


def _socket_range(washers: Sequence[Washer]) -> str:
    """First to last, such as 8–12, or just the one socket."""
    if len(washers) == 1:
        return washers[0].text
    return f"{washers[0].text}–{washers[-1].text}"
