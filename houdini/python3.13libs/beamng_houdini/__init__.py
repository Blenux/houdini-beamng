"""Houdini <-> beamng_core adapters.

Importable from any Python SOP / shelf script / hython session once the
``beamng`` package is on sys.path (the houdini-beamng package JSON adds
``$BEAMNG_HOUDINI/beamng_core``'s parent to PYTHONPATH automatically).
"""

from __future__ import annotations

import os
import sys

_PKG_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
_REPO_ROOT = os.path.dirname(_PKG_ROOT)
for _p in (_REPO_ROOT,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hou  # noqa: E402

from beamng_core import sjson  # noqa: E402
from beamng_core.coords import bng_to_hou, hou_to_bng  # noqa: E402
from beamng_core.cdae import cdae_load  # noqa: E402
from beamng_core.dae import load as dae_load, dump as dae_dump  # noqa: E402
from beamng_core.geometry import JbeamGeo, Mesh  # noqa: E402
from beamng_core.jbeam import JbeamFile, JbeamPart  # noqa: E402

NODE_NAME_ATTR = "jbeam_name"


# ---------------------------------------------------------------- dae -> geo

def mesh_to_geo(geo: hou.Geometry, mesh: Mesh,
                convert: bool = True) -> None:
    n_attr = uv_attr = None
    if mesh.normals and len(mesh.normals) == len(mesh.points):
        n_attr = geo.findPointAttrib("N") or \
            geo.addAttrib(hou.attribType.Point, "N", (0.0, 0.0, 0.0))
    if mesh.uvs and len(mesh.uvs) == len(mesh.points):
        uv_attr = geo.findPointAttrib("uv") or \
            geo.addAttrib(hou.attribType.Point, "uv", (0.0, 0.0, 0.0))
    mat_attr = geo.findPrimAttrib("shop_materialpath") or \
        geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")
    name_attr = geo.findPrimAttrib("name") or \
        geo.addAttrib(hou.attribType.Prim, "name", "")
    xform = bng_to_hou if convert else (lambda p: p)
    pts = []
    for i, pos in enumerate(mesh.points):
        pt = geo.createPoint()
        pt.setPosition(hou.Vector3(*xform(pos)))
        if n_attr:
            pt.setAttribValue(n_attr, tuple(xform(mesh.normals[i])[:3]))
        if uv_attr:
            pt.setAttribValue(uv_attr,
                              (mesh.uvs[i][0], mesh.uvs[i][1], 0.0))
        pts.append(pt)
    for indices, mat in zip(mesh.prims, mesh.prim_shaders or
                            [""] * len(mesh.prims)):
        prim = geo.createPolygon()
        for i in indices:
            prim.addVertex(pts[i])
        prim.setAttribValue(name_attr, mesh.name)
        if mat:
            prim.setAttribValue(mat_attr, mat)


def dae_to_geo(geo: hou.Geometry, path: str,
               convert: bool = True) -> list[str]:
    loader = cdae_load if path.lower().endswith(".cdae") else dae_load
    names = []
    for mesh in loader(path):
        mesh_to_geo(geo, mesh, convert=convert)
        names.append(mesh.name)
    return names


def geo_to_mesh(geo: hou.Geometry, name: str = "mesh",
                convert: bool = True) -> Mesh:
    xform = hou_to_bng if convert else (lambda p: p)
    mesh = Mesh(name=name)
    pts = geo.points()
    mesh.points = [xform(p.position()) for p in pts]
    n_attr = geo.findPointAttrib("N")
    if n_attr:
        mesh.normals = [xform(p.attribValue(n_attr))[:3] for p in pts]
    uv_attr = geo.findPointAttrib("uv")
    if uv_attr:
        mesh.uvs = [list(p.attribValue(uv_attr))[:2] for p in pts]
    mat_attr = geo.findPrimAttrib("shop_materialpath")
    pt_index = {pt: i for i, pt in enumerate(pts)}
    for prim in geo.prims():
        if prim.type() != hou.primType.Polygon:
            continue
        mesh.prims.append([pt_index[v.point()] for v in prim.vertices()])
        mat = prim.attribValue(mat_attr) if mat_attr else ""
        mesh.prim_shaders.append(mat)
        if mat and mat not in mesh.materials:
            mesh.materials.append(mat)
    return mesh


def geo_to_meshes(geo: hou.Geometry, name: str = "mesh",
                  convert: bool = True) -> list[Mesh]:
    name_attr = geo.findPrimAttrib("name")
    if not name_attr:
        return [geo_to_mesh(geo, name, convert=convert)]
    buckets: dict[str, list] = {}
    for prim in geo.prims():
        if prim.type() == hou.primType.Polygon:
            buckets.setdefault(prim.attribValue(name_attr), []).append(prim)
    meshes = []
    for mname, prims in buckets.items():
        sub = hou.Geometry()
        n_attr = geo.findPointAttrib("N")
        uv_attr = geo.findPointAttrib("uv")
        if n_attr:
            sub.addAttrib(hou.attribType.Point, "N", (0.0, 0.0, 0.0))
        if uv_attr:
            sub.addAttrib(hou.attribType.Point, "uv", (0.0, 0.0, 0.0))
        s_mat = sub.addAttrib(hou.attribType.Prim, "shop_materialpath", "")
        mat_attr = geo.findPrimAttrib("shop_materialpath")
        remap: dict = {}
        for prim in prims:
            out = sub.createPolygon()
            for v in prim.vertices():
                src = v.point()
                if src not in remap:
                    p = sub.createPoint()
                    p.setPosition(src.position())
                    if n_attr:
                        p.setAttribValue(sub.findPointAttrib("N"),
                                         src.attribValue(n_attr))
                    if uv_attr:
                        p.setAttribValue(sub.findPointAttrib("uv"),
                                         src.attribValue(uv_attr))
                    remap[src] = p
                out.addVertex(remap[src])
            if mat_attr:
                out.setAttribValue(s_mat, prim.attribValue(mat_attr))
        meshes.append(geo_to_mesh(sub, mname, convert=convert))
    return meshes


def geo_to_dae(geo: hou.Geometry, path: str, name: str = "mesh",
               convert: bool = True) -> None:
    dae_dump(geo_to_meshes(geo, name, convert=convert), path)


# ------------------------------------------------------------- jbeam -> geo

def jgeo_to_geo(geo: hou.Geometry, jg: JbeamGeo,
                convert: bool = True) -> None:
    """Append a JbeamGeo into a hou.Geometry.

    Merge-aware: safe to call repeatedly for multi-part files - point
    indices are offset by the existing point count and attributes are
    tail-filled rather than recreated.

    Uses only bulk APIs - every per-element write invalidates existing
    element handles on a standalone hou.Geometry.
    """
    xform = bng_to_hou if convert else (lambda p: p)

    pt0 = len(geo.points())
    prim0 = len(geo.prims())
    for pos in jg.points:
        pt = geo.createPoint()
        pt.setPosition(hou.Vector3(*xform(pos)))

    if not geo.findPointAttrib(NODE_NAME_ATTR):
        geo.addAttrib(hou.attribType.Point, NODE_NAME_ATTR, "")
    names = list(geo.pointStringAttribValues(NODE_NAME_ATTR))
    names[pt0:] = list(jg.node_names)
    geo.setPointStringAttribValues(NODE_NAME_ATTR, names)
    for key, vals in jg.node_attrs.items():
        _tail_attr(geo, hou.attribType.Point, f"jbeam_{key}", vals, pt0)

    n_beams = len(jg.beams)
    pts = geo.points()
    for spec in list(jg.beams) + list(jg.tris):
        prim = geo.createPolygon()
        for vi in spec:
            prim.addVertex(pts[vi + pt0])
        if len(spec) == 2:
            prim.setIsClosed(False)

    types = (["beam"] * n_beams +
             ["quad" if len(t) == 4 else "tri" for t in jg.tris])
    if not geo.findPrimAttrib("jb_type"):
        geo.addAttrib(hou.attribType.Prim, "jb_type", "")
    type_vals = list(geo.primStringAttribValues("jb_type"))
    type_vals[prim0:] = types
    geo.setPrimStringAttribValues("jb_type", type_vals)

    # merge beam/face attrs into prim-length lists (missing = default)
    n_new = len(geo.prims()) - prim0
    merged: dict[str, list] = {}
    for k, vals in jg.beam_attrs.items():
        merged[k] = list(vals) + [None] * len(jg.tris)
    for k, vals in jg.tri_attrs.items():
        merged.setdefault(k, [None] * n_beams)
        merged[k] = merged[k][:n_beams] + list(vals)
    for k, vals in merged.items():
        _tail_attr(geo, hou.attribType.Prim, f"jbeam_{k}",
                   vals[:n_new], prim0)


def _prep_vals(vals, numeric):
    import json as _json
    if numeric:
        return [float(v) if isinstance(v, (int, float))
                and not isinstance(v, bool) else 0.0 for v in vals]
    return ["" if v is None else
            (_json.dumps(v) if isinstance(v, (list, tuple, dict))
             else str(v)) for v in vals]


def _tail_attr(geo, atype, name, vals, start):
    """Write ``vals`` into attribute slots [start:start+len(vals)] via
    bulk APIs, creating the attribute if missing. Existing element
    values are preserved - safe for multi-part merges."""
    import re as _re
    name = _re.sub(r"[^A-Za-z0-9_]", "_", name)
    numeric = all(isinstance(v, (int, float)) and not isinstance(v, bool)
                  or v is None for v in vals)

    find = {hou.attribType.Point: geo.findPointAttrib,
            hou.attribType.Prim: geo.findPrimAttrib}[atype]
    attr = find(name)
    if attr is None:
        geo.addAttrib(atype, name, 0.0 if numeric else "")
        attr = find(name)
    if attr.dataType() == hou.attribData.String:
        numeric = False

    getters = {
        (hou.attribType.Point, True): geo.pointFloatAttribValues,
        (hou.attribType.Point, False): geo.pointStringAttribValues,
        (hou.attribType.Prim, True): geo.primFloatAttribValues,
        (hou.attribType.Prim, False): geo.primStringAttribValues,
    }
    setters = {
        (hou.attribType.Point, True): geo.setPointFloatAttribValues,
        (hou.attribType.Point, False): geo.setPointStringAttribValues,
        (hou.attribType.Prim, True): geo.setPrimFloatAttribValues,
        (hou.attribType.Prim, False): geo.setPrimStringAttribValues,
    }
    cur = list(getters[(atype, numeric)](name))
    cur[start:start + len(vals)] = _prep_vals(vals, numeric)
    setters[(atype, numeric)](name, cur)


def jbeam_to_geo(geo: hou.Geometry, path: str,
                 part: str | None = None,
                 convert: bool = True) -> list[str]:
    jf = JbeamFile.load(path)
    names = []
    import json as _json
    for name, p in jf.parts.items():
        if part and name != part:
            continue
        jgeo_to_geo(geo, p.to_geo(), convert=convert)
        names.append(name)
        refnodes = p.sections.get("refNodes")
        if refnodes:
            attr = geo.findGlobalAttrib("jbeam_refnodes") or \
                geo.addAttrib(hou.attribType.Global, "jbeam_refnodes", "")
            geo.setGlobalAttribValue(attr, _json.dumps(refnodes))
    return names


# ------------------------------------------------------------- geo -> jbeam

def geo_to_jgeo(geo: hou.Geometry, convert: bool = True) -> JbeamGeo:
    xform = hou_to_bng if convert else (lambda p: p)
    jg = JbeamGeo()
    pts = geo.points()
    pt_index = {pt: i for i, pt in enumerate(pts)}
    name_attr = geo.findPointAttrib(NODE_NAME_ATTR)
    for i, pt in enumerate(pts):
        jg.points.append(xform(pt.position()))
        nm = pt.attribValue(name_attr) if name_attr else ""
        jg.node_names.append(nm or f"n{i}")
    for attr in geo.pointAttribs():
        if attr.name() in ("P", NODE_NAME_ATTR) or \
                attr.name().startswith("__"):
            continue
        if not attr.name().startswith("jbeam_"):
            continue
        jg.node_attrs[attr.name()[6:]] = [
            pt.attribValue(attr) for pt in pts]
    for prim in geo.prims():
        if prim.type() != hou.primType.Polygon:
            continue
        idx = [pt_index[v.point()] for v in prim.vertices()]
        rec = {}
        for attr in geo.primAttribs():
            if not attr.name().startswith("jbeam_"):
                continue
            rec[attr.name()[6:]] = prim.attribValue(attr)
        if len(idx) == 2:
            jg.beams.append(idx)
            for k, v in rec.items():
                jg.beam_attrs.setdefault(k, []).append(v)
        else:
            jg.tris.append(idx)
            for k, v in rec.items():
                jg.tri_attrs.setdefault(k, []).append(v)
    return jg


def geo_to_jbeam(geo: hou.Geometry, path: str,
                 part_name: str = "part",
                 template_path: str | None = None,
                 convert: bool = True) -> None:
    """Write geometry as a jbeam part. If template_path is given, its
    non-geometry sections (information, slots, flexbodies, ...) are kept."""
    base = {}
    name = part_name
    if template_path:
        jf = JbeamFile.load(template_path)
        if jf.parts:
            src = jf.parts.get(part_name) or next(iter(jf.parts.values()))
            name = src.name
            base = {k: v for k, v in src.sections.items()
                    if k not in ("nodes", "beams", "triangles", "quads")}
    import json as _json
    jgeo = geo_to_jgeo(geo, convert=convert)
    ref_attr = geo.findGlobalAttrib("jbeam_refnodes")
    if ref_attr and "refNodes" not in base:
        try:
            base["refNodes"] = _json.loads(
                geo.stringAttribValue(ref_attr))
        except (ValueError, TypeError):
            pass
    elif "refNodes" not in base:
        mark_attr = geo.findPointAttrib("refnode")
        if mark_attr:
            roles: dict[str, str] = {}
            for pt in geo.points():
                role = pt.attribValue(mark_attr)
                if role:
                    nm = (pt.attribValue(geo.findPointAttrib("jbeam_name"))
                          if geo.findPointAttrib("jbeam_name") else "")
                    if nm:
                        roles[role] = nm
            if "ref" in roles:
                cols = sorted(roles)
                base["refNodes"] = [
                    [c + ":" for c in cols],
                    [roles[c] for c in cols],
                ]

    part = JbeamPart.from_geo(name, jgeo, base)
    JbeamFile({name: part}).dump(path)
