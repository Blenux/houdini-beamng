# houdini-beamng

BeamNG.drive tooling for Houdini: import/export `.jbeam` physics skeletons
and `.dae` (COLLADA) flexbody meshes, edit them as native geometry, and
author jbeam procedurally with SOPs.

## Layout

```
beamng_core/                    pure-Python core (no hou dependency)
    sjson.py                    BeamNG SJSON parser/serializer
    geometry.py                 shared Mesh / JbeamGeo data model
    jbeam.py                    jbeam table <-> geometry conversion
    dae.py                      COLLADA 1.4.1 import/export
houdini/
    python3.13libs/beamng_houdini/   hou adapters + Python-SOP entry points
    sop_snippets/               ready-to-paste Python SOP code
packages/beamng.json            Houdini package definition
tests/                          pytest suite for the core
```

## Install

Copy the package file into your Houdini user dir:

```sh
cp packages/beamng.json ~/houdini22.0/packages/
```

It sets `PYTHONPATH` and `HOUDINI_PATH` so `import beamng_houdini` and
`import beamng_core` work inside Houdini. Adjust `BEAMNG_HOUDINI` in the
JSON if you move the repo.

## Usage

Add a Python SOP (`TAB -> Python`), add spare string parms `file`,
`part`, `name`, `templ`, and paste one of the snippets from
`houdini/sop_snippets/`:

| Snippet | What it does |
|---|---|
| `jbeam_import.py` | `.jbeam` -> points/edges/faces + `jbeam_*` attributes |
| `jbeam_export.py` | geometry -> `.jbeam` (optional `templ` keeps information/slots/flexbodies) |
| `dae_import.py`   | `.dae` -> polygons + `N`, `uv`, `shop_materialpath` |
| `dae_export.py`   | polygons -> `.dae` |

Or call the API directly from hython / the Python shell:

```python
import beamng_houdini as bh
geo = hou.pwd().geometry()
bh.jbeam_to_geo(geo, "/path/car.jbeam")        # all parts
bh.geo_to_jbeam(geo, "/tmp/out.jbeam", part_name="my_part")
```

### jbeam -> geometry mapping

- `nodes` -> points (name in `jbeam_name` point attr)
- `beams` -> open 2-vertex polylines in group `jb_beams`
- `triangles`/`quads` -> polygon prims in group `jb_faces`
- every other table column -> `jbeam_<column>` point/prim attribute
- `$var` / `$=` expressions in `variables` and positions are evaluated

### CLI (no Houdini)

```python
from beamng_core.jbeam import JbeamFile
jf = JbeamFile.load("car.jbeam")
geo = jf.parts["car_body"].to_geo()
```

## Tests

```sh
python -m pytest tests
```

Validated against ~4200 real-world `.jbeam` files and full-vehicle `.dae`
meshes (up to 2.1M points).

## Status / TODO

- [x] SJSON parser + serializer
- [x] jbeam <-> geometry round-trip with attr passthrough
- [x] COLLADA import/export (positions, normals, UVs, materials, transforms)
- [ ] HDA wrappers with proper parameter interfaces
- [ ] slot/part-tree helpers, refNodes handling, flexbody material linking
- [ ] variable ($=) round-trip on export (currently bakes values)
