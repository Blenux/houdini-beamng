"""Minimal COLLADA 1.4.1 import/export for BeamNG meshes.

Import reads ``library_geometries`` (positions, normals, UVs, triangles and
polylist primitives) and applies the node transform hierarchy from
``library_visual_scenes``. Export writes a plain single-geometry document
that BeamNG/Blender accept.

Only geometry is handled - no animations, skins or controllers (BeamNG
flexbody meshes don't use them).
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from xml.dom import minidom

from .geometry import Mesh

NS = "http://www.collada.org/2005/11/COLLADASchema"
ET.register_namespace("", NS)


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def _floats(elem) -> list[float]:
    return [float(x) for x in (elem.text or "").split()]


def _ints(elem) -> list[int]:
    return [int(x) for x in (elem.text or "").split()]


def _chunks(vals: list, n: int):
    return [vals[i:i + n] for i in range(0, len(vals), n)]


def _mat_mul(a: list[float], b: list[float]) -> list[float]:
    """4x4 row-major (collada order) multiply."""
    out = [0.0] * 16
    for r in range(4):
        for c in range(4):
            out[r * 4 + c] = sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4))
    return out


def _xform_point(m: list[float], p: list[float]) -> list[float]:
    x, y, z = p
    return [
        m[0] * x + m[1] * y + m[2] * z + m[3],
        m[4] * x + m[5] * y + m[6] * z + m[7],
        m[8] * x + m[9] * y + m[10] * z + m[11],
    ]


def _node_matrix(node) -> list[float]:
    """Compose a <node>'s transforms (matrix/translate/rotate/scale)."""
    m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    for child in node:
        tag = child.tag
        if tag == _q("matrix"):
            m = _mat_mul(m, _floats(child))
        elif tag == _q("translate"):
            tx, ty, tz = _floats(child)[:3]
            t = [1, 0, 0, tx, 0, 1, 0, ty, 0, 0, 1, tz, 0, 0, 0, 1]
            m = _mat_mul(m, t)
        elif tag == _q("scale"):
            sx, sy, sz = _floats(child)[:3]
            s = [sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, sz, 0, 0, 0, 0, 1]
            m = _mat_mul(m, s)
        elif tag == _q("rotate"):
            rx, ry, rz, ang = _floats(child)[:4]
            ang = math.radians(ang)
            c, s = math.cos(ang), math.sin(ang)
            l = math.sqrt(rx * rx + ry * ry + rz * rz) or 1.0
            rx, ry, rz = rx / l, ry / l, rz / l
            r = [
                c + rx * rx * (1 - c), rx * ry * (1 - c) - rz * s,
                rx * rz * (1 - c) + ry * s, 0,
                ry * rx * (1 - c) + rz * s, c + ry * ry * (1 - c),
                ry * rz * (1 - c) - rx * s, 0,
                rz * rx * (1 - c) - ry * s, rz * ry * (1 - c) + rx * s,
                c + rz * rz * (1 - c), 0,
                0, 0, 0, 1,
            ]
            m = _mat_mul(m, r)
    return m


def load(path: str) -> list[Mesh]:
    return loads(ET.parse(path))


def loads(tree_or_root) -> list[Mesh]:
    root = tree_or_root.getroot() if hasattr(tree_or_root, "getroot") \
        else tree_or_root
    geoms = {}
    for g in root.iter(_q("geometry")):
        geoms[g.get("id")] = _read_geometry(g)

    out = []
    scene = root.find(f"{_q('library_visual_scenes')}/{_q('visual_scene')}")

    def walk(node, parent_m):
        m = _mat_mul(parent_m, _node_matrix(node))
        for inst in node.findall(_q("instance_geometry")):
            url = inst.get("url", "").lstrip("#")
            g = geoms.get(url)
            if g is None:
                continue
            mesh = Mesh(
                name=node.get("name") or node.get("id") or g.name,
                points=[_xform_point(m, p) for p in g.points],
                normals=g.normals,
                uvs=g.uvs,
                prims=[list(p) for p in g.prims],
                prim_shaders=list(g.prim_shaders),
                materials=list(g.materials),
            )
            out.append(mesh)
        for child in node.findall(_q("node")):
            walk(child, m)

    if scene is not None:
        ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
        for node in scene.findall(_q("node")):
            walk(node, ident)
    else:
        out.extend(geoms.values())
    return out


def _read_geometry(g) -> Mesh:
    mesh = Mesh(name=g.get("name") or g.get("id") or "mesh")
    mesh_el = g.find(_q("mesh"))
    if mesh_el is None:
        return mesh

    sources = {}
    for src in mesh_el.findall(_q("source")):
        arr = src.find(_q("float_array"))
        if arr is None:
            continue
        acc = src.find(f"{_q('technique_common')}/{_q('accessor')}")
        stride = int(acc.get("stride", "3")) if acc is not None else 3
        sources[src.get("id")] = _chunks(_floats(arr), stride)

    vertices_map = {}  # vertices id -> position source id
    for v in mesh_el.findall(_q("vertices")):
        for inp in v.findall(_q("input")):
            if inp.get("semantic") == "POSITION":
                vertices_map[v.get("id")] = \
                    inp.get("source", "").lstrip("#")

    for prim_el in mesh_el:
        if prim_el.tag not in (_q("triangles"), _q("polylist"),
                               _q("polygons")):
            continue
        inputs = []
        max_off = 0
        for inp in prim_el.findall(_q("input")):
            off = int(inp.get("offset", "0"))
            max_off = max(max_off, off)
            sem = inp.get("semantic")
            src_id = inp.get("source", "").lstrip("#")
            if sem == "VERTEX":
                src_id = vertices_map.get(src_id, src_id)
                sem = "POSITION"
            inputs.append((off, sem, src_id))
        stride = max_off + 1
        n_verts = int(prim_el.get("count", "0"))
        material = prim_el.get("material") or ""

        if prim_el.tag == _q("triangles"):
            counts = [3] * n_verts
            index_stream = _ints(prim_el.find(_q("p")))
        elif prim_el.tag == _q("polylist"):
            counts = _ints(prim_el.find(_q("vcount")))
            index_stream = _ints(prim_el.find(_q("p")))
        else:  # polygons: multiple <p>, one per polygon
            counts = []
            index_stream = []
            for p in prim_el.findall(_q("p")):
                vals = _ints(p)
                counts.append(len(vals) // stride)
                index_stream.extend(vals)

        # rebuild vertex data per collada index tuples -> unified indices
        remap: dict[tuple, int] = {}
        vi = 0
        cursor = 0
        for cnt in counts:
            prim = []
            for _ in range(cnt):
                tup = tuple(index_stream[cursor:cursor + stride])
                cursor += stride
                if tup not in remap:
                    remap[tup] = len(mesh.points)
                    for off, sem, src_id in inputs:
                        if sem == "POSITION" and src_id in sources:
                            mesh.points.append(sources[src_id][tup[off]])
                        elif sem == "NORMAL" and src_id in sources:
                            mesh.normals.append(sources[src_id][tup[off]])
                        elif sem == "TEXCOORD" and src_id in sources:
                            uv = sources[src_id][tup[off]]
                            mesh.uvs.append([uv[0], uv[1] if len(uv) > 1 else 0.0])
                    vi += 1
                prim.append(remap[tup])
            mesh.prims.append(prim)
            mesh.prim_shaders.append(material)
            if material and material not in mesh.materials:
                mesh.materials.append(material)
    return mesh


def dumps(meshes: list[Mesh]) -> str:
    doc = ET.Element(_q("COLLADA"), {"version": "1.4.1"})
    ET.SubElement(doc, _q("asset"))
    lib_g = ET.SubElement(doc, _q("library_geometries"))
    lib_vs = ET.SubElement(doc, _q("library_visual_scenes"))
    scene_el = ET.SubElement(lib_vs, _q("visual_scene"),
                             {"id": "Scene", "name": "Scene"})

    for mesh in meshes:
        gid = f"{mesh.name}-lib"
        g = ET.SubElement(lib_g, _q("geometry"),
                          {"id": gid, "name": mesh.name})
        mesh_el = ET.SubElement(g, _q("mesh"))

        def source(sid: str, data: list, stride: int, params: list[str]):
            src = ET.SubElement(mesh_el, _q("source"), {"id": sid})
            flat = " ".join(
                " ".join(repr(c) for c in comp) for comp in data)
            fa = ET.SubElement(src, _q("float_array"),
                               {"id": f"{sid}-array",
                                "count": str(len(data) * stride)})
            fa.text = flat
            tc = ET.SubElement(src, _q("technique_common"))
            acc = ET.SubElement(tc, _q("accessor"), {
                "source": f"#{sid}-array",
                "count": str(len(data)),
                "stride": str(stride),
            })
            for p in params:
                ET.SubElement(acc, _q("param"),
                              {"name": p, "type": "float"})

        pos_id = f"{gid}-positions"
        source(pos_id, mesh.points, 3, ["X", "Y", "Z"])
        nrm_id = f"{gid}-normals"
        if mesh.normals:
            source(nrm_id, mesh.normals, 3, ["X", "Y", "Z"])
        uv_id = f"{gid}-uv"
        if mesh.uvs:
            source(uv_id, mesh.uvs, 2, ["S", "T"])

        verts_id = f"{gid}-vertices"
        verts = ET.SubElement(mesh_el, _q("vertices"), {"id": verts_id})
        ET.SubElement(verts, _q("input"),
                      {"semantic": "POSITION", "source": f"#{pos_id}"})

        # group prims by material
        by_mat: dict[str, list[int]] = {}
        for pi, mat in enumerate(mesh.prim_shaders or
                                 [""] * len(mesh.prims)):
            by_mat.setdefault(mat or "default", []).append(pi)
        for mat, prim_ids in by_mat.items():
            all_tris = all(len(mesh.prims[pi]) == 3 for pi in prim_ids)
            tag = "triangles" if all_tris else "polylist"
            tris_el = ET.SubElement(mesh_el, _q(tag), {
                "count": str(len(prim_ids)), "material": mat})
            ET.SubElement(tris_el, _q("input"), {
                "semantic": "VERTEX", "source": f"#{verts_id}",
                "offset": "0"})
            off = 1
            if mesh.normals:
                ET.SubElement(tris_el, _q("input"), {
                    "semantic": "NORMAL", "source": f"#{nrm_id}",
                    "offset": str(off)})
                off += 1
            if mesh.uvs:
                ET.SubElement(tris_el, _q("input"), {
                    "semantic": "TEXCOORD", "source": f"#{uv_id}",
                    "offset": str(off), "set": "0"})
                off += 1
            if tag == "polylist":
                vc = ET.SubElement(tris_el, _q("vcount"))
                vc.text = " ".join(str(len(mesh.prims[pi]))
                                   for pi in prim_ids)
            p = ET.SubElement(tris_el, _q("p"))
            stride = off
            idx = []
            for pi in prim_ids:
                for v in mesh.prims[pi]:
                    idx.extend([v] * stride)
            p.text = " ".join(map(str, idx))

        node = ET.SubElement(scene_el, _q("node"),
                             {"id": mesh.name, "name": mesh.name})
        ET.SubElement(node, _q("instance_geometry"),
                      {"url": f"#{gid}"})

    scene_parent = ET.SubElement(doc, _q("scene"))
    ET.SubElement(scene_parent, _q("instance_visual_scene"),
                  {"url": "#Scene"})

    raw = ET.tostring(doc, encoding="unicode")
    return minidom.parseString(raw).toprettyxml(indent="  ")


def dump(meshes: list[Mesh], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(dumps(meshes))
