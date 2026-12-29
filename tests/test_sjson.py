import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core import sjson


def test_basic_json():
    assert sjson.loads('{"a": 1, "b": [1, 2, 3]}') == {"a": 1, "b": [1, 2, 3]}


def test_comments():
    text = """
    {
        // line comment
        /* block
           comment */
        "a": 1, // trailing
    }
    """
    assert sjson.loads(text) == {"a": 1}


def test_optional_commas_and_equals():
    text = """
    {
        "authors"="BeamNG"
        name:"Basic Front Brake Pads"
        "value" [150 3 16]
    }
    """
    assert sjson.loads(text) == {
        "authors": "BeamNG",
        "name": "Basic Front Brake Pads",
        "value": [150, 3, 16],
    }


def test_implicit_root_object():
    assert sjson.loads('"part" = {"a": 1}') == {"part": {"a": 1}}


def test_unquoted_keys():
    assert sjson.loads('{foo = 1, "bar": 2}') == {"foo": 1, "bar": 2}


def test_flt_max_and_infinity():
    data = sjson.loads('{"a": FLT_MAX, "b": -Infinity, "c": NaN}')
    assert data["a"] == math.inf
    assert data["b"] == -math.inf
    assert math.isnan(data["c"])


def test_trailing_commas():
    assert sjson.loads('{"a": [1, 2, 3,], "b": 4,}') == \
        {"a": [1, 2, 3], "b": 4}


def test_round_trip(tmp_path):
    src = {"vehicle": {
        "information": {"authors": "x", "name": "y"},
        "nodes": [["id", "posX", "posY", "posZ"],
                  ["n1", 0, 0, 0],
                  ["n2", 1, 0, 0]],
        "beams": [["id1", "id2"], ["n1", "n2"]],
    }}
    text = sjson.dumps(src)
    assert sjson.loads(text) == src
    p = tmp_path / "x.jbeam"
    sjson.dump(src, str(p))
    assert sjson.load(str(p)) == src


def test_single_quoted_strings():
    assert sjson.loads("{'a': 'b'}") == {"a": "b"}


def test_nested():
    data = sjson.loads('{"a":{"b":{"c":[1,{"d":2}]}}}')
    assert data["a"]["b"]["c"][1]["d"] == 2
