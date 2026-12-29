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
from beamng_core.dae import load as dae_load, dump as dae_dump  # noqa: E402
from beamng_core.geometry import JbeamGeo, Mesh  # noqa: E402
from beamng_core.jbeam import JbeamFile, JbeamPart  # noqa: E402

NODE_NAME_ATTR = "jbeam_name"


# ---------------------------------------------------------------- dae -> geo

def mesh_to_geo(geo: hou.Geometry, mesh: Mesh) -> None:
    pts = [geo.createPoint() for _ in mesh.points]
    for pt, pos in zip(pts, mesh.points):
        pt.setPosition(hou.Vector3(*pos))
    if mesh.normals and len(mesh.normals) == len(mesh.points):
        n_attr = geo.addAttrib(hou.attribType.Point, "N", (0.0, 0.0, 0.0))
        for pt, n in zip(pts, mesh.normals):
            pt.setAttribValue(n_attr, tuple(n[:3]))
    if mesh.uvs and len(mesh.uvs) == len(mesh.points):
        uv_attr = geo.addAttrib(hou.attribType.Point, "uv", (0.0, 0.0, 0.0))
        for pt, uv in zip(pts, mesh.uvs):
            pt.setAttribValue(uv_attr, (uv[0], uv[1], 0.0))
    mat_attr = geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")
    for indices, mat in zip(mesh.prims, mesh.prim_shaders or
                            [""] * len(mesh.prims)):
        prim = geo.createPolygon()
        for i in indices:
            prim.addVertex(pts[i])
        if mat:
            prim.setAttribValue(mat_attr, mat)


def dae_to_geo(geo: hou.Geometry, path: str) -> list[str]:
    names = []
    for mesh in dae_load(path):
        mesh_to_geo(geo, mesh)
        names.append(mesh.name)
    return names


def geo_to_mesh(geo: hou.Geometry, name: str = "mesh") -> Mesh:
    mesh = Mesh(name=name)
    pts = geo.points()
    mesh.points = [list(p.position()) for p in pts]
    n_attr = geo.findPointAttrib("N")
    if n_attr:
        mesh.normals = [list(p.attribValue(n_attr))[:3] for p in pts]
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


def geo_to_dae(geo: hou.Geometry, path: str, name: str = "mesh") -> None:
    dae_dump([geo_to_mesh(geo, name)], path)


# ------------------------------------------------------------- jbeam -> geo

def jgeo_to_geo(geo: hou.Geometry, jg: JbeamGeo,
                group_prefix: str = "jb_") -> None:
    pts = [geo.createPoint() for _ in jg.points]
    for pt, pos in zip(pts, jg.points):
        pt.setPosition(hou.Vector3(*pos))
    name_attr = geo.addAttrib(hou.attribType.Point, NODE_NAME_ATTR, "")
    for pt, nm in zip(pts, jg.node_names):
        pt.setAttribValue(name_attr, nm)

    for key, vals in jg.node_attrs.items():
        _add_element_attr(geo, hou.attribType.Point, f"jbeam_{key}",
                          pts, vals)

    def _set_attrs(prims_out, attrs):
        for key, vals in attrs.items():
            _add_element_attr(geo, hou.attribType.Prim, f"jbeam_{key}",
                              prims_out, vals)

    beam_prims = []
    for a, b in jg.beams:
        prim = geo.createPolygon()
        prim.addVertex(pts[a])
        prim.addVertex(pts[b])
        prim.setIsClosed(False)
        beam_prims.append(prim)
    _set_attrs(beam_prims, jg.beam_attrs)
    if beam_prims:
        grp = geo.createPrimGroup(f"{group_prefix}beams")
        for p in beam_prims:
            grp.add(p)

    tri_prims = []
    for idx in jg.tris:
        prim = geo.createPolygon()
        for i in idx:
            prim.addVertex(pts[i])
        tri_prims.append(prim)
    _set_attrs(tri_prims, jg.tri_attrs)
    if tri_prims:
        grp = geo.createPrimGroup(f"{group_prefix}faces")
        for p in tri_prims:
            grp.add(p)


def _add_element_attr(geo, atype, name, elements, vals):
    sample = next((v for v in vals if v is not None), 0)
    if isinstance(sample, bool):
        attr = geo.addAttrib(atype, name, 0)
    elif isinstance(sample, (int, float)):
        attr = geo.addAttrib(atype, name, float(sample))
    else:
        attr = geo.addAttrib(atype, name, str(sample))
    for el, v in zip(elements, vals):
        if v is not None:
            el.setAttribValue(attr, v)


def jbeam_to_geo(geo: hou.Geometry, path: str,
                 part: str | None = None) -> list[str]:
    jf = JbeamFile.load(path)
    names = []
    for name, p in jf.parts.items():
        if part and name != part:
            continue
        jgeo_to_geo(geo, p.to_geo())
        names.append(name)
    return names


# ------------------------------------------------------------- geo -> jbeam

def geo_to_jgeo(geo: hou.Geometry) -> JbeamGeo:
    jg = JbeamGeo()
    pts = geo.points()
    pt_index = {pt: i for i, pt in enumerate(pts)}
    name_attr = geo.findPointAttrib(NODE_NAME_ATTR)
    for i, pt in enumerate(pts):
        jg.points.append(list(pt.position()))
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
                 template_path: str | None = None) -> None:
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
    part = JbeamPart.from_geo(name, geo_to_jgeo(geo), base)
    JbeamFile({name: part}).dump(path)
