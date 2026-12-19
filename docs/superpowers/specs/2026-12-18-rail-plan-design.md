# Rail plan: an optional markdown file per run

## Intent

With `--add-rail-plan`, a run's folder gets a `rail-plan.md` saying what else to print for that set
of washers (nuts, holders) and which TrackTwist rails to mount it on, with the
space left over. It replaces doing the gridfinity arithmetic by hand. It's opt-in
because some runs only replace a few lost, broken or badly printed washers, and
those don't need a plan. A plan can also be added to a finished run later.

**Goals:** counts, total width, gridfinity units, a few useful rail layouts with
spare space, and each washer's width.

**Non-goals:** optimal bin packing, every possible combination, reordering
sockets to fit better, planning across several runs, drawer dimensions.

## Facts it relies on

Measured from the published STLs on 2026-12-18:

- Rails come in 1 to 8 units. An n-unit rail is `42 * n - 0.5` mm long, with
  open ends, so the whole length is usable.
- Shortest rail for a width: `ceil((width + 0.5) / 42)`, rounded up per rail
  because a washer can't straddle two. Spare = rail length - sum of washers.
- Each washer takes one rail nut and one socket holder. 1/4" drive has its own
  nut; 3/8", 1/2" and 3/4" share the larger one. Nuts are 12 and 18 mm long
  along the rail, narrower than any washer they go with, so only washer widths
  matter.

## Approaches

- **A. Fill each rail, then start the next.** Least code, but the last rail gets
  whatever is left.
- **B. Try every cut point (picked).** Order is fixed, so a layout is only a
  choice of where to cut the line: at most about 9,000 choices for 40 washers on
  4 rails. Gives the fewest units and evenly loaded rails.

## Command line

- `socket-washers --metric 8 10 12 --add-rail-plan`: make the washers and the plan.
- `socket-washers --add-rail-plan out/my-set`: add a plan to a finished run.
  Nothing is rendered, so it needs neither OpenSCAD nor a font.
- Without the flag: washers only, as today.
- Usage errors: sizes together with a folder (the plan could only describe one of
  them), or the bare flag with neither. Any other option given alongside a folder
  is ignored, since the folder's record already says what was made.

**The run record.** Every run, with or without the flag, writes `run.json`: the
drive, the socket type, and each washer's label, socket size in mm and width. The
plan is built from the recorded widths, not recalculated, so it matches the
washers in the folder even if the width rule changes later.

- A folder with no `run.json` (made before this feature), or an unreadable one,
  gives a clear error and writes nothing.
- An existing `rail-plan.md` is never overwritten, in case it has notes in it: the
  error says to delete or rename it first.

## Plan contents

- **Order:** smallest socket to largest, left to right, front rail to back,
  regardless of the order typed. 3MF output order doesn't change.
- **Rail counts shown:** from the fewest rails that can hold the set, through two
  more, never more than 4 rails.
- **No frivolous rails:** more rails than necessary are only suggested if every
  rail gets at least 6 sockets, so a set of up to 11 that fits on one rail gets
  just the one layout. (Raised from 3 in review: splitting 7 sockets is overkill.)
- **Necessary splits:** on the fewest rails that can hold the set, every rail gets
  at least 3 sockets and is at least 3 units long, or whatever fits if no cut
  manages that. This can cost a unit: 5 + 5 rather than 2 + 7. A minimum of 6 here
  would give up too easily and leave single sockets on a rail.
- **Layouts for each rail count:**
  - *shortest*: fewest total units. Ties go to the smallest longest rail.
  - *equal*: every rail the same length, as short as possible. Left out when it
    has the same rail lengths as *shortest*.
  - Remaining ties go to the most even spare space (smallest difference between
    the roomiest and tightest rail), then to more sockets on the front rails.
- One rail is labelled "Whole set together".
- **More than 4 rails needed:** one layout, filling 8-unit rails in order
  (approach A), with the last rail cut down to the shortest that fits.
- Widths are compared with a tiny tolerance so float rounding can't add a unit.

Example, `--metric 8 10 12 13 14 17 19`:

```markdown
# Rail plan

**Print:** 7 rail nuts (3/4, 1/2 and 3/8" size), 7 socket holders (3/8" drive)

**Total width:** 171.4 mm = 4.08 gridfinity units, so 5 units on one rail

| Layout             | Rails (front to back) | Sockets             | Spare (mm)         |
|--------------------|-----------------------|---------------------|--------------------|
| Whole set together | 5                     | 8–19                | 38.1               |

| Socket | Washer width (mm) |
|--------|-------------------|
| 8      | 23.9              |
| ...    | ...               |
```

With every size from 8 to 19 (12 sockets, 293.0 mm) there's a second layout:

| Layout             | Rails (front to back) | Sockets             | Spare (mm)         |
|--------------------|-----------------------|---------------------|--------------------|
| Whole set together | 7                     | 8–19                | 0.5                |
| 2 rails, shortest  | 4 + 4                 | 8–13 / 14–19        | 24.2 / 17.8        |

If the set doesn't fit on one 8-unit rail, the total-width line says so instead
of naming a rail.

## Code

- New `src/socket_washers/rail_plan.py`: pure functions that choose the layouts
  and return the markdown text. Constants carry comments giving units and source.
- `Washer` gains the socket size in mm, needed for sorting.
- Reading and writing `run.json` is a small module of its own. Both ways of
  asking for a plan go through the same record, so they give the same file.
- `cli`: `--add-rail-plan [DIR]`; sizes stop being required when DIR is given.
  New files are UTF-8 and listed in the run's output.
- README: the flag, both uses, and `run.json`.
- Tests: rail lengths, a width landing exactly on a rail length and just over,
  this example, SAE sort order (1/2 before 9/16), one washer, a set too big for
  one rail, a set needing more than 4 rails, small sets getting one layout, no
  nearly empty rail in a necessary split, nut choice per drive, no plan
  without the flag, `run.json` always written, the same plan from both routes,
  each usage error, a missing or broken `run.json`, and an existing plan left alone.

## Left to the builder

Function and type names, and exact wording.
