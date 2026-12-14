import pytest

from socket_washers.label_text import TEXT_SIZE, place_text

# Text measured at TEXT_SIZE (8) as 10.7 mm wide x 5.7 mm tall
# (about "13" in a bold font).
W, H = 10.7, 5.7


def test_corners():
    p = place_text(23.88, W, H)
    assert p.size == TEXT_SIZE
    # text 1's left edge and text 2's right edge sit 1.2 mm in from the washer's
    # ends: 0.2 mm inside the flat top, which starts 1 mm in (the r = 1 rounding)
    assert p.x1 - W / 2 == pytest.approx(1.2)
    assert p.x2 + W / 2 == pytest.approx(23.88 - 1.2)
    # same 1.2 mm in from each rail's outer edge (y = -2 and y = 38.95)
    assert p.y1 == pytest.approx(-2 + 1.2 + H / 2)
    assert p.y2 == pytest.approx(36.95 + 2 - 1.2 - H / 2)


def test_same_corner_on_any_width():
    # the text doesn't move with the washer's width (or its socket's size)
    narrow, wide = place_text(23.88, W, H), place_text(62.0, W, H)
    assert (narrow.x1, narrow.y1) == pytest.approx((wide.x1, wide.y1))
    assert wide.x2 == pytest.approx(62.0 - narrow.x1)


def test_shrinks_to_fit():
    p = place_text(15.0, 16.5, H)
    s = (15.0 - 2.4) / 16.5
    assert p.size == pytest.approx(TEXT_SIZE * s)
    w = 16.5 * s
    assert p.x1 - w / 2 == pytest.approx(1.2)
    assert p.x1 + w / 2 == pytest.approx(13.8)
