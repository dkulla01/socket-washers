"""Which TrackTwist rails to mount a set of washers on, as a markdown file.

Sockets always go smallest to largest, left to right and front rail to back, so
a layout is only a choice of where to cut that line into rails. There are few
enough cuts (about 9,000 for 40 washers on 4 rails) to try them all.

All lengths are millimetres unless they're called units (gridfinity units).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import accumulate, combinations, pairwise

from socket_washers.run_record import RunRecord
from socket_washers.washer import Washer

PLAN_FILE = "rail-plan.md"  # its name in the run's folder

GRIDFINITY_UNIT = 42.0  # mm; the gridfinity grid pitch

# The rails published with the TrackTwist model (tracktwist-rail-for-all-sizes-
# 1x1.stl to 1x8.stl), measured from those STLs.
LONGEST_RAIL = 8  # units; they come in every whole length from 1 to this
RAIL_SHORTFALL = 0.5  # mm; every rail is this much shorter than its grid cells

# How much to offer. These are choices, not measurements.
MAX_RAILS = 4  # most rails to look for a good split over
EXTRA_RAILS = 2  # how many more rails than necessary to show layouts for
MIN_SOCKETS = 3  # fewest sockets worth giving a rail of their own in a split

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

    @property
    def spare(self) -> float:
        """Length left over, in mm."""
        return rail_length(self.units) - _total_width(self.washers)


@dataclass(frozen=True)
class Layout:
    name: str
    rails: tuple[Rail, ...]  # front to back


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


def layouts(washers: Sequence[Washer]) -> list[Layout]:
    """The layouts worth showing, from the fewest rails up."""
    ordered = _by_size(washers)
    for w in ordered:
        if shortest_rail(w.width) is None:
            raise ValueError(
                f"no rail plan: the {w.text} washer is {w.width:.1f} mm wide, longer "
                f"than the longest rail ({rail_length(LONGEST_RAIL):g} mm)"
            )
    filled = _fill_in_order(ordered)
    fewest = len(filled)
    if fewest > MAX_RAILS:
        return [Layout(f"{fewest} rails, filled in order", filled)]
    found = []
    for count in range(fewest, min(fewest + EXTRA_RAILS, MAX_RAILS) + 1):
        found += _best_splits(ordered, count, forced=count == fewest)
    return found


def _fill_in_order(ordered: list[Washer]) -> tuple[Rail, ...]:
    """Fill each of the longest rails before starting the next, then swap each
    for the shortest that still holds its washers. Uses the fewest rails."""
    groups: list[list[Washer]] = [[]]
    for w in ordered:
        if shortest_rail(_total_width([*groups[-1], w])) is None:
            groups.append([])
        groups[-1].append(w)
    return tuple(
        Rail(shortest_rail(_total_width(g)) or LONGEST_RAIL, tuple(g)) for g in groups
    )


def _best_splits(ordered: list[Washer], count: int, *, forced: bool) -> list[Layout]:
    """The best shortest and equal-length layouts on this many rails. None if
    every split leaves a rail with under MIN_SOCKETS, unless the split is forced
    (the set doesn't fit on fewer rails)."""
    # ends[i] is the width of the first i washers
    ends = list(accumulate((w.width for w in ordered), initial=0.0))
    splits: list[tuple[list[int], list[int]]] = []  # (cut points, units per rail)
    for cuts in combinations(range(1, len(ordered)), count - 1):
        bounds = [0, *cuts, len(ordered)]
        units = [shortest_rail(ends[b] - ends[a]) for a, b in pairwise(bounds)]
        fitting = [u for u in units if u is not None]
        if len(fitting) == count:
            splits.append((bounds, fitting))
    roomy = [s for s in splits if all(b - a >= MIN_SOCKETS for a, b in pairwise(s[0]))]
    if not roomy and not forced:
        return []
    candidates = roomy or splits

    def rank(split: tuple[list[int], list[int]]) -> tuple[int, int, float, list[int]]:
        """Lower is better: fewest units, then the smallest longest rail, then
        the most even spare space, then more sockets on the front rails."""
        bounds, units = split
        spares = [
            rail_length(u) - (ends[b] - ends[a])
            for u, (a, b) in zip(units, pairwise(bounds), strict=True)
        ]
        unevenness = round(max(spares) - min(spares), 6)  # 6: hide float noise
        return sum(units), max(units), unevenness, [-b for b in bounds]

    def layout(name: str, split: tuple[list[int], list[int]]) -> Layout:
        bounds, units = split
        return Layout(
            name,
            tuple(
                Rail(u, tuple(ordered[a:b]))
                for u, (a, b) in zip(units, pairwise(bounds), strict=True)
            ),
        )

    shortest = min(candidates, key=rank)
    if count == 1:
        return [layout("Whole set together", shortest)]
    equal = min(((b, [max(u)] * count) for b, u in candidates), key=rank)
    found = [layout(f"{count} rails, shortest", shortest)]
    if equal[1] != shortest[1]:
        found.append(layout(f"{count} rails, equal", equal))
    return found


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
