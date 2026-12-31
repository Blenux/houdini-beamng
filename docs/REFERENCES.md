# Prior-art references — check before implementing anything

Mirrors the scan-first discipline from `beamng_suite/AGENTS.md`. Before
writing new format or domain code, grep these locations first. All
entries are this user's own projects — reuse or port rather than
reinvent.

## Canonical domain knowledge

| What | Where | Use for |
|---|---|---|
| `archive_beamng_domains/beamng_jbeam` | `/home/juso3d/Projects/archive_beamng_domains/beamng_jbeam` | multi-language jbeam libs incl. `python/` — cross-check our parser semantics |
| `archive_beamng_domains/beamng_sjson` | same | sjson reference implementation |
| `archive_beamng_domains/beamng_materials` | same | `*.materials.json` domain model — needed for `feature/flexbodies` |
| `archive_beamng_domains/beamng_vfs` | same | BeamNG virtual filesystem / zip+dir resolution — needed for vehicle packaging |
| `archive_beamng_domains/dcc-beamng-collada` | same | collada domain lib |
| `beamng_jbeam_reference/spec` | `/home/juso3d/Projects/beamng_jbeam_reference/spec` | `jbeam.schema.json` + `game_reference/` (enums, defaults, stage2 processing extracted from game Lua) — **primary source for `feature/validate`** |
| `beamng_suite` | `/home/juso3d/Projects/beamng_suite` | full Qt6 DCC: jbeam editing UX, mesh ops, validator, flexbody loading, live link — UX/semantics prior art |
| `blenux-jbeam-editor` | `/home/juso3d/Git/blenux-jbeam-editor` | Blender jbeam editor: `import_vehicle.py`, node naming, export logic — reference for `feature/mesh-to-jbeam` and parts assembly |
| `BeamNG_JBeam` | `/home/juso3d/Git/BeamNG_JBeam` | jbeam addon experiments, `sjson_parser.py`, reference guidelines |
| `vscode-jbeam-editor` | `/home/juso3d/Git/vscode-jbeam-editor` | jbeam validation/structure knowledge |
| `beamng_visual_map` | `/home/juso3d/Projects/beamng_visual_map` | visual jbeam structure mapping |
| `beamng_search` | `/home/juso3d/Projects/beamng_search` | search tooling |

## Game truth

- BeamNG install: `/home/juso3d/.local/share/Steam/steamapps/common/BeamNG.drive`
  — `lua/vehicle/jbeam/` is the ground truth for how the game interprets
  jbeam (stage1/stage2 processing, beam types, defaults)
- Extracted vehicles: `/mnt/1TB SSD/BeamNG Extracted Vehicles/` (v0.35–v0.41)
  — regression corpus + conventions reference
- `beamng_suite/devtools/lua` — in-game Lua probes for ground-truth dumps

## Rules

- Format questions: check game Lua first, `beamng_jbeam_reference` second,
  then these libs.
