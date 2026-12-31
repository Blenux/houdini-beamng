import numpy as np
import pytest

from beamng_core.nodesample import farthest_point_sample, name_nodes, side_of


def sphere_mesh(n=2000):
    rng = np.random.default_rng(7)
    pts = rng.normal(size=(n, 3))
    pts /= np.linalg.norm(pts, axis=1)[:, None]
    return pts


def test_samples_are_spread():
    pts = sphere_mesh()
    idx = farthest_point_sample(pts, 50)
    assert len(idx) == 50
    sel = pts[idx]
    # min pairwise distance near the Tammes-packing bound for n=50 (~0.4)
    d = np.sqrt(((sel[:, None] - sel[None, :]) ** 2).sum(axis=-1))
    d += np.eye(50) * 10
    assert d.min() > 0.3


def test_extremes_covered():
    pts = np.array([[0, 0, 0], [10, 0, 0], [0, 5, 0], [1, 1, 1]],
                   dtype=float)
    idx = farthest_point_sample(pts, 2)
    assert 1 in idx  # bbox extreme vertex always survives


def test_count_capped_at_input():
    pts = np.zeros((5, 3))
    assert len(farthest_point_sample(pts, 10)) == 5


def test_side_of():
    assert side_of(0.5) == "l"
    assert side_of(-0.5) == "r"
    assert side_of(0.0) == ""


def test_naming_pairs():
    pts = np.array([[0.5, 0, 0], [-0.5, 0, 0], [0.0, 0, 1]])
    names = name_nodes(pts, [0, 1, 2], "f")
    assert names[0] == "f1l"
    assert names[1] == "f1r"
    assert names[2] == "f1"  # centerline: no side letter


def test_counters_independent_per_side():
    pts = np.array([[0.5, 0, 0], [0.6, 0, 0], [-0.5, 0, 0]])
    names = name_nodes(pts, [0, 1, 2], "n")
    assert names[0] == "n1l"
    assert names[1] == "n2l"
    assert names[2] == "n1r"
