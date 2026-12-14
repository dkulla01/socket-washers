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
from enum import Enum

PLATE_DEPTH = 36.95  # plate size across the track (the original's --height)
RAIL = 2.0  # rail width (y) on each long edge
WASHER_DEPTH = PLATE_DEPTH + 2 * RAIL  # 40.95: full washer size in y
HOLE_Y = PLATE_DEPTH / 2  # 18.475: hole centre in y
PLATE_BOTTOM = 2.0  # z of the plate's underside (the rails are below it)
WASHER_TOP = 4.0  # z of the plate's top surface

LARGE_SOCKET_MM = 22.0  # sockets this size or bigger have thicker walls

DRIVES = ("1/4", "3/8", "1/2", "3/4")


class SocketType(Enum):
    STANDARD = "standard"
    IMPACT = "impact"  # thicker walls, so wider washers


@dataclass(frozen=True)
class Walls:
    """Socket wall allowance added on each side of the socket size."""

    small: float  # sockets below LARGE_SOCKET_MM
    large: float  # sockets at or above LARGE_SOCKET_MM


@dataclass(frozen=True)
class DriveParams:
    min_width: float  # a socket smaller than this still gets a washer this wide (+ walls)
    hole: float  # centre hole diameter
    walls: dict[SocketType, Walls]  # a socket type missing here has no washers for this drive


# One entry per drive size. Values come from the usage notes in
# washerGenerator.py and were confirmed by measuring the published washer sets
# for each drive (tests/test_dims.py). 3/8" and 1/2" share the same socket
# washers. No impact values are published for 1/4" or 3/4", so those drives
# refuse --impact.
DRIVE_TABLE: dict[str, DriveParams] = {
    # small sockets: narrow washers (9 mm min + 2*3 = 15 mm) and the smaller
    # 6.15 mm hole of the 1/4" socket holders
    "1/4": DriveParams(min_width=9.0, hole=6.15,
                       walls={SocketType.STANDARD: Walls(small=3.0, large=3.0)}),
    # min width 15.875 mm = 5/8"; walls thicken from 22 mm, where sockets switch
    # to a larger body
    "3/8": DriveParams(min_width=15.875, hole=11.2,
                       walls={SocketType.STANDARD: Walls(small=4.0, large=5.2),
                              SocketType.IMPACT: Walls(small=5.2, large=7.2)}),
    # identical to 3/8": the published "3/8 and 1/2" sets are one set
    "1/2": DriveParams(min_width=15.875, hole=11.2,
                       walls={SocketType.STANDARD: Walls(small=4.0, large=5.2),
                              SocketType.IMPACT: Walls(small=5.2, large=7.2)}),
    # big sockets: 21 mm min + 2*6 = 33 mm; uses the same 11.2 mm hole as the
    # 3/8" and 1/2" holders
    "3/4": DriveParams(min_width=21.0, hole=11.2,
                       walls={SocketType.STANDARD: Walls(small=6.0, large=6.0)}),
}


def drive_params(drive: str) -> DriveParams:
    try:
        return DRIVE_TABLE[drive]
    except KeyError:
        raise ValueError(f"unknown drive {drive!r}; choose from {', '.join(DRIVES)}") from None


def check_socket_type(drive: str, socket_type: SocketType) -> None:
    if socket_type not in drive_params(drive).walls:
        raise ValueError(f"{socket_type.value} washers aren't available for {drive}\" drive")


def wall(drive: str, size_mm: float, socket_type: SocketType) -> float:
    check_socket_type(drive, socket_type)
    walls = drive_params(drive).walls[socket_type]
    return walls.large if size_mm >= LARGE_SOCKET_MM else walls.small


def washer_width(drive: str, size_mm: float, socket_type: SocketType) -> float:
    return max(size_mm, drive_params(drive).min_width) + 2 * wall(drive, size_mm, socket_type)


def socket_od(drive: str, size_mm: float, socket_type: SocketType) -> float:
    """Rough socket outside diameter, used to keep the label text out from under it."""
    return size_mm + 2 * wall(drive, size_mm, socket_type)


def hole_diameter(drive: str) -> float:
    return drive_params(drive).hole
