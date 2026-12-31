"""Package a skeleton jbeam as a minimal spawnable vehicle folder.

Adds the sections a bare nodes/beams/triangles skeleton needs to spawn
in-game: information, slotType, refNodes (auto-picked spatially), and
per-node weights.

Usage:
    python tools/package_vehicle.py skeleton.jbeam testpart /tmp/veh_out
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from beamng_core.jbeam import JbeamFile, JbeamPart
from beamng_core.defaults import distribute_mass
from beamng_core.sjson import dumps as sjson_dumps


def pick_refnodes(nodes: list[list]) -> dict[str, str]:
    """Pick ref/back/left/up node names spatially: ref nearest the
    centroid, back/left/up maximizing distance along each axis."""
    pts = [(r[0], r[1], r[2], r[3]) for r in nodes
           if isinstance(r, list) and len(r) >= 4
           and isinstance(r[1], (int, float))]
    if len(pts) < 4:
        raise ValueError("need at least 4 positional nodes")
    cx = sum(p[1] for p in pts) / len(pts)
    cy = sum(p[2] for p in pts) / len(pts)
    cz = sum(p[3] for p in pts) / len(pts)

    def dist(p, dx, dy, dz):
        return ((p[1] - cx - dx) ** 2 + (p[2] - cy - dy) ** 2
                + (p[3] - cz - dz) ** 2)

    span_y = max(p[2] for p in pts) - min(p[2] for p in pts)
    span_x = max(p[1] for p in pts) - min(p[1] for p in pts)
    span_z = max(p[3] for p in pts) - min(p[3] for p in pts)

    # beamng: +x left, +y backward, +z up
    ref = min(pts, key=lambda p: dist(p, 0, 0, 0))[0]
    back = min(pts, key=lambda p: dist(p, 0, span_y * 0.4, 0))[0]
    left = min(pts, key=lambda p: dist(p, span_x * 0.4, 0, 0))[0]
    up = min(pts, key=lambda p: dist(p, 0, 0, span_z * 0.4))[0]
    return {"ref": ref, "back": back, "left": left, "up": up}


def package(skeleton_path: str, model: str, out_dir: str,
            total_mass: float = 300.0) -> str:
    jf = JbeamFile.load(skeleton_path)
    src_part = next(iter(jf.parts.values()))
    # round-trip through the geometry model so table headers get the
    # node-reference colon suffixes (id1:/id2:) the game requires
    geo = src_part.to_geo()
    if not any(v for v in geo.node_attrs.get("nodeWeight", [])):
        geo.node_attrs["nodeWeight"] = distribute_mass(
            len(geo.node_names), total_mass)
    part = JbeamPart.from_geo(
        model, geo,
        base_sections={k: v for k, v in src_part.sections.items()
                       if k not in ("nodes", "beams", "triangles",
                                    "quads")})

    refs = pick_refnodes(part.sections["nodes"][1:])
    cols = sorted(refs)
    part.sections.setdefault("refNodes", [
        [c + ":" for c in cols],
        [refs[c] for c in cols],
    ])

    part.sections["information"] = {
        "authors": "houdini-beamng",
        "name": model,
    }
    part.sections["slotType"] = "main"

    veh_dir = os.path.join(out_dir)
    os.makedirs(veh_dir, exist_ok=True)
    out_path = os.path.join(veh_dir, model + ".jbeam")
    part.name = model
    JbeamFile({model: part}).dump(out_path)

    pc_path = os.path.join(veh_dir, "default.pc")
    with open(pc_path, "w") as f:
        f.write('{\n  "format":2,\n  "model":"%s",\n  "parts":{}\n}\n'
                % model)
    return veh_dir


if __name__ == "__main__":
    skeleton, model = sys.argv[1], sys.argv[2]
    out = sys.argv[3] if len(sys.argv) > 3 else "/tmp/veh_" + model
    d = package(skeleton, model, out)
    print("packaged:", d)
