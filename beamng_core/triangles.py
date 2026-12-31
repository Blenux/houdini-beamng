"""Procedural jbeam collision-triangle generation.

Pure functions over node-index ring layers - no hou dependency.
"""

from __future__ import annotations


def _dedupe(tris):
    out, seen = [], set()
    for t in tris:
        key = tuple(sorted(t))
        if len(set(t)) == 3 and key not in seen:
            seen.add(key)
            out.append(list(t))
    return out


def zip_layers(ring_a: list[int], ring_b: list[int]) -> list[list[int]]:
    """Triangulate the strip between two rings (same winding assumed).

    March around ring_a mapping each edge onto a span of ring_b edges,
    so rings of different sizes still produce a clean strip.
    """
    m, n = len(ring_a), len(ring_b)
    if n < m:
        return [[t[0], t[2], t[1]] for t in zip_layers(ring_b, ring_a)]
    tris = []
    for i in range(m):
        i2 = (i + 1) % m
        j0 = round(i * n / m)
        j1 = round((i + 1) * n / m)
        tris.append([ring_a[i], ring_a[i2], ring_b[j0 % n]])
        for j in range(j0, min(j1, j0 + n)):
            tris.append([ring_a[i2], ring_b[(j + 1) % n], ring_b[j % n]])
    return _dedupe(tris)


def cap_ring(ring: list[int]) -> list[list[int]]:
    """Fan-triangulate a closed ring (jbeam end-cap)."""
    return [[ring[0], ring[i], ring[i + 1]] for i in range(1, len(ring) - 1)]


def triangulate_layers(layers: list[list[int]], caps: bool = True
                       ) -> list[list[int]]:
    """Strip-triangulate every consecutive pair of layers, fan caps on
    the first and last ring when ``caps``."""
    tris = []
    for a, b in zip(layers, layers[1:]):
        tris += zip_layers(a, b)
    if caps and len(layers) >= 2:
        tris += cap_ring(layers[0]) + cap_ring(layers[-1])
    return _dedupe(tris)
