# Socket Washers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A cross-platform CLI, `socket-washers`, that turns a list of metric or SAE socket sizes into PrusaSlicer 3MF beds of TrackTwist washers with raised labels in a second filament. Each row of washers sits on a shared break-away support bar.

**Architecture:** Pure-Python modules hold everything that can be computed without geometry: parsing sizes, the width table, font lookup and text metrics, label placement, packing rows onto beds, and support bars. OpenSCAD renders each washer from a packaged `washer.scad`, which reuses `fillets3d.scad`. The results are loaded with trimesh, placed by row, and written as one 3MF per bed. Each row is one PrusaSlicer object: each washer's body and text, plus the row's support bar, are named parts of that object. Each part carries its filament number, and the support part also carries its own setting overrides.

**Tech Stack:** Python 3.14, uv, trimesh, numpy, fonttools, pytest; OpenSCAD (2024+ with the Manifold backend preferred).

**Spec:** `docs/superpowers/specs/2026-12-13-socket-washers-design.md`

## Global Constraints

- Runs natively on macOS and Windows with only uv + OpenSCAD installed: `pathlib` everywhere, `subprocess.run([...])` with argument lists (never `shell=True`), temp files via `tempfile`, no Mac-only tools.
- Paths written into `.scad` files use `Path.as_posix()` (OpenSCAD accepts forward slashes on Windows).
- Washer local frame (mm): plate x 0 to width, y 0 to 36.95, z 2 to 4; rails y −2 to 0 and 36.95 to 38.95, z 0 to 4; overall depth 40.95; hole centred at (width/2, 18.475).
- Raised text 0.4 mm (z 4 to 4.4), label size 6, two labels (the second rotated 180°).
- Top rounding r = 1 (`topFillet(t=4, r=1, s=15)`), rail-bottom rounding r = 0.5 (`bottomFillet(b=0, r=0.5, s=8)`).
- Skirt: 0.2 mm high, 5 mm wide inboard of each rail, x from 2 to width − 2.
- Support: z from 0 to 2 − gap (gap default 0.2), centred on y = 18.475, width default hole + 4, allowed range [hole, 26.15].
- Layout: washer gap 2, row gap 3, bed margin 5; bed default 250 × 210.
- Two filaments: body/skirt/support on `--body-filament` (default 1), text on `--text-filament` (default 2). The text is the only geometry above z = 4, so there is exactly one filament change per print. `--purge-width` (default 0) keeps a strip clear on the right of the bed for the purge tower.
- Support part overrides: `perimeters = 1`, `bottom_solid_layers = 1`, `top_solid_layers = 2`.
- Never name the user's printer model or personal details in committed files.
- Every data table and non-obvious constant gets a comment saying what it is, its units, where its values came from, and why each entry is there. A reader should be able to tell what they're looking at from the code alone.
- `from_printables/` is reference only; never modify it.

## Review Focus

1. **A washer wider than the usable bed width** (for example a small `--print-bed-width`) must fail with a clear message naming the washer, not loop forever or write an empty bed. → test in Task 6.
2. **Font or OpenSCAD paths with spaces or backslashes** (Windows, `Arial Rounded Bold.ttf`) must render. → test in Task 5 (`washer_scad_source` emits posix paths in `use <...>`).
3. **OpenSCAD fails** (bad font, crash, missing binary) → the CLI prints `error: ...` with OpenSCAD's stderr and exits 1, without a Python traceback. → test in Task 8.
4. **`--support-width` outside [hole, 26.15], or `--impact` with 1/4"/3/4"** → argparse-style error before any rendering. → tests in Tasks 2 and 6, wired in Task 8.
5. **Duplicate sizes in one run** (`--metric 10 10`) → two washers, one render. → test in Task 8.

---

## File Structure

```
pyproject.toml                       uv project, console script socket-washers
README.md                            usage, Windows setup, slicer notes
fonts/README.md                      "drop your .ttf here" (rest of fonts/ is git-ignored)
src/socket_washers/
  __init__.py
  sizes.py        parse metric/SAE sizes -> Size(label, mm)
  dims.py         drive table, wall/width/hole rules, washer constants
  fonts.py        font lookup, OpenSCAD font name, text extents
  labels.py       label shrink-to-fit and placement (pure geometry)
  openscad.py     find OpenSCAD, backend flags, render a washer -> Trimesh
  layout.py       rows, beds, support bars
  threemf.py      PrusaSlicer multi-object, multi-part 3MF writer
  cli.py          argparse, orchestration, --support-test
  scad/washer.scad
  scad/fillets3d.scad         copied verbatim from from_printables/ (attribution kept)
  fonts/MPLUSRounded1c-Bold.ttf, fonts/OFL.txt
tests/
  test_sizes.py test_dims.py test_fonts.py test_labels.py
  test_openscad.py test_layout.py test_threemf.py test_cli.py
  conftest.py     `needs_openscad` skip marker
.devcontainer/devcontainer.json, .devcontainer/Dockerfile
```

---

### Task 1: Project scaffold and size parsing

**Files:**
- Create: `pyproject.toml`, `src/socket_washers/__init__.py`, `src/socket_washers/sizes.py`, `tests/test_sizes.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class Size: label: str; mm: float`; `parse_metric(text: str) -> Size`; `parse_sae(text: str) -> Size`. Both raise `ValueError` with a message naming the bad input.

- [ ] **Step 1: Scaffold.** `uv init --package --name socket-washers --python 3.14` (src layout; `requires-python = ">=3.14"`), add deps `trimesh numpy fonttools` and dev dep `pytest`, console script `socket-washers = "socket_washers.cli:main"`. Commit `uv.lock`.

- [ ] **Step 2: Write the failing tests** in `tests/test_sizes.py`:

```python
@pytest.mark.parametrize("text,label,mm", [
    ("10", "10", 10.0), ("5.5", "5.5", 5.5), ("40", "40", 40.0)])
def test_parse_metric(text, label, mm): ...  # assert parse_metric(text) == Size(label, mm)

@pytest.mark.parametrize("text,label,mm", [
    ("3/8", "3/8", 9.525), ("1", "1", 25.4), ("2", "2", 50.8),
    ("1-1/16", "1 1/16", 26.9875), ("1 1/16", "1 1/16", 26.9875),
    ("7/8", "7/8", 22.225)])
def test_parse_sae(text, label, mm): ...  # label exact, mm approx 1e-6

@pytest.mark.parametrize("bad", ["", "abc", "0", "-3", "1/0", "3/8mm"])
def test_parse_metric_rejects(bad): ...   # pytest.raises(ValueError)
@pytest.mark.parametrize("bad", ["", "abc", "0", "1/0", "1--1/2", "3.5/8"])
def test_parse_sae_rejects(bad): ...
```

- [ ] **Step 3: Run** `uv run pytest tests/test_sizes.py -v`. Expected: FAIL (import error).
- [ ] **Step 4: Implement `sizes.py`.** SAE grammar: `WHOLE`, `NUM/DEN`, or `WHOLE[- ]NUM/DEN` (integers). The label is the canonical form with a single space. A whole number is always inches.
- [ ] **Step 5: Run** the tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat: project scaffold and socket size parsing`.

### Task 2: Drive table and washer widths

**Files:**
- Create: `src/socket_washers/dims.py`, `tests/test_dims.py`

**Interfaces:**
- Produces: constants `PLATE_DEPTH = 36.95`, `RAIL = 2.0`, `WASHER_DEPTH = 40.95`, `HOLE_Y = 18.475`, `LARGE_SOCKET_MM = 22.0`, `DRIVES = ("1/4", "3/8", "1/2", "3/4")`;
  `wall(drive: str, size_mm: float, impact: bool) -> float`;
  `washer_width(drive: str, size_mm: float, impact: bool) -> float`, defined as `max(size_mm, min_width) + 2*wall`;
  `hole_diameter(drive: str) -> float`;
  `socket_od(drive: str, size_mm: float, impact: bool) -> float`, defined as `size_mm + 2*wall`;
  `check_impact(drive: str, impact: bool) -> None`, which raises `ValueError("impact washers aren't available for 1/4\" drive")` (similarly for 3/4).
- Values: the spec's table. The large wall applies when `size_mm >= 22`.

- [ ] **Step 1: Write the failing tests.** These are the regression table, measured from the published STLs (tolerance 0.01):

```python
# Expected washer widths, measured from the published Printables STLs
# (from_printables/examples/, not committed). Each row is
# (drive, impact, socket size in mm, published washer width in mm).
# Rows are picked to hit every branch of the width rule, not every file:
# sockets below the drive's minimum width, the first size above it, the
# last size below 22 mm, the first size at or above 22 mm, and the largest
# published size.
PUBLISHED = [
    # 1/4" drive (min width 9, wall 3)
    ("1/4", False, 4,       15.00),  # 4 mm: below min, clamps to 9 + 2*3
    ("1/4", False, 9.525,   15.53),  # 3/8": just above min
    ("1/4", False, 10,      16.00),  # 10 mm
    ("1/4", False, 14.2875, 20.29),  # 9/16": largest SAE
    ("1/4", False, 15,      21.00),  # 15 mm: largest metric
    # 3/8" drive (min 15.875, wall 4 below 22 mm / 5.2 from 22 mm)
    ("3/8", False, 10, 23.88),  # below min, clamps to 15.875 + 2*4
    ("3/8", False, 16, 24.00),  # first size above min
    ("3/8", False, 21, 29.00),  # last size with the small wall
    ("3/8", False, 22, 32.40),  # first size with the large wall
    ("3/8", False, 40, 50.40),  # largest metric
    # 1/2" drive: the published "3/8 and 1/2" SAE set, so this also checks
    # that 1/2" gives the same washers as 3/8"
    ("1/2", False, 16.66875, 24.67),  # 21/32": first SAE size above min
    ("1/2", False, 20.6375,  28.64),  # 13/16": last SAE size with the small wall
    ("1/2", False, 22.225,   32.62),  # 7/8": first SAE size with the large wall
    ("1/2", False, 26.9875,  37.39),  # 1 1/16": mixed fraction
    ("1/2", False, 41.275,   51.67),  # 1 5/8": largest SAE
    # 3/8" impact (min 15.875, wall 5.2 below 22 mm / 7.2 from 22 mm)
    ("3/8", True, 10,     26.27),  # below min
    ("3/8", True, 16,     26.40),  # first size above min
    ("3/8", True, 21,     31.40),  # last size with the small wall
    ("3/8", True, 22,     36.40),  # first size with the large wall
    ("3/8", True, 22.225, 36.62),  # 7/8": SAE, large wall
    ("3/8", True, 40,     54.40),  # largest metric
    # 3/4" drive (min 21, wall 6)
    ("3/4", False, 19.05,   33.00),  # 3/4": below min, clamps to 21 + 2*6
    ("3/4", False, 22.225,  34.23),  # 7/8": first size above min
    ("3/4", False, 26.9875, 38.99),  # 1 1/16"
    ("3/4", False, 49.2125, 61.21),  # 1 15/16": largest
]
# Published washers that are wrong, and the widths we produce instead.
# The original generator read whole-inch sizes without a slash ("1", "2")
# as millimetres, so those washers came out at the minimum width.
# (The 9/32" and 11/32" 3/8" washers are also 0.5 mm off, from a stale run;
# they aren't listed because the rule already gives the right width.)
FIXED = [
    ("3/8", False, 25.4, 35.80),  # 1": published 35.00
    ("3/4", False, 25.4, 37.40),  # 1": published 33.00
    ("3/4", False, 50.8, 62.80),  # 2": published 33.00
]
```
  Also test `hole_diameter("1/4") == 6.15` and `hole_diameter("3/8") == 11.2`; that `check_impact` raises for 1/4 and 3/4 and passes for 3/8 and 1/2; and `socket_od("3/8", 22, False) == 32.4`.
- [ ] **Step 2: Run** `uv run pytest tests/test_dims.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `dims.py`** with a frozen dataclass per drive.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: drive table and washer width rule`.

### Task 3: Fonts — lookup, OpenSCAD name, text extents

**Files:**
- Create: `src/socket_washers/fonts.py`, `src/socket_washers/fonts/MPLUSRounded1c-Bold.ttf`, `src/socket_washers/fonts/OFL.txt`, `fonts/README.md`, `tests/test_fonts.py`, `tests/conftest.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class FontChoice: path: Path; family: str; style: str; source: str` (source is one of `"--font"`, `"fonts/ folder"`, `"system"`, `"bundled"`);
  `find_font(explicit: Path | None, project_fonts_dir: Path, system_candidates: Sequence[Path] = SYSTEM_FONTS) -> FontChoice`;
  `openscad_font_name(f: FontChoice) -> str`, returning `f"{family}:style={style}"`;
  `text_extent(font_path: Path, text: str, size: float) -> tuple[float, float]`, the (width, height) in mm that OpenSCAD `text(size=size)` produces;
  `conftest.needs_openscad`, a pytest skip marker used when `socket_washers.openscad.find_openscad(None)` raises (define it so it imports lazily; Task 5 creates that function, so until then the marker just skips).
- `SYSTEM_FONTS = [Path("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"), Path(r"C:\Windows\Fonts\ARLRDBD.TTF"), Path.home()/"Library/Fonts/Arial Rounded Bold.ttf"]`.
- Family and style come from the name table: ID 16/17 if present, else 1/2.

- [ ] **Step 1: Fetch the bundled font.** Download `MPLUSRounded1c-Bold.ttf` and `OFL.txt` from `https://github.com/google/fonts/tree/main/ofl/mplusrounded1c` into `src/socket_washers/fonts/`. Write `fonts/README.md` (one paragraph: drop Arial Rounded MT Bold or any .ttf here; it's git-ignored).
- [ ] **Step 2: Write the failing tests.**
  - `test_explicit_font_wins`: given an explicit path, the source is `"--font"`.
  - `test_project_folder_before_system`: put a `tmp_path` folder containing a copy of the bundled ttf; the source is `"fonts/ folder"`.
  - `test_system_before_bundled`: system candidates = [copy of the bundled ttf]; the source is `"system"`.
  - `test_bundled_fallback`: no candidates; the source is `"bundled"` and the family is `"M PLUS Rounded 1c"`.
  - `test_explicit_missing_raises`: a nonexistent `--font` path raises `FileNotFoundError`.
  - `test_text_extent_scales_linearly`: `text_extent(bundled, "1 1/16", 12)` ≈ 2 × the result at size 6.
  - `@needs_openscad test_text_extent_matches_openscad`: render `text("13/32", size=6, font=...)` with `use <font>` to SVG via OpenSCAD, parse the path coordinates' bbox, and check that width and height are within 3 % of `text_extent`.
- [ ] **Step 3: Run** `uv run pytest tests/test_fonts.py -v`. Expected: FAIL.
- [ ] **Step 4: Implement `fonts.py`.** `text_extent` lays out glyph advances with the `cmap`/`hmtx` tables, ignoring kerning. The width runs from the first glyph's xMin to the last glyph's advance-adjusted xMax; the height comes from a `BoundsPen` union of the glyphs. Convert font units to mm with `size * K / unitsPerEm`. Determine OpenSCAD's constant `K` empirically in the `needs_openscad` test: render once, compare with the font-unit extent, and hard-code `K` as a named constant with a comment saying how it was measured.
- [ ] **Step 5: Run.** Expected: PASS (the OpenSCAD test is skipped until Task 5, then re-run there).
- [ ] **Step 6: Commit** `feat: font lookup and text metrics`.

### Task 4: Label fit and placement

**Files:**
- Create: `src/socket_washers/labels.py`, `tests/test_labels.py`

**Interfaces:**
- Consumes: `dims.PLATE_DEPTH`, `dims.RAIL`, `dims.HOLE_Y`.
- Produces: `LABEL_SIZE = 6.0`, `FLAT_INSET = 1.0` (top rounding), `EDGE_GAP = 0.2`;
  `@dataclass(frozen=True) class LabelPlacement: size: float; x1: float; y1: float; x2: float; y2: float`, holding the centres in the washer frame (label 2 is rotated 180°);
  `place_labels(width: float, text_w: float, text_h: float, socket_od: float | None) -> LabelPlacement`, where `text_w`/`text_h` are measured at `LABEL_SIZE`.
- Rules:
  - Shrink: `s = min(1, (width - 2*(FLAT_INSET+EDGE_GAP)) / text_w)`; size, w and h all scale by `s`.
  - Rows: `y1 = -RAIL + FLAT_INSET + EDGE_GAP + h/2`, `y2 = PLATE_DEPTH + RAIL - FLAT_INSET - EDGE_GAP - h/2`.
  - Slide (algorithm, label 1 toward x = 0; label 2 mirrored toward x = width):

```python
r = socket_od / 2; cx = width / 2
dy = HOLE_Y - (y1 + h/2)               # gap from the label's inner edge to the hole centre
if socket_od is None or dy >= r: x1 = cx
else:
    c = sqrt(r*r - dy*dy)              # half-chord of the socket circle at that edge
    x1 = min(cx, cx - c - w/2)          # right edge clears the circle
    x1 = max(x1, FLAT_INSET + EDGE_GAP + w/2)  # never leave the flat top
x2 = width - x1
```

- [ ] **Step 1: Write the failing tests.**
  - `test_no_socket_centres`: `place_labels(23.88, 8, 4.3, None)` gives x1 = x2 = 11.94, y1 = 1.35, y2 = 36.95 + 0.8 − 2.15 = 35.6, size 6.
  - `test_small_socket_no_slide`: `place_labels(23.88, 8, 4.3, socket_od=18)` stays centred.
  - `test_large_socket_slides`: `place_labels(32.4, 8, 4.3, 32.4)` gives x1 ≈ 6.02 (±0.02) and x2 ≈ 26.38.
  - `test_slide_clamped`: `place_labels(32.4, 20, 4.3, 32.4)` gives x1 = 11.2 (cannot clear, stays on the flat top).
  - `test_shrinks_to_fit`: `place_labels(15.0, 16.5, 4.3, None)` gives size ≈ 6 × 12.6 / 16.5, and the label stays within x 1.2 to 13.8.
- [ ] **Step 2: Run** `uv run pytest tests/test_labels.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `labels.py`.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: label shrink-to-fit and placement`.

### Task 5: Washer SCAD and OpenSCAD rendering

**Files:**
- Create: `src/socket_washers/scad/washer.scad`, `src/socket_washers/scad/fillets3d.scad` (a verbatim copy), `src/socket_washers/openscad.py`, `tests/test_openscad.py`

**Interfaces:**
- Consumes: `FontChoice`, `openscad_font_name`, `LabelPlacement`, `dims.hole_diameter`.
- Produces: `class OpenScadError(RuntimeError)`;
  `find_openscad(explicit: Path | None) -> Path`, which raises `OpenScadError` with install hints (`winget install OpenSCAD.OpenSCAD`, `brew install --cask openscad`);
  `backend_args(openscad: Path) -> list[str]`: `["--backend=Manifold"]` if `--help` mentions `--backend`, else `["--enable=manifold"]` if it mentions `manifold`, else `[]`;
  `washer_scad_source(part: Literal["body", "text"], width: float, hole: float, label: str, font: FontChoice, place: LabelPlacement, text_height: float = 0.4) -> str`;
  `render_scad(openscad: Path, backend: list[str], source: str) -> trimesh.Trimesh`, which renders in a `TemporaryDirectory` to STL and raises `OpenScadError(stderr)` on a nonzero exit or an empty mesh;
  `@dataclass(frozen=True) class WasherMesh: body: trimesh.Trimesh; text: trimesh.Trimesh`;
  `render_washer(openscad: Path, backend: list[str], width: float, hole: float, label: str, font: FontChoice, place: LabelPlacement) -> WasherMesh`, which renders the two parts separately with `render_scad`.
- `washer.scad` defines `module washer_body(width, hole)` and `module washer_text(width, label, font, size, x1, y1, x2, y2, text_height)`. The body, in this order:
  1. Build the body as the original union (plate plus two rails).
  2. Apply `bottomFillet(b=0, r=0.5, s=8) topFillet(t=4, r=1, s=15)` to the body.
  3. `difference()` the hole (as in the original, the hole is cut *after* the fillet).
  4. `union()` the two skirts (`translate([2, -1, 0]) cube([width-4, 6, 0.2])` and its mirror at y 31.95 to 37.95). They start 1 mm inside the rail so they fuse across the rail's rounded bottom edge, and they're added after the fillet so it doesn't eat them.
- The text: the two labels, `linear_extrude(text_height)` from exactly z = 4.0 (touching the body, not overlapping it, because they're separate parts), `halign="center", valign="center"`, the second `rotate(180)`.
- The generated source is: `use <{fillets.as_posix()}>`, `use <{font.path.as_posix()}>`, `use <{washer.as_posix()}>`, then the `washer_body(...)` or `washer_text(...)` call with the label escaped for OpenSCAD strings (`\` and `"`).

- [ ] **Step 1: Write the failing tests.**
  - `test_source_uses_posix_paths`: a `FontChoice` path `Path("C:/Program Files/My Fonts/Arial Rounded Bold.ttf")` appears with forward slashes in a `use <...>` line, and no backslashes appear in the source.
  - `test_source_escapes_label`: the label `a"b` is emitted as `"a\"b"`.
  - `test_find_openscad_explicit_missing_raises`.
  - `@needs_openscad test_render_washer_shape` (3/8 drive, label "22", width 32.4, bundled font, placement from `place_labels`):
    - body: bbox x ≈ 0 to 32.4 and y ≈ −2 to 38.95 (±0.1), z 0 to 4.0 (±0.05), watertight;
    - text: z 4.0 to 4.4 (±0.01), watertight, bbox within y −1 to 37.95 and x 1 to 31.4;
    - a body section at z = 0.1 has area ≥ 2 × (32.4 − 4) × 5 (the skirts);
    - a body section at z = 3 has an interior ring of diameter ≈ 11.2 (the hole).
  - Re-run Task 3's `test_text_extent_matches_openscad` now that OpenSCAD can be found.
- [ ] **Step 2: Run** `uv run pytest tests/test_openscad.py tests/test_fonts.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the SCAD module and `openscad.py`. Lookup order: explicit, `shutil.which("openscad")`, then `/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD`, `/Applications/OpenSCAD-Nightly.app/Contents/MacOS/OpenSCAD`, `C:\Program Files\OpenSCAD\openscad.exe`, `C:\Program Files\OpenSCAD (Nightly)\openscad.exe`, `/usr/bin/openscad`, `/usr/local/bin/openscad`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: washer SCAD (body and text parts) and OpenSCAD rendering`.

### Task 6: Layout and support bars

**Files:**
- Create: `src/socket_washers/layout.py`, `tests/test_layout.py`

**Interfaces:**
- Consumes: `dims.WASHER_DEPTH`, `dims.RAIL`, `dims.HOLE_Y`.
- Produces: `WASHER_GAP = 2.0`, `ROW_GAP = 3.0`, `BED_MARGIN = 5.0`, `MAX_SUPPORT_WIDTH = 26.15`;
  `@dataclass class Row: y: float; xs: list[float]; widths: list[float]; indices: list[int]`, where `y` is the bed y of the washer's local y = −2 edge and `xs` are the left edges;
  `@dataclass class Bed: rows: list[Row]`;
  `fill_rows(widths: list[float], bed_width: float) -> list[list[int]]`, which packs greedily in the given order and raises `ValueError` naming the index and width of any washer wider than `bed_width − 2*BED_MARGIN`;
  `stack_rows(groups: list[list[int]], widths: list[float], bed_width: float, bed_length: float, side_by_side: bool = False) -> list[Bed]`, which starts a new bed when rows run out of length and raises `ValueError` if a single row doesn't fit the bed length. With `side_by_side=True` (support test), short rows share a line: consecutive rows go left to right with `ROW_GAP` between them while they fit the usable width, then wrap to the next line;
  `default_support_width(hole: float) -> float` = hole + 4;
  `check_support_width(w: float, hole: float) -> None`, which raises `ValueError` outside [hole, 26.15];
  `support_bar(row: Row, width: float, gap: float) -> trimesh.Trimesh`: a box spanning x from `row.xs[0]` to `row.xs[-1]+row.widths[-1]`, y `row.y + RAIL + HOLE_Y ± width/2`, and z from 0 to `2 − gap`;
  `washer_offset(row: Row, k: int) -> tuple[float, float]`, the translation `(row.xs[k], row.y + RAIL)` that takes washer local coordinates to bed coordinates.

- [ ] **Step 1: Write the failing tests.**
  - `test_fill_rows_greedy`: ten widths of 23.88 on a 250 bed give rows of 9 and 1 (usable 240: 9 × 23.88 + 8 × 2 = 230.92).
  - `test_fill_rows_preserves_order`.
  - `test_too_wide_washer_raises`: width 62.8 with `bed_width = 60` raises a message containing `62.8`.
  - `test_stack_rows_new_bed`: six rows on a 250 × 210 bed give 4 rows, then 2 (row pitch 43.95; usable 200).
  - `test_row_too_deep_raises`: `bed_length = 40`.
  - `test_side_by_side`: five groups of three 23.88 washers (each 75.64 long) on 250 × 210 fit one bed. Three share the first line (3 × 75.64 + 2 × 3 = 232.92 ≤ 240), the other two share the second line at y = 5 + 43.95, and the second row's first x = 5 + 75.64 + 3.
  - `test_support_bar_dims`: with a row at y = 5 and xs [5, 30.88] of widths 23.88, the bar at width 15.2 and gap 0.2 has bounds x 5 to 54.76, y 5 + 2 + 18.475 ± 7.6, z 0 to 1.8.
  - `test_check_support_width`: raises at 11.1 and 26.2 for hole 11.2; passes at 11.2, 15.2 and 26.15.
- [ ] **Step 2: Run** `uv run pytest tests/test_layout.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `layout.py`.** Rows start at x = `BED_MARGIN`; row k has y = `BED_MARGIN + k*(WASHER_DEPTH + ROW_GAP)`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: row/bed packing and support bars`.

### Task 7: PrusaSlicer 3MF writer

**Files:**
- Create: `src/socket_washers/threemf.py`, `tests/test_threemf.py`

**Interfaces:**
- Produces: `@dataclass class Part: name: str; mesh: trimesh.Trimesh; extruder: int = 1; settings: dict[str, str] = field(default_factory=dict)`;
  `@dataclass class Object3mf: name: str; parts: list[Part]`;
  `SUPPORT_SETTINGS = {"perimeters": "1", "bottom_solid_layers": "1", "top_solid_layers": "2"}`;
  `write_prusa_3mf(path: Path, objects: list[Object3mf]) -> None`.
- Format: extend `write_prusa_3mf` in the sibling stl_inlay project (`stl_inlay.py`) to several objects. Each object gets one `<object id=N>` mesh holding all its parts' triangles, plus a `<build><item objectid=N/>` for each object. In `Metadata/Slic3r_PE_model.config`, each `<object id=N>` carries the name metadata and one `<volume firstid lastid>` per part, with `name`, `volume_type=ModelPart`, `extruder`, and one `<metadata type="volume" key=K value=V/>` per entry in `part.settings`. Triangle ids restart at 0 for each object. Coordinates are written as-is (bed coordinates).

- [ ] **Step 1: Write the failing tests.**
  - `test_roundtrip_objects_and_parts`: write 2 objects (2 boxes + 1 box), then:
    - reopen the zip and parse the XML;
    - there are 2 `<object>` elements and 2 build items;
    - the config holds volume names in order, and the firstid/lastid ranges cover each object's triangles exactly;
    - each part's `extruder` (1 and 2 used) and the support part's three settings appear as volume metadata;
    - `trimesh.load(path)` loads and the total vertex count matches.
- [ ] **Step 2: Run** `uv run pytest tests/test_threemf.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `threemf.py`.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: multi-object PrusaSlicer 3MF writer with per-part settings`.

### Task 8: CLI and support test

**Files:**
- Create: `src/socket_washers/cli.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `main(argv: list[str] | None = None) -> int`; `build_parser() -> argparse.ArgumentParser`.
- Arguments:
  - A required mutually exclusive group: `--metric SIZE...`, `--sae SIZE...`, `--support-test [N]` (`nargs="?"`, `const=5`, `type=int`).
  - `--drive` (choices `DRIVES`, default `3/8`), `--impact`, `--print-bed-width` 250, `--print-bed-length` 210.
  - `--support-width` (default `None`, meaning `default_support_width(hole)`), `--support-gap` 0.2.
  - `--body-filament` 1, `--text-filament` 2 (ints ≥ 1), `--purge-width` 0 (mm, ≥ 0). Washers are packed into `print_bed_width − purge_width`; if that leaves no room for the widest washer, the existing `fill_rows` error applies.
  - `--font`, `--openscad`, `-o/--output` (default `out`).
- Validation via `parser.error(...)` (exit 2): parse errors from `sizes`, `check_impact`, `check_support_width`, and `--support-test` N < 1.
- Flow:
  1. Build the job list `(label, width, socket_od|None)`.
  2. Render the unique `(label, width)` pairs in a `ThreadPoolExecutor`.
  3. For each bed, build one `Object3mf("row {k}")` per row. For each washer it holds `Part("washer {label}", body, body_filament)` and `Part("washer {label} text", text, text_filament)`, both translated by `washer_offset`. It also holds `Part("support", support_bar(...), body_filament, SUPPORT_SETTINGS)`.
  4. Write `{system}-{drive.replace('/','-')}-drive[-impact]-bed{n}.3mf` into the output dir (created if missing).
- Prints `font: {family} {style} ({source}: {path})`, `openscad: {path}`, and `wrote {path} ({rows} rows, {washers} washers)`. When `--purge-width` > 0, it also prints `purge tower: keep it within x {bed_width − purge_width:.0f} to {bed_width:.0f} mm`.
- `OpenScadError`, `FileNotFoundError` and `ValueError` raised after parsing are printed as `error: ...` to stderr, and the exit code is 1.
- Support test: `np.linspace(hole, MAX_SUPPORT_WIDTH, N)`. Each width makes one row of 3 washers, each of width `washer_width(drive, 0, impact)`, labelled `f"{w:.1f}"`, with no socket (`socket_od=None`) and the row's own support width. Groups come from `stack_rows(..., side_by_side=True)`. Only bed 1 is written, as `support-test-{drive}-drive[-impact].3mf`; if rows were dropped, a warning says how many.

- [ ] **Step 1: Write the failing tests.**
  - Fast tests (monkeypatch `render_washer` to return a `WasherMesh` of two `trimesh.creation.box`es, and `find_openscad` to return a dummy path):
    - `test_metric_and_sae_exclusive`: exits 2.
    - `test_impact_quarter_drive_rejected`: exits 2 and the message mentions 1/4.
    - `test_support_width_out_of_range`: exits 2.
    - `test_duplicates_render_once`: `--metric 10 10` gives 1 render call and 2 washers (4 washer parts).
    - `test_parts_and_filaments`: `--metric 10 --body-filament 3 --text-filament 5` gives parts `washer 10` (extruder 3), `washer 10 text` (extruder 5), `support` (extruder 3).
    - `test_purge_width_narrows_rows`: 9 metric `10` washers fit one row by default; with `--purge-width 60` the first row holds 7 (usable 250 − 60 − 10 = 180: 7 × 23.88 + 6 × 2 = 179.16).
    - `test_bed_split_filenames`: 40 metric washers write `metric-3-8-drive-bed1.3mf` and `-bed2.3mf`.
    - `test_impact_filename`: `--sae 1/2 --drive 1/2 --impact` writes `sae-1-2-drive-impact-bed1.3mf`.
    - `test_support_test_rows`: `--support-test` (default 5) writes 1 file with 5 objects, each with 3 washers (body + text parts) + a support part. The first object's labels are `11.2` and the last object's support part is 26.15 wide in y.
    - `test_openscad_error_exit_1`: the render stub raises `OpenScadError("boom")`; the exit code is 1, stderr contains `error:` and `boom`, and there is no traceback.
  - `@needs_openscad test_end_to_end_small`: `--metric 10 22 --sae ...` (separate runs), real render into `tmp_path`, and the 3MF opens in trimesh.
- [ ] **Step 2: Run** `uv run pytest tests/test_cli.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `cli.py`.**
- [ ] **Step 4: Run** the full suite, `uv run pytest -v`. Expected: all PASS (none skipped on a machine with OpenSCAD).
- [ ] **Step 5: Commit** `feat: socket-washers CLI and support test`.

### Task 9: Slicer check and README

**Files:**
- Create: `README.md`
- Modify (only if the check fails): `src/socket_washers/threemf.py`, `src/socket_washers/cli.py`

- [ ] **Step 1: Generate samples.** `uv run socket-washers --metric 8 10 13 22 -o out/check` and `uv run socket-washers --support-test -o out/check`.
- [ ] **Step 2: PrusaSlicer round-trip.**
  - Run `/Applications/PrusaSlicer.app/Contents/MacOS/PrusaSlicer --export-3mf -o out/check/roundtrip.3mf out/check/metric-3-8-drive-bed1.3mf` (adjust flags to the installed version's `--help`).
  - Unzip and check that `Slic3r_PE_model.config` still has each row as an object, with `washer …` and `support` volumes, and `perimeters`/`bottom_solid_layers`/`top_solid_layers` on the support volume.
  - If the settings were dropped, follow the spec's fallback: remove `SUPPORT_SETTINGS` from the output and document the settings in the README instead.
- [ ] **Step 3: Ask the user** to open `out/check/*.3mf` in PrusaSlicer and confirm:
  - each row is one object with named parts, and the bodies and texts are on filaments 1 and 2;
  - the support part shows its overrides;
  - labels and skirts look right;
  - the slice preview shows the plate bridging onto the bar.
- [ ] **Step 4: Write `README.md`.**
  - What it does, and usage examples (`--metric`, `--sae` with `1-1/16`, `--drive 1/4`, `--impact`, `--support-test`).
  - Install on macOS and Windows (`winget install astral-sh.uv`, `winget install OpenSCAD.OpenSCAD` or a nightly build for speed).
  - The font lookup order, and copying Arial Rounded into `fonts/`.
  - Slicer notes: 0.2 mm layers, slicer supports off, PETG, the filament numbers, and fitting the purge tower in the `--purge-width` strip (rotate it 90° and narrow it in Print Settings → Multiple Extruders).
  - Credits for the original generator and `fillets3d.scad`.
  - No printer model or personal details.
- [ ] **Step 5: Commit** `docs: README and verified PrusaSlicer output`.

### Task 10: Devcontainer

**Files:**
- Create: `.devcontainer/devcontainer.json`, `.devcontainer/Dockerfile`

- [ ] **Step 1: Write the Dockerfile.**
  - Base on `mcr.microsoft.com/devcontainers/python:1-3.14-trixie` (fall back to `-bookworm` if that tag is missing) and `COPY --from=ghcr.io/astral-sh/uv:<current pinned> /uv /uvx /usr/local/bin/`.
  - Install a pinned OpenSCAD nightly AppImage: pick the current x86_64 file from `https://files.openscad.org/snapshots/` and pin its URL in an `ARG`. Run `--appimage-extract` into `/opt/openscad` and symlink `/usr/local/bin/openscad` to `squashfs-root/AppRun`.
  - Install the runtime libs it needs (`libfuse2` is not needed after extraction; add `libgl1 libglib2.0-0 libfontconfig1` as required).
- [ ] **Step 2: Write `devcontainer.json`.**
  - Follow the sibling stl_inlay project's `.devcontainer/devcontainer.json`: a separate `.venv` volume, `UV_LINK_MODE=copy`, and `postCreateCommand` `sudo chown vscode:vscode .venv && uv sync --locked`.
  - No font mounts: fonts come from `fonts/`.
- [ ] **Step 3: Verify.**
  - `docker build .devcontainer` succeeds, and `docker run --rm <image> openscad --version` prints the pinned version.
  - Inside the container, `uv run pytest -v` passes with the bundled font (or `fonts/`).
- [ ] **Step 4: Commit** `chore: optional devcontainer with pinned OpenSCAD`.
