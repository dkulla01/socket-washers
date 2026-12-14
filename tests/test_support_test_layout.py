import pytest

from socket_washers.support_test_layout import split_rows, stack_rows_side_by_side
from socket_washers.washer import Washer

W = 23.88  # a 3/8" washer for any socket up to 15.875 mm


def washers(*widths: float) -> list[Washer]:
    """Washers of these widths, each labelled with its position (1, 2, ...)."""
    return [Washer(str(i), w, 15.2) for i, w in enumerate(widths, start=1)]


def test_split_rows():
    rows = split_rows(washers(*[W] * 7), 3)
    assert [len(r.items) for r in rows] == [3, 3, 1]
    assert all(r.x0 == pytest.approx(5) for r in rows)


def test_side_by_side():
    # five support-test rows of three washers, each 3*23.88 + 2*2 = 75.64 long
    rows = split_rows(washers(*[W] * 15), 3)
    beds = stack_rows_side_by_side(rows, 250, 210)
    assert len(beds) == 1
    lines = beds[0].lines
    assert [len(line.rows) for line in lines] == [3, 2]
    assert [line.y for line in lines] == pytest.approx([5, 48.95])
    assert lines[0].rows[1].x0 == pytest.approx(5 + 75.64 + 3)
    assert lines[1].rows[0].x0 == pytest.approx(5)
    assert [len(r.items) for r in beds[0].rows] == [3] * 5
