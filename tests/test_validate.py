import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core.geometry import JbeamGeo
from beamng_core.validate import validate_jgeo


def good_geo():
    jg = JbeamGeo()
    jg.node_names = ["a", "b", "c"]
    jg.points = [[0, 0, 0], [1, 0, 0], [0, 1, 0]]
    jg.beams = [[0, 1], [1, 2], [0, 2]]
    jg.node_attrs["nodeWeight"] = [10.0, 10.0, 10.0]
    return jg


def test_clean_passes():
    issues = validate_jgeo(good_geo())
    assert not [i for i in issues if i.severity == "error"]


def test_dup_node_name():
    jg = good_geo()
    jg.node_names[1] = "a"
    codes = {i.code for i in validate_jgeo(jg)}
    assert "dup-node-name" in codes


def test_beam_self_loop():
    jg = good_geo()
    jg.beams.append([1, 1])
    codes = {i.code for i in validate_jgeo(jg)}
    assert "beam-self-loop" in codes


def test_dup_beam():
    jg = good_geo()
    jg.beams.append([0, 1])
    codes = {i.code for i in validate_jgeo(jg)}
    assert "dup-beam" in codes


def test_beam_out_of_range():
    jg = good_geo()
    jg.beams.append([0, 99])
    codes = {i.code for i in validate_jgeo(jg)}
    assert "beam-ref-range" in codes


def test_orphan_node():
    jg = good_geo()
    jg.node_names.append("orphan")
    jg.points.append([5, 5, 5])
    codes = {i.code for i in validate_jgeo(jg)}
    assert "orphan-node" in codes


def test_zero_length_beam():
    jg = good_geo()
    jg.points[1] = list(jg.points[0])
    codes = {i.code for i in validate_jgeo(jg)}
    assert "beam-zero-length" in codes


def test_degenerate_tri():
    jg = good_geo()
    jg.tris = [[0, 1, 1]]
    codes = {i.code for i in validate_jgeo(jg)}
    assert "tri-repeated-index" in codes


def test_missing_refnodes():
    jg = good_geo()
    codes = {i.code for i in validate_jgeo(jg, part_sections={"slotType": "main"})}
    assert "no-refnodes" in codes


def test_refnodes_present():
    jg = good_geo()
    sections = {"refNodes": [["ref:", "back:", "left:", "up:"],
                         ["a", "b", "c", "a"]]}
    codes = {i.code for i in validate_jgeo(jg, part_sections=sections)}
    assert "no-refnodes" not in codes
