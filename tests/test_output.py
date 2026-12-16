from datetime import datetime

import pytest

from socket_washers.dims import SocketType
from socket_washers.output import (
    check_run_name,
    default_run_name,
    run_tag,
    washer_file_name,
)


def test_run_tag():
    assert run_tag("metric", "3/8", SocketType.STANDARD) == "metric-3-8-drive"
    assert run_tag("sae", "1/2", SocketType.IMPACT) == "sae-1-2-drive-impact"


def test_default_run_name():
    assert (
        default_run_name("metric-3-8-drive", datetime(2026, 12, 16, 9, 5))
        == "2026-12-16-0905-metric-3-8-drive"
    )


@pytest.mark.parametrize(
    "label, name",
    [
        ("10", "10.3mf"),
        ("5.5", "5.5.3mf"),
        ("7/16", "7-16.3mf"),
        ("1 1/16", "1-1-16.3mf"),
        ("1", "1.3mf"),
    ],
)
def test_washer_file_name(label, name):
    assert washer_file_name(label) == name


@pytest.mark.parametrize("bad", ["", ".", "..", "a/b", "a\\b", "/abs", "C:foo", "D:"])
def test_check_run_name_rejects(bad):
    with pytest.raises(ValueError):
        check_run_name(bad)


def test_check_run_name_accepts():
    check_run_name("garage-metric")
