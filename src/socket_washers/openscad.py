"""Find OpenSCAD and use it to render washer parts."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import trimesh

from .fonts import FontChoice, openscad_font_name
from .labels import LabelPlacement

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


class OpenScadError(RuntimeError):
    pass


def find_openscad(explicit: Path | None) -> Path:
    if explicit is not None:
        if explicit.is_file():
            return explicit
        raise OpenScadError(f"OpenSCAD not found at {explicit}")
    on_path = shutil.which("openscad")
    if on_path:
        return Path(on_path)
    for p in OPENSCAD_CANDIDATES:
        if p.is_file():
            return p
    raise OpenScadError(f"OpenSCAD not found; {INSTALL_HINT}")


def backend_args(openscad: Path) -> list[str]:
    """Use the fast Manifold geometry engine when this OpenSCAD has it."""
    out = subprocess.run([str(openscad), "--help"], capture_output=True, text=True)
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
    label: str,
    font: FontChoice,
    place: LabelPlacement,
    text_height: float = TEXT_HEIGHT,
) -> str:
    lines = [f"use <{WASHER_SCAD.as_posix()}>"]
    if part == "body":
        lines.append(f"washer_body({width}, {hole});")
    else:
        lines.insert(0, f"use <{font.path.as_posix()}>")
        lines.append(
            f"washer_text({_scad_string(label)}, {_scad_string(openscad_font_name(font))}, "
            f"{place.size}, {place.x1}, {place.y1}, {place.x2}, {place.y2}, {text_height});"
        )
    return "\n".join(lines) + "\n"


def render_scad(openscad: Path, backend: list[str], source: str) -> trimesh.Trimesh:
    with tempfile.TemporaryDirectory() as tmp:
        scad, stl = Path(tmp) / "part.scad", Path(tmp) / "part.stl"
        scad.write_text(source, encoding="utf-8")
        out = subprocess.run(
            [str(openscad), *backend, "-o", str(stl), str(scad)],
            capture_output=True,
            text=True,
        )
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
    label: str,
    font: FontChoice,
    place: LabelPlacement,
) -> WasherMesh:
    def part(p: Literal["body", "text"]) -> trimesh.Trimesh:
        return render_scad(openscad, backend, washer_scad_source(p, width, hole, label, font, place))

    return WasherMesh(part("body"), part("text"))
