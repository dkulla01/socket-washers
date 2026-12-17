# Break-away feet and one file per washer — design

Date: 2026-12-16. Builds on `2026-12-13-socket-washers-design.md`; everything
not mentioned here stays as that design says.

## Intent and why

The first support-bar test print showed:

- Rail-to-rail bridges that land on a thin support bar in the middle print well
  in PETG.
- Narrow bars (11.2 mm, the hole diameter) fail **around the hole**: the hole's
  perimeters, sitting on a narrow bar, aren't a reliable anchor for the bridged
  solid infill coming in from the rails.

A second test print (a throwaway spike, `out/spike/feet-underside-spike-2.3mf`)
compared four underside designs on 1/4" and 3/8" washers. The clear winner:

- **Break-away feet**: two small support pads per washer, one each side of the
  hole along x, stopping one layer below the plate like the old bars did, and
  sliced with the bars' minimal settings.
- **Stepped underside ("square hole trick")**: the plate's bottom three 0.2 mm
  layers are shaped so each layer's bridges are anchored on both ends and no
  bridge ever ends on the hole's perimeter.

The holes came out "totally acceptable". Permanent feet (sized to drop into the
track's slot and clear the T-nut) sagged badly on 1/4" washers, and a version
with no feet wasn't expected to work; both are dropped.

Because each washer now carries its own supports, there are no shared bars and
no need to lay washers out in rows on a bed. Each washer becomes its own 3MF and
the slicer arranges the bed. That deletes most of the layout machinery and
makes the tool independent of bed size.

## Goals

- Each washer gets the stepped underside and two break-away feet, and prints
  with slicer supports off.
- One PrusaSlicer 3MF **per washer**, written into a new folder per run. The
  user drags them into PrusaSlicer and presses Arrange.
- Each 3MF keeps the filament setup: body and feet on `--body-filament`, text
  on `--text-filament`. The feet carry the support bars' per-part settings.
- Delete the row/bed layout code and its options.

## Non-goals

- Caching renders between runs. Prove the approach first. (Discussed for later:
  a cache folder keyed by a hash of the whole `scad/` folder, holding a copy of
  that source and the meshes, with no "is it committed?" check.)
- Bed packing, bed size, purge-tower placement.
- Hexagonal ("±30° bridge") hole trick: discussed, not needed; the square trick's
  holes are acceptable.
- A fit test or nut/slot clearances: break-away feet don't go into the track, so
  the T-nut doesn't constrain them.
- Optimising print time.

## Anti-goals

- Any bridge that has to anchor on the hole's perimeter.
- Feet that fuse to the washer or don't snap off cleanly.
- Feet sliced with full washer settings (wasted time and filament on throwaway
  parts).
- Losing the per-part filament or settings when the files are loaded into
  PrusaSlicer.
- Two runs writing into the same folder.

## Approaches considered

Underside (decided by the spike print):

- **A. Permanent feet in the track slot, steps around the nut zone.** Bands over
  1 mm feet on 1/4" were too narrow to anchor the next layer; sagged badly.
- **B + permanent feet.** Better hole, same narrow-feet problem on 1/4".
- **B + break-away feet (chosen).** Best print; no nut constraints.
- **B with no feet.** A bare 37 mm rail-to-rail bridge; not expected to hold.
- Support enforcers in the 3MF instead of modelled feet were considered: PrusaSlicer
  can store them, but they need supports switched on and tie the result to
  PrusaSlicer's support generator. Modelled feet work in any slicer.

Output shape:

1. One 3MF per run, every washer a separate object.
2. **One 3MF per washer, in a new folder per run (chosen by the user).** Washers
   can be reused or reprinted individually; runs never collide.
3. One 3MF per run with all washers stacked at the origin.

Geometry stays in OpenSCAD (`washer.scad`), as today.

## Design

### Washer geometry (washer local frame)

x along the washer's width (along the track), y across the track, z up. Hole
centre `(cx, cy) = (width/2, 18.475)`, hole radius `r = hole/2`. `LAYER = 0.2`
(the print layer height). All of these go in `dims.py`/`washer.scad` as named
constants with what/units/source/why comments.

**Stepped underside**: cut into the plate's bottom (plate is z 2–4), so the top
and overall height don't change. Applies to the plate between the rails
(y 0 to 36.95); the rails are untouched.

| z | plate material present | how it prints |
|---|---|---|
| 2.0–2.2 | everything except the **hole column** `|x − cx| < r` (full depth, rail to rail) | bridges along y, rail to rail, landing on the feet midway |
| 2.2–2.4 | everything except the **hole square** `|x − cx| < r` and `|y − cy| < r` | bridges along x across the hole column, anchored on layer 1 both sides |
| 2.4–4.0 | everything except the round hole (as now) | the square's corners bridge from the layer below on all sides |

The cuts are a hair wider than the hole (spike used 0.01 mm) so their faces
aren't tangent to the hole's cylinder; tangent faces made a non-manifold mesh in
the spike.

**Break-away feet**: two blocks per washer, a separate part from the body:

- z 0 to `2.0 − SUPPORT_GAP` (1.8). `SUPPORT_GAP = 0.2`, one layer, same as the
  old bars, which separated cleanly.
- y: `|y − cy| ≤ FOOT_HALF_DEPTH` with `FOOT_HALF_DEPTH = 6.6` (13.2 deep), as
  printed in the spike.
- x: from each end of the washer to `FOOT_HOLE_CLEARANCE = 0.4` short of the
  hole column: `0 ≤ x ≤ cx − r − 0.4` and `cx + r + 0.4 ≤ x ≤ width`. Spike sizes:
  about 4.0 mm long on a 1/4" min washer, 5.9 mm on 3/8".
- They sit under layer 1 only; nothing is under the hole column.

The rail skirts stay as they are; the feet (y ≈ 11.9 to 25.1) don't touch them
(y 0–5 and 31.95–36.95).

`washer.scad` gets a third part: `part = "feet"` alongside `"body"` and `"text"`.

### Output

- **Run folder:** `--name NAME` writes into `<output>/NAME/`. Without it, the
  folder is `<output>/<YYYY-MM-DD-HHMM>-<what>/`, where `<what>` is
  `metric-3-8-drive` or `sae-1-2-drive-impact` (same tag as today's file names). If
  the folder already exists the run stops with an error before rendering anything.
  The run prints the folder and each file it wrote.
- **One 3MF per washer**, named after the label with `/` and spaces made
  file-safe: `10.3mf`, `5.5.3mf`, `7-16.3mf`, `1-1-16.3mf`. A size given twice
  is written once.
- Each 3MF has **one object** (`washer 10`) with three parts:
  - `washer 10`: body, `--body-filament`
  - `washer 10 text`: text, `--text-filament`
  - `washer 10 feet`: both feet in one part, `--body-filament`, with
    `SUPPORT_SETTINGS` (perimeters 1, bottom 1, top 2, min solid thicknesses 0)
  using the existing `write_prusa_3mf` with a single object, placed with z = 0 at
  the bottom.
- **Check in the real PrusaSlicer during the build:** drag several of these 3MFs
  in at once (including when it asks "project or geometry only") and confirm each
  part keeps its filament and the feet keep their settings. If they don't, stop
  and report before going further.

### CLI

Kept: `--metric`/`--sae` (one required), `--drive`, `--impact`,
`--body-filament`, `--text-filament`, `--font`, `--openscad`,
`-o/--output` (parent folder, default `out`). New: `--name`.

Removed: `--support-test`, `--print-bed-width`, `--print-bed-length`,
`--support-width`, `--support-gap`, `--purge-width`.

### Code that goes away

`layout.py`, `support_test_layout.py` and their tests; `Plan`, the purge-tower
message, `Washer.support_width`, `SUPPORT_TEST_WASHERS`. `cli.py` becomes:
parse → list of washers → render each in parallel (as now, now three parts) →
write one 3MF each. README and the CLI description are updated to match.

### Constraints

- Every data table or constant gets comments covering what it is, its units,
  where the values came from and why (standing instruction).
- Cross-platform as before: `pathlib`, no shell, no Mac-only tools.
- PETG, 0.2 mm layers, slicer supports off.

### Testing

- Unit: run-folder naming and the "already exists" error (nothing rendered or
  written), file-safe names, duplicate sizes written once, removed options are
  rejected, foot extents per drive.
- Integration (skipped without OpenSCAD), on a rendered washer:
  - sections of the body at z = 2.1 and 2.3 have no material in the hole column /
    hole square respectively, and material just outside them; z = 2.5 matches
    the full plate minus the hole;
  - feet: two pieces, top at 1.8, inside the y and x limits above, no material
    under the hole column;
  - body is watertight; overall bounding box unchanged (width × 40.95 × 4.4 with
    text);
  - each 3MF has one object with the three named parts, the right filament
    numbers, and the support settings only on the feet.

### Build order

Geometry has been proven by the spike, so the order is: washer geometry and its
tests → 3MF per washer and run folders → delete the layout code → PrusaSlicer
check. A real print of a few washers from the finished tool closes it out.

## Follow-ups (not in this design)

- **Shim washer.** With the bolt tightened, the nut's boss stops below the track
  face (CAD: boss 1.85 tall in 2.0 lips, so ~0.15 mm), and the stepped underside
  adds up to 0.4 mm more under the hole. The user sees a gap about a utility-knife
  blade thick (~0.5 mm); the plate flexes into it when the bolt is cranked down.
  A printed shim between boss and washer would take it up. Start with
  one-layer and two-layer shims. Reference measurements (from the TrackTwist STLs):
  slot opening 14.0 wide, lips 2.0 thick; nut boss 13.6 across the track × 18.0
  along it (3/8–3/4 nut) or 12.0 (1/4 nut), thread centred on the boss.
- Render cache (see Non-goals).

## Left to the builder

- How the stepped cuts and feet are modelled in OpenSCAD.
- Whether `SUPPORT_GAP`, `FOOT_HALF_DEPTH`, `FOOT_HOLE_CLEARANCE` are exposed as
  options (not required; constants are fine).
- The exact default run-folder timestamp format, within `YYYY-MM-DD-HHMM`.

## Calls made while writing this up (check these)

- `--name` containing a path separator is rejected.
- "The same size given twice" means the same label text after parsing (`1-1/16`
  and `"1 1/16"` are one washer).
- Both feet go in one part (the spike used two parts; one is simpler and
  gets the same settings).
- The object is placed at the origin; its x/y position doesn't matter since
  the slicer arranges it.
