from pathlib import Path

import numpy as np
import pytest

from conftest import needs_openscad
from socket_washers.dims import SocketType, hole_diameter, socket_od, washer_width
from socket_washers.fonts import BUNDLED_FONT, FontChoice, find_font, text_extent
from socket_washers.labels import LABEL_SIZE, LabelPlacement, place_labels
from socket_washers.openscad import (
    OpenScadError,
    backend_args,
    find_openscad,
    render_washer,
    washer_scad_source,
)

PLACE = LabelPlacement(6, 10, 1.35, 22.4, 35.6)


def test_source_uses_posix_paths():
    font = FontChoice(Path("C:/Program Files/My Fonts/Arial Rounded Bold.ttf"), "Arial Rounded MT Bold", "Regular", "system")
    src = washer_scad_source("text", 32.4, 11.2, "22", font, PLACE)
    assert "use <C:/Program Files/My Fonts/Arial Rounded Bold.ttf>" in src
    assert "\\" not in src


def test_source_escapes_label():
    font = FontChoice(BUNDLED_FONT, "Rounded Mplus 1c", "Bold", "bundled")
    src = washer_scad_source("text", 32.4, 11.2, 'a"b', font, PLACE)
    assert '"a\\"b"' in src


def test_find_openscad_explicit_missing_raises(tmp_path):
    with pytest.raises(OpenScadError):
        find_openscad(tmp_path / "no-openscad")


def _section_area(mesh, z):
    sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None:
        return 0.0, None
    planar, to_3d = sec.to_2D()
    return planar.area, planar


@needs_openscad
def test_render_washer_shape():
    exe = find_openscad(None)
    font = find_font(BUNDLED_FONT, Path("."), system_candidates=[])
    width = washer_width("3/8", 22, SocketType.STANDARD)  # 32.4
    tw, th = text_extent(font.path, "22", LABEL_SIZE)
    place = place_labels(width, tw, th, socket_od("3/8", 22, SocketType.STANDARD))
    m = render_washer(exe, backend_args(exe), width, hole_diameter("3/8"), "22", font, place)

    body, text = m.body, m.text
    (bx0, by0, bz0), (bx1, by1, bz1) = body.bounds
    assert (bx0, by0) == pytest.approx((0, -2), abs=0.1)
    assert (bx1, by1) == pytest.approx((32.4, 38.95), abs=0.1)
    assert (bz0, bz1) == pytest.approx((0, 4.0), abs=0.05)
    assert body.is_watertight

    (tx0, ty0, tz0), (tx1, ty1, tz1) = text.bounds
    assert (tz0, tz1) == pytest.approx((4.0, 4.4), abs=0.01)
    assert text.is_watertight
    assert ty0 >= -1 and ty1 <= 37.95
    assert tx0 >= 1 and tx1 <= 31.4

    # skirts: two 5 mm strips (plus the rails' own footprint) on the bed
    area, _ = _section_area(body, 0.1)
    assert area >= 2 * (32.4 - 4) * 5

    # rail bottoms are rounded (r = 0.5): just above the skirts, at z = 0.25,
    # each rail is inset ~0.07 mm on every side, so the two rails' cross-section
    # is ~120 mm² rather than the square-edged 2 * 2 * 32.4 = 129.6
    area, _ = _section_area(body, 0.25)
    assert area == pytest.approx(2 * (32.4 - 0.134) * (2 - 0.134), abs=1.0)

    # top edges are rounded (r = 1): near the top the outline is inset ~1 mm
    top = body.section(plane_origin=[0, 0, 3.99], plane_normal=[0, 0, 1])
    (x0, y0, _), (x1, y1, _) = top.bounds
    assert (x0, y0, x1, y1) == pytest.approx((0.95, -1.05, 31.45, 38.0), abs=0.1)

    # hole through the plate, ~11.2 across
    _, planar = _section_area(body, 3.0)
    holes = [i for poly in planar.polygons_full for i in poly.interiors]
    assert len(holes) == 1
    ext = np.ptp(np.array(holes[0].coords), axis=0)
    assert ext.max() == pytest.approx(11.2, abs=0.1)


def test_prefers_console_openscad_on_windows(tmp_path):
    # openscad.exe is a GUI program on Windows; openscad.com next to it is the
    # console version whose output reaches our pipes
    exe = tmp_path / "openscad.exe"
    exe.write_text("")
    (tmp_path / "openscad.com").write_text("")
    assert find_openscad(exe) == tmp_path / "openscad.com"


def test_unrunnable_openscad_raises_openscad_error(tmp_path):
    fake = tmp_path / "openscad"
    fake.write_text("")  # exists but isn't executable
    with pytest.raises(OpenScadError):
        backend_args(fake)
    from socket_washers.openscad import render_scad
    with pytest.raises(OpenScadError):
        render_scad(fake, [], "cube(1);")


@needs_openscad
def test_wrong_font_name_is_detected():
    # OpenSCAD silently substitutes its default font for a name it can't find
    exe = find_openscad(None)
    font = FontChoice(BUNDLED_FONT, "NoSuchFamily", "Bold", "--font")
    tw, th = text_extent(font.path, "13", LABEL_SIZE)
    place = place_labels(23.88, tw, th, None)
    with pytest.raises(OpenScadError, match="font"):
        render_washer(exe, backend_args(exe), 23.88, 11.2, "13", font, place)
