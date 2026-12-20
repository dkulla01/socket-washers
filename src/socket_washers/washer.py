"""What to make for one socket."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Washer:
    """One washer to make: the label for one socket and the washer's width."""

    text: str  # printed on the washer (the socket size as typed or canonicalised)
    size_mm: float  # socket size in millimetres
    width: float  # washer width in mm (dims.washer_width)
