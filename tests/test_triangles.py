import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core.triangles import zip_layers, cap_ring, triangulate_layers


def test_zip_equal_rings():
    tris = zip_layers([0, 1, 2, 3], [4, 5, 6, 7])
    # a quad strip between two 4-rings -> 8 triangles
    assert len(tris) == 8
    assert all(len(t) == 3 and len(set(t)) == 3 for t in tris)


def test_zip_unequal_rings():
    tris = zip_layers([0, 1, 2], [3, 4, 5, 6, 7, 8])
    assert all(len(set(t)) == 3 for t in tris)
    # every edge node appears at least once
    used = {i for t in tris for i in t}
    assert used == set(range(9))


def test_cap():
    assert cap_ring([0, 1, 2, 3]) == [[0, 1, 2], [0, 2, 3]]


def test_layers_with_caps():
    tris = triangulate_layers([[0, 1, 2, 3], [4, 5, 6, 7]])
    assert len(tris) == 8 + 2 + 2  # strip + 2 fan caps


def test_layers_no_caps():
    tris = triangulate_layers([[0, 1, 2, 3], [4, 5, 6, 7]], caps=False)
    assert len(tris) == 8


def test_three_layers():
    tris = triangulate_layers(
        [[0, 1, 2], [3, 4, 5], [6, 7, 8]], caps=False)
    assert len(tris) > 6
    assert len({tuple(sorted(t)) for t in tris}) == len(tris)
