"""Shared lightweight geometry model.

Both the Collada I/O and the jbeam I/O convert to/from this representation;
the Houdini adapter converts this to/from ``hou.Geometry``. Keeping it
dependency-free lets the whole core be unit-tested without Houdini.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Mesh:
    name: str = "mesh"
    points: list[list[float]] = field(default_factory=list)  # [[x,y,z],...]
    normals: list[list[float]] = field(default_factory=list)  # per-vertex
    uvs: list[list[float]] = field(default_factory=list)      # per-vertex [u,v]
    # prims: list of vertex-index lists (triangles or polygons)
    prims: list[list[int]] = field(default_factory=list)
    prim_shaders: list[str] = field(default_factory=list)  # material per prim
    materials: list[str] = field(default_factory=list)     # material names


@dataclass
class JbeamGeo:
    """Geometry view of a jbeam part.

    nodes -> points, beams -> 2-vertex prims, triangles/quads -> polygon prims.
    Extra per-element jbeam properties live in the attr dicts keyed by the
    jbeam column name (e.g. ``nodeWeight``, ``beamSpring``).
    """
    node_names: list[str] = field(default_factory=list)
    points: list[list[float]] = field(default_factory=list)
    node_attrs: dict[str, list] = field(default_factory=dict)
    beams: list[list[int]] = field(default_factory=list)  # index pairs
    beam_attrs: dict[str, list] = field(default_factory=dict)
    tris: list[list[int]] = field(default_factory=list)   # 3-4 idx lists
    tri_attrs: dict[str, list] = field(default_factory=dict)

    def node_index(self, name: str) -> int:
        try:
            return self.node_names.index(name)
        except ValueError:
            raise KeyError(f"unknown node {name!r}")
