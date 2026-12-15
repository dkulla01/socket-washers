import xml.etree.ElementTree as ET
import zipfile

import trimesh

from socket_washers.threemf import SUPPORT_SETTINGS, Object3mf, Part, write_prusa_3mf

NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def _box(x):
    b = trimesh.creation.box(extents=[1, 1, 1])
    b.apply_translation([x, 0, 0.5])
    return b


def test_roundtrip_objects_and_parts(tmp_path):
    path = tmp_path / "bed.3mf"
    objects = [
        Object3mf(
            "row 1",
            [
                Part("washer 10", _box(0), 1),
                Part("washer 10 text", _box(2), 2),
                Part("support", _box(4), 1, SUPPORT_SETTINGS),
            ],
        ),
        Object3mf("row 2", [Part("washer 12", _box(6), 1)]),
    ]
    write_prusa_3mf(path, objects)

    with zipfile.ZipFile(path) as z:
        model = ET.fromstring(z.read("3D/3dmodel.model"))
        config = ET.fromstring(z.read("Metadata/Slic3r_PE_model.config"))

    objs = model.findall("m:resources/m:object", NS)
    assert len(objs) == 2
    assert len(model.findall("m:build/m:item", NS)) == 2
    tri_counts = [len(o.findall("m:mesh/m:triangles/m:triangle", NS)) for o in objs]
    assert tri_counts == [36, 12]

    cfg_objs = config.findall("object")
    assert [o.get("id") for o in cfg_objs] == [o.get("id") for o in objs]
    for cfg, count, obj in zip(cfg_objs, tri_counts, objects):
        name = {m.get("key"): m.get("value") for m in cfg.findall("metadata")}["name"]
        assert name == obj.name
        vols = cfg.findall("volume")
        # triangle ranges are contiguous and cover the object exactly
        assert int(vols[0].attrib["firstid"]) == 0
        assert int(vols[-1].attrib["lastid"]) == count - 1
        for a, b in zip(vols, vols[1:]):
            assert int(b.attrib["firstid"]) == int(a.attrib["lastid"]) + 1
        meta = [
            {m.get("key"): m.get("value") for m in v.findall("metadata")} for v in vols
        ]
        assert [m["name"] for m in meta] == [p.name for p in obj.parts]
        assert [m["extruder"] for m in meta] == [str(p.extruder) for p in obj.parts]
        assert all(m["volume_type"] == "ModelPart" for m in meta)

    support = {
        m.get("key"): m.get("value")
        for m in cfg_objs[0].findall("volume")[2].findall("metadata")
    }
    assert support["perimeters"] == "1"
    assert support["bottom_solid_layers"] == "1"
    assert support["top_solid_layers"] == "2"
    # or the profile's minimum shell thickness adds layers back
    assert support["bottom_solid_min_thickness"] == "0"
    assert support["top_solid_min_thickness"] == "0"

    loaded = trimesh.load_scene(path)
    total = sum(len(g.vertices) for g in loaded.geometry.values())
    assert total == sum(len(p.mesh.vertices) for o in objects for p in o.parts)
