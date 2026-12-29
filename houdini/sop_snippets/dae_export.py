import beamng_houdini.sops as bs

geo = hou.pwd().geometry()
bs.dae_export(hou.pwd(), geo)
