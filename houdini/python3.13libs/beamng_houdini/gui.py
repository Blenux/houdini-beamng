"""Shelf-button actions: one-click import/export for .jbeam and .dae.

Each function pops a file dialog, creates the matching beamng::* HDA
inside a new geo node (imports) or writes directly from the selected
geometry (exports). The optional ``path`` argument lets hython tests
skip the dialog.
"""

from __future__ import annotations

import os

import hou


def _pick_file(pattern: str, title: str, save: bool = False) -> str | None:
    if save:
        return hou.ui.selectFile(
            title=title, pattern=pattern,
            file_type=hou.fileType.Write)
    return hou.ui.selectFile(
        title=title, pattern=pattern,
        file_type=hou.fileType.Read)


def _new_geo_node(label: str):
    obj = hou.node("/obj")
    node = obj.createNode("geo", label)
    for ch in node.children():
        ch.destroy()
    node.moveToGoodPosition()
    return node


def import_jbeam(path: str | None = None):
    path = path or _pick_file("*.jbeam", "Import JBeam")
    if not path:
        return
    name = os.path.splitext(os.path.basename(path))[0]
    geo = _new_geo_node(name + "_jbeam")
    sop = geo.createNode("beamng::jbeam_import::1.0", "jbeam_import")
    sop.parm("bng_file").set(path)
    sop.setDisplayFlag(True)
    sop.setRenderFlag(True)
    geo.setDisplayFlag(True)
    sop.cook()
    return sop


def import_dae(path: str | None = None):
    path = path or _pick_file("*.dae *.cdae", "Import BeamNG DAE")
    if not path:
        return
    name = os.path.splitext(os.path.basename(path))[0]
    geo = _new_geo_node(name + "_mesh")
    sop = geo.createNode("beamng::dae_import::1.0", "dae_import")
    sop.parm("bng_file").set(path)
    sop.setDisplayFlag(True)
    sop.setRenderFlag(True)
    geo.setDisplayFlag(True)
    sop.cook()
    return sop


def _selected_geometry():
    sel = hou.selectedNodes()
    if not sel:
        raise hou.Error("select a node to export")
    node = sel[0]
    if node.type().name() == "geo":
        child = node.displayNode()
        if child is None:
            raise hou.Error(f"{node.path()} has no display node")
        return child.geometry()
    return node.geometry()


def export_jbeam(path: str | None = None):
    geo = _selected_geometry()
    path = path or _pick_file("*.jbeam", "Export JBeam", save=True)
    if not path:
        return
    if not path.endswith(".jbeam"):
        path += ".jbeam"
    import beamng_houdini as bh
    bh.geo_to_jbeam(geo, path, part_name=os.path.splitext(
        os.path.basename(path))[0])
    hou.ui.displayMessage(f"wrote {path}")


def export_dae(path: str | None = None):
    geo = _selected_geometry()
    path = path or _pick_file("*.dae", "Export BeamNG DAE", save=True)
    if not path:
        return
    if not path.endswith(".dae"):
        path += ".dae"
    import beamng_houdini as bh
    bh.geo_to_dae(geo, path, name=os.path.splitext(
        os.path.basename(path))[0])
    hou.ui.displayMessage(f"wrote {path}")
