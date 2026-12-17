"""Write PrusaSlicer 3MF files: several objects, each made of named parts.

Each object is one mesh holding all of its parts' triangles. PrusaSlicer's own
`Metadata/Slic3r_PE_model.config` then splits that mesh back into parts by
triangle range and gives each part its name, filament (extruder) and any
per-part setting overrides. Extends the single-object writer in stl_inlay.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import quoteattr

import trimesh

# Per-part overrides for a washer's break-away feet (the same values the old
# shared support bars used, which printed and broke off cleanly). The feet only
# have to hold the plate up and then snap off, so they get as little material
# as will do the job:
SUPPORT_SETTINGS = {
    "perimeters": "1",  # one wall: easy to snap and peel away
    "bottom_solid_layers": "1",  # it just has to stick to the bed
    # a closed, flat top for the plate's first layer to land on
    "top_solid_layers": "2",
    # Prusa's print profiles also set a minimum solid thickness (bottom 0.5 mm,
    # top 0.7 mm), which adds layers beyond the counts above: 3 at the bottom and
    # 4 at the top with 0.2 mm layers. 0 turns the minimums off for the feet.
    "bottom_solid_min_thickness": "0",
    "top_solid_min_thickness": "0",
}


@dataclass
class Part:
    name: str
    mesh: trimesh.Trimesh
    extruder: int = 1  # PrusaSlicer filament number (1-based)
    settings: dict[str, str] = field(default_factory=dict)


@dataclass
class Object3mf:
    name: str
    parts: list[Part]


_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
    ' <Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
    ' <Default Extension="model" '
    'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
    ' <Default Extension="config" ContentType="text/xml"/>\n'
    "</Types>\n"
)
_RELS = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
    ' <Relationship Target="/3D/3dmodel.model" Id="rel0" '
    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
    "</Relationships>\n"
)


def _meta(kind: str, key: str, value: object) -> str:
    attrs = f"type={quoteattr(kind)} key={quoteattr(key)} value={quoteattr(str(value))}"
    return f"<metadata {attrs}/>"


def write_prusa_3mf(path: Path, objects: list[Object3mf]) -> None:
    model_objs: list[str] = []
    build_items: list[str] = []
    config_objs: list[str] = []
    for oid, obj in enumerate(objects, start=1):
        verts: list[str] = []
        tris: list[str] = []
        volumes: list[str] = []
        v_off = t_off = 0
        for part in obj.parts:
            m = part.mesh
            verts.extend(
                f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>'
                for x, y, z in m.vertices
            )
            tris.extend(
                f'<triangle v1="{a + v_off}" v2="{b + v_off}" v3="{c + v_off}"/>'
                for a, b, c in m.faces
            )
            meta = [
                _meta("volume", "name", part.name),
                _meta("volume", "volume_type", "ModelPart"),
                _meta("volume", "extruder", part.extruder),
                *(_meta("volume", k, v) for k, v in part.settings.items()),
            ]
            volumes.append(
                f'  <volume firstid="{t_off}" lastid="{t_off + len(m.faces) - 1}">\n   '
                + "\n   ".join(meta)
                + "\n  </volume>\n"
            )
            v_off += len(m.vertices)
            t_off += len(m.faces)
        model_objs.append(
            f'  <object id="{oid}" type="model"><mesh>\n'
            f"   <vertices>{''.join(verts)}</vertices>\n"
            f"   <triangles>{''.join(tris)}</triangles>\n"
            "  </mesh></object>\n"
        )
        build_items.append(f'  <item objectid="{oid}"/>\n')
        config_objs.append(
            f' <object id="{oid}" instances_count="1">\n'
            f"  {_meta('object', 'name', obj.name)}\n"
            + "".join(volumes)
            + " </object>\n"
        )

    model = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n'
        ' <metadata name="slic3rpe:Version3mf">1</metadata>\n'
        " <resources>\n" + "".join(model_objs) + " </resources>\n"
        " <build>\n" + "".join(build_items) + " </build>\n"
        "</model>\n"
    )
    config = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n'
        + "".join(config_objs)
        + "</config>\n"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES)
        zf.writestr("_rels/.rels", _RELS)
        zf.writestr("3D/3dmodel.model", model)
        zf.writestr("Metadata/Slic3r_PE_model.config", config)
