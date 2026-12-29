"""BeamNG <-> Houdini axis conversion.

BeamNG vehicle space is Z-up right-handed: +X = left, +Y = backward,
+Z = up (forward = -Y). Houdini is Y-up right-handed with +Z as the
character-forward axis (SideFX "Z Up right-handed" convention: Up +Z,
Front -Y, Cross +X - identical to BeamNG's frame).

    BeamNG  ->  Houdini :  (x, y, z) -> (x, z, -y)
    Houdini ->  BeamNG  :  (x, y, z) -> (x, -z, y)

Both are proper rotations (det = +1), so applying them to normals and
tangents is safe; winding order is preserved.
"""

from __future__ import annotations


def bng_to_hou(p) -> list[float]:
    return [p[0], p[2], -p[1]]


def hou_to_bng(p) -> list[float]:
    return [p[0], -p[2], p[1]]
