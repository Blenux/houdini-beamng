import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core.jbeam import JbeamFile, JbeamPart
from beamng_core.geometry import JbeamGeo

SAMPLE = """
{
    "testpart": {
        "information": {
            "authors": "tester",
            "name": "Test Part"
        },
        "refNodes": [
            ["ref:", "back:", "left:", "up:"]
            ["n1", "n2", "n3", "n1"]
        ],
        "nodes": [
            ["id", "posX", "posY", "posZ"],
            {"nodeWeight": 10},
            ["n1", 0, 0, 0],
            ["n2", 1, 0, 0, {"nodeWeight": 20}],
            ["n3", 1, 1, 0]
        ],
        "beams": [
            ["id1", "id2"],
            {"beamSpring": 100, "beamDamp": 5},
            ["n1", "n2"],
            ["n2", "n3"],
            ["n1", "n3", {"beamDeform": 50}]
        ],
        "triangles": [
            ["id1", "id2", "id3"],
            ["n1", "n2", "n3"]
        ]
    }
}
"""


def test_load_parts():
    jf = JbeamFile.loads(SAMPLE)
    assert list(jf.parts) == ["testpart"]
    assert jf.parts["testpart"].sections["information"]["name"] == \
        "Test Part"


def test_nodes_to_geo():
    jg = JbeamFile.loads(SAMPLE).parts["testpart"].to_geo()
    assert jg.node_names == ["n1", "n2", "n3"]
    assert jg.points[1] == [1.0, 0.0, 0.0]
    # stateful option row applied to n1 and n3; row override on n2
    assert jg.node_attrs["nodeWeight"] == [10, 20, 10]


def test_beams_and_tris_to_geo():
    jg = JbeamFile.loads(SAMPLE).parts["testpart"].to_geo()
    assert jg.beams == [[0, 1], [1, 2], [0, 2]]
    assert jg.tris == [[0, 1, 2]]
    assert jg.beam_attrs["beamSpring"] == [100, 100, 100]
    assert jg.beam_attrs["beamDeform"] == [50]


def test_geo_roundtrip():
    jg = JbeamFile.loads(SAMPLE).parts["testpart"].to_geo()
    part = JbeamPart.from_geo("testpart", jg,
                              {"information": {"name": "Test Part"}})
    jg2 = part.to_geo()
    assert jg2.node_names == jg.node_names
    assert jg2.points == jg.points
    assert jg2.beams == jg.beams
    assert jg2.tris == jg.tris
    assert jg2.node_attrs["nodeWeight"] == jg.node_attrs["nodeWeight"]


def test_file_roundtrip(tmp_path):
    jf = JbeamFile.loads(SAMPLE)
    out = tmp_path / "out.jbeam"
    jf.dump(str(out))
    jf2 = JbeamFile.load(str(out))
    assert jf2.parts["testpart"].sections["refNodes"] == \
        jf.parts["testpart"].sections["refNodes"]


def test_quads():
    jg = JbeamGeo()
    jg.node_names = ["a", "b", "c", "d"]
    jg.points = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]
    jg.tris = [[0, 1, 2, 3]]
    part = JbeamPart.from_geo("q", jg)
    assert "quads" in part.sections
    jg2 = part.to_geo()
    assert jg2.tris == [[0, 1, 2, 3]]


def test_export_id_cols_have_colons():
    """BeamNG resolves node references only when the header cell carries
    the colon suffix (id1:/id2:) — regression test for spawn failure."""
    geo = JbeamGeo(node_names=["a", "b"], points=[(0, 0, 0), (1, 0, 0)],
                   beams=[[0, 1]])
    part = JbeamPart.from_geo("t", geo)
    assert part.sections["beams"][0] == ["id1:", "id2:"]
    tri_geo = JbeamGeo(node_names=["a", "b", "c"],
                       points=[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
                       tris=[[0, 1, 2]])
    part = JbeamPart.from_geo("t", tri_geo)
    assert part.sections["triangles"][0] == ["id1:", "id2:", "id3:"]


def test_export_drops_degenerate_zero_columns():
    """All-zero beamSpring/beamDamp columns are dropped rather than
    overriding BeamNG defaults with literal zeros."""
    geo = JbeamGeo(node_names=["a", "b"], points=[(0, 0, 0), (1, 0, 0)],
                   beams=[[0, 1]],
                   beam_attrs={"beamSpring": [0.0], "beamDamp": [0.0],
                               "beamDeform": [8000.0]})
    part = JbeamPart.from_geo("t", geo)
    assert "beamSpring" not in part.sections["beams"][0]
    assert "beamDamp" not in part.sections["beams"][0]
    assert "beamDeform" in part.sections["beams"][0]


def test_export_keeps_meaningful_zero_columns():
    """dragCoef 0 is meaningful (no aero) and must survive export."""
    geo = JbeamGeo(node_names=["a", "b", "c"],
                   points=[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
                   tris=[[0, 1, 2]], tri_attrs={"dragCoef": [0]})
    part = JbeamPart.from_geo("t", geo)
    assert "dragCoef" in part.sections["triangles"][0]


def test_export_injects_stock_section_defaults():
    """Generated geometry gets stock-convention dict rows for unset
    section properties; authored columns win over injection."""
    geo = JbeamGeo(node_names=["a", "b"], points=[(0, 0, 0), (1, 0, 0)],
                   beams=[[0, 1]],
                   beam_attrs={"beamSpring": [900000.0]})
    part = JbeamPart.from_geo("t", geo)
    dicts = [r for r in part.sections["beams"][1:] if isinstance(r, dict)]
    assert any(d.get("beamType") == "|NORMAL" for d in dicts)
    assert any(d.get("beamPrecompression") == 1 for d in dicts)
    assert "beamSpring" in part.sections["beams"][0]
    nd = [r for r in part.sections["nodes"][1:] if isinstance(r, dict)]
    assert any(d.get("nodeMaterial") == "|NM_METAL" for d in nd)
    td = [r for r in part.sections["triangles"][1:] if isinstance(r, dict)] \
        if "triangles" in part.sections else []
