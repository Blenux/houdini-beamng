"""JBeam validation - catches broken structures before export.

Pure python over JbeamGeo (post-expansion geometry view), so it is
unit-testable without hou. Rules are informed by the game's own
stage2.lua processing and the beamng_jbeam_reference spec.

Severity: "error" (broken - game will reject or misbehave),
"warning" (suspicious - probably unintended).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geometry import JbeamGeo


@dataclass
class Issue:
    severity: str  # "error" | "warning"
    code: str
    message: str

    def __str__(self):
        return f"[{self.severity}] {self.code}: {self.message}"


def _dist(a, b):
    return math.dist(a, b)


def validate_jgeo(jg: JbeamGeo, part_sections: dict | None = None
                  ) -> list[Issue]:
    """Validate a jbeam geometry view. ``part_sections`` (optional) is
    the raw sections dict of the source part, enabling refNodes and
    other section-level checks."""
    issues: list[Issue] = []

    # duplicate node names
    seen: dict[str, int] = {}
    for n in jg.node_names:
        seen[n] = seen.get(n, 0) + 1
    for n, c in seen.items():
        if c > 1:
            issues.append(Issue("error", "dup-node-name",
                                f"node {n!r} defined {c} times"))

    n_pts = len(jg.points)
    used: set[int] = set()

    # beams: range, self-loop, degenerate length, duplicates
    pairs: dict[frozenset, int] = {}
    lengths = []
    for i, (a, b) in enumerate(jg.beams):
        for vi in (a, b):
            if vi < 0 or vi >= n_pts:
                issues.append(Issue("error", "beam-ref-range",
                                    f"beam {i} references node index {vi} "
                                    f"but only {n_pts} nodes exist"))
                continue
            used.add(vi)
        if a == b:
            issues.append(Issue("error", "beam-self-loop",
                                f"beam {i} connects node {a} to itself"))
        elif 0 <= a < n_pts and 0 <= b < n_pts:
            d = _dist(jg.points[a], jg.points[b])
            lengths.append(d)
            if d < 1e-6:
                issues.append(Issue("warning", "beam-zero-length",
                                    f"beam {i} has zero length "
                                    f"({jg.node_names[a]!r}/{jg.node_names[b]!r})"))
        pair = frozenset((a, b))
        pairs[pair] = pairs.get(pair, 0) + 1
    for pair, c in pairs.items():
        if c > 1:
            a, b = sorted(pair)
            issues.append(Issue("warning", "dup-beam",
                                f"{c} beams connect "
                                f"{jg.node_names[a]!r}<->{jg.node_names[b]!r}"))

    if lengths:
        avg = sum(lengths) / len(lengths)
        for i, (a, b) in enumerate(jg.beams):
            if 0 <= a < n_pts and 0 <= b < n_pts and a != b:
                d = _dist(jg.points[a], jg.points[b])
                if d > avg * 5:
                    issues.append(Issue(
                        "warning", "beam-long",
                        f"beam {i} ({jg.node_names[a]!r}<->"
                        f"{jg.node_names[b]!r}) is {d:.2f}m - "
                        f"5x the average {avg:.2f}m"))

    # tris/quads: index range, repeated indices, degenerate area
    for i, spec in enumerate(jg.tris):
        if len(set(spec)) != len(spec):
            issues.append(Issue("error", "tri-repeated-index",
                                f"face {i} repeats a node index"))
        for vi in spec:
            if vi < 0 or vi >= n_pts:
                issues.append(Issue("error", "tri-ref-range",
                                    f"face {i} references node index {vi} "
                                    f"but only {n_pts} nodes exist"))
            else:
                used.add(vi)
        if len(spec) >= 3 and len(set(spec)) == len(spec) and \
                all(0 <= vi < n_pts for vi in spec):
            p0, p1, p2 = (jg.points[spec[0]], jg.points[spec[1]],
                          jg.points[spec[2]])
            ux, uy, uz = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            vx, vy, vz = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            cx = uy * vz - uz * vy
            cy = uz * vx - ux * vz
            cz = ux * vy - uy * vx
            area2 = math.sqrt(cx * cx + cy * cy + cz * cz)
            if area2 < 1e-9:
                issues.append(Issue("warning", "tri-degenerate",
                                    f"face {i} has ~zero area"))

    # orphan nodes (in no beam and no face)
    for vi in sorted(set(range(n_pts)) - used):
        issues.append(Issue("warning", "orphan-node",
                            f"node {jg.node_names[vi]!r} is in no beam "
                            f"or face"))

    # nodeWeight coverage
    if "nodeWeight" not in jg.node_attrs:
        issues.append(Issue("warning", "no-nodeweight",
                            "no nodeWeight column - game applies defaults"))

    # refNodes (section-level, needs source part). Real format is a
    # 2-row table: header ["ref:", "back:", "left:", "up:", ...] then a
    # row of node names.
    if part_sections is not None:
        ref = part_sections.get("refNodes")
        # only main parts carry refNodes in stock content; child parts
        # inherit orientation through the slot hierarchy
        slot_type = ""
        info = part_sections.get("slotType")
        if isinstance(info, str):
            slot_type = info
        if not ref:
            if slot_type == "main":
                issues.append(Issue("error", "no-refnodes",
                                    "main part has no refNodes section - "
                                    "the game cannot orient it"))
        elif isinstance(ref, list):
            header = ref[0] if ref and isinstance(ref[0], list) else []
            keys = {str(k).rstrip(":") for k in header}
            if "ref" not in keys:
                issues.append(Issue("warning", "refnodes-incomplete",
                                    "refNodes header has no 'ref' column"))

    if not jg.beams and jg.points:
        issues.append(Issue("warning", "no-beams",
                            "part has nodes but no beams - it will fall "
                            "apart in game"))

    return issues
