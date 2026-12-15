from pathlib import Path

import pytest
import trimesh

from conftest import needs_openscad
from socket_washers import cli, openscad
from socket_washers.openscad import OpenScadError, WasherMesh


@pytest.fixture
def stub(monkeypatch):
    """Fake OpenSCAD: every washer renders as two boxes. Records render calls
    and the objects written to each 3MF."""
    calls, written = [], {}

    def render(exe, backend, width, hole, label, font, place):
        calls.append(label)
        body = trimesh.creation.box(extents=[width, 40.95, 4])
        text = trimesh.creation.box(extents=[5, 5, 0.4])
        return WasherMesh(body, text)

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


def test_support_width_out_of_range(tmp_path, stub):
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--metric", "10", "--support-width", "30")
    assert e.value.code == 2


def test_duplicates_render_once(tmp_path, stub):
    calls, written = stub
    assert run(tmp_path, "--metric", "10", "10") == 0
    assert calls == ["10"]
    (objects,) = written.values()
    names = [p.name for o in objects for p in o.parts]
    assert names.count("washer 10") == 2 and names.count("washer 10 text") == 2


def test_parts_and_filaments(tmp_path, stub):
    _, written = stub
    run(tmp_path, "--metric", "10", "--body-filament", "3", "--text-filament", "5")
    (objects,) = written.values()
    assert [(p.name, p.extruder) for p in objects[0].parts] == [
        ("washer 10", 3),
        ("washer 10 text", 5),
        ("support", 3),
    ]
    assert objects[0].parts[2].settings["perimeters"] == "1"


def test_purge_width_narrows_rows(tmp_path, stub):
    _, written = stub
    run(tmp_path, "--metric", *["10"] * 9)
    (objects,) = written.values()
    assert len(objects) == 1
    written.clear()
    # usable 250 - 60 - 2*5 = 180: 7 washers take 7*23.88 + 6*2 = 179.16
    run(tmp_path, "--metric", *["10"] * 9, "--purge-width", "60")
    (objects,) = written.values()
    assert sum(p.name.endswith("text") for p in objects[0].parts) == 7


def test_purge_tower_behind_washers(tmp_path, stub, capsys):
    # 4 full rows on the default 210 mm bed leave y 180.8 to 205: 24 mm
    assert run(tmp_path, "--metric", *["10"] * 36) == 0
    assert "behind the washers, within y 181 to 205 mm" in capsys.readouterr().out


def test_purge_tower_too_deep_for_back_strip(tmp_path, stub, capsys):
    # a 200 mm bed still holds 4 rows but leaves only 195 - 180.8 = 14 mm
    assert run(tmp_path, "--metric", *["10"] * 36, "--print-bed-length", "200") == 0
    out = capsys.readouterr().out
    assert "only 14 mm is free" in out and "--purge-width" in out


def test_purge_width_strip_reported(tmp_path, stub, capsys):
    assert run(tmp_path, "--metric", "10", "--purge-width", "60") == 0
    assert "within x 190 to 250 mm" in capsys.readouterr().out


def test_bed_split_filenames(tmp_path, stub):
    # 4 rows of 9 fit one bed, so 40 washers need two
    assert run(tmp_path, "--metric", *["10"] * 40) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "metric-3-8-drive-bed1.3mf",
        "metric-3-8-drive-bed2.3mf",
    ]


def test_impact_filename(tmp_path, stub):
    run(tmp_path, "--sae", "1/2", "--drive", "1/2", "--impact")
    assert [p.name for p in tmp_path.iterdir()] == ["sae-1-2-drive-impact-bed1.3mf"]


def test_support_test_rows(tmp_path, stub):
    _, written = stub
    assert run(tmp_path, "--support-test") == 0
    assert list(written) == ["support-test-3-8-drive.3mf"]
    objects = written["support-test-3-8-drive.3mf"]
    assert len(objects) == 5
    for o in objects:
        assert [p.name for p in o.parts].count("support") == 1
        assert sum(p.name.endswith(" text") for p in o.parts) == 3
    assert objects[0].parts[0].name == "washer 11.2"
    support = [p for p in objects[-1].parts if p.name == "support"][0]
    assert support.mesh.extents[1] == pytest.approx(26.15)


def test_openscad_error_exit_1(tmp_path, stub, monkeypatch, capsys):
    def boom(*a, **k):
        raise OpenScadError("boom")

    monkeypatch.setattr(openscad, "render_washer", boom)
    assert run(tmp_path, "--metric", "10") == 1
    err = capsys.readouterr().err
    assert "error:" in err and "boom" in err and "Traceback" not in err


@needs_openscad
def test_end_to_end_small(tmp_path):
    assert cli.main(["--metric", "10", "22", "-o", str(tmp_path)]) == 0
    (out,) = tmp_path.iterdir()
    scene = trimesh.load_scene(out)
    assert len(scene.geometry) == 1  # one row object


@pytest.mark.parametrize("gap", ["0", "-0.1", "1.5", "2.5"])
def test_support_gap_out_of_range(tmp_path, stub, gap):
    # 0 or less fuses the bar to the plate; much more and the plate isn't supported
    # (2 or more would put the bar below the bed)
    with pytest.raises(SystemExit) as e:
        run(tmp_path, "--metric", "10", "--support-gap", gap)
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
    assert run(target, "--metric", "10") == 1
    assert "error:" in capsys.readouterr().err
