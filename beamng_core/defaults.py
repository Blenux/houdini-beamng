"""Stock-convention default properties for generated jbeam content.

Values sampled from shipping vehicles (covet / sunburst2 / bx body shells).
Applied to generated geometry so exports behave like real BeamNG parts:
deformation limits, collision materials, friction, drag.
"""

from __future__ import annotations

# section-level defaults every generated node gets unless already set
NODE_DEFAULTS = {
    "frictionCoef": 0.5,
    "nodeMaterial": "|NM_METAL",
    "collision": True,
    "selfCollision": True,
}

# modern body-shell convention (sunburst2/bx): |NORMAL beams with bound
# range 1 + deformLimitExpansion, precompression 1
BEAM_DEFAULTS = {
    "beamType": "|NORMAL",
    "beamPrecompression": 1,
    "beamLongBound": 1,
    "beamShortBound": 1,
    "deformLimitExpansion": 1.1,
    "beamSpring": 900000,     # corpus median across 625k beams
    "beamDamp": 100,
    "beamDeform": 12000,
    "beamStrength": 60000,
}

TRIANGLE_DEFAULTS = {
    "groundModel": "metal",
    "dragCoef": 10,   # body shells resolve to 10-17 per-tri
}


def apply_defaults(attrs: dict[str, list], count: int,
                   defaults: dict) -> None:
    """Fill missing attr columns on generated geometry in-place.

    ``attrs`` maps column name -> per-element values. Columns absent or
    entirely unset get the default value; user-painted values win.
    """
    for key, val in defaults.items():
        vals = attrs.get(key)
        if vals is None or len(vals) < count or all(
                v in (None, 0, 0.0, "") for v in vals):
            attrs[key] = [val] * count


def distribute_mass(node_count: int, total_mass: float) -> list[float]:
    """Even mass split across nodes — bx_body uses exactly this pattern
    (uniform nodeWeight column)."""
    if node_count <= 0:
        return []
    return [total_mass / node_count] * node_count


def inject_section_defaults(table: list, defaults: dict) -> list:
    """Prepend stock-convention option dicts after the header row for
    every default key the table neither carries as a column nor already
    sets in a dict row. Row values and existing dicts always win."""
    if len(table) < 1 or not isinstance(table[0], list):
        return table
    header_cols = {str(c).rstrip(":") for c in table[0]}
    dict_keys = set()
    for r in table[1:]:
        if isinstance(r, dict):
            dict_keys.update(str(k).rstrip(":") for k in r)
        elif isinstance(r, list):
            break
    missing = {k: v for k, v in defaults.items()
               if k not in header_cols and k not in dict_keys}
    if not missing:
        return table
    return [table[0], dict(missing)] + table[1:]
