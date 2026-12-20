import json
from pathlib import Path

import pytest

from socket_washers.dims import SocketType
from socket_washers.run_record import RUN_FILE, RunRecord, read_record, write_record
from socket_washers.washer import Washer


def _json(**changes: object) -> str:
    """A valid record's JSON, with these top-level values replaced."""
    good = {
        "drive": "3/8",
        "socket_type": "standard",
        "washers": [{"text": "10", "size_mm": 10.0, "width": 23.875}],
    }
    return json.dumps({**good, **changes})


def test_round_trip(tmp_path: Path):
    record = RunRecord(
        "1/2",
        SocketType.IMPACT,
        (Washer("1 1/16", 26.9875, 41.3875), Washer("1/2", 12.7, 26.275)),
    )
    assert write_record(tmp_path, record) == tmp_path / RUN_FILE
    assert read_record(tmp_path) == record


def test_file_format(tmp_path: Path):
    """The helper's JSON, which the tests below break, is itself readable."""
    (tmp_path / RUN_FILE).write_text(_json(), encoding="utf-8")
    assert read_record(tmp_path) == RunRecord(
        "3/8", SocketType.STANDARD, (Washer("10", 10.0, 23.875),)
    )


def test_missing_record(tmp_path: Path):
    with pytest.raises(ValueError, match="run.json"):
        read_record(tmp_path)


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{",  # cut off partway
        "[]",  # JSON, but not a record
        "{}",
        _json(drive="5/8"),  # no such drive
        _json(socket_type="chrome"),  # no such type
        _json(washers=[{"text": "10", "size_mm": 10.0}]),  # no width
        _json(washers=[{"text": "10", "size_mm": 10.0, "width": "wide"}]),
        _json(washers=[]),
    ],
)
def test_unusable_record(tmp_path: Path, content: str):
    (tmp_path / RUN_FILE).write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="run.json"):
        read_record(tmp_path)


def test_record_in_another_encoding(tmp_path: Path):
    """An editor that re-saves the file as UTF-16 still gets a useful error."""
    (tmp_path / RUN_FILE).write_bytes(_json().encode("utf-16"))
    with pytest.raises(ValueError, match="run.json"):
        read_record(tmp_path)
