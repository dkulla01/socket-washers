"""Find OpenSCAD and use it to render washer parts."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import trimesh

from socket_washers.fonts import FontChoice, openscad_font_name, text_extent
from socket_washers.label_text import TextPlacement

WASHER_SCAD = Path(__file__).parent / "scad" / "washer.scad"
TEXT_HEIGHT = 0.4  # raised text: two 0.2 mm layers

# Usual install locations, checked after --openscad and PATH.
OPENSCAD_CANDIDATES: list[Path] = [
    Path("/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"),
    Path("/Applications/OpenSCAD-Nightly.app/Contents/MacOS/OpenSCAD"),
    Path(r"C:\Program Files\OpenSCAD\openscad.exe"),
    Path(r"C:\Program Files\OpenSCAD (Nightly)\openscad.exe"),
    Path("/usr/bin/openscad"),
    Path("/usr/local/bin/openscad"),
]

INSTALL_HINT = (
    "install it with `winget install OpenSCAD.OpenSCAD` (Windows) or "
    "`brew install --cask openscad` (macOS), or pass --openscad PATH"
)


# How far rendered text may differ from the size fonttools predicts before
# we decide OpenSCAD drew it in some other font (it substitutes silently).
FONT_CHECK_TOLERANCE = 0.05


class OpenScadError(RuntimeError):
    pass


def _console(path: Path) -> Path:
    """On Windows, openscad.exe is a GUI program whose output doesn't reach our
    pipes; the openscad.com next to it is the console version."""
    if path.name.lower() == "openscad.exe":
        com = path.with_name("openscad.com")
        if com.is_file():
            return com
    return path


def find_openscad(explicit: Path | None) -> Path:
    if explicit is not None:
        if explicit.is_file():
            return _console(explicit)
        raise OpenScadError(f"OpenSCAD not found at {explicit}")
    on_path = shutil.which("openscad")
    if on_path:
        return _console(Path(on_path))
    for p in OPENSCAD_CANDIDATES:
        if p.is_file():
            return _console(p)
    raise OpenScadError(f"OpenSCAD not found; {INSTALL_HINT}")


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, capture_output=True, text=True)
    except OSError as e:
        raise OpenScadError(f"couldn't run OpenSCAD ({cmd[0]}): {e}") from None


def backend_args(openscad: Path) -> list[str]:
    """Use the fast Manifold geometry engine when this OpenSCAD has it."""
    out = _run([str(openscad), "--help"])
    help_text = out.stdout + out.stderr
    if "--backend" in help_text:
        return ["--backend=Manifold"]
    if "manifold" in help_text:
        return ["--enable=manifold"]
    return []


def _scad_string(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def washer_scad_source(
    part: Literal["body", "text"],
    width: float,
    hole: float,
    text: str,
    font: FontChoice,
    place: TextPlacement,
    text_height: float = TEXT_HEIGHT,
) -> str:
    lines = [f"use <{WASHER_SCAD.as_posix()}>"]
    if part == "body":
        lines.append(f"washer_body({width}, {hole});")
    else:
        lines.insert(0, f"use <{font.path.as_posix()}>")
        lines.append(
            f"washer_text({_scad_string(text)}, {_scad_string(openscad_font_name(font))}, "
            f"{place.size}, {place.x1}, {place.y1}, {place.x2}, {place.y2}, {text_height});"
        )
    return "\n".join(lines) + "\n"


def render_scad(openscad: Path, backend: list[str], source: str) -> trimesh.Trimesh:
    with tempfile.TemporaryDirectory() as tmp:
        scad, stl = Path(tmp) / "part.scad", Path(tmp) / "part.stl"
        scad.write_text(source, encoding="utf-8")
        out = _run([str(openscad), *backend, "-o", str(stl), str(scad)])
        if out.returncode != 0 or not stl.is_file():
            raise OpenScadError(f"OpenSCAD failed:\n{out.stderr.strip()}")
        mesh = trimesh.load(stl, force="mesh")
    if mesh.is_empty:
        raise OpenScadError(f"OpenSCAD produced an empty mesh:\n{out.stderr.strip()}")
    return mesh


@dataclass(frozen=True)
class WasherMesh:
    body: trimesh.Trimesh
    text: trimesh.Trimesh


def render_washer(
    openscad: Path,
    backend: list[str],
    width: float,
    hole: float,
    text: str,
    font: FontChoice,
    place: TextPlacement,
) -> WasherMesh:
    def part(p: Literal["body", "text"]) -> trimesh.Trimesh:
        return render_scad(openscad, backend, washer_scad_source(p, width, hole, text, font, place))

    text_mesh = part("text")
    _check_font_used(text_mesh, text, font, place)
    return WasherMesh(part("body"), text_mesh)


def _check_font_used(text_mesh: trimesh.Trimesh, text: str, font: FontChoice, place: TextPlacement) -> None:
    """Compare text 1's rendered size with the font's own metrics."""
    v = text_mesh.vertices
    first = v[v[:, 1] < (place.y1 + place.y2) / 2]  # text 1 is the one near y = 0
    got_w, got_h = np.ptp(first[:, 0]), np.ptp(first[:, 1])
    want_w, want_h = text_extent(font.path, text, place.size)
    if abs(got_w - want_w) > FONT_CHECK_TOLERANCE * want_w or abs(got_h - want_h) > FONT_CHECK_TOLERANCE * want_h:
        raise OpenScadError(
            f"OpenSCAD didn't draw the label text in {openscad_font_name(font)!r} from {font.path} "
            "(it substitutes another font when the name doesn't match); "
            "check the font's family and style names"
        )
