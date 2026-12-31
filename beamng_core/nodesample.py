"""Sample jbeam nodes from mesh geometry.

BeamNG node placement practice: nodes sit ON the body surface, denser
where structure matters, with names encoding position and side
(``f4l`` = front region, index 4, left). This module implements the
pure sampling/naming logic; the Houdini adapter wires geometry to it.
"""

from __future__ import annotations

import numpy as np


def farthest_point_sample(points: np.ndarray, count: int) -> list[int]:
    """Indices of ``count`` vertices spread over the mesh by iterative
    farthest-point selection. Starts from the bbox-extreme vertices so
    extremities (bumpers, roof edges) are always covered."""
    points = np.asarray(points, dtype=np.float64)
    n = len(points)
    if count >= n:
        return list(range(n))

    mins = points.min(axis=0)
    maxs = points.max(axis=0)
    lo = int(np.argmin(((points - mins) ** 2).sum(axis=1)))
    hi = int(np.argmin(((points - maxs) ** 2).sum(axis=1)))

    chosen = [lo, hi]
    dist = np.minimum(
        ((points - points[lo]) ** 2).sum(axis=1),
        ((points - points[hi]) ** 2).sum(axis=1))
    in_chosen = np.zeros(n, dtype=bool)
    in_chosen[lo] = in_chosen[hi] = True

    while len(chosen) < count:
        masked = np.where(in_chosen, -1.0, dist)
        nxt = int(np.argmax(masked))
        chosen.append(nxt)
        in_chosen[nxt] = True
        np.minimum(dist, ((points - points[nxt]) ** 2).sum(axis=1),
                   out=dist)
    return chosen


def assign_layers(points: np.ndarray, indices: list[int],
                  axis: int = 2, gap_ratio: float = 0.03) -> dict[int, int]:
    """Cluster sampled nodes into ring layers along the vehicle forward
    axis. Sorted positions are split wherever the gap to the next node
    exceeds ``gap_ratio`` of the total axis length; each segment is one
    layer cross-section, numbered front-to-back 0, 1, 2, ..."""
    if not indices:
        return {}
    coords = sorted((float(points[i][axis]), i) for i in indices)
    span = coords[-1][0] - coords[0][0]
    gap = max(span * gap_ratio, 1e-6)
    layers: dict[int, int] = {}
    layer = 0
    prev = coords[0][0]
    for c, i in coords:
        if c - prev > gap:
            layer += 1
        layers[i] = layer
        prev = c
    return layers


def side_of(x: float, tol: float = 1e-4) -> str:
    """BeamNG side letter: +X is left, -X right, centerline none."""
    if x > tol:
        return "l"
    if x < -tol:
        return "r"
    return ""


def name_nodes(points: np.ndarray, indices: list[int], prefix: str,
               center_tol: float = 1e-4) -> dict[int, str]:
    """Name sampled nodes ``<prefix><counter><side>`` per BeamNG
    convention; centerline nodes get no side letter. Counters run per
    side so ``f3l``/``f3r`` read as a mirrored pair."""
    out = {}
    counters: dict[str, int] = {}
    for idx in indices:
        side = side_of(float(points[idx][0]), center_tol)
        key = side or "c"
        counters[key] = counters.get(key, 0) + 1
        out[idx] = f"{prefix}{counters[key]}{side}"
    return out
