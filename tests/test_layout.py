import pytest

from socket_washers.layout import (
    Row,
    RowBuilder,
    back_strip,
    check_support_width,
    default_support_width,
    fill_rows,
    stack_rows,
    support_bar,
    washer_offset,
)
from socket_washers.washer import Washer

W = 23.88  # a 3/8" washer for any socket up to 15.875 mm


def washers(*widths: float) -> list[Washer]:
    """Washers of these widths, each labelled with its position (1, 2, ...)."""
    return [Washer(str(i), w, 15.2) for i, w in enumerate(widths, start=1)]


def row(*widths: float) -> Row:
    """One row of washers of these widths, however long."""
    builder = RowBuilder()
    for w in washers(*widths):
        builder.add(w)
    return builder.build()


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


def test_stack_rows_new_bed():
    # line pitch 40.95 + 3 = 43.95; usable length 200 holds 4 lines
    rows = [row(W) for _ in range(6)]
    beds = stack_rows(rows, 250, 210)
    assert [len(b.lines) for b in beds] == [4, 2]
    assert [line.y for line in beds[0].lines] == pytest.approx([5, 48.95, 92.9, 136.85])
    assert beds[1].lines[0].y == pytest.approx(5)
    assert all(len(line.rows) == 1 for b in beds for line in b.lines)


def test_row_too_deep_raises():
    with pytest.raises(ValueError):
        stack_rows([row(W)], 250, 40)


def test_row_too_long_raises():
    with pytest.raises(ValueError, match="row"):
        stack_rows([row(*[W] * 11)], 250, 210)


def test_back_strip():
    # 6 rows on a 210 mm bed: 4 lines on bed 1, 2 on bed 2. The full bed's last
    # line starts at y 136.85 and ends at 177.8; 3 mm gap, then up to 205.
    beds = stack_rows([row(W) for _ in range(6)], 250, 210)
    assert back_strip(beds, 210) == pytest.approx((180.8, 205))


def test_back_strip_one_line():
    beds = stack_rows([row(W)], 250, 210)
    assert back_strip(beds, 210) == pytest.approx((5 + 40.95 + 3, 205))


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
