"""What to make for one socket."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Washer:
    """One washer to make: the label for one socket.

    Not just its text: everything needed to make and place the whole washer.
    """

    text: str  # printed on the washer (the socket size, or a support-test bar width)
    width: float  # washer width in mm (dims.washer_width)
    socket_od: float | None  # None: no socket to keep the text clear of
    support_width: float  # width of the support bar under the washer's row
