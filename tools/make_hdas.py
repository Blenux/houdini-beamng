import os
import hou

OTL_DIR = "/mnt/nvme0n1/git/houdini/houdini/otls"
os.makedirs(OTL_DIR, exist_ok=True)

BOOT = """import sys
for _p in ("/mnt/nvme0n1/git/houdini/houdini/python3.13libs",
           "/mnt/nvme0n1/git/houdini"):
    if _p not in sys.path:
        sys.path.insert(0, _p)
"""

def make_hda(name, label, fn, parms, min_inputs, max_inputs, icon="SOP_file"):
    # build a throwaway geo to host the subnet
    container = hou.node("/obj").createNode("geo", "hda_build_tmp")
    for ch in container.children():
        ch.destroy()
    sub = container.createNode("subnet", name)
    for ch in sub.children():
        ch.destroy()
    py = sub.createNode("python", "beamng_op")
    py.parm("python").set(BOOT + f"""
import beamng_houdini.sops as bs
geo = hou.pwd().geometry()
bs.{fn}(hou.pwd().parent(), geo)
""")
    py.moveToGoodPosition()
    ins = sub.indirectInputs()
    if ins:
        py.setFirstInput(ins[0])


    hda_path = os.path.join(OTL_DIR, name + ".hda")
    defn = sub.createDigitalAsset(
        name=f"beamng::{name}::1.0",
        hda_file_name=hda_path,
        description=label,
        min_num_inputs=min_inputs,
        max_num_inputs=max_inputs,
    )
    grp = hou.ParmTemplateGroup()
    grp.append(hou.FolderParmTemplate("beamng_folder", "BeamNG",
                                      parm_templates=parms))
    defn = defn.type().definition()
    defn.setParmTemplateGroup(grp)
    defn.setIcon(icon)
    container.destroy()
    print("wrote", hda_path)

file_parm = lambda label, name="bng_file": hou.StringParmTemplate(
    name, label, 1,
    string_type=hou.stringParmType.FileReference,
    file_type=hou.fileType.Any)
conv = lambda: hou.ToggleParmTemplate("bng_convert", "Convert BeamNG Axes",
                                       default_value=True)

make_hda("jbeam_import", "JBeam Import", "jbeam_import",
         [file_parm("JBeam File"),
          hou.StringParmTemplate("bng_part", "Part (empty = all)", 1),
          conv()],
         0, 0)

make_hda("jbeam_export", "JBeam Export", "jbeam_export",
         [file_parm("Output JBeam"),
          hou.StringParmTemplate("bng_name", "Part Name", 1,
                                 default_value=("part",)),
          file_parm("Template JBeam (optional)", name="bng_templ"),
          conv()],
         1, 1)

make_hda("dae_import", "BeamNG DAE Import", "dae_import",
         [file_parm("DAE File"), conv()],
         0, 0)

make_hda("dae_export", "BeamNG DAE Export", "dae_export",
         [file_parm("Output DAE"),
          hou.StringParmTemplate("bng_name", "Mesh Name", 1,
                                 default_value=("mesh",)),
          conv()],
         1, 1)

float_parm = lambda name, label, dv: hou.FloatParmTemplate(
    name, label, 1, default_value=(dv,))

make_hda("jbeam_beams", "JBeam Auto Beams", "auto_beams",
         [hou.IntParmTemplate("k", "Neighbors per node", 1,
                              default_value=(4,), min=1, max=16),
          float_parm("maxdist", "Max distance (0 = unlimited)", 0.0),
          float_parm("beamSpring", "Beam Spring", 4300000.0),
          float_parm("beamDamp", "Beam Damp", 580.0),
          float_parm("beamDeform", "Beam Deform", 190000.0),
          float_parm("beamStrength", "Beam Strength", 280000.0),
          hou.StringParmTemplate("bng_deformgroup", "Deform Group", 1)],
         1, 1)

make_hda("jbeam_from_mesh", "JBeam Nodes from Mesh", "nodes_from_mesh",
         [hou.IntParmTemplate("count", "Node Count", 1,
                              default_value=(50,), min=2, max=2000),
          hou.StringParmTemplate("prefix", "Name Prefix", 1,
                                 default_value=("n",)),
          hou.ToggleParmTemplate("mirror", "Mirror across X",
                                 default_value=True),
          hou.ToggleParmTemplate("layers", "Assign Ring Layers",
                                 default_value=True),
          hou.ToggleParmTemplate("zones", "Zone Prefixes (f/m/r)",
                                 default_value=True)],
         1, 1)

make_hda("jbeam_validate", "JBeam Validate", "validate_jbeam_geo",
         [], 1, 1)

make_hda("jbeam_triangulate", "JBeam Auto Triangles", "auto_triangles",
         [hou.StringParmTemplate("bng_layerattr", "Layer Attribute", 1,
                                 default_value=("layer",)),
          hou.ToggleParmTemplate("caps", "End Caps", default_value=True)],
         1, 1)

print("done")
