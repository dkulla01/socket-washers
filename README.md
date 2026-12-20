# socket-washers

Makes the rectangular washers for the TrackTwist socket organizer
([Printables model 680228](https://www.printables.com/model/680228)) with
**raised** size labels instead of engraved ones, ready to print text-side-up in
two colours.

- Each washer carries its own supports: two small **break-away feet** under the
  plate, one each side of the hole, stopping one layer below it so they snap
  off. The plate's bottom three layers are stepped around the hole so every
  bridge lands on something solid.
- Each washer has a thin built-in **skirt** inside each rail for bed adhesion.
  Trim it with a deburring tool; it stops 2 mm short of each end so there's a
  corner to start from.
- Labels are raised 0.4 mm (two 0.2 mm layers) and are a separate part on their
  own filament. The text is the only thing above the top of the washer, so
  each print has exactly **one filament change**.
- Output is one PrusaSlicer 3MF per washer, in a new folder per run. Each is
  one object whose parts are the body, the text and the feet, with filaments
  and the feet's settings already assigned. Drag them into the slicer and
  press Arrange: nothing depends on your bed size.

## Install

You need [uv](https://docs.astral.sh/uv/) and [OpenSCAD](https://openscad.org/).
uv fetches the right Python by itself.

- **macOS:** `brew install uv` and `brew install --cask openscad`
- **Windows:** `winget install astral-sh.uv` and `winget install OpenSCAD.OpenSCAD`

A recent OpenSCAD (2024 or later, including the nightly builds) renders much
faster because it has the Manifold geometry engine; it's used automatically when
available.

## Use

```sh
uv run socket-washers --metric 8 10 12 13 14 17 19
uv run socket-washers --sae 3/8 7/16 1/2 9/16 1-1/16
uv run socket-washers --sae 1/4 5/16 --drive 1/4
uv run socket-washers --metric 10 13 22 --impact --name impact-set
uv run socket-washers --metric 8 10 12 13 --add-rail-plan
uv run socket-washers --add-rail-plan out/impact-set
```

Each run writes into a new folder under `out/`: `--name` if you give one,
otherwise the date, time and what was made, such as
`out/2026-12-16-0905-metric-3-8-drive/`. Inside there's one file per washer,
named after its label: `10.3mf`, `7-16.3mf`, `1-1-16.3mf`, plus `run.json`, a record
of what was made. A run never writes into an existing folder.

| Option | Default | |
|---|---|---|
| `--metric SIZE...` / `--sae SIZE...` | | socket sizes; SAE is always inches (`1` means 1"). Write mixed fractions as `1-1/16` or `"1 1/16"` |
| `--drive {1/4,3/8,1/2,3/4}` | `3/8` | 3/8" and 1/2" use the same washers |
| `--impact` | off | wider washers for impact sockets (3/8" and 1/2" only) |
| `--body-filament N`, `--text-filament N` | 1, 2 | filament numbers for the washer (and its feet) and for the text |
| `--name NAME` | date, time and what was made | this run's folder under `-o` |
| `--add-rail-plan [DIR]` | off | also write a [rail plan](#rail-plan); with `DIR` and no sizes, add one to a finished run |
| `--font PATH`, `--openscad PATH`, `-o DIR` | | `-o` is the parent of the run folders (default `out`) |

### Rail plan

`--add-rail-plan` writes `rail-plan.md` next to the washers. It says how many
rail nuts and socket holders to print, how wide the set is in millimetres and
gridfinity units, and how many rails of which length hold it. For metric 8 to 19:

| Rails needed | Rail length (units) | Sockets (front to back) |
|---|---|---|
| 1 | 7 | 8–19 |
| 2 | 4 | 8–14 / 15–19 |
| 4 | 2 | 8–10 / 11–13 / 14–16 / 17–19 |

Sockets go smallest to largest, filling each rail before starting the next. Only
the shortest length is shown for each number of rails: 5- and 6-unit rails also
take two here. Rows that leave fewer than 3 sockets on a rail are left out, except
the one with the fewest rails.

Leave the flag out when you're only replacing a few washers. To add a plan later,
give the run's folder instead of sizes: `--add-rail-plan out/impact-set`. That
reads the folder's `run.json` and renders nothing, so it doesn't work on folders
made before runs had a `run.json`. An existing `rail-plan.md` is never
overwritten.

### Font

Labels default to **Arial Rounded MT Bold**, whose rounded strokes print well
at small sizes. The first of these that exists is used, and the run prints which:

1. `--font PATH`
2. any `.ttf`/`.otf` in this project's `fonts/` folder (git-ignored, so fonts
   you can't redistribute stay out of the repo)
3. Arial Rounded MT Bold from macOS, or from Windows if MS Office installed it
4. the bundled open font M PLUS Rounded 1c Bold (SIL Open Font License)

### Slicing

- 0.2 mm layers, so the 0.2 mm feet gap, the stepped underside and the 0.4 mm
  text line up with layers.
- Turn PrusaSlicer's own supports **off**; the feet are part of the model.
- Drag the run's 3MFs into PrusaSlicer and press Arrange (A); it places the
  purge tower too.
- Check the filament numbers match your MMU slots (body colour on 1, black on 2 by default).
- The feet are sliced with minimal settings (one perimeter, one bottom layer,
  two top layers). Snap them off after printing.
- Printed in PETG, which bridges well.

## Development

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
uv run pyright
```

Code style is Ruff's (configured in `pyproject.toml`: 88-character lines,
pycodestyle, pyflakes and import sorting). `uv run ruff format` and
`uv run ruff check --fix` fix most of it. Types are checked by pyright in
`standard` mode (`[tool.pyright]`), which is also what Pylance shows in VS Code.
`.vscode/` sets VS Code up to format with Ruff on save; install the recommended
Ruff extension.

Tests that need OpenSCAD are skipped when it isn't installed. `from_printables/`
holds the original generator for reference; the published STLs used to check
the width rule go in `from_printables/examples/` (git-ignored).

The optional devcontainer (`.devcontainer/`) has uv and a pinned OpenSCAD.
It reads fonts from `fonts/`.

## Credits

- Washer design and the original generator: AutoCode3D,
  [TrackTwist socket holder organizer, Printables model 680228](https://www.printables.com/model/680228),
  licensed CC BY-NC-SA 4.0. This project adapts that design: raised two-colour
  labels instead of engraved ones, a different font, built-in skirts,
  break-away feet, smaller rail-bottom rounding, and corrected widths for
  whole-inch SAE sizes.
- Edge rounding: [Round-Anything](https://github.com/Irev-Dev/Round-Anything)
  by Kurt Hutten (IrevDev), MIT License.
- M PLUS Rounded 1c: The M+ FONTS Project Authors, SIL Open Font License 1.1.

## License

Because it adapts a design licensed under Creative Commons
Attribution-NonCommercial-ShareAlike 4.0, this project is licensed under the
same terms: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
(full text in [LICENSE](LICENSE)). You may share and adapt it for
non-commercial purposes, with attribution, under the same licence. Washers you
print with it fall under the same terms, so don't sell them.

Some files keep their own authors' terms:

- `from_printables/` is the original generator and its libraries, kept
  unchanged for reference (CC BY-NC-SA 4.0, AutoCode3D; the fillet libraries
  are by Kevin Gravier).
- `src/socket_washers/scad/vendor/round-anything/` is an unchanged copy of
  Round-Anything's `polyround.scad` (commit `061fef7`), under the MIT License
  (`LICENSE` in the same folder).
- `src/socket_washers/fonts/MPLUSRounded1c-Bold.ttf` is under the SIL Open Font
  License 1.1 (`src/socket_washers/fonts/OFL.txt`).
