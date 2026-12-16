"""Where a run's files go.

Each run writes into a new folder of its own under the output folder: `--name`
if given, otherwise a timestamp plus what was made, such as
`2026-12-16-0905-metric-3-8-drive`. Inside it there's one 3MF per washer, named
after the washer's label (`10.3mf`, `1-1-16.3mf`).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath, PureWindowsPath

from socket_washers.dims import SocketType


def run_tag(system: str, drive: str, socket_type: SocketType) -> str:
    """What a run made: "metric-3-8-drive", "sae-1-2-drive-impact"."""
    impact = "" if socket_type is SocketType.STANDARD else f"-{socket_type.value}"
    return f"{system}-{drive.replace('/', '-')}-drive{impact}"


def default_run_name(tag: str, now: datetime) -> str:
    """The run folder's name when --name isn't given: sorts by date."""
    return f"{now:%Y-%m-%d-%H%M}-{tag}"


def check_run_name(name: str) -> None:
    """A --name must be a single folder name, not a path, on every platform: a
    Windows drive prefix ("C:foo") would make pathlib drop the output folder."""
    single = PurePosixPath(name).name == name and PureWindowsPath(name).name == name
    if name in ("", ".", "..") or not single:
        raise ValueError(f"--name must be a plain folder name, not {name!r}")


def washer_file_name(label: str) -> str:
    """A washer's 3MF file name: its label with "/" and spaces (not allowed or
    awkward in file names) turned into "-"."""
    return label.replace("/", "-").replace(" ", "-") + ".3mf"
