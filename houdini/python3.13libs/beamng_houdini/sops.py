"""One-line entry points for Python SOPs.

Usage in a Python SOP (set the node to the matching snippet via parms):

    import beamng_houdini.sops as bs
    bs.jbeam_import(node, geo)

Each function reads spare parameters on the SOP (add them via the
parameter interface or create the matching snippet from the provided
HDA later). Parameters:

- ``file``   (string)  - path to the .jbeam/.dae file
- ``part``   (string)  - jbeam part name filter (empty = all parts)
- ``name``   (string)  - part name to write on export
- ``templ``  (string)  - optional template .jbeam for export
"""

from __future__ import annotations

import hou

from . import (dae_to_geo, geo_to_dae, geo_to_jbeam, jbeam_to_geo)


def _parm(node, *names: str) -> str:
    for name in names:
        p = node.parm(name)
        if p:
            return p.evalAsString()
    return ""


def _convert(node) -> bool:
    p = node.parm("convert") or node.parm("bng_convert")
    return bool(p.eval()) if p else True


def jbeam_import(node: hou.Node, geo: hou.Geometry) -> None:
    path = _parm(node, "bng_file", "file", "filepath")
    if not path:
        raise hou.NodeError("set the 'file' parameter to a .jbeam path")
    jbeam_to_geo(geo, path, part=_parm(node, "bng_part", "part") or None,
                 convert=_convert(node))


def jbeam_export(node: hou.Geometry or hou.Node, geo=None) -> None:
    # support both (node, geo) from a Python SOP and (geo) direct calls
    if geo is None:
        node, geo = None, node
    path = _parm(node, "bng_file", "file", "filepath") if node else ""
    if not path:
        raise hou.NodeError("set the 'file' parameter to an output path")
    geo_to_jbeam(geo, path,
                 part_name=_parm(node, "bng_name", "name") or "part",
                 template_path=_parm(node, "bng_templ", "templ") or None,
                 convert=_convert(node))


def dae_import(node: hou.Node, geo: hou.Geometry) -> None:
    path = _parm(node, "bng_file", "file", "filepath")
    if not path:
        raise hou.NodeError("set the 'file' parameter to a .dae path")
    dae_to_geo(geo, path, convert=_convert(node))


def dae_export(node: hou.Node, geo: hou.Geometry) -> None:
    path = _parm(node, "bng_file", "file", "filepath")
    if not path:
        raise hou.NodeError("set the 'file' parameter to an output path")
    geo_to_dae(geo, path, name=_parm(node, "bng_name", "name") or "mesh",
               convert=_convert(node))


def auto_triangles(node: hou.Node, geo: hou.Geometry) -> None:
    """Generate collision triangles between node ring-layers.

    Groups points by the integer ``layerattr`` point parm value
    (default 'layer'), sorts the layer values, strip-triangulates
    consecutive rings, and fans end caps. Parms: layerattr (string),
    caps (toggle).
    """
    from beamng_core.triangles import triangulate_layers

    aname = _parm(node, "bng_layerattr", "layerattr") or "layer"
    caps_p = node.parm("caps") or node.parm("bng_caps")
    caps = bool(caps_p.eval()) if caps_p else True

    attr = geo.findPointAttrib(aname)
    if attr is None:
        raise hou.NodeError(
            "need a '%s' integer point attribute grouping nodes into "
            "ring layers" % aname)

    pts = geo.points()
    layers = {}
    for i, pt in enumerate(pts):
        layers.setdefault(int(pt.attribValue(attr)), []).append(i)
    if len(layers) < 2:
        raise hou.NodeError("need at least two '%s' values" % aname)
    ordered = [layers[k] for k in sorted(layers)]

    new = triangulate_layers(ordered, caps=caps)
    if not new:
        return
    for tri in new:
        prim = geo.createPolygon()
        for i in tri:
            prim.addVertex(pts[i])

    n_prev = len(geo.prims()) - len(new)
    type_vals = (list(geo.primStringAttribValues("jb_type"))
                 if geo.findPrimAttrib("jb_type") else
                 ["tri"] * len(geo.prims()))
    type_vals[n_prev:] = ["tri"] * len(new)
    if not geo.findPrimAttrib("jb_type"):
        geo.addAttrib(hou.attribType.Prim, "jb_type", "")
    geo.setPrimStringAttribValues("jb_type", type_vals)


def nodes_from_mesh(node: hou.Node, geo: hou.Geometry) -> None:
    """Sample jbeam nodes off mesh surface geometry (input 1). Output is
    points only, at mesh vertex positions, named per BeamNG convention
    (prefix + counter + l/r side letter). Feed into jbeam_beams /
    jbeam_triangulate downstream.

    Parms: count (int), prefix (string), mirror (toggle) - when on,
    asymmetric samples get a mirrored counterpart across x=0 named as
    the exact pair of their source (f3l -> f3r).
    """
    import numpy as np
    from beamng_core.nodesample import (assign_layers,
                                        farthest_point_sample, name_nodes)

    count = int(_fparm(node, "count", 50))
    prefix = _parm(node, "prefix") or "n"
    mirror = bool(int(_fparm(node, "mirror", 1)))
    dolayers = bool(int(_fparm(node, "layers", 1)))
    zones = bool(int(_fparm(node, "zones", 1)))

    src = geo.points()
    positions = np.array([tuple(p.position()) for p in src],
                         dtype=np.float64)
    if len(positions) == 0:
        return
    indices = farthest_point_sample(positions, count)

    def zone_of(z: float) -> str:
        return "n"

    if zones:
        zs = [float(positions[i][2]) for i in indices]
        zlo, zhi = min(zs), max(zs)
        third = (zhi - zlo) / 3.0 or 1.0

        # front of the car is +Z in houdini coords (beamng forward -Y)
        def zone_of(z: float) -> str:
            if z >= zhi - third:
                return "f"
            if z <= zlo + third:
                return "r"
            return "m"

    names = {}
    by_zone: dict[str, list[int]] = {}
    for i in indices:
        by_zone.setdefault(zone_of(float(positions[i][2]))
                         if zones else prefix, []).append(i)
    for zpre, group in by_zone.items():
        names.update(name_nodes(positions, group, zpre))

    chosen_pos = {i: positions[i] for i in indices}
    chosen_names = dict(names)
    if mirror:
        tol = 1e-3
        for i in indices:
            x, y, z = positions[i]
            if abs(x) < tol:
                continue
            mx = -x
            if not any(abs(p[0] - mx) < tol and abs(p[1] - y) < tol
                       and abs(p[2] - z) < tol for p in chosen_pos.values()):
                key = ("mirror", i)
                chosen_pos[key] = np.array([mx, y, z])
                base = names[i]
                if base.endswith("l"):
                    cand = base[:-1] + "r"
                elif base.endswith("r"):
                    cand = base[:-1] + "l"
                else:
                    cand = base
                # bump the counter until unique: the mirrored pair name
                # may collide with an independently sampled node
                used = set(chosen_names.values())
                while cand in used:
                    stem = cand[:-1] if cand[-1] in "lr" else cand
                    side = cand[-1] if cand[-1] in "lr" else ""
                    digits = ""
                    for ch in reversed(stem):
                        if ch.isdigit():
                            digits = ch + digits
                        else:
                            break
                    num = int(digits or 0) + 1
                    cand = stem[:-len(digits)] + str(num) + side if digits \
                        else stem + "1" + side
                chosen_names[key] = cand

    layers = {}
    if dolayers:
        keys = list(chosen_pos)
        allpos = np.array([chosen_pos[k] for k in keys])
        lmap = assign_layers(allpos, list(range(len(keys))))
        layers = {keys[i]: lmap[i] for i in lmap}

    geo.clear()
    name_attr = geo.addAttrib(hou.attribType.Point, "jbeam_name", "")
    layer_attr = geo.addAttrib(hou.attribType.Point, "layer", 0)
    for key, pos in chosen_pos.items():
        pt = geo.createPoint()
        pt.setPosition(hou.Vector3(float(pos[0]), float(pos[1]),
                                   float(pos[2])))
        pt.setAttribValue(name_attr, chosen_names[key])
        if key in layers:
            pt.setAttribValue(layer_attr, layers[key])


def validate_jbeam_geo(node: hou.Node, geo: hou.Geometry) -> None:
    """Validate the input geometry as a jbeam structure. Passes geometry
    through unchanged; issues surface as node warnings and a
    ``jbeam_validation`` detail attribute summary."""
    from beamng_core.validate import validate_jgeo
    from . import geo_to_jgeo

    jg = geo_to_jgeo(geo, convert=False)
    issues = validate_jgeo(jg)
    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]

    summary = (f"{len(errors)} errors, {len(warnings)} warnings\n" +
               "\n".join(str(i) for i in issues[:50]))
    if not geo.findGlobalAttrib("jbeam_validation"):
        geo.addAttrib(hou.attribType.Global, "jbeam_validation", "")
    geo.setGlobalAttribValue("jbeam_validation", summary)

    if errors or warnings:
        raise hou.NodeWarning(
            "%d errors, %d warnings:\n%s" %
            (len(errors), len(warnings),
             "\n".join(str(i) for i in issues[:20])))


def _fparm(node, name: str, default: float) -> float:
    p = node.parm(name)
    return float(p.eval()) if p else default


def auto_beams(node: hou.Node, geo: hou.Geometry) -> None:
    """Generate beam edges between points (jbeam_import output or any
    named-point geometry). Existing 2-vertex prims are never duplicated.

    Parms: k (int), maxdist (float, <=0 = unlimited), plus beam property
    floats beamSpring/beamDamp/beamDeform/beamStrength and string
    deformGroup - written as jbeam_* prim attrs for jbeam_export.
    """
    from beamng_core.beams import knn_beams
    import math

    k = int(_fparm(node, "k", 4))
    maxdist = _fparm(node, "maxdist", 0.0)
    md = maxdist if maxdist > 0 else math.inf

    pts = geo.points()
    positions = [tuple(p.position()) for p in pts]
    pt_index = {p: i for i, p in enumerate(pts)}
    existing = set()
    for prim in geo.prims():
        v = prim.vertices()
        if len(v) == 2:
            existing.add(frozenset((pt_index[v[0].point()],
                                    pt_index[v[1].point()])))

    new = knn_beams(positions, k=k, max_dist=md, existing=existing)
    if not new:
        return

    # prim handles stale on every createPolygon: build topology first,
    # write all attributes via bulk APIs afterwards
    for a, b in new:
        prim = geo.createPolygon()
        prim.addVertex(pts[a])
        prim.addVertex(pts[b])
        prim.setIsClosed(False)

    # bulk getters already return values for the new prims (defaults);
    # fill the tail rather than appending
    n_prev = len(geo.prims()) - len(new)
    type_vals = (list(geo.primStringAttribValues("jb_type"))
                 if geo.findPrimAttrib("jb_type") else
                 ["tri"] * len(geo.prims()))
    type_vals[n_prev:] = ["beam"] * len(new)
    if not geo.findPrimAttrib("jb_type"):
        geo.addAttrib(hou.attribType.Prim, "jb_type", "")
    geo.setPrimStringAttribValues("jb_type", type_vals)

    for pname, aname in (("beamSpring", "jbeam_beamSpring"),
                         ("beamDamp", "jbeam_beamDamp"),
                         ("beamDeform", "jbeam_beamDeform"),
                         ("beamStrength", "jbeam_beamStrength")):
        p = node.parm(pname)
        if p is None:
            continue
        val = float(p.eval())
        attr = geo.findPrimAttrib(aname)
        if attr is not None and attr.dataType() == hou.attribData.String:
            # imported prop contains non-numeric text (e.g. FLT_MAX)
            prior = list(geo.primStringAttribValues(aname))
            prior[n_prev:] = [str(val)] * len(new)
            geo.setPrimStringAttribValues(aname, prior)
            continue
        if attr is None:
            geo.addAttrib(hou.attribType.Prim, aname, 0.0)
        prior = list(geo.primFloatAttribValues(aname))
        prior[n_prev:] = [val] * len(new)
        geo.setPrimFloatAttribValues(aname, prior)

    dg = _parm(node, "deformGroup", "bng_deformgroup")
    if dg:
        aname = "jbeam_deformGroup"
        prior = (list(geo.primStringAttribValues(aname))
                 if geo.findPrimAttrib(aname) else
                 [""] * len(geo.prims()))
        prior[n_prev:] = [dg] * len(new)
        if not geo.findPrimAttrib(aname):
            geo.addAttrib(hou.attribType.Prim, aname, "")
        geo.setPrimStringAttribValues(aname, prior)
