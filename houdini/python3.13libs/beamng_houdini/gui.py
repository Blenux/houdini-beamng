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
    mode = hou.fileChooserMode.Write if save else hou.fileChooserMode.Read
    return hou.ui.selectFile(
        title=title, pattern=pattern,
        file_type=hou.fileType.Any, chooser_mode=mode)


def _new_geo_node(label: str):
    obj = hou.node("/obj")
    node = obj.createNode("geo", label)
    for ch in node.children():
        ch.destroy()
    node.moveToGoodPosition()
    return node


def _cook_or_report(sop):
    try:
        sop.cook()
    except hou.OperationFailed:
        details = "".join(sop.errors() + sop.warnings())
        raise hou.Error(
            "%s failed to cook:\n%s" % (sop.path(), details or "(no details)"))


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
    _cook_or_report(sop)
    return sop


def _node_safe(name: str) -> str:
    out = "".join(c if c.isalnum() or c == "_" else "_" for c in name)
    if out and out[0].isdigit():
        out = "m_" + out
    return out


def import_dae(path: str | None = None):
    path = path or _pick_file("*.dae *.cdae", "Import BeamNG DAE")
    if not path:
        return
    name = os.path.splitext(os.path.basename(path))[0]

    # NOTE: obj-level part objects give per-part visibility/editability but
    # sacrifice the single merged stream: edits inside part objects do not
    # flow back into _src, so whole-vehicle export currently misses them.
    # Future better design: collect all subnet part objects at export time
    # (or use a Houdini node gallery / python panel for Blender-outliner-
    # style solo+hide UX that also drives export selection).
    subnet = hou.node("/obj").createNode("subnet", _node_safe(name))
    for ch in subnet.children():
        ch.destroy()

    src = subnet.createNode("geo", "_src")
    for ch in src.children():
        ch.destroy()
    sop = src.createNode("beamng::dae_import::1.0", "dae_import")
    sop.parm("bng_file").set(path)
    sop.setDisplayFlag(True)
    sop.setRenderFlag(True)
    _cook_or_report(sop)
    src.setDisplayFlag(False)

    names = sorted({n for n in
                    sop.geometry().primStringAttribValues("name") if n})
    if len(names) <= 1:
        src.setDisplayFlag(True)
        subnet.moveToGoodPosition()
        return sop

    for mname in names:
        blast = src.createNode("blast", "split_" + _node_safe(mname))
        blast.parm("group").set("@name=%s" % mname)
        blast.parm("grouptype").set("prims")
        blast.parm("negate").set(True)
        blast.setInput(0, sop)

        part = subnet.createNode("geo", _node_safe(mname))
        for ch in part.children():
            ch.destroy()
        om = part.createNode("object_merge", mname[:20])
        om.parm("objpath1").set(blast.path())
        om.parm("xformtype").set(0)
        om.setDisplayFlag(True)
        om.setRenderFlag(True)
        part.setDisplayFlag(True)

    subnet.layoutChildren()
    subnet.moveToGoodPosition()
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


def _node_geometry(node):
    if node.type().name() == "geo":
        child = node.displayNode()
        if child is None:
            raise hou.Error(f"{node.path()} has no display node")
        return child.geometry()
    return node.geometry()


def _collect_export_geometries():
    """Geometries to export from the selection. Selecting a subnet (as
    created by DAE Import) collects every part object inside it, so
    edits made inside the individual parts are included; the hidden
    _src object is skipped since the parts already cover its split
    branches. Multiple selected objects are all collected."""
    sel = hou.selectedNodes()
    if not sel:
        raise hou.Error("select a node to export")
    geos = []
    for node in sel:
        if node.type().name() == "subnet":
            parts = [c for c in node.children()
                     if c.type().name() == "geo" and c.name() != "_src"]
            if not parts:
                parts = [c for c in node.children()
                         if c.type().name() == "geo"]
            if not parts:
                raise hou.Error(f"{node.path()} contains no geo objects")
            for part in sorted(parts, key=lambda n: n.name()):
                geos.append(_node_geometry(part))
        else:
            geos.append(_node_geometry(node))
    return geos


def export_dae(path: str | None = None):
    geos = _collect_export_geometries()
    path = path or _pick_file("*.dae", "Export BeamNG DAE", save=True)
    if not path:
        return
    if not path.endswith(".dae"):
        path += ".dae"
    import beamng_houdini as bh
    from beamng_core.dae import dump as dae_dump
    meshes = []
    base = os.path.splitext(os.path.basename(path))[0]
    for geo in geos:
        meshes.extend(bh.geo_to_meshes(geo, name=base))
    dae_dump(meshes, path)
    hou.ui.displayMessage(f"wrote {len(meshes)} meshes to {path}")


def _sop_context():
    """Current network if it takes SOPs, else a new geo node at /obj."""
    pane = (hou.ui.paneTabOfType(hou.paneTabType.NetworkEditor)
            if hasattr(hou, "ui") else None)
    net = pane.pwd() if pane else None
    if net and net.childTypeCategory() == hou.sopNodeTypeCategory():
        return net
    return _new_geo_node("beamng_part")


def create_sop(type_name: str, node_name: str | None = None):
    """Insert a beamng::* generator SOP at the current context.

    Inside a geometry network: creates the node and wires it after the
    display node. At /obj: makes a fresh geo node first.
    """
    net = _sop_context()
    sop = net.createNode(f"beamng::{type_name}::1.0",
                         node_name or type_name)
    if net.type().name() == "geo":
        disp = net.displayNode()
        if disp and disp != sop:
            sop.setFirstInput(disp)
            disp.setDisplayFlag(False)
    sop.setDisplayFlag(True)
    sop.setRenderFlag(True)
    sop.moveToGoodPosition()
    return sop


def gen_beams():
    return create_sop("jbeam_beams")


def gen_triangles():
    return create_sop("jbeam_triangulate")


def gen_validate():
    return create_sop("jbeam_validate")


def gen_frommesh():
    return create_sop("jbeam_from_mesh")


def mesh_to_jbeam_chain():
    """One-click mesh->jbeam skeleton chain after the display node:
    nodes from mesh -> auto beams -> validate, wired and displayed."""
    net = _sop_context()
    disp = net.displayNode() if net.type().name() == "geo" else None
    nodes = net.createNode("beamng::jbeam_from_mesh::1.0", "jnodes")
    beams = net.createNode("beamng::jbeam_beams::1.0", "jbeams")
    tris = net.createNode("beamng::jbeam_triangulate::1.0", "jtris")
    val = net.createNode("beamng::jbeam_validate::1.0", "jvalidate")
    if disp and disp not in (nodes, beams, tris, val):
        nodes.setFirstInput(disp)
        disp.setDisplayFlag(False)
    beams.setFirstInput(nodes)
    tris.setFirstInput(beams)
    val.setFirstInput(tris)
    val.setDisplayFlag(True)
    val.setRenderFlag(True)
    net.layoutChildren()
    return val


def new_export_jbeam():
    return create_sop("jbeam_export")


def new_export_dae():
    return create_sop("dae_export")
