# Round-Anything (vendored)

`polyround.scad` is an unmodified copy from
[Round-Anything](https://github.com/Irev-Dev/Round-Anything) by Kurt Hutten
(IrevDev), under the MIT License (`LICENSE`, copied from the same commit).

- Upstream commit: `061fef7c429628808e847696bb345a9b0ec6e279` (2023-08-07)
- Used by: `../../washer.scad`, for `polyRoundExtrude`

It's copied rather than installed because OpenSCAD has no package manager:
the copy pins the version, so the washer's shape can't change under us, and
the tool works without any setup.

To update: copy `polyround.scad` and `LICENSE` from the new upstream commit,
change the commit above, run `uv run pytest`, and compare a rendered washer
with one from before the update.
