from typing import NamedTuple

import pytest

from socket_washers.dims import SocketType, washer_width
from socket_washers.rail_plan import Layout, Rail, fill_rails, layouts, rail_plan
from socket_washers.run_record import RunRecord
from socket_washers.washer import Washer

# The spec's example set (metric, 3/8" drive, mm), deliberately out of order:
# the plan must sort it.
EXAMPLE = [19, 8, 10, 12, 13, 14, 17]
# 8-19 mm fits on one rail, with enough sockets to be worth splitting too
LONGER = range(8, 20)


def _metric(*sizes: float) -> list[Washer]:
    """Standard 3/8" drive washers for these metric sizes."""
    return [
        Washer(f"{s:g}", s, washer_width("3/8", s, SocketType.STANDARD)) for s in sizes
    ]


def _wide(count: int, width: float) -> list[Washer]:
    """`count` washers, all `width` mm wide, for sockets labelled 1, 2, 3..."""
    return [Washer(str(n), n, width) for n in range(1, count + 1)]


def _record(washers: list[Washer], drive: str = "3/8") -> RunRecord:
    return RunRecord(drive, SocketType.STANDARD, tuple(washers))


class Shape(NamedTuple):
    """The parts of a layout worth comparing in a test."""

    rail_units: int  # length of every rail
    socket_counts: list[int]  # how many sockets on each rail, front to back


def _shape(layout: Layout) -> Shape:
    return Shape(layout.rail.units, [len(row) for row in layout.rows])


@pytest.mark.parametrize(
    "count, width, units, sockets",
    [
        (1, 41.5, 1, [1]),  # exactly a 1-unit rail
        (5, 33.5, 4, [5]),  # exactly a 4-unit rail: 167.5, not 4 * 42
        (5, 33.6, 4, [4, 1]),  # just over
        # Exactly the longest rail, 335.5, though the floats add up to a hair more
        (10, 33.55, 8, [10]),
        # 245 mm is less than two 3-unit rails (251), but only three fit on each
        (7, 35, 3, [3, 3, 1]),
    ],
)
def test_fill_rails(count: int, width: float, units: int, sockets: list[int]):
    layout = fill_rails(_wide(count, width), Rail(units))
    assert _shape(layout) == Shape(units, sockets)


def test_small_set_gets_one_layout():
    """Splitting 7 sockets would leave 2 on one of the rails."""
    found = layouts(_metric(*EXAMPLE))
    assert [_shape(x) for x in found] == [Shape(5, [7])]
    labels = [w.text for w in found[0].rows[0]]
    assert labels == ["8", "10", "12", "13", "14", "17", "19"]


def test_shortest_length_for_each_rail_count():
    """5 and 6 units also need two rails, so only 4 is shown. 3 units would
    leave 2 sockets on the last rail, and 1 unit would give every socket its own."""
    assert [_shape(x) for x in layouts(_metric(*LONGER))] == [
        Shape(7, [12]),
        Shape(4, [7, 5]),
        Shape(2, [3, 3, 3, 3]),
    ]


def test_fewest_rails_always_shown():
    """26 big sockets need five rails, which leaves 2 on the last one. That's
    normally too few, but there has to be some answer."""
    found = layouts(_wide(26, 48))
    assert _shape(found[0]) == Shape(7, [6, 6, 6, 6, 2])


def test_washer_longer_than_any_rail():
    with pytest.raises(ValueError, match="1000"):
        layouts(_metric(10, 1000))


def test_example_markdown():
    lines = rail_plan(_record(_metric(*EXAMPLE))).splitlines()
    for line in [
        '**Print:** 7 rail nuts (3/4, 1/2 and 3/8" size), '
        '7 socket holders (3/8" drive)',
        "**Total width:** 171.4 mm = 4.08 gridfinity units, fits on one 5-unit rail",
        "| 1 | 5 | 8–19 |",
        "| 8 | 23.9 |",
    ]:
        assert line in lines


def test_split_markdown():
    lines = rail_plan(_record(_metric(*LONGER))).splitlines()
    assert "| 2 | 4 | 8–14 / 15–19 |" in lines


def test_one_quarter_drive_socket():
    text = rail_plan(_record([Washer("10", 10, 16)], drive="1/4"))
    assert '1 rail nut (1/4" size), 1 socket holder (1/4" drive)' in text
    assert "| 1 | 1 | 10 |" in text


def test_too_long_for_one_rail():
    text = rail_plan(_record(_wide(10, 40)))
    assert (
        "**Total width:** 400.0 mm = 9.52 gridfinity units, "
        "too long for one rail (8 units at most)"
    ) in text


def test_sae_sorted_by_size():
    washers = [
        Washer("9/16", 14.2875, 23.875),
        Washer("1/2", 12.7, 23.875),
        Washer("7/16", 11.1125, 23.875),
    ]
    text = rail_plan(_record(washers))
    assert "| 1 | 2 | 7/16–9/16 |" in text
    rows = [text.index(f"| {label} | 23.9 |") for label in ("7/16", "1/2", "9/16")]
    assert rows == sorted(rows)
