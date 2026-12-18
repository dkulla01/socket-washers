"""What a run made."""

from __future__ import annotations

from dataclasses import dataclass

from socket_washers.dims import SocketType
from socket_washers.washer import Washer


@dataclass(frozen=True)
class RunRecord:
    drive: str  # a key of dims.DRIVE_TABLE
    socket_type: SocketType
    washers: tuple[Washer, ...]  # in the order they were asked for
