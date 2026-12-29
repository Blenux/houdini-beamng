import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core.coords import bng_to_hou, hou_to_bng


def test_bng_to_hou_axes():
    # +X left stays +X (Houdini character-left is +X too)
    assert bng_to_hou([1, 0, 0]) == [1, 0, 0]
    # +Z up -> +Y up
    assert bng_to_hou([0, 0, 1]) == [0, 1, 0]
    # BeamNG forward -Y -> Houdini forward +Z
    assert bng_to_hou([0, -1, 0]) == [0, 0, 1]


def test_roundtrip():
    p = [0.5, -2.0, 0.7]
    assert hou_to_bng(bng_to_hou(p)) == p
    q = [1.0, 0.3, -4.0]
    assert bng_to_hou(hou_to_bng(q)) == q
