"""BeamNG cached-Collada (.cdae) v31 reader.

Format documented at
https://documentation.beamng.com/modding/file_formats/cdae/ :
u32 version word, u32 header size, msgpack header dict, then the body
(msgpack stream, optionally zstd-compressed) holding TSShape data.

Only standard/skin meshes are converted to geometry; decal/sorted/null
meshes are parsed structurally (to keep the stream aligned) but skipped.
"""

from __future__ import annotations

import struct

import msgpack

from .geometry import Mesh

_SUPPORTED_VERSION = 31

_PRIM_TYPE_MASK = 0b11 << 30
_PRIM_TYPE_TRIANGLES = 0 << 30
_PRIM_TYPE_STRIP = 1 << 30
_PRIM_TYPE_FAN = 2 << 30
_PRIM_NO_MATERIAL = 1 << 28
_PRIM_MATERIAL_MASK = (~(_PRIM_TYPE_MASK | (1 << 29) | _PRIM_NO_MATERIAL)
                       & 0xFFFFFFFF)

_MESH_STANDARD = 0
_MESH_SKIN = 1
_MESH_NULL = 4


class CdaeError(Exception):
    pass


class _Cursor:
    def __init__(self, unpacker):
        self._u = unpacker

    def obj(self):
        try:
            return next(self._u)
        except StopIteration as e:
            raise CdaeError("truncated .cdae body") from e


def _pack_vector(cur: _Cursor):
    length = cur.obj()
    elem_size = cur.obj()
    data = cur.obj()
    if not isinstance(length, int) or not isinstance(elem_size, int) \
            or length < 0 or elem_size < 0:
        raise CdaeError("malformed pack_vector header")
    if not isinstance(data, (bytes, bytearray)):
        raise CdaeError("malformed pack_vector payload")
    nbytes = length * elem_size
    if len(data) < nbytes:
        raise CdaeError("pack_vector payload shorter than declared")
    return length, elem_size, bytes(data[:nbytes])


def _floats(data: bytes, count: int):
    return list(struct.unpack(f"<{count}f", data[:count * 4]))


def _vec3s(data: bytes):
    n = len(data) // 12
    fl = _floats(data, n * 3)
    return [fl[i * 3:i * 3 + 3] for i in range(n)]


def _vec2s(data: bytes):
    n = len(data) // 8
    fl = _floats(data, n * 2)
    return [fl[i * 2:i * 2 + 2] for i in range(n)]


def _ints(data: bytes):
    n = len(data) // 4
    return list(struct.unpack(f"<{n}i", data[:n * 4]))


_SHAPE_VECTOR_COUNT = 19


def _read_mesh(cur: _Cursor):
    """Returns dict of mesh data or None (null/decal/sorted mesh)."""
    mesh_type = cur.obj()
    if not isinstance(mesh_type, int):
        raise CdaeError("malformed mesh type")
    if mesh_type == _MESH_NULL:
        return None

    cur.obj()  # numFrames
    cur.obj()  # numMatFrames
    parent_mesh = cur.obj()
    cur.obj()  # bounds[6] - one array object
    cur.obj()  # center[3] - one array object
    cur.obj()  # radius float

    _lv, _sv, verts_raw = _pack_vector(cur)
    _ltv, _stv, tverts_raw = _pack_vector(cur)
    _pack_vector(cur)  # tverts2
    _pack_vector(cur)  # colors
    _ln, _sn, norms_raw = _pack_vector(cur)
    _pack_vector(cur)  # encodedNorms
    _lp, _sp, primitives_raw = _pack_vector(cur)
    _li, _si, indices_raw = _pack_vector(cur)
    _pack_vector(cur)  # tangents

    cur.obj()  # vertsPerFrame
    cur.obj()  # meshFlags

    if mesh_type == _MESH_SKIN:
        is_parent = isinstance(parent_mesh, int) and parent_mesh < 0
        if is_parent:
            _pack_vector(cur)  # initialVerts
            _pack_vector(cur)  # initialNorms
        _pack_vector(cur)  # initialTransforms
        if is_parent:
            for _ in range(4):  # vertexIndex/boneIndex/weight/nodeIndex
                _pack_vector(cur)

    if mesh_type not in (_MESH_STANDARD, _MESH_SKIN):
        return None

    prims = []
    for i in range(len(primitives_raw) // 12):
        start, count, mat_raw = struct.unpack_from(
            "<3i", primitives_raw, i * 12)
        prims.append((start, count, mat_raw))

    return {
        "verts": _vec3s(verts_raw),
        "norms": _vec3s(norms_raw),
        "uvs": _vec2s(tverts_raw),
        "prims": prims,
        "indices": _ints(indices_raw),
    }


def _primitive_triangles(prims, indices):
    """Decode TS primitives into (mat_index, [tri,...]) pairs."""
    out = []
    for start, count, mat_raw in prims:
        if count <= 0:
            continue
        prim_type = mat_raw & _PRIM_TYPE_MASK
        no_mat = bool(mat_raw & _PRIM_NO_MATERIAL)
        mat = -1 if no_mat else (mat_raw & _PRIM_MATERIAL_MASK)
        seg = indices[start:start + count]
        tris = []
        if prim_type == _PRIM_TYPE_TRIANGLES:
            for t in range(len(seg) // 3):
                tris.append([seg[t * 3], seg[t * 3 + 1], seg[t * 3 + 2]])
        elif prim_type == _PRIM_TYPE_STRIP:
            for t in range(len(seg) - 2):
                if t % 2 == 0:
                    tris.append([seg[t], seg[t + 1], seg[t + 2]])
                else:
                    tris.append([seg[t + 1], seg[t], seg[t + 2]])
        elif prim_type == _PRIM_TYPE_FAN:
            for t in range(1, len(seg) - 1):
                tris.append([seg[0], seg[t], seg[t + 1]])
        out.append((mat, tris))
    return out


def _read_materials(cur: _Cursor):
    try:
        count = cur.obj()
    except CdaeError:
        return []
    if not isinstance(count, int) or count < 0 or count > 100000:
        return []
    mats = []
    for _ in range(count):
        try:
            name = cur.obj()
            for _ in range(6):  # flags, reflectance, bump, detail, x2
                cur.obj()
            mats.append(name.decode("utf-8", "replace")
                        if isinstance(name, bytes) else str(name))
        except CdaeError:
            break
    return mats


def cdae_load(path: str) -> list[Mesh]:
    data = open(path, "rb").read()
    if len(data) < 8:
        raise CdaeError("file too small")
    version, header_size = struct.unpack_from("<Ii", data, 0)
    if (version & 0xFF) != _SUPPORTED_VERSION:
        raise CdaeError(
            f"unsupported .cdae version {version & 0xFF} (need v31)")

    header = msgpack.unpackb(data[8:8 + header_size], raw=False)
    body_raw = data[8 + header_size:]
    if header.get("compression"):
        import zstandard
        body = zstandard.ZstdDecompressor().decompress(
            body_raw, max_output_size=max(len(body_raw) * 20, 1 << 24))
    else:
        body = body_raw

    unpacker = msgpack.Unpacker(raw=True, max_buffer_size=len(body) + 16)
    unpacker.feed(body)
    cur = _Cursor(unpacker)

    # smallestVisibleSize/DL, radius, tubeRadius, center[3], bounds[6]:
    # center and bounds are single array objects in the msgpack stream
    for _ in range(2 + 2 + 1 + 1):
        cur.obj()
    vectors = [_pack_vector(cur) for _ in range(_SHAPE_VECTOR_COUNT)]
    # vectors[1] is the object table: 24 bytes per record
    # <nameIndex, numMeshes, startMeshIndex, nodeIndex, nextSibling, firstDecal>
    obj_records = []
    _lv, _sv, objs_raw = vectors[1]
    for i in range(len(objs_raw) // 24):
        obj_records.append(struct.unpack_from("<6i", objs_raw, i * 24))

    name_count = cur.obj()
    names = []
    for _ in range(name_count):
        n = cur.obj()
        names.append(n.decode("utf-8", "replace")
                     if isinstance(n, bytes) else str(n))

    total_meshes = cur.obj()
    meshes = [_read_mesh(cur) for _ in range(total_meshes)]

    # sequences: count then per-sequence fixed ints + TSIntegerSets;
    # skipped structurally - materials are read best-effort after
    materials = []
    try:
        num_seq = cur.obj()
        for _ in range(num_seq):
            for _ in range(14):
                cur.obj()
            cur.obj()  # toolBegin float
            for _ in range(6):  # TSIntegerSets
                cur.obj()
        materials = _read_materials(cur)
    except CdaeError:
        pass

    out = []
    for i, m in enumerate(meshes):
        if m is None or not m["verts"]:
            continue
        mname = f"mesh{i}"
        for name_idx, num_meshes, start_mesh, *_ in obj_records:
            if (num_meshes > 0 and 0 <= name_idx < len(names)
                    and start_mesh <= i < start_mesh + num_meshes):
                mname = names[name_idx]
                break
        mesh = Mesh(name=mname)
        mesh.points = m["verts"]
        mesh.normals = m["norms"]
        mesh.uvs = m["uvs"]
        mesh.materials = materials
        for mat, tris in _primitive_triangles(m["prims"], m["indices"]):
            mat_name = (materials[mat]
                        if 0 <= mat < len(materials) else "")
            for tri in tris:
                mesh.prims.append(tri)
                mesh.prim_shaders.append(mat_name)
        out.append(mesh)
    return out
