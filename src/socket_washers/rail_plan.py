"""How many TrackTwist rails a set of washers needs, as a markdown file.

Sockets always go smallest to largest, left to right and front rail to back, and
each rail is filled before the next is started.

All lengths are millimetres unless they're called units (gridfinity units).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from socket_washers.run_record import RunRecord
from socket_washers.washer import Washer

PLAN_FILE = "rail-plan.md"  # its name in the run's folder

GRIDFINITY_UNIT = 42.0  # mm; the gridfinity grid pitch

# The rails published with the TrackTwist model (tracktwist-rail-for-all-sizes-
# 1x1.stl to 1x8.stl), measured from those STLs.
LONGEST_RAIL = 8  # units; they come in every whole length from 1 to this
RAIL_SHORTFALL = 0.5  # mm; every rail is this much shorter than its grid cells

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


# The washers on one rail, left to right
type Rail = tuple[Washer, ...]


@dataclass(frozen=True)
class Layout:
    """A set laid out on rails that are all the same length."""

    units: int  # length of every rail
    rails: tuple[Rail, ...]  # front to back


def rail_length(units: int) -> float:
    return GRIDFINITY_UNIT * units - RAIL_SHORTFALL


def _fits(width: float, units: int) -> bool:
    """Whether a rail this many units long holds this width."""
    return width <= rail_length(units) + TOLERANCE


def check_fits_a_rail(washers: Sequence[Washer]) -> None:
    """A washer wider than the longest rail can't be mounted at all."""
    for w in washers:
        if not _fits(w.width, LONGEST_RAIL):
            raise ValueError(
                f"no rail plan: the {w.text} washer is {w.width:.1f} mm wide, longer "
                f"than the longest rail ({rail_length(LONGEST_RAIL):g} mm)"
            )


def fill_rails(washers: Sequence[Washer], units: int) -> Layout:
    """Put the washers, in the order given, on as few rails of this length as
    will hold them. Every washer must fit on a rail of this length.

    Dividing the total width by the rail length isn't enough: a washer can't
    straddle two rails, so there's usually some room left at the end of each.
    """
    rails: list[Rail] = []
    current: list[Washer] = []
    used = 0.0  # mm; total width of the washers on the current rail
    for washer in washers:
        if current and not _fits(used + washer.width, units):
            rails.append(tuple(current))
            current = []
            used = 0.0
        current.append(washer)
        used += washer.width
    rails.append(tuple(current))
    return Layout(units, tuple(rails))


def layouts(washers: Sequence[Washer]) -> list[Layout]:
    """The layouts worth showing, fewest rails first."""
    check_fits_a_rail(washers)
    ordered = _by_size(washers)
    widest = max(w.width for w in washers)

    # Several lengths can need the same number of rails. Going from longest to
    # shortest, each replaces the one before, which leaves the shortest. That's
    # also the least lopsided, having the least room to overfill the front rails.
    by_rail_count: dict[int, Layout] = {}
    for units in range(LONGEST_RAIL, 0, -1):
        if _fits(widest, units):
            layout = fill_rails(ordered, units)
            by_rail_count[len(layout.rails)] = layout

    fewest_rails, *others = by_rail_count.values()
    return [fewest_rails, *(x for x in others if not _has_nearly_empty_rail(x))]


def _by_size(washers: Sequence[Washer]) -> list[Washer]:
    return sorted(washers, key=lambda w: w.size_mm)


def _has_nearly_empty_rail(layout: Layout) -> bool:
    return any(len(rail) < MIN_SOCKETS for rail in layout.rails)


def rail_plan(record: RunRecord) -> str:
    """The rail plan for a run, as markdown."""
    ordered = _by_size(record.washers)
    count = len(ordered)
    s = "" if count == 1 else "s"
    width = sum(w.width for w in ordered)
    found = layouts(ordered)
    if len(found[0].rails) == 1:
        fit = f"fits on one {found[0].units}-unit rail"
    else:
        fit = f"too long for one rail ({LONGEST_RAIL} units at most)"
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
    sockets = " / ".join(_socket_range(rail) for rail in layout.rails)
    return f"| {len(layout.rails)} | {layout.units} | {sockets} |"


def _socket_range(washers: Sequence[Washer]) -> str:
    """First to last, such as 8–12, or just the one socket."""
    if len(washers) == 1:
        return washers[0].text
    return f"{washers[0].text}–{washers[-1].text}"
