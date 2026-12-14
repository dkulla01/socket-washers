import pytest

from socket_washers.layout import (
    Row,
    check_support_width,
    default_support_width,
    fill_rows,
    stack_rows,
    support_bar,
    washer_offset,
)

W = 23.88  # a 3/8" washer for any socket up to 15.875 mm


def test_fill_rows_greedy():
    # usable width 250 - 2*5 = 240; 9 washers take 9*23.88 + 8*2 = 230.92
    assert [len(r) for r in fill_rows([W] * 10, 250)] == [9, 1]


def test_fill_rows_preserves_order():
    widths = [30, 30, 30, 30, 30, 30, 30, 30, 10]
    rows = fill_rows(widths, 250)
    assert [i for r in rows for i in r] == list(range(len(widths)))


def test_too_wide_washer_raises():
    with pytest.raises(ValueError, match="62.8"):
        fill_rows([W, 62.8], 60)


def test_stack_rows_new_bed():
    # row pitch 40.95 + 3 = 43.95; usable length 200 holds 4 rows
    widths = [W] * 6
    beds = stack_rows([[i] for i in range(6)], widths, 250, 210)
    assert [len(b.rows) for b in beds] == [4, 2]
    assert [r.y for r in beds[0].rows] == pytest.approx([5, 48.95, 92.9, 136.85])
    assert beds[1].rows[0].y == pytest.approx(5)


def test_row_too_deep_raises():
    with pytest.raises(ValueError):
        stack_rows([[0]], [W], 250, 40)


def test_side_by_side():
    # five support-test groups of three washers, each 3*23.88 + 2*2 = 75.64 long
    widths = [W] * 15
    groups = [[3 * g, 3 * g + 1, 3 * g + 2] for g in range(5)]
    beds = stack_rows(groups, widths, 250, 210, side_by_side=True)
    assert len(beds) == 1
    rows = beds[0].rows
    assert len(rows) == 5
    assert [r.y for r in rows] == pytest.approx([5, 5, 5, 48.95, 48.95])
    assert rows[1].xs[0] == pytest.approx(5 + 75.64 + 3)
    assert rows[3].xs[0] == pytest.approx(5)


def test_support_bar_dims():
    row = Row(y=5, xs=[5, 30.88], widths=[W, W], indices=[0, 1])
    (x0, y0, z0), (x1, y1, z1) = support_bar(row, 15.2, 0.2).bounds
    assert (x0, x1) == pytest.approx((5, 54.76))
    centre = 5 + 2 + 18.475  # row edge + rail + hole centre
    assert (y0, y1) == pytest.approx((centre - 7.6, centre + 7.6))
    assert (z0, z1) == pytest.approx((0, 1.8))


def test_washer_offset():
    row = Row(y=48.95, xs=[5, 30.88], widths=[W, W], indices=[0, 1])
    assert washer_offset(row, 1) == pytest.approx((30.88, 50.95))


def test_check_support_width():
    assert default_support_width(11.2) == pytest.approx(15.2)
    for bad in (11.1, 26.2):
        with pytest.raises(ValueError):
            check_support_width(bad, 11.2)
    for ok in (11.2, 15.2, 26.15):
        check_support_width(ok, 11.2)
