# Socket washers with raised labels — design

Date: 2026-12-13

## Intent

The TrackTwist socket organizer on Printables
(https://www.printables.com/model/680228) holds sockets on a rail with
rectangular "washers" that carry the socket size as **engraved** text. The goal is
the same washers with **raised** text in Arial Rounded MT Bold, because rounded,
raised text prints more legibly at small sizes.

Raised text means the washer has to print text-side-up. A washer is a 2 mm plate
that sits on two rails, so text-side-up the plate bridges ~37 mm over a 2 mm air
gap, with a hole in the middle. All washers share the same depth and height, so
when they sit side by side on the bed their rails line up and one shared,
break-away support bar per row can fill that gap. The underside finish doesn't
matter.

The tool: give it a list of socket sizes, get back print-ready files with the
washers packed in rows that fit the bed, each row on a shared support bar.

## Goals

- CLI that takes metric **or** SAE socket sizes and produces print-ready
  PrusaSlicer 3MF files, one per bed.
- Washer geometry matches the original generator's (`from_printables/washerGenerator.py`)
  except for the intended changes: raised text, font, supports.
- Two colours: the washer body in one filament (blue metric / red SAE), the
  raised text in another (black), printed on a multi-material printer.
- Runs natively on macOS now and Windows next month with only uv + OpenSCAD
  installed. A devcontainer is also provided, as an optional extra.

## Non-goals (for now)

- Torx / E-Torx washers (`--torx` may come later), wrench washers.
- Impact washers for 1/4" and 3/4" drive (no published dimensions, and not needed yet).
- Mixing metric and SAE in one run (they're colour-coded: blue metric, red SAE,
  so they're separate prints anyway).

## Anti-goals

- Washers that don't fit the existing organizer (wrong height, hole or rail).
- Washers that come loose from the bed mid-print.
- Sharp edges that snag or cut hands.
- Labels that are illegible or hang off the washer.
- Supports that fuse to the washer and can't be broken off.
- A tool that only works on one OS.

## What the original generator does (reference)

`washerGenerator.py` writes one OpenSCAD file per label and renders it. A washer,
in its local frame (x = width, y = across the rail, z = up):

- plate: `cube([width, 36.95, 2])` at z = 2 to 4
- two rails, 2 mm wide (y = −2 to 0 and y = 36.95 to 38.95), z = 0 to 4, full width
- overall: `width × 40.95 × 4` mm
- centre hole through the plate, diameter 11.2 (6.15 for 1/4" drive)
- `topBottomFillet(b=0, t=4, r=1, s=15)` from `fillets3d.scad` rounds top and bottom edges
- label engraved 1 mm deep, `size=6`, Calibri Bold, twice: centred at
  y = 2.3 and y = 36.95 − 2.3, the second rotated 180° so it reads from either side

### Width rule (verified against all published STLs)

`width = max(socket_size_mm, min_width) + 2 × wall`, where `wall` depends on the
drive, whether it's an impact socket, and whether the socket is ≥ 22 mm:

| `--drive` | min_width | wall < 22 mm | wall ≥ 22 mm | impact wall < 22 / ≥ 22 | hole |
|---|---|---|---|---|---|
| 1/4 | 9 | 3 | 3 | not supported | 6.15 |
| 3/8 (default) | 15.875 | 4 | 5.2 | 5.2 / 7.2 | 11.2 |
| 1/2 | 15.875 | 4 | 5.2 | 5.2 / 7.2 | 11.2 |
| 3/4 | 21 | 6 | 6 | not supported | 11.2 |

3/8" and 1/2" use the same socket washers. Measurements of every published STL
match this rule, except for known defects we deliberately **don't** reproduce:

- The original parses a whole-inch size with no slash (`"1"`, `"2"`) as
  millimetres, so the published 1" and 2" SAE washers are too narrow. We
  always read SAE sizes as inches.
- 9/32 and 11/32 in the 3/8" SAE set are 0.5 mm narrower than the rule (stale run).

The published STLs are unzipped in `from_printables/examples/` and make a good
regression check for the width rule.

## Approaches considered

- **A. OpenSCAD per washer + Python layout (chosen).** Python renders each
  washer with OpenSCAD (reusing `fillets3d.scad` and the font), then uses trimesh
  to pack them into rows, add support bars, and write the 3MF. Keeps the
  original geometry, renders in parallel, and gives named parts in the slicer.
- **B. Pure Python (trimesh/manifold3d + font outlines).** Faster and no OpenSCAD,
  but reimplements the fillet and text layout and risks drifting from the original.
- **C. One OpenSCAD file per bed.** Least code, but slow, nothing is reused, and the
  output is one merged mesh.

A was chosen.

## Design

### CLI

```
uv run socket-washers (--metric SIZE... | --sae SIZE...)
                      [--drive {1/4,3/8,1/2,3/4}]   # default 3/8
                      [--impact]                     # error with 1/4 or 3/4
                      [--print-bed-width MM] [--print-bed-length MM]
                      [--support-width MM] [--support-gap MM]
                      [--body-filament N] [--text-filament N] [--purge-width MM]
                      [--font PATH] [--openscad PATH] [-o OUTDIR]
uv run socket-washers --support-test [N] [--drive ...] [--support-gap MM] ...
```

- `--metric` and `--sae` are mutually exclusive; exactly one is required. Each takes one or more sizes.
- Metric sizes: decimal mm, such as `10` or `5.5`. Label prints as given (`5.5`).
- SAE sizes: `1/2`, `1`, `2`, `1-1/16`, or a quoted `"1 1/16"`. Always read as inches. Label prints
  as `1 1/16` (space-separated mixed fraction).
- `--drive` and `--impact` apply to the whole run.
- The run prints which font it used, which OpenSCAD it used, and the files it wrote.

### Washer changes vs. original

- **Raised text:** both labels are extruded **0.4 mm** above the top surface
  (z = 4 to 4.4), at the original positions and orientations, *after* the fillet
  so the text itself isn't filleted. Nothing is engraved.
- **Font:** Arial Rounded MT Bold by default (see Font lookup).
- **Fit:** Arial Rounded is wider than Calibri, so a label at size 6 can be wider
  than a narrow washer (for example "13/32" on a 15 mm 1/4" washer). Labels keep size 6
  but shrink uniformly to fit within the washer width minus a margin when
  needed. Measure the text in Python, for example with fonttools; don't rely on
  OpenSCAD's experimental textmetrics.
- **Label placement:** sockets don't rest on the washer: the holder keeps the
  socket's bottom a couple of mm above the plate, so raised text never touches
  it. Seen from above, though, a large socket hides part of the washer. Labels
  move outward so each one starts about 0.2 mm inside the flat part of the top.
  The top-edge rounding takes the outer 1 mm, so a label centre is about
  1 mm closer to the edge than the original 2.3 mm. When a label would still sit under the
  socket's outline (a circle of diameter ≈ socket size + 2 × wall, centred on the
  hole), slide it along x toward a corner (opposite corners for the two labels)
  just far enough to clear it, without leaving the flat top. If it can't clear,
  leave it there. *(Builder's call how exactly; the goal is labels readable
  from above with the socket in place, where there's room.)*
- **Edge rounding:** the top keeps the original r = 1 rounding. The rail bottoms
  get a smaller r = 0.5 rounding (`topBottomFillet` with separate top and bottom
  radii, or `topFillet` + `bottomFillet`). The original r = 1 left each rail
  touching the bed on a strip only ~0.7 mm wide, too little to stand on
  text-side-up. r = 0.5 still takes off the sharp corner.
- **Built-in brim:** each washer gets a 0.2 mm high, 5 mm wide **skirt** on the
  inward-facing side of each rail (y = 0 to 5 and y = 31.95 to 36.95, z = 0 to 0.2),
  joined to the rail. It stops 2 mm short of each end of the rail
  (x = 2 to width − 2), so there's a bare corner to start the deburring tool on. It holds the washer to the bed and gets
  trimmed with a deburring tool. Any leftover faces the organizer's track, so it
  isn't seen in use. It's part of the model, not a slicer setting.
- Everything else (dimensions, hole, rail width and height, top rounding) is unchanged.

### Shared support

- Washers in a row sit side by side along x, all in the same y position, so their
  rails form two continuous lines and the channel between them is continuous.
- One **support bar** per row runs under the middle of that channel, centred on
  the holes. It spans x from the first washer's left edge to the last washer's
  right edge and z from 0 to 2 − z-gap. Its width in y is `--support-width`: as
  small as works, since the washers print in PETG, which bridges well. The plate bridges
  from each rail to the bar.
- `--support-width` ranges from the hole diameter (the bar still holds up the
  edge of the hole) to the space between the skirts minus xy-clearance (about 26 mm).
  The default is hole diameter + 4 mm (a 2 mm ring of support around the hole,
  15.2 mm for 3/8" and 1/2"). Tune it with the support test below.
- z-gap defaults to 0.2 mm (one layer, `--support-gap`) and xy-clearance to 0.4 mm, so the slicer
  doesn't merge the bar with the washer and it breaks off. The bar is solid under
  the hole too.
- Gap between washers in a row: 2 mm. Gap between rows: 3 mm. Margin from bed edge: 5 mm.

### Support test (`--support-test`)

Prints a small calibration bed to tune `--support-width` (and `--support-gap`)
before printing full beds. It replaces `--metric`/`--sae`; `--drive`, `--impact`,
`--support-gap`, the bed and font options still apply.

- `--support-test` makes one row per support width, with N evenly spaced widths
  (default 5) from the hole diameter to the maximum. Each row is
  3 washers of the drive's minimum width on its own bar.
- Each washer's label is the row's support width in mm (`11.2`, `14.9`, …), so a
  printed washer tells you which setting produced it.
- Output: `out/support-test-3-8-drive.3mf` (one bed; fewer rows if they don't fit).
- *(Possible later: a second axis that varies `--support-gap` across columns.)*

### Layout

- Washers are placed in the order given, filling a row along the bed **width**
  (x) until the next one won't fit, then starting a new row along the bed **length** (y).
- When rows run out of bed length, start a new bed (a new 3MF file).
- Bed defaults: 250 × 210 mm.

### Output

- No print or printer profile in the file, only the support part's overrides
  (below). Print at 0.2 mm layers with slicer supports off.
- One 3MF per bed, written for PrusaSlicer, for example
  `out/metric-3-8-drive-bed1.3mf` or `out/sae-1-2-drive-impact-bed2.3mf`.
- **Each row is one PrusaSlicer object** (`row 1`, `row 2`, …) whose **parts**
  are that row's washer bodies (`washer 10`, …), their texts (`washer 10 text`, …)
  and its support bar (`support`). Moving
  or rotating a row in the slicer keeps the bar aligned with its washers, while
  each part can still take its own settings. PrusaSlicer has only two levels
  (object → parts), which is exactly this.
- Written the way stl_inlay's `write_prusa_3mf` does it (one mesh per object,
  with triangle ranges per part in `Metadata/Slic3r_PE_model.config`),
  extended to several objects.
- The support part comes with its overrides already set in the file, so there's
  nothing to remember in the slicer: `perimeters = 1`, `bottom_solid_layers = 1`,
  `top_solid_layers = 2` (per-volume metadata in `Slic3r_PE_model.config`).
  Check during the build that PrusaSlicer picks them up. If it doesn't, fall back
  to geometry only and note the settings in the README.
- Rows are placed at their packed positions with the bottom at z = 0.

### Two colours and the purge tower

- The text is the only geometry above z = 4 (it runs from 4.0 to 4.4), so every
  print has **exactly one filament change**, at 4.0 mm. Body, skirts and support
  bars are all in the body filament.
- Each washer is written as two parts: the body (`washer 10`, filament
  `--body-filament`, default 1) and its text (`washer 10 text`, filament
  `--text-filament`, default 2). The support part uses the body filament. The
  filament number is stored per part in the 3MF (`extruder` volume metadata, as
  stl_inlay does).
- The text part starts exactly at z = 4.0 and doesn't overlap the body.
- `--purge-width MM` (default 0) keeps a strip of that width clear along the
  right-hand side of the bed for PrusaSlicer's purge tower: washers are packed
  into `bed width − purge width`. The run prints where the free strip is. Rotate
  and narrow the tower in PrusaSlicer to fit it there.
- Possible later: purging into the washer holes or support bars.

### Font lookup

The first match wins, and the run prints which one it used:

1. `--font PATH`
2. any `.ttf`/`.otf` in the project's git-ignored `fonts/` folder
3. Arial Rounded MT Bold in system locations: macOS
   `/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf`, Windows
   `C:\Windows\Fonts\ARLRDBD.TTF` (installed with MS Office)
4. **M PLUS Rounded 1c Bold** bundled in the repo with its OFL licence (an open
   font close to Arial Rounded)

The font file is passed to OpenSCAD with `use <font.ttf>`, and the font's family
name is read from the file (fonttools) for `text(font=...)`.

### OpenSCAD lookup

`--openscad PATH`, else `openscad` on PATH, else the usual install locations:
`/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD`, `C:\Program Files\OpenSCAD\openscad.exe`
(and the Nightly variants), `/usr/bin/openscad`. If none is found, exit with
install instructions (`winget install OpenSCAD.OpenSCAD`, `brew install --cask openscad`).
Call it with an argument list (no shell). Prefer `--backend=manifold` when the
version supports it (much faster).

### Platform and packaging

- Python project managed by uv (`pyproject.toml`, `uv.lock`), console script
  `socket-washers`. Dependencies: trimesh (plus what it needs for 3MF and booleans),
  numpy, fonttools.
- Cross-platform: `pathlib`, no shell commands or Mac-only tools, temp files via `tempfile`.
- `fillets3d.scad` copied into the package with its attribution kept.
  `from_printables/` stays untouched as reference.
- `.devcontainer/`: optional. Dockerfile based on the same
  `mcr.microsoft.com/devcontainers/python` image stl_inlay uses, with uv and a
  recent OpenSCAD (nightly AppImage, extracted, x86_64), rather than Debian's
  2021.01. The container reads the font from `fonts/`, with no host-path mounts.
- `git init` the project. `.gitignore` covers `fonts/*` (except a README),
  `out/`, `.venv/`, and `from_printables/examples/`. `from_printables/` keeps the
  original generator and `.scad` files under version control as reference. The
  width-rule regression test uses a small committed table of measured widths
  instead of the STLs.

### Testing

- Unit: size parsing (including `1`, `2`, `1-1/16`), the width table (checked
  against the measured published STLs, with the known defects excluded), impact/drive
  validation, row/bed packing, and support bar dimensions.
- Integration (skipped if OpenSCAD is missing): render a small set and check
  each washer's bounding box (width × 40.95 × 4.4), that the text is above z = 4,
  that the rail bottoms plus skirts give a solid footprint at z = 0,
  that each support bar sits inside its row's channel with the z-gap, and
  that the 3MF has one object per row with the expected named parts, filament
  numbers and support overrides.

## Left to the builder

- row/washer/edge gaps, clearances (sensible defaults above; expose
  them as options only if cheap).
- Whether to cache rendered washers between runs, and how to parallelise rendering.
- Text-fit margin and how the shrink is applied.
