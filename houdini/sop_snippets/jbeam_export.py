import beamng_houdini.sops as bs

geo = hou.pwd().geometry()
bs.jbeam_export(hou.pwd(), geo)
