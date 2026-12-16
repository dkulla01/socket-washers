# Break-away feet and one file per washer — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each washer prints on its own with a stepped underside and two break-away feet, and the tool writes one PrusaSlicer 3MF per washer into a new folder per run, with all row/bed layout code removed.

**Architecture:** `washer.scad` gains the stepped cuts in `washer_body` and a new `"feet"` part; `openscad.render_washer` renders three parts. A new `output.py` holds the pure run-folder/file-name rules. `cli.py` shrinks to parse → render in parallel → write one single-object 3MF per washer; `layout.py` and `support_test_layout.py` are deleted.

**Tech Stack:** Python 3.14, uv, OpenSCAD (manifold backend), trimesh, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-washer-feet-design.md` (builds on `docs/superpowers/specs/2026-12-13-socket-washers-design.md`).

## Global Constraints

- Every data table or constant gets comments covering what it is, its units, where the values came from and why each entry is what it is.
- Cross-platform: `pathlib`, no shell commands, no Mac-only tools.
- Print assumptions: PETG, 0.2 mm layers, slicer supports off.
- Geometry stays in OpenSCAD (`src/socket_washers/scad/washer.scad`).
- Run tests with `uv run pytest -q`; integration tests use `needs_openscad` from `tests/conftest.py`.

## Review Focus

- Two runs in the same minute without `--name` → the second stops with a "folder already exists" error that suggests `--name`, and writes nothing (Task 3).
- OpenSCAD fails partway through a run → no run folder is left behind (Task 3).
- `--name` with a path separator, `..`, or empty → rejected as a usage error (exit 2), not written somewhere unexpected (Task 2, Task 3).
- SAE labels with spaces and slashes (`1 1/16`, `7/16`) → valid file names on Windows and macOS (Task 2).
- Narrowest washer (1/4" drive, 15 mm) → feet still two separate pieces of the spec's size, clear of the hole column (Task 1).

---

### Task 1: Stepped underside and break-away feet in the washer model

**Files:**
- Modify: `src/socket_washers/scad/washer.scad`
- Modify: `src/socket_washers/openscad.py` (`washer_args`, `WasherMesh`, `render_washer`)
- Modify: `src/socket_washers/threemf.py` (comment on `SUPPORT_SETTINGS` only)
- Test: `tests/test_openscad.py`

**Interfaces:**
- Produces: `class WasherPart(StrEnum)` in `openscad.py` with `BODY = "body"`, `TEXT = "text"`, `FEET = "feet"` (the values are what `washer.scad`'s `part` variable accepts), replacing the `Literal["body", "text"]` type; `WasherMesh(body: trimesh.Trimesh, text: trimesh.Trimesh, feet: trimesh.Trimesh)`; `washer_args(part: WasherPart, ...)` (same other parameters as today); `render_washer(...)` signature unchanged, now returns all three meshes.

Geometry, in the washer frame (`cx = width/2`, `cy = PLATE_DEPTH/2`, `r = hole/2`), all as named constants in `washer.scad` with comments:
- `LAYER = 0.2` (print layer height), `CUT_EPS = 0.01` (cuts a hair wider than the hole so faces aren't tangent to its cylinder; tangent faces made a non-manifold mesh in the spike).
- Body: subtract from `washer_body` (y 0 to `PLATE_DEPTH` only, never the rails) the hole column `|x−cx| < r+CUT_EPS` for z 2.0–2.2, and the hole square `|x−cx|, |y−cy| < r+CUT_EPS` for z 2.0–2.4. Start the cuts slightly below z 2 so no zero-thickness skin is left.
- Feet (new module, `part == "feet"`): two blocks, z 0 to `PLATE_THICKNESS − SUPPORT_GAP` with `SUPPORT_GAP = 0.2`; y `cy ± FOOT_HALF_DEPTH` with `FOOT_HALF_DEPTH = 6.6`; x `0 … cx−r−FOOT_HOLE_CLEARANCE` and `cx+r+FOOT_HOLE_CLEARANCE … width` with `FOOT_HOLE_CLEARANCE = 0.4`. Source for these values: the spike print (`out/spike/feet-underside-spike-2.3mf`), where they separated cleanly.
- Reference implementation of both: the spike source at `/private/tmp/claude-501/s/232373067324/scratchpad/spike/washer.scad` (variant B, `feet = "breakaway"`), if still present.

- [ ] **Step 1: Write the failing tests** in `tests/test_openscad.py`

Update `test_args_body` and `test_args_escape_text` to pass `WasherPart.BODY` / `WasherPart.TEXT`, and add `test_args_feet`: `washer_args(WasherPart.FEET, 23.88, 11.2, "10", font, place)` contains `-D part="feet"`, `width=23.88`, `hole=11.2`, and no text arguments.

Add `@needs_openscad def test_stepped_underside_and_feet()` rendering a 3/8" washer (width `washer_width("3/8", 22, STANDARD)` = 32.4, hole 11.2, `cx` 16.2, `cy` 18.475), using `_section_area` and a helper `_solid_at(mesh, z, x, y) -> bool` (point inside the section's polygons):
- z 2.1: `not _solid_at(body, 2.1, cx, 2)` (column open near the rail), `not _solid_at(body, 2.1, cx, cy)`, `_solid_at(body, 2.1, cx - 5.6 - 0.5, 2)` (just outside the column).
- z 2.3: `not _solid_at(body, 2.3, cx + 5, cy + 5)` (square corner open), `_solid_at(body, 2.3, cx, 2)` (column closed outside the square), `_solid_at(body, 2.3, cx - 6.1, cy)`.
- z 2.5: `_solid_at(body, 2.5, cx + 5, cy + 5)` (square corner closed), `not _solid_at(body, 2.5, cx, cy)` (hole).
- `body.is_watertight`; body bounds unchanged: `(0, -2, 0)`–`(32.4, 38.95, 4.0)` within 0.1.
- Feet: `len(feet.split(only_watertight=False)) == 2`; `feet.bounds[1][2] == approx(1.8, abs=0.01)`, `feet.bounds[0][2] == approx(0)`; y bounds `cy ± 6.6`; x bounds `(0, 32.4)`; `not _solid_at(feet, 1.0, cx, cy)` and the gap between the two pieces at z 1.0 spans `cx ± (5.6 + 0.4)` within 0.05.

Add `@needs_openscad def test_quarter_drive_feet()`: width 15, hole 6.15: two feet pieces, each `≈ 7.5 − 3.075 − 0.4 = 4.025` long in x (abs 0.05).

Update `test_render_washer_shape`: also assert `m.feet` is not empty (the existing body/text assertions should still pass — the cuts are below z 2.6 and the z = 3.0 hole check is above them).

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest -q tests/test_openscad.py`
Expected: FAIL (`WasherPart` doesn't exist, `WasherMesh` has no `feet`).

- [ ] **Step 3: Implement** the cuts and `feet` part in `washer.scad` (the `part` dispatch at the bottom accepts `"feet"`; update the header comment's frame description), `WasherPart` and its use in `washer_args` (`FEET` gets no text args, like `BODY`; pass `part.value` to OpenSCAD), `feet` field in `WasherMesh`, and render it in `render_washer`. Update the `SUPPORT_SETTINGS` comment in `threemf.py` to describe the break-away feet instead of the support bar (values unchanged).

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q tests/test_openscad.py tests/test_threemf.py`
Expected: PASS. (`tests/test_cli.py` will break until Task 3 because its stub builds a two-field `WasherMesh`; that's expected here.)

- [ ] **Step 5: Commit**

```bash
git add src/socket_washers/scad/washer.scad src/socket_washers/openscad.py src/socket_washers/threemf.py tests/test_openscad.py
git commit -m "washer: stepped underside and break-away feet part"
```

---

### Task 2: Run-folder and file-name rules

**Files:**
- Create: `src/socket_washers/output.py`
- Test: `tests/test_output.py`

**Interfaces:**
- Produces:
  - `run_tag(system: str, drive: str, socket_type: SocketType) -> str` — `"metric-3-8-drive"`, `"sae-1-2-drive-impact"` (moves `cli._file_tag`'s logic here).
  - `default_run_name(tag: str, now: datetime) -> str` — `f"{now:%Y-%m-%d-%H%M}-{tag}"`.
  - `check_run_name(name: str) -> None` — raises `ValueError` for `""`, `"."`, `".."`, or any name containing `/` or `\`.
  - `washer_file_name(label: str) -> str` — label with `/` and spaces replaced by `-`, plus `.3mf`.

- [ ] **Step 1: Write the failing tests** in `tests/test_output.py`

```python
def test_run_tag():
    assert run_tag("metric", "3/8", SocketType.STANDARD) == "metric-3-8-drive"
    assert run_tag("sae", "1/2", SocketType.IMPACT) == "sae-1-2-drive-impact"

def test_default_run_name():
    assert default_run_name("metric-3-8-drive", datetime(2026, 12, 16, 9, 5)) == "2026-12-16-0905-metric-3-8-drive"

@pytest.mark.parametrize("label, name", [("10", "10.3mf"), ("5.5", "5.5.3mf"), ("7/16", "7-16.3mf"), ("1 1/16", "1-1-16.3mf"), ("1", "1.3mf")])
def test_washer_file_name(label, name): ...

@pytest.mark.parametrize("bad", ["", ".", "..", "a/b", "a\\b", "/abs"])
def test_check_run_name_rejects(bad): ...  # pytest.raises(ValueError)

def test_check_run_name_accepts():
    check_run_name("garage-metric")  # no error
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest -q tests/test_output.py`
Expected: FAIL (`ModuleNotFoundError: socket_washers.output`).

- [ ] **Step 3: Implement `output.py`** with a module docstring stating the run-folder rules from the spec.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q tests/test_output.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/socket_washers/output.py tests/test_output.py
git commit -m "output: run-folder names and washer file names"
```

---

### Task 3: One 3MF per washer; remove the layout code

**Files:**
- Modify: `src/socket_washers/cli.py` (rewrite of `build_parser`, `main`, `_render`, `_write`; delete `Plan`, `_sizes_plan`, `_support_test_plan`, `_layout_width`, `_print_purge_tower_spot`, `_file_tag`, `SUPPORT_TEST_WASHERS`)
- Modify: `src/socket_washers/washer.py` (drop `support_width`; `Washer(text: str, width: float)`)
- Delete: `src/socket_washers/layout.py`, `src/socket_washers/support_test_layout.py`, `tests/test_layout.py`, `tests/test_support_test_layout.py`
- Modify: `tests/test_cli.py`, `README.md`

**Interfaces:**
- Consumes: Task 1 `WasherMesh(body, text, feet)`, `render_washer`; Task 2 `run_tag`, `default_run_name`, `check_run_name`, `washer_file_name`; existing `write_prusa_3mf(path, [Object3mf])`, `Part`, `SUPPORT_SETTINGS`.

Behaviour:
- Options: as the spec's CLI section. `--metric`/`--sae` mutually exclusive and required; new `--name NAME`; removed: `--support-test`, `--print-bed-width`, `--print-bed-length`, `--support-width`, `--support-gap`, `--purge-width`. Parser description no longer mentions beds or support bars.
- Washers: parse sizes, then deduplicate by label text keeping first-seen order.
- Run folder: `args.output / (args.name or default_run_name(run_tag(...), datetime.now()))`. Invalid `--name` → `parser.error` (exit 2). If the folder exists → `error: <folder> already exists; pick another --name` on stderr, exit 1, before any rendering. Create it (`mkdir(parents=True, exist_ok=False)`) only after all renders succeed, so a failed render leaves nothing.
- Each washer → `run_dir / washer_file_name(label)`, one `Object3mf(f"washer {label}", [Part(f"washer {label}", body, body_filament), Part(f"washer {label} text", text, text_filament), Part(f"washer {label} feet", feet, body_filament, SUPPORT_SETTINGS)])`, meshes at their rendered (origin) position.
- Prints: font, openscad (as now), then `wrote <folder>/` and one line per file.

- [ ] **Step 1: Rewrite `tests/test_cli.py`**

Stub `render` returns `WasherMesh(body, text, feet)` (feet: `trimesh.creation.box(extents=[4, 13.2, 1.8])`). Keep `test_metric_and_sae_exclusive`, `test_impact_quarter_drive_rejected`, `test_bad_size_rejected`, `test_openscad_error_exit_1`, `test_not_a_font_is_an_error`, `test_output_is_a_file_is_an_error`. Delete the support-width, purge, bed-split, support-test and support-gap tests. Add (all using `--name run` unless testing the default):
- `test_one_file_per_washer`: `--sae 7/16 "1 1/16" --name run` → `sorted(os.listdir(tmp/"run")) == ["1-1-16.3mf", "7-16.3mf"]`; each written entry is one object named `washer <label>`.
- `test_parts_filaments_and_feet_settings`: `--metric 10 --body-filament 3 --text-filament 5` → parts `[("washer 10", 3), ("washer 10 text", 5), ("washer 10 feet", 3)]`; feet `settings == SUPPORT_SETTINGS`; body and text `settings == {}`.
- `test_duplicates_render_and_write_once`: `--metric 10 10 12` → `calls == ["10", "12"]` and two files; `--sae 1-1/16 "1 1/16"` → one call, one file `1-1-16.3mf`.
- `test_default_run_name`: monkeypatch `cli._now` (a module-level `_now = datetime.now` that `main` calls) to return 2026-12-16 09:05 → folder `2026-12-16-0905-metric-3-8-drive`; with `--drive 1/2 --impact --sae 1/2` → `…-sae-1-2-drive-impact`.
- `test_existing_folder_is_an_error`: create `tmp/run`; run with `--name run` → returns 1, stderr has `already exists` and `--name`, `calls == []`, `tmp/run` still empty.
- `test_failed_render_leaves_no_folder`: `render_washer` raises `OpenScadError` → exit 1 and `not (tmp/"run").exists()`.
- `test_bad_name_rejected` (parametrize `"a/b"`, `".."`, `""`): `SystemExit` code 2.
- `test_removed_options_rejected` (parametrize `--support-test`, `--purge-width 10`, `--print-bed-width 200`, `--support-width 15`, `--support-gap 0.2`): `SystemExit` code 2.
- `test_end_to_end_small` (`needs_openscad`): `--metric 10 22 --name e2e` → two files; each loads with `trimesh.load_scene` as one geometry whose z range is 0 to 4.4.

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest -q tests/test_cli.py`
Expected: FAIL (unknown `--name`, old file layout).

- [ ] **Step 3: Implement** the `cli.py` rewrite and `Washer` change; delete the layout modules and their tests; update `README.md` (what it makes, usage with `--name`, options table without the removed rows, output description "one 3MF per washer in `out/<run>/`", printing notes: supports off, feet snap off, press Arrange; drop the purge-tower and support-test sections).

- [ ] **Step 4: Run the whole suite**

Run: `uv run pytest -q`
Expected: PASS, and `grep -rn "layout\|support_width\|purge\|print_bed" src tests` finds nothing.

- [ ] **Step 5: Commit**

```bash
git add -A src tests README.md
git commit -m "cli: one 3MF per washer in a run folder; remove row/bed layout"
```

---

### Task 4: Check in PrusaSlicer and print

No code. Needs the user.

- [ ] **Step 1:** Generate a sample: `uv run socket-washers --metric 10 13 --drive 3/8 --name check-3-8` and `uv run socket-washers --sae 1/4 7/16 --drive 1/4 --name check-1-4`.
- [ ] **Step 2:** Ask the user to drag all four 3MFs into PrusaSlicer at once (answering both "project" and "geometry only" if asked) and confirm: each object has three parts; body and feet on filament 1, text on filament 2; the feet part shows its settings override (perimeters 1, bottom 1, top 2). **If anything is lost, stop and report** — don't work around it.
- [ ] **Step 3:** User prints them; record the outcome (feet snap off, underside around the hole) in the PR description.
