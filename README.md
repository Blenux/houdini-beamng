# houdini-beamng

BeamNG.drive tooling for Houdini: import/export `.jbeam` physics skeletons
and `.dae`/`.cdae` (COLLADA + cached-Collada) flexbody meshes, edit them as native geometry, and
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

`.cdae` support needs `msgpack` (and `zstandard` for compressed bodies)
in Houdini's python:

```sh
/opt/hfs22.0.508/bin/hython -m pip install --user msgpack zstandard
```

## Usage

### Shelf (easiest)

A **BeamNG** shelf ships in `houdini/toolbar/` and auto-loads with the
package: four buttons that pop a file dialog and do everything for you:

- **JBeam Import** / **DAE Import** - pick a file, get a geo node
- **JBeam Export** / **DAE Export** - select a node, pick a path, done

(After installing the package, restart Houdini and enable the shelf via
the `+` in the shelf area if it isn't visible.)

### HDAs

Add a Python SOP (`TAB -> Python`), add spare string parms `file`,
`part`, `name`, `templ`, and paste one of the snippets from
`houdini/sop_snippets/`:

The easiest way is the prebuilt HDAs in `houdini/otls/` (auto-installed
via the package's `HOUDINI_PATH`):

| TAB node | What it does |
|---|---|
| `beamng::jbeam_import` | `.jbeam` -> points/edges/faces + `jbeam_*` attrs |
| `beamng::jbeam_export` | geometry -> `.jbeam` (optional `bng_templ` keeps information/slots/flexbodies) |
| `beamng::dae_import`   | `.dae`/`.cdae` -> polygons + `N`, `uv`, `shop_materialpath` |
| `beamng::dae_export`   | polygons -> `.dae` |
| `beamng::jbeam_from_mesh` | sample jbeam nodes off flexbody mesh surfaces, mirrored BeamNG-style naming |
| `beamng::jbeam_beams`  | generates beam edges between points (k-NN + max distance, deduped, never duplicates existing beams); `beamSpring`/`beamDamp`/`beamDeform`/`beamStrength`/`bng_deformgroup` parms are stamped onto the new beams |
| `beamng::jbeam_triangulate` | generates collision triangles between node ring-layers: group points by an int `layer` attr, strips consecutive rings, optional end caps |

The file tools expose a `bng_file` parm and a `bng_convert` toggle
(BeamNG Z-up/-Y-forward <-> Houdini Y-up/+Z-forward, on by default).
Exports write on cook. Rebuild with `hython tools/make_hdas.py`.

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

Validated against 5476 real-world `.jbeam` files (v0.41), 383 `.cdae` files (21M points), and full-vehicle `.dae`
meshes (up to 2.1M points).

## Status / TODO

- [x] SJSON parser + serializer
- [x] jbeam <-> geometry round-trip with attr passthrough
- [x] COLLADA import/export (positions, normals, UVs, materials, transforms)
- [x] HDA wrappers (`beamng::*` SOPs in `houdini/otls/`)
- [ ] slot/part-tree helpers, refNodes handling, flexbody material linking
- [ ] variable ($=) round-trip on export (currently bakes values)
