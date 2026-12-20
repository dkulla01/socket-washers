"""What a run made, kept as `run.json` in the run's folder so that something can
be worked out from a finished run later, such as its rail plan."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from socket_washers.dims import SocketType, drive_params
from socket_washers.washer import Washer

RUN_FILE = "run.json"


@dataclass(frozen=True)
class RunRecord:
    drive: str  # a key of dims.DRIVE_TABLE
    socket_type: SocketType
    washers: tuple[Washer, ...]  # in the order they were asked for


def write_record(run_dir: Path, record: RunRecord) -> Path:
    data = {
        "drive": record.drive,
        "socket_type": record.socket_type.value,
        "washers": [asdict(w) for w in record.washers],
    }
    path = run_dir / RUN_FILE
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def read_record(run_dir: Path) -> RunRecord:
    path = run_dir / RUN_FILE
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ValueError(
            f"{path} not found; only runs that wrote one can be read back"
        ) from None
    except UnicodeDecodeError as e:
        raise ValueError(f"can't use {path}: {e}") from None
    try:
        data = json.loads(text)
        drive_params(data["drive"])  # raises if there's no such drive
        washers = tuple(
            Washer(str(w["text"]), _length(w["size_mm"]), _length(w["width"]))
            for w in data["washers"]
        )
        if not washers:
            raise ValueError("no washers")
        return RunRecord(data["drive"], SocketType(data["socket_type"]), washers)
    except KeyError as e:
        raise ValueError(f"can't use {path}: no {e} in it") from None
    except (TypeError, ValueError) as e:  # ValueError includes JSON errors
        raise ValueError(f"can't use {path}: {e}") from None


def _length(value: object) -> float:
    """A length in mm from the file."""
    if not isinstance(value, int | float) or not (math.isfinite(value) and value > 0):
        raise ValueError(f"not a length in mm: {value!r}")
    return float(value)
