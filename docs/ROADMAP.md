# Houdini ↔ BeamNG Toolshelf Roadmap

## Vision

Make Houdini the procedural half of a two-tool BeamNG pipeline:

- **Houdini**: jbeam skeletons, physics structures, procedural variants,
  validation, batch export
- **Blender/Bforartists**: organic sculpting, UVs, texture work, final
  mesh polish
- **BeamNG.drive**: in-game validation only — iteration happens upstream

## Phases

### Phase 0 — Foundation (done)

- [x] SJSON parser/serializer (comments, optional commas, `=`/`:`,
      FLT_MAX, variable expressions)
- [x] JBeam ↔ geometry core (nodes→points, beams→edges, tris/quads→polys,
      props→`jbeam_*` attrs)
- [x] COLLADA import/export with transforms, normals, UVs, materials
- [x] Axis conversion (BeamNG Z-up/-Y-forward ↔ Houdini Y-up/+Z-forward)
- [x] I/O HDAs + BeamNG shelf + auto-loading package
- [x] CI + feature-branch workflow

### Phase 1 — Skeleton authoring

| Branch | Tool | Status |
|---|---|---|
| `feature/auto-beams` | `jbeam_beams` — k-NN beam generation, spring/damp stamping | PR #2 |
| `feature/auto-triangles` | `jbeam_triangulate` — collision tris between node rings + caps | PR #3 |
| `feature/mesh-to-jbeam` | `jbeam_from_mesh` — sample nodes off a flexbody, zone auto-naming, `_l`/`_r` mirror | planned |
| `feature/refnodes` | refNode helpers — create/position `ref`, `refX`, `refY`, `back` nodes; viewport visualization | planned |
| `feature/weight-balance` | `nodeWeight` distribution from neighborhood volume; mass sum matching `information.weight` | planned |

### Phase 2 — Vehicle structure

| Branch | Tool |
|---|---|
| `feature/shelf-v2` | Shelf reorg: workflow-stage sections (Import / Generate / Edit / Validate / Export) |
| `feature/parts-assembler` | Multi-part networks → slots2/slotType metadata → multi-part jbeam export |
| `feature/symmetry` | Mirror honoring BeamNG `_l`/`_r`/center naming conventions |
| `feature/props-paint` | Paint `beamSpring`/`beamDamp`/`deformGroup` via attribute paint + ramps |
| `feature/flexbodies` | Flexbody↔skeleton linkage: bind `.dae` verts to jbeam triangles |

### Phase 3 — Validation & export

| Branch | Tool |
|---|---|
| `feature/validate` | `jbeam_validate` SOP — refNodes, orphan nodes, dangling beam refs, naming lint, beam-length sanity |
| `feature/export-vehicle` | One-click export: jbeam + dae + materials → mod folder/zip |
| `feature/game-test` | Hot-test loop: export → spawn in BeamNG (Lua bridge if feasible) |

### Phase 4 — Procedural power plays

| Branch | Tool |
|---|---|
| `feature/vellum-preview` | jbeam → vellum constraints for viewport sag/crumple preview |
| `feature/pdg-variants` | TOP networks: wheelbase/stiffness sweeps → N variant jbeams |
| `feature/rig-patterns` | Preset recipes: ladder frame, unibody cage, suspension corner, solid axle |

### Phase 5 — UX polish

| Branch | Tool |
|---|---|
| `feature/wizard` | New-vehicle wizard: part name, template, scaffolded network |
| `feature/docs` | Blender-user onboarding guide + annotated example hips |

## Priority order (next 3)

1. `feature/shelf-v2` — UX scales with tool count
2. `feature/validate` — safety net before mass-authoring
3. `feature/mesh-to-jbeam` — the mesh→skeleton payoff

## Working rules

- One branch = one feature; PR per branch; review; squash-merge;
  delete branch
- Core logic in `beamng_core/` (pure python, unit tested);
  `sops.py` stays thin; HDAs rebuilt via `tools/make_hdas.py`
- Real-data regression: 4239 extracted jbeams + 8 dae files; CI uses
  extracted stats fixtures, not raw game files
- `main` only via PR

## Open questions

- **$= expression preservation**: values bake on export today; symbolic
  write-back needs template-aware export
- **BeamNG Lua bridge**: hot-reload feasibility — investigate under
  `feature/game-test`
- **Vellum accuracy**: good enough for structural sanity, not
  BeamNG-equivalent — decide how honest the preview needs to be
- **Materials manifest**: `.dae` ↔ `materials.cs` linkage — lands with
  `feature/flexbodies`
