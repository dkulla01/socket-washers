"""socket-washers: TrackTwist washers with raised two-colour labels, packed onto
print beds, each row on a shared break-away support bar."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from socket_washers import dims, openscad
from socket_washers.dims import SocketType
from socket_washers.fonts import find_font, text_extent
from socket_washers.labels import LABEL_SIZE, place_labels
from socket_washers.layout import (
    MAX_SUPPORT_WIDTH,
    check_support_gap,
    check_support_width,
    default_support_width,
    fill_rows,
    stack_rows,
    support_bar,
    washer_offset,
)
from socket_washers.sizes import parse_metric, parse_sae
from socket_washers.threemf import SUPPORT_SETTINGS, Object3mf, Part, write_prusa_3mf

# Washers per support-test row: enough that the bar spans washer-to-washer gaps
# as it does in a real row, while five rows still fit one bed (two lines of rows).
SUPPORT_TEST_WASHERS = 3


@dataclass(frozen=True)
class Label:
    text: str
    width: float
    socket_od: float | None  # None: no socket to keep the labels clear of
    support_width: float


def _positive_int(text: str) -> int:
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more: {text}")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="socket-washers",
        description="Make TrackTwist socket washers with raised labels, packed onto print beds "
        "with a shared break-away support bar under each row.",
    )
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("--metric", nargs="+", metavar="SIZE", help="metric socket sizes in mm, e.g. 10 12 5.5")
    what.add_argument("--sae", nargs="+", metavar="SIZE", help="SAE socket sizes in inches, e.g. 3/8 1 1-1/16")
    what.add_argument("--support-test", nargs="?", const=5, type=_positive_int, metavar="N",
                      help="print N rows (default 5) with support bars from the hole diameter to the "
                      "widest that fits; each washer is labelled with its row's bar width")
    p.add_argument("--drive", choices=dims.DRIVES, default="3/8", help="drive size (default 3/8)")
    p.add_argument("--impact", dest="socket_type", action="store_const", const=SocketType.IMPACT,
                   default=SocketType.STANDARD, help="wider washers for impact sockets (3/8 and 1/2 only)")
    p.add_argument("--print-bed-width", type=float, default=250.0, metavar="MM")
    p.add_argument("--print-bed-length", type=float, default=210.0, metavar="MM")
    p.add_argument("--support-width", type=float, metavar="MM",
                   help=f"support bar width (default: hole diameter + 4; max {MAX_SUPPORT_WIDTH})")
    p.add_argument("--support-gap", type=float, default=0.2, metavar="MM",
                   help="gap between the support bar and the plate (default 0.2, one layer)")
    p.add_argument("--body-filament", type=_positive_int, default=1, metavar="N", help="filament for washer bodies and supports")
    p.add_argument("--text-filament", type=_positive_int, default=2, metavar="N", help="filament for the raised text")
    p.add_argument("--purge-width", type=float, default=0.0, metavar="MM",
                   help="keep a strip this wide clear on the right of the bed for the purge tower")
    p.add_argument("--font", type=Path, help="label font file (default: fonts/, then Arial Rounded MT Bold, then the bundled font)")
    p.add_argument("--openscad", type=Path, help="path to the OpenSCAD executable")
    p.add_argument("-o", "--output", type=Path, default=Path("out"), help="output folder (default out)")
    return p


def _labels(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[list[Label], list[list[int]] | None]:
    """The washers to make, and (support test only) how they group into rows."""
    hole = dims.hole_diameter(args.drive)
    if args.support_test is not None:
        width = dims.washer_width(args.drive, 0, args.socket_type)
        jobs: list[Label] = []
        groups = []
        for w in np.linspace(hole, MAX_SUPPORT_WIDTH, args.support_test):
            groups.append(list(range(len(jobs), len(jobs) + SUPPORT_TEST_WASHERS)))
            jobs += [Label(f"{w:.1f}", width, None, float(w))] * SUPPORT_TEST_WASHERS
        return jobs, groups

    support = args.support_width if args.support_width is not None else default_support_width(hole)
    try:
        check_support_width(support, hole)
        parse = parse_metric if args.metric else parse_sae
        sizes = [parse(t) for t in (args.metric or args.sae)]
    except ValueError as e:
        parser.error(str(e))
    return [
        Label(s.label, dims.washer_width(args.drive, s.mm, args.socket_type),
            dims.socket_od(args.drive, s.mm, args.socket_type), support)
        for s in sizes
    ], None


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dims.check_socket_type(args.drive, args.socket_type)
        check_support_gap(args.support_gap)
    except ValueError as e:
        parser.error(str(e))
    if args.purge_width < 0:
        parser.error("--purge-width can't be negative")
    jobs, groups = _labels(args, parser)
    try:
        return _run(args, jobs, groups)
    except (openscad.OpenScadError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace, jobs: list[Label], groups: list[list[int]] | None) -> int:
    font = find_font(args.font, Path.cwd() / "fonts")
    print(f"font: {font.family} {font.style} ({font.source}: {font.path})")
    exe = openscad.find_openscad(args.openscad)
    print(f"openscad: {exe}")
    backend = openscad.backend_args(exe)
    hole = dims.hole_diameter(args.drive)

    # Lay out first, so a washer that can't fit fails before any rendering.
    widths = [j.width for j in jobs]
    usable_width = args.print_bed_width - args.purge_width
    if groups is None:
        beds = stack_rows(fill_rows(widths, usable_width), widths, usable_width, args.print_bed_length)
    else:
        beds = stack_rows(groups, widths, usable_width, args.print_bed_length, side_by_side=True)
        if len(beds) > 1:
            dropped = sum(len(b.rows) for b in beds[1:])
            print(f"warning: {dropped} support-test rows don't fit on one bed and were left out", file=sys.stderr)
            beds = beds[:1]

    # Render each distinct washer once, in parallel.
    keys = list(dict.fromkeys((j.text, j.width, j.socket_od) for j in jobs))

    def render(key):
        label, width, od = key
        tw, th = text_extent(font.path, label, LABEL_SIZE)
        return openscad.render_washer(exe, backend, width, hole, label, font, place_labels(width, tw, th, od))

    with ThreadPoolExecutor() as pool:
        meshes = dict(zip(keys, pool.map(render, keys)))

    args.output.mkdir(parents=True, exist_ok=True)
    # file-name suffix: none for standard sockets, "-impact" for impact
    socket = "" if args.socket_type is SocketType.STANDARD else f"-{args.socket_type.value}"
    drive = args.drive.replace("/", "-")
    for n, bed in enumerate(beds, start=1):
        objects = []
        for k, row in enumerate(bed.rows, start=1):
            parts = []
            for i, idx in enumerate(row.indices):
                job = jobs[idx]
                mesh = meshes[(job.text, job.width, job.socket_od)]
                dx, dy = washer_offset(row, i)
                body, text = mesh.body.copy(), mesh.text.copy()
                body.apply_translation([dx, dy, 0])
                text.apply_translation([dx, dy, 0])
                parts.append(Part(f"washer {job.text}", body, args.body_filament))
                parts.append(Part(f"washer {job.text} text", text, args.text_filament))
            bar = support_bar(row, jobs[row.indices[0]].support_width, args.support_gap)
            parts.append(Part("support", bar, args.body_filament, SUPPORT_SETTINGS))
            objects.append(Object3mf(f"row {k}", parts))
        if groups is None:
            system = "metric" if args.metric else "sae"
            name = f"{system}-{drive}-drive{socket}-bed{n}.3mf"
        else:
            name = f"support-test-{drive}-drive{socket}.3mf"
        path = args.output / name
        write_prusa_3mf(path, objects)
        print(f"wrote {path} ({len(bed.rows)} rows, {sum(len(r.indices) for r in bed.rows)} washers)")

    if args.purge_width > 0:
        print(f"purge tower: keep it within x {usable_width:.0f} to {args.print_bed_width:.0f} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
