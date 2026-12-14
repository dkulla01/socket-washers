import pytest

from socket_washers.layout import (
    check_support_width,
    default_support_width,
    fill_rows,
    split_rows,
    stack_rows,
    stack_rows_side_by_side,
    support_bar,
    washer_offset,
)
from socket_washers.washer import Washer

W = 23.88  # a 3/8" washer for any socket up to 15.875 mm


def washers(*widths: float) -> list[Washer]:
    """Washers of these widths, each labelled with its position (1, 2, ...)."""
    return [Washer(str(i), w, None, 15.2) for i, w in enumerate(widths, start=1)]


def test_fill_rows_greedy():
    # usable width 250 - 2*5 = 240; 9 washers take 9*23.88 + 8*2 = 230.92
    assert [len(r.items) for r in fill_rows(washers(*[W] * 10), 250)] == [9, 1]


def test_fill_rows_preserves_order():
    ws = washers(30, 30, 30, 30, 30, 30, 30, 30, 10)
    rows = fill_rows(ws, 250)
    assert [i.washer for r in rows for i in r.items] == ws


def test_fill_rows_positions():
    (row,) = fill_rows(washers(W, W), 250)
    assert [i.x for i in row.items] == pytest.approx([5, 5 + W + 2])
    assert row.x1 == pytest.approx(5 + 2 * W + 2)


def test_too_wide_washer_raises():
    with pytest.raises(ValueError, match="62.8"):
        fill_rows(washers(W, 62.8), 60)


def test_split_rows():
    rows = split_rows(washers(*[W] * 7), 3)
    assert [len(r.items) for r in rows] == [3, 3, 1]
    assert all(r.x0 == pytest.approx(5) for r in rows)


def test_stack_rows_new_bed():
    # line pitch 40.95 + 3 = 43.95; usable length 200 holds 4 lines
    rows = split_rows(washers(*[W] * 6), 1)
    beds = stack_rows(rows, 250, 210)
    assert [len(b.lines) for b in beds] == [4, 2]
    assert [line.y for line in beds[0].lines] == pytest.approx([5, 48.95, 92.9, 136.85])
    assert beds[1].lines[0].y == pytest.approx(5)
    assert all(len(line.rows) == 1 for b in beds for line in b.lines)


def test_row_too_deep_raises():
    with pytest.raises(ValueError):
        stack_rows(split_rows(washers(W), 1), 250, 40)


def test_row_too_long_raises():
    with pytest.raises(ValueError, match="row"):
        stack_rows(split_rows(washers(*[W] * 11), 11), 250, 210)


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


def test_support_bar_dims():
    (row,) = fill_rows(washers(W, W), 250)
    (x0, y0, z0), (x1, y1, z1) = support_bar(row, 5, 15.2, 0.2).bounds
    assert (x0, x1) == pytest.approx((5, 54.76))
    centre = 5 + 2 + 18.475  # line y + rail + hole centre
    assert (y0, y1) == pytest.approx((centre - 7.6, centre + 7.6))
    assert (z0, z1) == pytest.approx((0, 1.8))


def test_washer_offset():
    (row,) = fill_rows(washers(W, W), 250)
    assert washer_offset(row.items[1], 48.95) == pytest.approx((30.88, 50.95))


def test_check_support_width():
    assert default_support_width(11.2) == pytest.approx(15.2)
    for bad in (11.1, 26.2):
        with pytest.raises(ValueError):
            check_support_width(bad, 11.2)
    for ok in (11.2, 15.2, 26.15):
        check_support_width(ok, 11.2)
