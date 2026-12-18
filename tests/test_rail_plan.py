import pytest

from socket_washers.dims import SocketType, washer_width
from socket_washers.rail_plan import Layout, layouts, rail_plan, shortest_rail
from socket_washers.run_record import RunRecord
from socket_washers.washer import Washer

# The spec's example set (metric, 3/8" drive, mm), deliberately out of order:
# the plan must sort it.
EXAMPLE = [19, 8, 10, 12, 13, 14, 17]
# 8-19 mm fits on one rail, with enough sockets for a 2-rail layout too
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


def _shape(layout: Layout) -> tuple[str, list[int], list[int]]:
    """A layout's name, units per rail, and sockets per rail."""
    return (
        layout.name,
        [r.units for r in layout.rails],
        [len(r.washers) for r in layout.rails],
    )


@pytest.mark.parametrize(
    "width, units",
    [
        (41.5, 1),  # exactly a 1-unit rail
        (41.5 + 1e-9, 1),  # float noise doesn't add a unit
        (41.6, 2),
        (168.0, 5),  # 4 * 42, but a 4-unit rail is 167.5
        (335.5, 8),  # exactly the longest rail
        (335.6, None),
    ],
)
def test_shortest_rail(width: float, units: int | None):
    assert shortest_rail(width) == units


def test_example_layouts():
    found = layouts(_metric(*EXAMPLE))
    assert [_shape(x) for x in found] == [
        ("Whole set together", [5], [7]),
    ]
    labels = [w.text for w in found[0].rails[0].washers]
    assert labels == ["8", "10", "12", "13", "14", "17", "19"]
    assert found[0].rails[0].spare == pytest.approx(38.125)


def test_layouts_with_an_optional_split():
    found = layouts(_metric(*LONGER))
    assert [_shape(x) for x in found] == [
        ("Whole set together", [7], [12]),
        ("2 rails, shortest", [4, 4], [6, 6]),
    ]
    assert [r.spare for r in found[1].rails] == pytest.approx([24.25, 17.75])


def test_shortest_and_equal_rails_can_differ():
    found = layouts(_metric(*range(6, 20)))  # 340.75 mm: too long for one rail
    assert [_shape(x) for x in found] == [
        ("2 rails, shortest", [5, 4], [8, 6]),
        ("2 rails, equal", [5, 5], [7, 7]),
    ]


@pytest.mark.parametrize("count", [1, 3, 7, 11])  # 12 is enough for 6 and 6
def test_small_set_gets_one_layout(count: int):
    assert [x.name for x in layouts(_wide(count, 24))] == ["Whole set together"]


@pytest.mark.parametrize(
    "count, width, rail_counts",
    [
        (12, 15, {1, 2}),  # fits on one rail; 3 rails would need 18 sockets
        (22, 15, {1, 2, 3}),  # 4 rails would be more than 2 extra
        (24, 15, {2, 3, 4}),  # 360 mm needs two
        (27, 24, {3, 4}),  # 13 to a rail, so 27 need three; never more than 4
        (40, 24, {4}),
    ],
)
def test_rail_counts_tried(count: int, width: float, rail_counts: set[int]):
    found = layouts(_wide(count, width))
    assert {len(x.rails) for x in found} == rail_counts


def test_forced_split_avoids_a_nearly_empty_rail():
    """Nine 3/4" drive sockets, 7/8 to 1-3/8, need two rails and can't go 6 and
    6. One socket in front and eight behind would be fewer units, but silly."""
    sizes = [n / 16 * 25.4 for n in range(14, 23)]
    washers = [
        Washer(f"{s:.1f}", s, washer_width("3/4", s, SocketType.STANDARD))
        for s in sizes
    ]
    assert [_shape(x) for x in layouts(washers)] == [
        ("2 rails, shortest", [5, 5], [5, 4])
    ]


def test_forced_split_avoids_a_tiny_rail():
    """Ten impact sockets too long for one rail. 2 + 7 units is the shortest way
    to hold them, but a 2-unit rail isn't worth having."""
    sizes = [12, 13, 16, 18, 21, 23, 26, 30, 34, 36]
    washers = [
        Washer(str(s), s, washer_width("1/2", s, SocketType.IMPACT)) for s in sizes
    ]
    assert [_shape(x) for x in layouts(washers)] == [
        ("2 rails, shortest", [5, 5], [6, 4])
    ]


def test_forced_split_may_have_under_three_sockets():
    assert [_shape(x) for x in layouts(_wide(4, 100))] == [
        ("2 rails, shortest", [5, 5], [2, 2])
    ]


def test_more_than_four_rails_fills_in_order():
    assert [_shape(x) for x in layouts(_wide(13, 100))] == [
        ("5 rails, filled in order", [8, 8, 8, 8, 3], [3, 3, 3, 3, 1])
    ]


def test_washer_longer_than_any_rail():
    with pytest.raises(ValueError, match="1000"):
        layouts(_metric(10, 1000))


def test_example_markdown():
    lines = rail_plan(_record(_metric(*EXAMPLE))).splitlines()
    for line in [
        '**Print:** 7 rail nuts (3/4, 1/2 and 3/8" size), '
        '7 socket holders (3/8" drive)',
        "**Total width:** 171.4 mm = 4.08 gridfinity units, so 5 units on one rail",
        "| Whole set together | 5 | 8–19 | 38.1 |",
        "| 8 | 23.9 |",
    ]:
        assert line in lines


def test_split_markdown():
    lines = rail_plan(_record(_metric(*LONGER))).splitlines()
    assert "| 2 rails, shortest | 4 + 4 | 8–13 / 14–19 | 24.2 / 17.8 |" in lines


def test_one_quarter_drive_socket():
    text = rail_plan(_record([Washer("10", 10, 16)], drive="1/4"))
    assert '1 rail nut (1/4" size), 1 socket holder (1/4" drive)' in text
    assert "| Whole set together | 1 | 10 | 25.5 |" in text


def test_too_long_for_one_rail():
    text = rail_plan(_record(_wide(4, 100)))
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
    assert "| 7/16–9/16 |" in text
    rows = [text.index(f"| {label} | 23.9 |") for label in ("7/16", "1/2", "9/16")]
    assert rows == sorted(rows)
