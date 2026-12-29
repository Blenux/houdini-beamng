"""Render a JbeamGeo skeleton to PNG (top + side views) for quick visual
checks without launching Houdini. Requires Pillow."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw

from beamng_core.jbeam import JbeamFile

W, H = 900, 600
MARGIN = 40


def _project(points, ax0, ax1):
    xs = [p[ax0] for p in points]
    ys = [p[ax1] for p in points]
    lo_x, hi_x = min(xs), max(xs)
    lo_y, hi_y = min(ys), max(ys)
    span_x = max(hi_x - lo_x, 1e-6)
    span_y = max(hi_y - lo_y, 1e-6)
    scale = min((W - 2 * MARGIN) / span_x, (H - 2 * MARGIN) / span_y)
    return [
        (MARGIN + (x - lo_x) * scale, H - MARGIN - (y - lo_y) * scale)
        for x, y in zip(xs, ys)
    ]


def _draw(draw, jg, ax0, ax1, ox):
    px = _project(jg.points, ax0, ax1)
    for a, b in jg.beams:
        draw.line([px[a], px[b]], fill=(80, 140, 220), width=1)
    for tri in jg.tris:
        pts = [px[i] for i in tri] + [px[tri[0]]]
        draw.line(pts, fill=(60, 180, 120), width=1)
    for x, y in px:
        draw.ellipse([x - 2 + ox, y - 2, x + 2 + ox, y + 2],
                     fill=(230, 80, 60))


def render(jg, out_path: str, label: str = "") -> None:
    img = Image.new("RGB", (W * 2, H), (22, 22, 26))
    d = ImageDraw.Draw(img)
    _draw(d, jg, 0, 2, 0)        # top view (x/z)
    right = Image.new("RGB", (W, H), (22, 22, 26))
    _draw(ImageDraw.Draw(right), jg, 1, 2, 0)  # side view (y/z)
    img.paste(right, (W, 0))
    d.text((MARGIN, 10), f"{label} - top view (x/z)", fill=(200, 200, 200))
    d.text((W + MARGIN, 10), "side view (y/z)", fill=(200, 200, 200))
    img.save(out_path)


if __name__ == "__main__":
    src = sys.argv[1]
    part = sys.argv[2] if len(sys.argv) > 2 else None
    out = sys.argv[3] if len(sys.argv) > 3 else "jbeam_render.png"
    jf = JbeamFile.load(src)
    for name, p in jf.parts.items():
        if part and name != part:
            continue
        jg = p.to_geo()
        print(f"{name}: {len(jg.node_names)} nodes, "
              f"{len(jg.beams)} beams, {len(jg.tris)} faces")
        render(jg, out if part else out.replace(".png", f"_{name}.png"),
               label=name)
