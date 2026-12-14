import pytest

from socket_washers.labels import place_labels

# A label measured at size 6 as 8 mm wide x 4.3 mm tall (about "13" in a bold font).
W, H = 8.0, 4.3


def test_no_socket_centres():
    p = place_labels(23.88, W, H, None)
    assert p.size == 6
    assert p.x1 == pytest.approx(11.94) and p.x2 == pytest.approx(11.94)
    # 0.2 mm inside the flat top, which starts 1 mm in from the rail's outer edge (y = -2)
    assert p.y1 == pytest.approx(-2 + 1 + 0.2 + H / 2)  # 1.35
    assert p.y2 == pytest.approx(36.95 + 2 - 1 - 0.2 - H / 2)  # 35.6


def test_small_socket_no_slide():
    p = place_labels(23.88, W, H, socket_od=18)
    assert p.x1 == pytest.approx(11.94) and p.x2 == pytest.approx(11.94)


def test_large_socket_slides():
    # 22 mm socket on 3/8" drive: washer 32.4 wide, socket ~32.4 across
    p = place_labels(32.4, W, H, 32.4)
    assert p.x1 == pytest.approx(6.02, abs=0.02)
    assert p.x2 == pytest.approx(32.4 - 6.02, abs=0.02)  # opposite corner


def test_slide_clamped():
    # too wide to clear the socket: slides as far as the flat top allows
    p = place_labels(32.4, 20, H, 32.4)
    assert p.x1 == pytest.approx(1.2 + 10)
    assert p.x2 == pytest.approx(32.4 - 11.2)


def test_shrinks_to_fit():
    p = place_labels(15.0, 16.5, H, None)
    s = (15.0 - 2.4) / 16.5
    assert p.size == pytest.approx(6 * s)
    w = 16.5 * s
    assert p.x1 - w / 2 == pytest.approx(1.2)
    assert p.x1 + w / 2 == pytest.approx(13.8)
