"""Washer dimensions: the drive table and the width rule.

All values are millimetres. They come from the original generator
(`from_printables/washerGenerator.py`) and were checked by measuring every
published washer STL from the Printables model (see tests/test_dims.py).

Washer local frame: x runs along the washer's width, y across the organizer's
track, z up. The plate spans x 0..width, y 0..PLATE_DEPTH, z 2..4; a rail
RAIL wide runs along each long edge (y -2..0 and PLATE_DEPTH..PLATE_DEPTH+2),
from the bed (z 0) to the top (z 4).
"""

from __future__ import annotations

from dataclasses import dataclass

PLATE_DEPTH = 36.95  # plate size across the track (the original's --height)
RAIL = 2.0  # rail width (y) on each long edge
WASHER_DEPTH = PLATE_DEPTH + 2 * RAIL  # 40.95: full washer size in y
HOLE_Y = PLATE_DEPTH / 2  # 18.475: hole centre in y
PLATE_BOTTOM = 2.0  # z of the plate's underside (the rails are below it)
WASHER_TOP = 4.0  # z of the plate's top surface

LARGE_SOCKET_MM = 22.0  # sockets this size or bigger have thicker walls

DRIVES = ("1/4", "3/8", "1/2", "3/4")


@dataclass(frozen=True)
class DriveParams:
    min_width: float  # a socket smaller than this still gets a washer this wide (+ walls)
    wall: float  # socket wall allowance, sockets below LARGE_SOCKET_MM
    wall_large: float  # socket wall allowance, sockets at or above LARGE_SOCKET_MM
    impact_wall: float | None  # same for impact sockets; None = no impact washers
    impact_wall_large: float | None
    hole: float  # centre hole diameter


# One entry per drive size. Values come from the usage notes in
# washerGenerator.py and were confirmed by measuring the published washer sets
# for each drive (tests/test_dims.py). 3/8" and 1/2" share the same socket
# washers. No impact values are published for 1/4" or 3/4", so those drives
# refuse --impact.
DRIVE_TABLE: dict[str, DriveParams] = {
    # small sockets: narrow washers (9 mm min + 2*3 = 15 mm) and the smaller
    # 6.15 mm hole of the 1/4" socket holders
    "1/4": DriveParams(min_width=9.0, wall=3.0, wall_large=3.0,
                       impact_wall=None, impact_wall_large=None, hole=6.15),
    # min width 15.875 mm = 5/8"; walls thicken from 22 mm, where sockets switch
    # to a larger body
    "3/8": DriveParams(min_width=15.875, wall=4.0, wall_large=5.2,
                       impact_wall=5.2, impact_wall_large=7.2, hole=11.2),
    # identical to 3/8": the published "3/8 and 1/2" sets are one set
    "1/2": DriveParams(min_width=15.875, wall=4.0, wall_large=5.2,
                       impact_wall=5.2, impact_wall_large=7.2, hole=11.2),
    # big sockets: 21 mm min + 2*6 = 33 mm; uses the same 11.2 mm hole as the
    # 3/8" and 1/2" holders
    "3/4": DriveParams(min_width=21.0, wall=6.0, wall_large=6.0,
                       impact_wall=None, impact_wall_large=None, hole=11.2),
}


def drive_params(drive: str) -> DriveParams:
    try:
        return DRIVE_TABLE[drive]
    except KeyError:
        raise ValueError(f"unknown drive {drive!r}; choose from {', '.join(DRIVES)}") from None


def check_impact(drive: str, impact: bool) -> None:
    p = drive_params(drive)
    if impact and p.impact_wall is None:
        raise ValueError(f"impact washers aren't available for {drive}\" drive")


def wall(drive: str, size_mm: float, impact: bool) -> float:
    check_impact(drive, impact)
    p = drive_params(drive)
    large = size_mm >= LARGE_SOCKET_MM
    if impact:
        return p.impact_wall_large if large else p.impact_wall  # type: ignore[return-value]
    return p.wall_large if large else p.wall


def washer_width(drive: str, size_mm: float, impact: bool) -> float:
    return max(size_mm, drive_params(drive).min_width) + 2 * wall(drive, size_mm, impact)


def socket_od(drive: str, size_mm: float, impact: bool) -> float:
    """Rough socket outside diameter, used to keep labels out from under it."""
    return size_mm + 2 * wall(drive, size_mm, impact)


def hole_diameter(drive: str) -> float:
    return drive_params(drive).hole
