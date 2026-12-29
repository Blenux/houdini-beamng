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
