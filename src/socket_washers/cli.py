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
from socket_washers.label_text import TEXT_SIZE, place_text
from socket_washers.layout import (
    MAX_SUPPORT_WIDTH,
    PURGE_TOWER_DEPTH,
    Bed,
    back_strip,
    check_support_gap,
    check_support_width,
    default_support_width,
    fill_rows,
    stack_rows,
    support_bar,
    washer_offset,
)
from socket_washers.sizes import parse_metric, parse_sae
from socket_washers.support_test_layout import split_rows, stack_rows_side_by_side
from socket_washers.threemf import SUPPORT_SETTINGS, Object3mf, Part, write_prusa_3mf
from socket_washers.washer import Washer

# Washers per support-test row: enough that the bar spans washer-to-washer gaps
# as it does in a real row, while five rows still fit one bed (two lines of rows).
SUPPORT_TEST_WASHERS = 3


def _positive_int(text: str) -> int:
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more: {text}")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="socket-washers",
        description="Make TrackTwist socket washers with raised labels, packed onto "
        "print beds with a shared break-away support bar under each row.",
    )
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument(
        "--metric",
        nargs="+",
        metavar="SIZE",
        help="metric socket sizes in mm, e.g. 10 12 5.5",
    )
    what.add_argument(
        "--sae",
        nargs="+",
        metavar="SIZE",
        help="SAE socket sizes in inches, e.g. 3/8 1 1-1/16",
    )
    what.add_argument(
        "--support-test",
        nargs="?",
        const=5,
        type=_positive_int,
        metavar="N",
        help="print N rows (default 5) with support bars from the hole diameter to the "
        "widest that fits; each washer is labelled with its row's bar width",
    )
    p.add_argument(
        "--drive", choices=dims.DRIVES, default="3/8", help="drive size (default 3/8)"
    )
    p.add_argument(
        "--impact",
        dest="socket_type",
        action="store_const",
        const=SocketType.IMPACT,
        default=SocketType.STANDARD,
        help="wider washers for impact sockets (3/8 and 1/2 only)",
    )
    p.add_argument("--print-bed-width", type=float, default=250.0, metavar="MM")
    p.add_argument("--print-bed-length", type=float, default=210.0, metavar="MM")
    p.add_argument(
        "--support-width",
        type=float,
        metavar="MM",
        help=f"support bar width (default: hole diameter + 4; max {MAX_SUPPORT_WIDTH})",
    )
    p.add_argument(
        "--support-gap",
        type=float,
        default=0.2,
        metavar="MM",
        help="gap between the support bar and the plate (default 0.2, one layer)",
    )
    p.add_argument(
        "--body-filament",
        type=_positive_int,
        default=1,
        metavar="N",
        help="filament for washer bodies and supports",
    )
    p.add_argument(
        "--text-filament",
        type=_positive_int,
        default=2,
        metavar="N",
        help="filament for the raised text",
    )
    p.add_argument(
        "--purge-width",
        type=float,
        default=0.0,
        metavar="MM",
        help="keep a strip this wide clear on the right of the bed for the purge tower",
    )
    p.add_argument(
        "--font",
        type=Path,
        help="label font file (default: fonts/, then Arial Rounded MT Bold, "
        "then the bundled font)",
    )
    p.add_argument("--openscad", type=Path, help="path to the OpenSCAD executable")
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("out"),
        help="output folder (default out)",
    )
    return p


@dataclass(frozen=True)
class Plan:
    """What to make and where: the same shape for both modes, so rendering and
    writing don't need to know which mode they're in."""

    # every washer on the beds (each distinct one is rendered once)
    washers: list[Washer]
    beds: list[Bed]
    names: list[str]  # output file name for each bed


def _file_tag(args: argparse.Namespace) -> str:
    """The drive and socket type in file names: "3-8-drive", "1-2-drive-impact"."""
    drive = args.drive.replace("/", "-")
    socket = (
        "" if args.socket_type is SocketType.STANDARD else f"-{args.socket_type.value}"
    )
    return f"{drive}-drive{socket}"


def _layout_width(args: argparse.Namespace) -> float:
    """The part of the bed's width given to washers: all of it but the
    --purge-width strip on the right."""
    return args.print_bed_width - args.purge_width


def _sizes_plan(args: argparse.Namespace, parser: argparse.ArgumentParser) -> Plan:
    """One washer per --metric/--sae size, packed into as many beds as needed."""
    hole = dims.hole_diameter(args.drive)
    support = (
        args.support_width
        if args.support_width is not None
        else default_support_width(hole)
    )
    try:
        check_support_width(support, hole)
        parse = parse_metric if args.metric else parse_sae
        sizes = [parse(t) for t in (args.metric or args.sae)]
    except ValueError as e:
        parser.error(str(e))
    washers = [
        Washer(s.text, dims.washer_width(args.drive, s.mm, args.socket_type), support)
        for s in sizes
    ]
    layout_width = _layout_width(args)
    rows = fill_rows(washers, layout_width)
    beds = stack_rows(rows, layout_width, args.print_bed_length)
    system = "metric" if args.metric else "sae"
    names = [f"{system}-{_file_tag(args)}-bed{n}.3mf" for n in range(1, len(beds) + 1)]
    return Plan(washers, beds, names)


def _support_test_plan(args: argparse.Namespace) -> Plan:
    """--support-test N: N rows of SUPPORT_TEST_WASHERS washers, with bar widths
    evenly spaced from the hole diameter to MAX_SUPPORT_WIDTH, on one bed. Each
    washer is labelled with its row's bar width."""
    hole = dims.hole_diameter(args.drive)
    width = dims.washer_width(args.drive, 0, args.socket_type)
    washers = [
        Washer(f"{bar:.1f}", width, float(bar))
        for bar in np.linspace(hole, MAX_SUPPORT_WIDTH, args.support_test)
        for _ in range(SUPPORT_TEST_WASHERS)
    ]
    rows = split_rows(washers, SUPPORT_TEST_WASHERS)
    beds = stack_rows_side_by_side(rows, _layout_width(args), args.print_bed_length)
    if len(beds) > 1:
        dropped = sum(len(b.rows) for b in beds[1:])
        print(
            f"warning: {dropped} support-test rows don't fit on one bed "
            "and were left out",
            file=sys.stderr,
        )
        beds = beds[:1]
        washers = [item.washer for row in beds[0].rows for item in row.items]
    return Plan(washers, beds, [f"support-test-{_file_tag(args)}.3mf"])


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
    try:
        # Lay out first, so a washer that can't fit fails before any rendering.
        plan = (
            _support_test_plan(args)
            if args.support_test is not None
            else _sizes_plan(args, parser)
        )
        meshes = _render(args, plan.washers)
        _write(args, plan, meshes)
    except (openscad.OpenScadError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    _print_purge_tower_spot(args, plan)
    return 0


def _print_purge_tower_spot(args: argparse.Namespace, plan: Plan) -> None:
    """Say where the purge tower can go: the --purge-width strip if there is one,
    otherwise the empty strip behind the washers, if it's deep enough."""
    if args.purge_width > 0:
        x0, x1 = _layout_width(args), args.print_bed_width
        print(f"purge tower: keep it within x {x0:.0f} to {x1:.0f} mm")
        return
    y0, y1 = back_strip(plan.beds, args.print_bed_length)
    depth = max(0.0, y1 - y0)
    if depth >= PURGE_TOWER_DEPTH:
        print(
            f"purge tower: put it behind the washers, within y {y0:.0f} to {y1:.0f} mm"
        )
    else:
        print(
            f"purge tower: only {depth:.0f} mm is free behind the washers and it "
            f"needs about {PURGE_TOWER_DEPTH:.0f}; use --purge-width to keep a strip "
            "clear on the right"
        )


def _count(n: int, noun: str) -> str:
    """ "1 row", "2 rows"."""
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _mesh_key(w: Washer) -> tuple[str, float]:
    """What a washer's geometry depends on: washers with the same key share one
    render."""
    return w.text, w.width


def _render(
    args: argparse.Namespace, washers: list[Washer]
) -> dict[tuple, openscad.WasherMesh]:
    """Render each distinct washer once, in parallel."""
    font = find_font(args.font, Path.cwd() / "fonts")
    print(f"font: {font.family} {font.style} ({font.source}: {font.path})")
    exe = openscad.find_openscad(args.openscad)
    print(f"openscad: {exe}")
    backend = openscad.backend_args(exe)
    hole = dims.hole_diameter(args.drive)
    keys = list(dict.fromkeys(_mesh_key(w) for w in washers))

    def render(key):
        text, width = key
        tw, th = text_extent(font.path, text, TEXT_SIZE)
        return openscad.render_washer(
            exe, backend, width, hole, text, font, place_text(width, tw, th)
        )

    with ThreadPoolExecutor() as pool:
        return dict(zip(keys, pool.map(render, keys)))


def _write(
    args: argparse.Namespace, plan: Plan, meshes: dict[tuple, openscad.WasherMesh]
) -> None:
    """One 3MF per bed. Each row is one object, made of its washers' parts and its
    support bar."""
    args.output.mkdir(parents=True, exist_ok=True)
    for bed, name in zip(plan.beds, plan.names, strict=True):
        objects: list[Object3mf] = []
        for line in bed.lines:
            for row in line.rows:
                parts = []
                for item in row.items:
                    washer = item.washer
                    mesh = meshes[_mesh_key(washer)]
                    dx, dy = washer_offset(item, line.y)
                    body_mesh, text_mesh = mesh.body.copy(), mesh.text.copy()
                    body_mesh.apply_translation([dx, dy, 0])
                    text_mesh.apply_translation([dx, dy, 0])
                    parts.append(
                        Part(f"washer {washer.text}", body_mesh, args.body_filament)
                    )
                    parts.append(
                        Part(
                            f"washer {washer.text} text", text_mesh, args.text_filament
                        )
                    )
                # every washer in a row has the same support width
                bar = support_bar(
                    row, line.y, row.items[0].washer.support_width, args.support_gap
                )
                parts.append(Part("support", bar, args.body_filament, SUPPORT_SETTINGS))
                objects.append(Object3mf(f"row {len(objects) + 1}", parts))
        path = args.output / name
        write_prusa_3mf(path, objects)
        washer_count = sum(len(row.items) for row in bed.rows)
        rows = len(bed.rows)
        print(f"wrote {path} ({_count(rows, 'row')}, {_count(washer_count, 'washer')})")


if __name__ == "__main__":
    sys.exit(main())
