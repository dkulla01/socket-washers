"""Find OpenSCAD and use it to render washer parts."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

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


class WasherPart(StrEnum):
    """The parts washer.scad renders; each value is what its `part` variable takes."""

    BODY = "body"  # plate, rails, skirts, stepped underside
    TEXT = "text"  # the raised label, printed in the text filament
    FEET = "feet"  # break-away supports under the plate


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


def _run(
    cmd: list[str], env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, env=env)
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


def washer_args(
    part: WasherPart,
    width: float,
    hole: float,
    text: str,
    font: FontChoice,
    place: TextPlacement,
    text_height: float = TEXT_HEIGHT,
) -> list[str]:
    """`-D name=value` arguments that make washer.scad render one part.

    Values are OpenSCAD expressions, so strings are quoted and escaped.
    """
    values: dict[str, object] = {
        "part": _scad_string(part.value),
        "width": width,
        "hole": hole,
    }
    if part is WasherPart.TEXT:
        values |= {
            "label_text": _scad_string(text),
            "font": _scad_string(openscad_font_name(font)),
            "text_size": place.size,
            "x1": place.x1,
            "y1": place.y1,
            "x2": place.x2,
            "y2": place.y2,
            "text_height": text_height,
        }
    return [arg for name, value in values.items() for arg in ("-D", f"{name}={value}")]


def font_env(font: FontChoice) -> dict[str, str]:
    """The environment for OpenSCAD, with the font's folder added to the folders
    it searches for fonts (OPENSCAD_FONT_PATH), so the font needn't be installed."""
    env = dict(os.environ)
    folders = [
        str(font.path.parent),
        *filter(None, env.get("OPENSCAD_FONT_PATH", "").split(os.pathsep)),
    ]
    env["OPENSCAD_FONT_PATH"] = os.pathsep.join(folders)
    return env


def render_scad(
    openscad: Path,
    backend: list[str],
    args: list[str],
    env: dict[str, str] | None = None,
) -> trimesh.Trimesh:
    """Render washer.scad with these arguments, reading the mesh from OpenSCAD's
    stdout. ASCII STL rather than binary: on Windows, stdout may turn "\n" into
    "\r\n", which would corrupt binary STL but not ASCII."""
    cmd = [
        str(openscad),
        *backend,
        *args,
        "--export-format",
        "asciistl",
        "-o",
        "-",
        str(WASHER_SCAD),
    ]
    out = _run(cmd, env)
    if out.returncode != 0 or not out.stdout.strip():
        raise OpenScadError(f"OpenSCAD failed:\n{out.stderr.strip()}")
    mesh = trimesh.load_mesh(io.BytesIO(out.stdout.encode()), file_type="stl")
    if mesh.is_empty:
        raise OpenScadError(f"OpenSCAD produced an empty mesh:\n{out.stderr.strip()}")
    return mesh


@dataclass(frozen=True)
class WasherMesh:
    body: trimesh.Trimesh
    text: trimesh.Trimesh
    feet: trimesh.Trimesh


def render_washer(
    openscad: Path,
    backend: list[str],
    width: float,
    hole: float,
    text: str,
    font: FontChoice,
    place: TextPlacement,
) -> WasherMesh:
    def part(p: WasherPart) -> trimesh.Trimesh:
        return render_scad(
            openscad,
            backend,
            washer_args(p, width, hole, text, font, place),
            font_env(font),
        )

    text_mesh = part(WasherPart.TEXT)
    _check_font_used(text_mesh, text, font, place)
    return WasherMesh(part(WasherPart.BODY), text_mesh, part(WasherPart.FEET))


def _check_font_used(
    text_mesh: trimesh.Trimesh, text: str, font: FontChoice, place: TextPlacement
) -> None:
    """Compare text 1's rendered size with the font's own metrics."""
    v = text_mesh.vertices
    first = v[v[:, 1] < (place.y1 + place.y2) / 2]  # text 1 is the one near y = 0
    got_w, got_h = np.ptp(first[:, 0]), np.ptp(first[:, 1])
    want_w, want_h = text_extent(font.path, text, place.size)
    if (
        abs(got_w - want_w) > FONT_CHECK_TOLERANCE * want_w
        or abs(got_h - want_h) > FONT_CHECK_TOLERANCE * want_h
    ):
        raise OpenScadError(
            f"OpenSCAD didn't draw the label text in {openscad_font_name(font)!r} "
            f"from {font.path} "
            "(it substitutes another font when the name doesn't match); "
            "check the font's family and style names"
        )
