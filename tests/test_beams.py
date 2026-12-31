import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core.beams import knn_beams, ring_beams, between_layers


def test_knn_line():
    pts = [[0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0]]
    beams = knn_beams(pts, k=1)
    # every point gets 1 beam: 3 links to its nearest unconnected (1)
    assert sorted(map(tuple, beams)) == \
        [(0, 1), (1, 2), (1, 3), (2, 3)]


def test_knn_maxdist():
    pts = [[0, 0, 0], [1, 0, 0], [100, 0, 0]]
    beams = knn_beams(pts, k=2, max_dist=2.0)
    assert sorted(map(tuple, beams)) == [(0, 1)]


def test_knn_skips_existing():
    pts = [[0, 0, 0], [1, 0, 0], [2, 0, 0]]
    beams = knn_beams(pts, k=1, existing={frozenset((0, 1))})
    assert (0, 1) not in [tuple(b) for b in beams]
    assert (1, 2) in [tuple(b) for b in beams]


def test_knn_dedupes():
    # square: both corners pick each other - no duplicates
    pts = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]]
    beams = knn_beams(pts, k=1)
    assert len(beams) == len(set(map(tuple, beams)))


def test_ring():
    beams = ring_beams([[0, 1, 2, 3]])
    assert sorted(map(tuple, beams)) == [(0, 1), (0, 3), (1, 2), (2, 3)]


def test_ring_diagonals():
    beams = ring_beams([[0, 1, 2, 3]], diagonals=True)
    assert len(beams) == 6


def test_between_layers():
    beams = between_layers([[0, 1], [2, 3]])
    assert beams == [[0, 2], [1, 3]]
