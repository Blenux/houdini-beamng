"""Procedural jbeam beam generation.

Pure functions over point lists - no hou dependency, so the SOP wrapper
is thin and everything here is unit-tested.
"""

from __future__ import annotations

import math


def _dist2(a, b) -> float:
    dx, dy, dz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return dx * dx + dy * dy + dz * dz


def knn_beams(points, k: int = 4, max_dist: float = math.inf,
              existing: set[frozenset] | None = None,
              exclude: set[frozenset] | None = None) -> list[list[int]]:
    """Connect each point to its ``k`` nearest neighbors within
    ``max_dist``. Returns index pairs, deduped and skipping pairs in
    ``existing`` (already-beamed) and ``exclude`` (forbidden)."""
    existing = existing or set()
    exclude = exclude or set()
    out = []
    seen = set(existing) | set(exclude)
    n = len(points)
    for i in range(n):
        order = sorted(
            (( _dist2(points[i], points[j]), j) for j in range(n) if j != i),
            key=lambda t: t[0])
        added = 0
        for d2, j in order:
            if added >= k or math.sqrt(d2) > max_dist:
                break
            pair = frozenset((i, j))
            if pair not in seen:
                seen.add(pair)
                out.append(sorted(pair))
                added += 1
    return out


def ring_beams(layers: list[list[int]], close: bool = True,
               diagonals: bool = False) -> list[list[int]]:
    """Connect consecutive nodes within each ring layer (classic
    chassis-rail pattern). ``layers`` is a list of node-index rings;
    optionally adds cross diagonals."""
    out = []
    seen = set()
    for layer in layers:
        m = len(layer)
        for i in range(m):
            nxt = (i + 1) % m
            if not close and nxt == 0:
                break
            pair = frozenset((layer[i], layer[nxt]))
            if len(pair) == 2 and pair not in seen:
                seen.add(pair)
                out.append(sorted(pair))
            if diagonals:
                d = (i + 2) % m
                pair = frozenset((layer[i], layer[d]))
                if len(pair) == 2 and pair not in seen:
                    seen.add(pair)
                    out.append(sorted(pair))
    return out


def between_layers(layers: list[list[int]]) -> list[list[int]]:
    """Beam consecutive ring layers node-to-node (i -> i of next layer)."""
    out = []
    for a, b in zip(layers, layers[1:]):
        for i, j in zip(a, b):
            out.append([i, j])
    return out
