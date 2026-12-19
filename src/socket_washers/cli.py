"""socket-washers: TrackTwist washers with raised two-colour labels and
break-away feet, one PrusaSlicer 3MF per washer."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from socket_washers import dims, openscad
from socket_washers.dims import SocketType
from socket_washers.fonts import find_font, text_extent
from socket_washers.label_text import TEXT_SIZE, place_text
from socket_washers.output import (
    check_run_name,
    default_run_name,
    run_tag,
    washer_file_name,
)
from socket_washers.rail_plan import PLAN_FILE, check_fits_a_rail, rail_plan
from socket_washers.run_record import RunRecord, read_record, write_record
from socket_washers.sizes import parse_metric, parse_sae
from socket_washers.threemf import SUPPORT_SETTINGS, Object3mf, Part, write_prusa_3mf
from socket_washers.washer import Washer

# The clock for default run-folder names; tests replace it.
_now = datetime.now


def _positive_int(text: str) -> int:
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more: {text}")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="socket-washers",
        description="Make TrackTwist socket washers with raised labels and "
        "break-away feet: one PrusaSlicer 3MF per washer, in a new folder per run.",
    )
    what = p.add_mutually_exclusive_group()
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
    p.add_argument(
        "--body-filament",
        type=_positive_int,
        default=1,
        metavar="N",
        help="filament for washer bodies and their feet",
    )
    p.add_argument(
        "--text-filament",
        type=_positive_int,
        default=2,
        metavar="N",
        help="filament for the raised text",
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
        help="parent folder for run folders (default out)",
    )
    p.add_argument(
        "--name",
        help="name of this run's folder (default: date, time and what was made)",
    )
    p.add_argument(
        "--add-rail-plan",
        nargs="?",
        const=True,  # given without a folder: plan the washers being made
        type=Path,
        metavar="DIR",
        help=f"also write {PLAN_FILE}: what else to print and which rails to use. "
        "With DIR, and no sizes, add it to that finished run instead",
    )
    return p


def _washers(args: argparse.Namespace) -> tuple[Washer, ...]:
    """One washer per distinct size, in the order given. Sizes count as the same
    when their labels match (1-1/16 and "1 1/16" are one washer)."""
    parse = parse_metric if args.metric else parse_sae
    sizes = {}
    for text in args.metric or args.sae:
        size = parse(text)
        sizes.setdefault(size.text, size)
    return tuple(
        Washer(s.text, s.mm, dims.washer_width(args.drive, s.mm, args.socket_type))
        for s in sizes.values()
    )


def _run_dir(args: argparse.Namespace) -> Path:
    system = "metric" if args.metric else "sae"
    name = args.name or default_run_name(
        run_tag(system, args.drive, args.socket_type), _now()
    )
    return args.output / name


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    has_sizes = bool(args.metric or args.sae)
    has_finished_run = isinstance(args.add_rail_plan, Path)
    if has_sizes and has_finished_run:
        parser.error(
            "--add-rail-plan DIR plans a finished run; leave out DIR to plan "
            "the sizes given here, or leave out the sizes"
        )
    if not has_sizes and not has_finished_run:
        parser.error(
            "give socket sizes with --metric or --sae, or a finished run's folder "
            "with --add-rail-plan DIR"
        )
    try:
        if has_finished_run:
            run_dir = args.add_rail_plan
            print(f"wrote {_write_plan(run_dir, read_record(run_dir))}")
        else:
            _make_run(args, _requested_record(parser, args))
    except (openscad.OpenScadError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


def _requested_record(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> RunRecord:
    """What the command line asks for. Anything wrong with it is a usage error,
    which exits here, before any rendering."""
    try:
        dims.check_socket_type(args.drive, args.socket_type)
        if args.name is not None:
            check_run_name(args.name)
        record = RunRecord(args.drive, args.socket_type, _washers(args))
        if args.add_rail_plan:
            check_fits_a_rail(record.washers)
    except ValueError as e:
        parser.error(str(e))
    return record


def _make_run(args: argparse.Namespace, record: RunRecord) -> None:
    """Render the washers and write them, and the rail plan if asked for, to a
    new folder."""
    run_dir = _run_dir(args)
    if run_dir.exists():
        raise ValueError(
            f"{run_dir} already exists; pick another --name to keep both runs"
        )
    meshes = _render(args, record.washers)
    _write(args, run_dir, record, meshes)
    if args.add_rail_plan:
        print(f"  {_write_plan(run_dir, record).name}")


def _write_plan(run_dir: Path, record: RunRecord) -> Path:
    """Never replaces a plan that's already there: it may have notes in it."""
    plan = rail_plan(record)
    path = run_dir / PLAN_FILE
    try:
        with path.open("x", encoding="utf-8") as f:
            f.write(plan)
    except FileExistsError:
        raise ValueError(
            f"{path} already exists; delete or rename it to make a new one"
        ) from None
    return path


def _render(
    args: argparse.Namespace, washers: Sequence[Washer]
) -> list[openscad.WasherMesh]:
    """Render each washer, in parallel."""
    font = find_font(args.font, Path.cwd() / "fonts")
    print(f"font: {font.family} {font.style} ({font.source}: {font.path})")
    exe = openscad.find_openscad(args.openscad)
    print(f"openscad: {exe}")
    backend = openscad.backend_args(exe)
    hole = dims.hole_diameter(args.drive)

    def render(w: Washer) -> openscad.WasherMesh:
        tw, th = text_extent(font.path, w.text, TEXT_SIZE)
        return openscad.render_washer(
            exe, backend, w.width, hole, w.text, font, place_text(w.width, tw, th)
        )

    with ThreadPoolExecutor() as pool:
        return list(pool.map(render, washers))


def _write(
    args: argparse.Namespace,
    run_dir: Path,
    record: RunRecord,
    meshes: list[openscad.WasherMesh],
) -> None:
    """One 3MF per washer, each one object made of its body, text and feet, and
    the run's record. The run folder is created only now, so a failed render
    leaves nothing behind."""
    run_dir.mkdir(parents=True, exist_ok=False)
    print(f"wrote {run_dir}/")
    for washer, mesh in zip(record.washers, meshes, strict=True):
        name = f"washer {washer.text}"
        parts = [
            Part(name, mesh.body, args.body_filament),
            Part(f"{name} text", mesh.text, args.text_filament),
            Part(f"{name} feet", mesh.feet, args.body_filament, SUPPORT_SETTINGS),
        ]
        path = run_dir / washer_file_name(washer.text)
        write_prusa_3mf(path, [Object3mf(name, parts)])
        print(f"  {path.name}")
    print(f"  {write_record(run_dir, record).name}")


if __name__ == "__main__":
    sys.exit(main())
