import sys
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from beamng_core import dae
from beamng_core.geometry import Mesh

MINIMAL_DAE = """<?xml version="1.0"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
  <library_geometries>
    <geometry id="cube-lib" name="cube">
      <mesh>
        <source id="cube-pos">
          <float_array id="cube-pos-arr" count="9">0 0 0  1 0 0  0 1 0</float_array>
          <technique_common>
            <accessor source="#cube-pos-arr" count="3" stride="3">
              <param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/>
            </accessor>
          </technique_common>
        </source>
        <vertices id="cube-verts">
          <input semantic="POSITION" source="#cube-pos"/>
        </vertices>
        <triangles count="1" material="matA">
          <input semantic="VERTEX" source="#cube-verts" offset="0"/>
          <p>0 1 2</p>
        </triangles>
      </mesh>
    </geometry>
  </library_geometries>
  <library_visual_scenes>
    <visual_scene id="Scene">
      <node id="cube_node" name="cube">
        <translate>10 0 0</translate>
        <instance_geometry url="#cube-lib"/>
      </node>
    </visual_scene>
  </library_visual_scenes>
  <scene><instance_visual_scene url="#Scene"/></scene>
</COLLADA>
"""


def test_import_positions_and_transform():
    meshes = dae.loads(ET.fromstring(MINIMAL_DAE))
    assert len(meshes) == 1
    m = meshes[0]
    assert m.name == "cube"
    assert m.prims == [[0, 1, 2]]
    assert m.prim_shaders == ["matA"]
    # node translate applied
    assert m.points[1] == [11.0, 0.0, 0.0]


def test_export_produces_parseable_dae(tmp_path):
    mesh = Mesh(
        name="tri",
        points=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
        normals=[[0, 0, 1]] * 3,
        uvs=[[0, 0], [1, 0], [0, 1]],
        prims=[[0, 1, 2]],
        prim_shaders=["bodymat"],
        materials=["bodymat"],
    )
    text = dae.dumps([mesh])
    back = dae.loads(ET.fromstring(text))
    assert len(back) == 1
    m = back[0]
    assert sorted(m.points) == sorted(mesh.points)
    assert m.prims == [[0, 1, 2]]
    assert m.normals and abs(m.normals[0][2] - 1.0) < 1e-9
    assert len(m.uvs) == 3
    p = tmp_path / "tri.dae"
    dae.dump([mesh], str(p))
    assert dae.load(str(p))[0].prims == [[0, 1, 2]]


def test_polylist_import():
    dae_text = MINIMAL_DAE.replace(
        """<triangles count="1" material="matA">
          <input semantic="VERTEX" source="#cube-verts" offset="0"/>
          <p>0 1 2</p>
        </triangles>""",
        """<polylist count="1" material="matA">
          <input semantic="VERTEX" source="#cube-verts" offset="0"/>
          <vcount>3</vcount>
          <p>0 1 2</p>
        </polylist>""")
    m = dae.loads(ET.fromstring(dae_text))[0]
    assert m.prims == [[0, 1, 2]]
