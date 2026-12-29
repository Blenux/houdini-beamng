import beamng_houdini.sops as bs

geo = hou.pwd().geometry()
bs.jbeam_import(hou.pwd(), geo)
