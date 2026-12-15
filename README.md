# socket-washers

Makes the rectangular washers for the TrackTwist socket organizer
([Printables model 680228](https://www.printables.com/model/680228)) with
**raised** size labels instead of engraved ones, ready to print text-side-up in
two colours.

- Washers are packed side by side in rows that fit your print bed. Each row
  sits on one shared, break-away **support bar** under the plates and holes.
- Each washer has a thin built-in **skirt** inside each rail for bed adhesion.
  Trim it with a deburring tool; it stops 2 mm short of each end so there's a
  corner to start from.
- Labels are raised 0.4 mm (two 0.2 mm layers) and are a separate part on their
  own filament. The text is the only thing above the top of the washer, so
  each print has exactly **one filament change**.
- Output is one PrusaSlicer 3MF per bed. Each row is one object whose parts are
  the washer bodies, their text and the support bar, with filaments and the
  support's settings already assigned.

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
uv run socket-washers --metric 10 13 22 --impact
uv run socket-washers --support-test
```

Files are written to `out/`, named like `metric-3-8-drive-bed1.3mf`.

| Option | Default | |
|---|---|---|
| `--metric SIZE...` / `--sae SIZE...` | | socket sizes; SAE is always inches (`1` means 1"). Write mixed fractions as `1-1/16` or `"1 1/16"` |
| `--drive {1/4,3/8,1/2,3/4}` | `3/8` | 3/8" and 1/2" use the same washers |
| `--impact` | off | wider washers for impact sockets (3/8" and 1/2" only) |
| `--print-bed-width`, `--print-bed-length` | 250, 210 | mm |
| `--purge-width MM` | 0 | keep a strip this wide clear on the right of the bed for the purge tower, when it doesn't fit behind the washers |
| `--body-filament N`, `--text-filament N` | 1, 2 | filament numbers for the washer (and support) and for the text |
| `--support-width MM` | hole + 4 | width of the support bar, from the hole diameter up to 26.15 mm |
| `--support-gap MM` | 0.2 | air gap between the support bar and the plate |
| `--support-test [N]` | 5 rows | calibration print: N rows with support bars from the narrowest to the widest; each washer's label is its row's bar width |
| `--font PATH`, `--openscad PATH`, `-o DIR` | | |

### Font

Labels default to **Arial Rounded MT Bold**, whose rounded strokes print well
at small sizes. The first of these that exists is used, and the run prints which:

1. `--font PATH`
2. any `.ttf`/`.otf` in this project's `fonts/` folder (git-ignored, so fonts
   you can't redistribute stay out of the repo)
3. Arial Rounded MT Bold from macOS, or from Windows if MS Office installed it
4. the bundled open font M PLUS Rounded 1c Bold (SIL Open Font License)

### Slicing

- 0.2 mm layers, so the 0.2 mm support gap and the 0.4 mm text line up with layers.
- Turn PrusaSlicer's own supports **off**; the support bars are part of the model.
- Check the filament numbers match your MMU slots (body colour on 1, black on 2 by default).
- Purge tower: each run prints where it fits. Usually that's the empty strip
  behind the last row (about 24 mm deep on a 210 mm bed). If that's too shallow,
  rerun with `--purge-width` to keep a strip clear on the right instead. In
  Print Settings → Multiple Extruders → Wipe tower you can narrow it and rotate it 90°.
- Printed in PETG, which bridges well. If the plate sags between the rails and
  the bar, print `--support-test` and choose a wider `--support-width`.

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
  labels instead of engraved ones, a different font, built-in skirts, shared
  support bars, smaller rail-bottom rounding, and corrected widths for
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
