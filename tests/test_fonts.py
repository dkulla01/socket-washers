import re
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import needs_openscad
from socket_washers.fonts import (
    BUNDLED_FONT,
    find_font,
    openscad_font_name,
    text_extent,
)


def test_explicit_font_wins(tmp_path):
    choice = find_font(BUNDLED_FONT, tmp_path, system_candidates=[])
    assert choice.source == "--font"
    assert choice.path == BUNDLED_FONT


def test_explicit_missing_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        find_font(tmp_path / "nope.ttf", tmp_path, system_candidates=[])


def test_project_folder_before_system(tmp_path):
    project = tmp_path / "fonts"
    project.mkdir()
    shutil.copy(BUNDLED_FONT, project / "Mine.ttf")
    choice = find_font(None, project, system_candidates=[BUNDLED_FONT])
    assert choice.source == "fonts/ folder"
    assert choice.path == project / "Mine.ttf"


def test_system_before_bundled(tmp_path):
    system = tmp_path / "System.ttf"
    shutil.copy(BUNDLED_FONT, system)
    choice = find_font(
        None, tmp_path / "missing", system_candidates=[tmp_path / "absent.ttf", system]
    )
    assert choice.source == "system"
    assert choice.path == system


def test_bundled_fallback(tmp_path):
    choice = find_font(None, tmp_path, system_candidates=[])
    assert choice.source == "bundled"
    assert choice.family == "Rounded Mplus 1c"  # the name the font file itself declares
    assert choice.style == "Bold"
    assert openscad_font_name(choice) == "Rounded Mplus 1c:style=Bold"


def test_text_extent_scales_linearly():
    w6, h6 = text_extent(BUNDLED_FONT, "1 1/16", 6)
    w12, h12 = text_extent(BUNDLED_FONT, "1 1/16", 12)
    assert w12 == pytest.approx(2 * w6)
    assert h12 == pytest.approx(2 * h6)
    assert w6 > h6 > 0


def _openscad_text_bbox(
    font_path: Path, text: str, size: float, tmp_path: Path
) -> tuple[float, float]:
    from socket_washers.openscad import find_openscad

    choice = find_font(font_path, tmp_path, system_candidates=[])
    scad = tmp_path / "t.scad"
    scad.write_text(
        f"use <{font_path.as_posix()}>\n"
        f'text("{text}", size={size}, font="{openscad_font_name(choice)}");\n'
    )
    svg = tmp_path / "t.svg"
    subprocess.run(
        [str(find_openscad(None)), "-o", str(svg), str(scad)],
        check=True,
        capture_output=True,
    )
    nums = [
        float(n)
        for n in re.findall(
            r"-?\d+\.?\d*", " ".join(re.findall(r'd="([^"]*)"', svg.read_text()))
        )
    ]
    xs, ys = nums[0::2], nums[1::2]
    return max(xs) - min(xs), max(ys) - min(ys)


@needs_openscad
@pytest.mark.parametrize("text", ["13/32", "1 1/16", "8"])
def test_text_extent_matches_openscad(tmp_path, text):
    w, h = _openscad_text_bbox(BUNDLED_FONT, text, 6, tmp_path)
    ew, eh = text_extent(BUNDLED_FONT, text, 6)
    assert ew == pytest.approx(w, rel=0.03)
    assert eh == pytest.approx(h, rel=0.03)


def test_not_a_font_raises_value_error(tmp_path):
    junk = tmp_path / "junk.ttf"
    junk.write_text("not a font")
    with pytest.raises(ValueError, match="junk.ttf"):
        find_font(junk, tmp_path, system_candidates=[])
