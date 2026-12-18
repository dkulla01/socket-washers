import os
from datetime import datetime
from pathlib import Path

import pytest
import trimesh

from conftest import needs_openscad
from socket_washers import cli, openscad
from socket_washers.dims import SocketType
from socket_washers.openscad import OpenScadError, WasherMesh
from socket_washers.run_record import read_record
from socket_washers.threemf import SUPPORT_SETTINGS


@pytest.fixture
def stub(monkeypatch):
    """Fake OpenSCAD: every washer renders as three boxes. Records render calls
    and the objects written to each 3MF."""
    calls, written = [], {}

    def render(exe, backend, width, hole, label, font, place):
        calls.append(label)
        body = trimesh.creation.box(extents=[width, 40.95, 4])
        text = trimesh.creation.box(extents=[5, 5, 0.4])
        feet = trimesh.creation.box(extents=[4, 13.2, 1.8])
        return WasherMesh(body, text, feet)

    real_write = cli.write_prusa_3mf

    def write(path, objects):
        written[Path(path).name] = objects
        real_write(path, objects)

    monkeypatch.setattr(
        openscad, "find_openscad", lambda explicit: Path("/fake/openscad")
    )
    monkeypatch.setattr(openscad, "backend_args", lambda exe: [])
    monkeypatch.setattr(openscad, "render_washer", render)
    monkeypatch.setattr(cli, "write_prusa_3mf", write)
    return calls, written


def run(tmp_path, *args):
    return cli.main([*args, "-o", str(tmp_path)])


def test_metric_and_sae_exclusive(tmp_path, stub):
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--metric", "10", "--sae", "1/2")
    assert e.value.code == 2


def test_impact_quarter_drive_rejected(tmp_path, stub, capsys):
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--metric", "10", "--drive", "1/4", "--impact")
    assert e.value.code == 2
    assert "1/4" in capsys.readouterr().err


def test_bad_size_rejected(tmp_path, stub):
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--sae", "3/8mm")
    assert e.value.code == 2


def test_one_file_per_washer(tmp_path, stub):
    _, written = stub
    assert run(tmp_path, "--sae", "7/16", "1 1/16", "--name", "run") == 0
    assert sorted(os.listdir(tmp_path / "run")) == [
        "1-1-16.3mf",
        "7-16.3mf",
        "run.json",
    ]
    assert [o.name for o in written["7-16.3mf"]] == ["washer 7/16"]
    assert [o.name for o in written["1-1-16.3mf"]] == ["washer 1 1/16"]


def test_parts_filaments_and_feet_settings(tmp_path, stub):
    _, written = stub
    run(
        tmp_path,
        "--metric", "10",
        "--body-filament", "3",
        "--text-filament", "5",
        "--name", "run",
    )  # fmt: skip
    ((obj,),) = written.values()
    assert [(p.name, p.extruder) for p in obj.parts] == [
        ("washer 10", 3),
        ("washer 10 text", 5),
        ("washer 10 feet", 3),
    ]
    body, text, feet = obj.parts
    assert feet.settings == SUPPORT_SETTINGS
    assert body.settings == {} and text.settings == {}


def test_duplicates_render_and_write_once(tmp_path, stub):
    calls, _ = stub
    assert run(tmp_path, "--metric", "10", "10", "12", "--name", "m") == 0
    assert sorted(calls) == ["10", "12"]  # rendered in parallel, any order
    assert sorted(os.listdir(tmp_path / "m")) == ["10.3mf", "12.3mf", "run.json"]
    calls.clear()
    assert run(tmp_path, "--sae", "1-1/16", "1 1/16", "--name", "s") == 0
    assert calls == ["1 1/16"]
    assert sorted(os.listdir(tmp_path / "s")) == ["1-1-16.3mf", "run.json"]


def test_every_run_is_recorded(tmp_path, stub):
    args = ["--sae", "1/2", "--drive", "1/2", "--impact", "--name", "r"]
    assert run(tmp_path, *args) == 0
    record = read_record(tmp_path / "r")
    assert (record.drive, record.socket_type) == ("1/2", SocketType.IMPACT)
    assert [(w.text, w.size_mm) for w in record.washers] == [("1/2", 12.7)]


@pytest.mark.parametrize(
    "args, folder",
    [
        (["--metric", "10"], "2026-12-16-0905-metric-3-8-drive"),
        (
            ["--sae", "1/2", "--drive", "1/2", "--impact"],
            "2026-12-16-0905-sae-1-2-drive-impact",
        ),
    ],
)
def test_default_run_name(tmp_path, stub, monkeypatch, args, folder):
    monkeypatch.setattr(cli, "_now", lambda: datetime(2026, 12, 16, 9, 5))
    assert run(tmp_path, *args) == 0
    assert os.listdir(tmp_path) == [folder]


def test_existing_folder_is_an_error(tmp_path, stub, capsys):
    calls, _ = stub
    (tmp_path / "run").mkdir()
    assert run(tmp_path, "--metric", "10", "--name", "run") == 1
    err = capsys.readouterr().err
    assert "already exists" in err and "--name" in err
    assert calls == []
    assert os.listdir(tmp_path / "run") == []


def test_failed_render_leaves_no_folder(tmp_path, stub, monkeypatch, capsys):
    def boom(*a, **k):
        raise OpenScadError("boom")

    monkeypatch.setattr(openscad, "render_washer", boom)
    assert run(tmp_path, "--metric", "10", "--name", "run") == 1
    err = capsys.readouterr().err
    assert "error:" in err and "boom" in err and "Traceback" not in err
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("name", ["a/b", "..", ""])
def test_bad_name_rejected(tmp_path, stub, name):
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--metric", "10", "--name", name)
    assert e.value.code == 2


@pytest.mark.parametrize(
    "option",
    [
        ["--support-test"],
        ["--purge-width", "10"],
        ["--print-bed-width", "200"],
        ["--support-width", "15"],
        ["--support-gap", "0.2"],
    ],
)
def test_removed_options_rejected(tmp_path, stub, option):
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--metric", "10", *option)
    assert e.value.code == 2


def test_not_a_font_is_an_error(tmp_path, stub, capsys):
    junk = tmp_path / "junk.ttf"
    junk.write_text("not a font")
    assert run(tmp_path / "out", "--metric", "10", "--font", str(junk)) == 1
    err = capsys.readouterr().err
    assert "error:" in err and "junk.ttf" in err and "Traceback" not in err


def test_output_is_a_file_is_an_error(tmp_path, stub, capsys):
    target = tmp_path / "taken"
    target.write_text("")
    assert run(target, "--metric", "10", "--name", "run") == 1
    assert "error:" in capsys.readouterr().err


@needs_openscad
def test_end_to_end_small(tmp_path):
    assert cli.main(["--metric", "10", "22", "--name", "e2e", "-o", str(tmp_path)]) == 0
    files = sorted((tmp_path / "e2e").iterdir())
    assert [f.name for f in files] == ["10.3mf", "22.3mf", "run.json"]
    for f in files[:2]:
        scene = trimesh.load_scene(f)
        assert len(scene.geometry) == 1
        (_, _, z0), (_, _, z1) = scene.bounds
        assert (z0, z1) == pytest.approx((0, 4.4), abs=0.01)
