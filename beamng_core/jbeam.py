"""jbeam <-> JbeamGeo conversion.

A jbeam file is ``{"partName": {section: value, ...}}``. Sections map to
geometry like this:

- ``nodes``      -> named points (name + posX/Y/Z + extra columns as attrs)
- ``beams``      -> 2-node edges (id1/id2 resolved to point indices)
- ``triangles``  -> 3-node faces
- ``quads``      -> 4-node faces

Table sections in jbeam use a header row followed by data rows; dict rows
inside the table set persistent options for subsequent rows (stateful
options), and dicts *inside* a data row are per-row overrides. Both are
expanded into per-element attribute dicts here.

Unknown sections are preserved verbatim in ``sections`` so round-tripping
a real vehicle file does not lose data.
"""

from __future__ import annotations

import math
import re

from .geometry import JbeamGeo
from . import sjson

GEOMETRY_SECTIONS = ("nodes", "beams", "triangles", "quads")
# columns that mean "the element identity", not a property
_NODE_ID_COLS = ("id", "posX", "posY", "posZ")
_ELEM_ID_COLS = ("id1", "id2", "id3", "id4")


# zero values in these columns are degenerate (a beam with literally no
# stiffness/damping), so an all-zero column means "never authored" and is
# dropped rather than overriding BeamNG defaults with zeros
_ZERO_DEGENERATE_COLS = frozenset((
    "beamSpring", "beamDamp", "beamDeform", "beamStrength",
    "beamLimitSpring", "beamLimitDamp", "beamPrecompression",
))


def _column_all_zero(key: str, vals: list) -> bool:
    if key not in _ZERO_DEGENERATE_COLS:
        return False
    return all(v is None or (isinstance(v, (int, float)) and v == 0)
               for v in vals)


def _expand_table(rows: list) -> tuple[list[str], list[dict]]:
    """Expand a jbeam table into (header, [{col: val, ...}, ...]).

    Dict rows update the persistent option state; dicts inside data rows
    apply to that row only.
    """
    header = None
    state: dict = {}
    out: list[dict] = []
    for row in rows:
        if isinstance(row, dict):
            state.update({str(k).rstrip(":"): v for k, v in row.items()})
            continue
        if not isinstance(row, list):
            continue
        if header is None:
            header = [str(c).rstrip(":") for c in row]
            continue
        rec = dict(state)
        for k, v in zip(header, row):
            rec[k] = v
        for extra in row:
            if isinstance(extra, dict):
                rec.update({str(k).rstrip(":"): v
                            for k, v in extra.items()})
        out.append(rec)
    return header or [], out


def _eval_expr(v, ctx: dict):
    """Evaluate a BeamNG ``$=`` expression or ``$var`` reference."""
    if isinstance(v, str) and v.startswith("$="):
        names = {}
        expr = re.sub(r"\$([A-Za-z_]\w*)",
                      lambda m: f"__v_{m.group(1)}", v[2:])
        for k, val in ctx.items():
            names[f"__v_{k}"] = val
        try:
            return eval(expr, {"__builtins__": {}}, names)  # noqa: S307
        except Exception:
            return v
    if isinstance(v, str) and v.startswith("$") and v[1:] in ctx:
        return ctx[v[1:]]
    return v


def _num(v, ctx: dict) -> float:
    v = _eval_expr(v, ctx)
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _build_table(header: list[str], records: list[dict],
                 persistent_keys: set[str]) -> list:
    """Inverse of _expand_table: emits header row + data rows, hoisting
    values that are identical across all records into a leading option
    dict so the output stays compact and idiomatic."""
    rows = [list(header)]
    if not records:
        return rows
    common = {}
    data_keys = set(header)
    for key in persistent_keys - data_keys:
        vals = {r.get(key) for r in records if key in r}
        if len(vals) == 1 and len(vals | {None}) > 0:
            common[key] = next(iter(vals))
    if common:
        rows.append(dict(common))
    for r in records:
        rows.append([r.get(k) for k in header])
    return rows


class JbeamPart:
    def __init__(self, name: str, sections: dict):
        self.name = name
        self.sections = sections  # raw, unparsed non-geometry sections live here

    # ---------- import ----------

    def _var_ctx(self) -> dict:
        """Evaluate the ``variables`` table; each row is name/$=expr and may
        reference earlier variables."""
        ctx: dict = {}
        _, recs = _expand_table(self.sections.get("variables") or [])
        for r in recs:
            name = r.get("name")
            if name is None:
                continue
            ctx[name.lstrip("$")] = _eval_expr(r.get("value"), ctx)
        return ctx

    def to_geo(self) -> JbeamGeo:
        geo = JbeamGeo()
        ctx = self._var_ctx()
        nodes_tbl = self.sections.get("nodes") or []
        _, records = _expand_table(nodes_tbl)
        extra_cols = []
        for r in records:
            name = r.get("id")
            geo.node_names.append(name)
            geo.points.append([
                _num(r.get("posX"), ctx),
                _num(r.get("posY"), ctx),
                _num(r.get("posZ"), ctx),
            ])
            for k, v in r.items():
                if k not in _NODE_ID_COLS:
                    if k not in extra_cols:
                        extra_cols.append(k)
                    geo.node_attrs.setdefault(k, []).append(v)
        for section, dest, attr_dest, min_len in (
            ("beams", geo.beams, geo.beam_attrs, 2),
            ("triangles", geo.tris, geo.tri_attrs, 3),
            ("quads", geo.tris, geo.tri_attrs, 4),
        ):
            _, recs = _expand_table(self.sections.get(section) or [])
            id_cols = _ELEM_ID_COLS[:min_len]
            for r in recs:
                idx = []
                ok = True
                for c in id_cols:
                    nm = r.get(c)
                    if nm is None:
                        ok = False
                        break
                    try:
                        idx.append(geo.node_index(nm))
                    except KeyError:
                        ok = False
                        break
                if not ok:
                    continue
                dest.append(idx)
                for k, v in r.items():
                    if k not in id_cols:
                        attr_dest.setdefault(k, []).append(v)
        return geo

    # ---------- export ----------

    @staticmethod
    def _scalar_attrs(attrs: dict[str, list], count: int) -> list[dict]:
        """Per-element dicts: attrs[k][i], with missing entries = absent."""
        out = []
        for i in range(count):
            rec = {}
            for k, vals in attrs.items():
                if i < len(vals):
                    rec[k] = vals[i]
            out.append(rec)
        return out

    @classmethod
    def from_geo(cls, name: str, geo: JbeamGeo,
                 base_sections: dict | None = None) -> "JbeamPart":
        sections = dict(base_sections or {})

        node_header = ["id", "posX", "posY", "posZ"]
        extra_node_cols = [k for k in geo.node_attrs
                           if k not in node_header]
        node_header += sorted(extra_node_cols)
        node_recs = []
        for i, nm in enumerate(geo.node_names):
            rec = {"id": nm,
                   "posX": geo.points[i][0],
                   "posY": geo.points[i][1],
                   "posZ": geo.points[i][2]}
            for k, vals in geo.node_attrs.items():
                if i < len(vals):
                    rec[k] = vals[i]
            node_recs.append(rec)
        sections["nodes"] = _build_table(
            node_header, node_recs, set(extra_node_cols))

        def elem_table(id_cols, elems, attrs):
            attrs = {k: v for k, v in attrs.items()
                     if not _column_all_zero(k, v)}
            recs = cls._scalar_attrs(attrs, len(elems))
            for r, idx in zip(recs, elems):
                for c, ni in zip(id_cols, idx):
                    r[c + ":"] = geo.node_names[ni]
            # BeamNG requires the colon suffix on node-reference columns
            # (id1:, id2:, ...) to resolve them to node ids.
            header = [c + ":" for c in id_cols] + sorted(
                k for k in attrs if k not in id_cols)
            return _build_table(header, recs, set(attrs))

        if geo.beams:
            sections["beams"] = elem_table(
                ["id1", "id2"], geo.beams, geo.beam_attrs)
        tris = [t for t in geo.tris if len(t) == 3]
        quads = [t for t in geo.tris if len(t) == 4]
        if tris:
            sections["triangles"] = elem_table(
                ["id1", "id2", "id3"], tris, geo.tri_attrs)
        if quads:
            sections["quads"] = elem_table(
                ["id1", "id2", "id3", "id4"], quads, geo.tri_attrs)

        # generated geometry gets stock-convention section defaults for
        # anything not explicitly authored (dict rows, the stock idiom)
        from .defaults import (NODE_DEFAULTS, BEAM_DEFAULTS,
                               TRIANGLE_DEFAULTS, inject_section_defaults)
        sections["nodes"] = inject_section_defaults(
            sections["nodes"], NODE_DEFAULTS)
        if "beams" in sections:
            sections["beams"] = inject_section_defaults(
                sections["beams"], BEAM_DEFAULTS)
        if "triangles" in sections:
            sections["triangles"] = inject_section_defaults(
                sections["triangles"], TRIANGLE_DEFAULTS)
        return cls(name, sections)


class JbeamFile:
    """A whole .jbeam file: an ordered dict of part name -> JbeamPart."""

    def __init__(self, parts: dict[str, JbeamPart] | None = None):
        self.parts = parts or {}

    @classmethod
    def load(cls, path: str) -> "JbeamFile":
        return cls.from_data(sjson.load(path))

    @classmethod
    def loads(cls, text: str) -> "JbeamFile":
        return cls.from_data(sjson.loads(text))

    @classmethod
    def from_data(cls, data: dict) -> "JbeamFile":
        parts = {name: JbeamPart(name, sec) for name, sec in data.items()
                 if isinstance(sec, dict)}
        return cls(parts)

    def to_data(self) -> dict:
        return {name: p.sections for name, p in self.parts.items()}

    def dumps(self) -> str:
        return sjson.dumps(self.to_data())

    def dump(self, path: str) -> None:
        sjson.dump(self.to_data(), path)
