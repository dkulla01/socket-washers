import pytest

from socket_washers import dims
from socket_washers.dims import SocketType

STANDARD, IMPACT = SocketType.STANDARD, SocketType.IMPACT

# Expected washer widths, measured from the published Printables STLs
# (from_printables/examples/, not committed). Each row is
# (drive, socket type, socket size in mm, published washer width in mm).
# Rows are picked to hit every branch of the width rule, not every file:
# sockets below the drive's minimum width, the first size above it, the
# last size below 22 mm, the first size at or above 22 mm, and the largest
# published size.
PUBLISHED = [
    # 1/4" drive (min width 9, wall 3)
    ("1/4", STANDARD, 4,       15.00),  # 4 mm: below min, clamps to 9 + 2*3
    ("1/4", STANDARD, 9.525,   15.53),  # 3/8": just above min
    ("1/4", STANDARD, 10,      16.00),  # 10 mm
    ("1/4", STANDARD, 14.2875, 20.29),  # 9/16": largest SAE
    ("1/4", STANDARD, 15,      21.00),  # 15 mm: largest metric
    # 3/8" drive (min 15.875, wall 4 below 22 mm / 5.2 from 22 mm)
    ("3/8", STANDARD, 10, 23.88),  # below min, clamps to 15.875 + 2*4
    ("3/8", STANDARD, 16, 24.00),  # first size above min
    ("3/8", STANDARD, 21, 29.00),  # last size with the small wall
    ("3/8", STANDARD, 22, 32.40),  # first size with the large wall
    ("3/8", STANDARD, 40, 50.40),  # largest metric
    # 1/2" drive: the published "3/8 and 1/2" SAE set, so this also checks
    # that 1/2" gives the same washers as 3/8"
    ("1/2", STANDARD, 16.66875, 24.67),  # 21/32": first SAE size above min
    ("1/2", STANDARD, 20.6375,  28.64),  # 13/16": last SAE size with the small wall
    ("1/2", STANDARD, 22.225,   32.62),  # 7/8": first SAE size with the large wall
    ("1/2", STANDARD, 26.9875,  37.39),  # 1 1/16": mixed fraction
    ("1/2", STANDARD, 41.275,   51.67),  # 1 5/8": largest SAE
    # 3/8" impact (min 15.875, wall 5.2 below 22 mm / 7.2 from 22 mm)
    ("3/8", IMPACT,  10,     26.27),  # below min
    ("3/8", IMPACT,  16,     26.40),  # first size above min
    ("3/8", IMPACT,  21,     31.40),  # last size with the small wall
    ("3/8", IMPACT,  22,     36.40),  # first size with the large wall
    ("3/8", IMPACT,  22.225, 36.62),  # 7/8": SAE, large wall
    ("3/8", IMPACT,  40,     54.40),  # largest metric
    # 3/4" drive (min 21, wall 6)
    ("3/4", STANDARD, 19.05,   33.00),  # 3/4": below min, clamps to 21 + 2*6
    ("3/4", STANDARD, 22.225,  34.23),  # 7/8": first size above min
    ("3/4", STANDARD, 26.9875, 38.99),  # 1 1/16"
    ("3/4", STANDARD, 49.2125, 61.21),  # 1 15/16": largest
]
# Published washers that are wrong, and the widths we produce instead.
# The original generator read whole-inch sizes without a slash ("1", "2")
# as millimetres, so those washers came out at the minimum width.
# (The 9/32" and 11/32" 3/8" washers are also 0.5 mm off, from a stale run;
# they aren't listed because the rule already gives the right width.)
FIXED = [
    ("3/8", STANDARD, 25.4, 35.80),  # 1": published 35.00
    ("3/4", STANDARD, 25.4, 37.40),  # 1": published 33.00
    ("3/4", STANDARD, 50.8, 62.80),  # 2": published 33.00
]


@pytest.mark.parametrize("drive,socket_type,size_mm,width", PUBLISHED)
def test_width_matches_published(drive, socket_type, size_mm, width):
    assert dims.washer_width(drive, size_mm, socket_type) == pytest.approx(width, abs=0.01)


@pytest.mark.parametrize("drive,socket_type,size_mm,width", FIXED)
def test_width_fixes_published_defects(drive, socket_type, size_mm, width):
    assert dims.washer_width(drive, size_mm, socket_type) == pytest.approx(width, abs=0.01)


def test_hole_diameter():
    assert dims.hole_diameter("1/4") == 6.15
    assert dims.hole_diameter("3/8") == 11.2
    assert dims.hole_diameter("1/2") == 11.2
    assert dims.hole_diameter("3/4") == 11.2


@pytest.mark.parametrize("drive", ["1/4", "3/4"])
def test_impact_unsupported(drive):
    with pytest.raises(ValueError, match=drive):
        dims.check_socket_type(drive, IMPACT)
    dims.check_socket_type(drive, STANDARD)  # standard is fine


@pytest.mark.parametrize("drive", ["3/8", "1/2"])
def test_impact_supported(drive):
    dims.check_socket_type(drive, IMPACT)


def test_socket_od():
    # estimated socket outside diameter: size + both walls (no minimum width)
    assert dims.socket_od("3/8", 22, STANDARD) == pytest.approx(32.4)
    assert dims.socket_od("3/8", 10, STANDARD) == pytest.approx(18.0)
