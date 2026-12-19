"""Which TrackTwist rails to mount a set of washers on, as a markdown file.

Sockets always go smallest to largest, left to right and front rail to back, so
a layout is only a choice of where to cut that line into rails. There are few
enough cuts (about 9,000 for 40 washers on 4 rails) to try them all.

All lengths are millimetres unless they're called units (gridfinity units).
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from itertools import combinations, pairwise

from socket_washers.run_record import RunRecord
from socket_washers.washer import Washer

PLAN_FILE = "rail-plan.md"  # its name in the run's folder

GRIDFINITY_UNIT = 42.0  # mm; the gridfinity grid pitch

# The rails published with the TrackTwist model (tracktwist-rail-for-all-sizes-
# 1x1.stl to 1x8.stl), measured from those STLs.
LONGEST_RAIL = 8  # units; they come in every whole length from 1 to this
RAIL_SHORTFALL = 0.5  # mm; every rail is this much shorter than its grid cells

# How much to offer. These are choices, not measurements.
#
# Layouts are shown for the fewest rails a set needs and up to EXTRA_RAILS more,
# but never over MAX_RAILS, which keeps the table short and the cuts few enough
# to try them all:
#   needs 1 rail: try 1, 2, 3     needs 3: try 3, 4
#   needs 2:      try 2, 3, 4     needs 4: try 4
#   needs 5 or more: no choosing, just fill the longest rails in order
MAX_RAILS = 4
EXTRA_RAILS = 2

# What each rail of a split needs, so that none is tiny or nearly empty. Ignored
# if the set doesn't fit on fewer rails and no split manages it.
MIN_UNITS = 3
MIN_SOCKETS = 3  # when the set doesn't fit on fewer rails
MIN_SOCKETS_EXTRA = 6  # when it does fit, so another rail has to be worth having

# mm; far below anything printable. Stops float rounding in a sum of widths
# from adding a unit.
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


@dataclass(frozen=True)
class Rail:
    units: int
    washers: tuple[Washer, ...]  # left to right
    width: float  # mm; total of the washers, so it's only added up once

    @property
    def spare(self) -> float:
        """Length left over, in mm."""
        return rail_length(self.units) - self.width


# One way to divide a set over rails, front to back
type Split = tuple[Rail, ...]


@dataclass(frozen=True)
class Layout:
    name: str
    rails: Split


def rail_length(units: int) -> float:
    return GRIDFINITY_UNIT * units - RAIL_SHORTFALL


def shortest_rail(width: float) -> int | None:
    """Units of the shortest rail that holds this width; None if none does."""
    units = math.ceil((width + RAIL_SHORTFALL - TOLERANCE) / GRIDFINITY_UNIT)
    return units if units <= LONGEST_RAIL else None


def _total_width(washers: Sequence[Washer]) -> float:
    return sum(w.width for w in washers)


def _by_size(washers: Sequence[Washer]) -> list[Washer]:
    return sorted(washers, key=lambda w: w.size_mm)


def _fits_a_rail(width: float) -> bool:
    """Whether the longest rail can hold this width."""
    return shortest_rail(width) is not None


def check_fits_a_rail(washers: Sequence[Washer]) -> None:
    """A washer wider than the longest rail can't be mounted at all."""
    for w in washers:
        if not _fits_a_rail(w.width):
            raise ValueError(
                f"no rail plan: the {w.text} washer is {w.width:.1f} mm wide, longer "
                f"than the longest rail ({rail_length(LONGEST_RAIL):g} mm)"
            )


def layouts(washers: Sequence[Washer]) -> list[Layout]:
    """The layouts worth showing, from the fewest rails up."""
    check_fits_a_rail(washers)
    ordered = _by_size(washers)
    filled = _fill_longest_rails(ordered)
    fewest = len(filled)
    if fewest > MAX_RAILS:
        return [Layout(f"{fewest} rails, filled in order", filled)]
    most = min(fewest + EXTRA_RAILS, MAX_RAILS)
    found = []
    for rail_count in range(fewest, most + 1):
        splits = list(_every_split(ordered, rail_count))
        if rail_count == fewest:
            # It doesn't fit on fewer rails, so show something whatever happens
            found += _best_layouts(_without_small_rails(splits, MIN_SOCKETS) or splits)
        elif worthwhile := _without_small_rails(splits, MIN_SOCKETS_EXTRA):
            found += _best_layouts(worthwhile)
    return found


def _without_small_rails(splits: Sequence[Split], min_sockets: int) -> list[Split]:
    """The splits where every rail has MIN_UNITS and this many sockets."""
    return [
        s
        for s in splits
        if all(r.units >= MIN_UNITS and len(r.washers) >= min_sockets for r in s)
    ]


class _RailBuilder:
    """A rail being filled, left to right, up to the longest there is.

    Mostly this just counts how many rails a set needs. _every_split and _rank
    choose the actual layout, except for a set that needs more than MAX_RAILS.
    """

    def __init__(self) -> None:
        self._washers: list[Washer] = []
        self._width = 0.0  # mm; total of the washers so far
        self._units = 0  # the shortest rail that holds them

    def has_room(self, washer: Washer) -> bool:
        return _fits_a_rail(self._width + washer.width)

    def add(self, washer: Washer) -> None:
        units = shortest_rail(self._width + washer.width)
        if units is None:
            raise ValueError(f"not enough room for washer {washer}")
        self._washers.append(washer)
        self._width += washer.width
        self._units = units

    def build(self) -> Rail:
        return Rail(self._units, tuple(self._washers), self._width)


def _fill_longest_rails(ordered: Sequence[Washer]) -> Split:
    """Fill each 8-unit rail before starting the next, then cut each down to the
    shortest rail that still holds its washers.

    This uses the fewest rails possible, so its length says how many rails a set
    needs. It's also the layout itself for a set too big for MAX_RAILS.
    """
    rails = [_RailBuilder()]
    for washer in ordered:
        if not rails[-1].has_room(washer):
            rails.append(_RailBuilder())
        rails[-1].add(washer)
    return tuple(r.build() for r in rails)


def _every_split(ordered: Sequence[Washer], rail_count: int) -> Iterator[Split]:
    """Every way to cut the line of washers into this many rails, each the
    shortest that holds its washers. Skips cuts that leave a rail overfull.

    Cuts go in the gaps between washers, numbered from 1. Cutting 7 washers at
    gaps 3 and 6 makes three rails, holding washers[0:3], [3:6] and [6:7]:

        8 | 10 | 12 | 13 | 14 | 17 | 19
          1    2    3    4    5    6
    """
    gaps = range(1, len(ordered))
    for cuts in combinations(gaps, rail_count - 1):
        edges = [0, *cuts, len(ordered)]
        rails = [_rail_for(ordered[start:end]) for start, end in pairwise(edges)]
        split = tuple(r for r in rails if r is not None)
        if len(split) == rail_count:  # every group fits on a rail
            yield split


def _rail_for(washers: Sequence[Washer]) -> Rail | None:
    """The shortest rail that holds these washers, if there is one."""
    width = _total_width(washers)
    units = shortest_rail(width)
    return None if units is None else Rail(units, tuple(washers), width)


def _best_layouts(splits: Sequence[Split]) -> list[Layout]:
    """The best split as it is, and the best with every rail the same length.
    The splits all have the same number of rails."""
    shortest = min(splits, key=_rank)
    rail_count = len(shortest)
    if rail_count == 1:
        return [Layout("Whole set together", shortest)]
    found = [Layout(f"{rail_count} rails, shortest", shortest)]
    equal = min((_equal_lengths(s) for s in splits), key=_rank)
    if [r.units for r in equal] != [r.units for r in shortest]:
        found.append(Layout(f"{rail_count} rails, equal", equal))
    return found


def _equal_lengths(split: Split) -> Split:
    """The same split with every rail as long as its longest."""
    longest = max(r.units for r in split)
    return tuple(replace(r, units=longest) for r in split)


def _rank(split: Split) -> tuple[int, int, float, list[int]]:
    """Sort key, best first: fewest units, then the smallest longest rail, then
    the most even spare space, then more sockets on the front rails."""
    units = [r.units for r in split]
    spares = [r.spare for r in split]
    unevenness = round(max(spares) - min(spares), 6)  # 6 places: hide float noise
    front_first = [-len(r.washers) for r in split]
    return sum(units), max(units), unevenness, front_first


def rail_plan(record: RunRecord) -> str:
    """The rail plan for a run, as markdown."""
    ordered = _by_size(record.washers)
    count = len(ordered)
    s = "" if count == 1 else "s"
    width = _total_width(ordered)
    units = shortest_rail(width)
    if units is None:
        fit = f"too long for one rail ({LONGEST_RAIL} units at most)"
    else:
        fit = f"so {units} unit{'' if units == 1 else 's'} on one rail"
    lines = [
        "# Rail plan",
        "",
        f"**Print:** {count} rail nut{s} ({NUT_SIZES[record.drive]} size), "
        f'{count} socket holder{s} ({record.drive}" drive)',
        "",
        f"**Total width:** {width:.1f} mm = {width / GRIDFINITY_UNIT:.2f} "
        f"gridfinity units, {fit}",
        "",
        "| Layout | Rails (front to back) | Sockets | Spare (mm) |",
        "|---|---|---|---|",
        *(_layout_row(x) for x in layouts(ordered)),
        "",
        "| Socket | Washer width (mm) |",
        "|---|---|",
        *(f"| {w.text} | {w.width:.1f} |" for w in ordered),
    ]
    return "\n".join(lines) + "\n"


def _layout_row(layout: Layout) -> str:
    units = " + ".join(str(r.units) for r in layout.rails)
    sockets = " / ".join(_socket_range(r.washers) for r in layout.rails)
    spare = " / ".join(f"{r.spare:.1f}" for r in layout.rails)
    return f"| {layout.name} | {units} | {sockets} | {spare} |"


def _socket_range(washers: Sequence[Washer]) -> str:
    """First to last, such as 8–12, or just the one socket."""
    if len(washers) == 1:
        return washers[0].text
    return f"{washers[0].text}–{washers[-1].text}"
