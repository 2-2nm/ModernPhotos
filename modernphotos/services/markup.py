"""Markup strokes: data, geometry and drawing on a Pillow image. No Qt here.

Points are kept in pixels of the upright source photo, so strokes follow later crops, turns and straightening."""
from __future__ import annotations

import math
from dataclasses import dataclass

from PIL import Image, ImageColor, ImageDraw

HIGHLIGHT_ALPHA = 0.45
_OPS = {"cw": lambda x, y, w, h: (h - y, x), "ccw": lambda x, y, w, h: (y, w - x),
        "fh": lambda x, y, w, h: (w - x, y), "fv": lambda x, y, w, h: (x, h - y)}
_BACK = {"cw": "ccw", "ccw": "cw", "fh": "fh", "fv": "fv"}


@dataclass(frozen=True)
class Stroke:
    points: tuple[tuple[float, float], ...]
    color: str
    width: float  # source pixels
    highlight: bool = False
    shape: str = "free"  # free / line, optionally + "_arrow" (end) or "_double" (both ends)


def _turn(point, ops, size):
    (x, y), (w, h) = point, size
    for op in ops:
        x, y = _OPS[op](x, y, w, h)
        if op in ("cw", "ccw"):
            w, h = h, w
    return (x, y), (w, h)


def output_size(state, full):
    size = _turn((0, 0), state.ops, full)[1]
    return (state.crop[2], state.crop[3]) if state.crop else size


def to_output(point, state, full):
    (x, y), (w, h) = _turn(point, state.ops, full)
    left, top = state.crop[:2] if state.crop else (0.0, 0.0)
    c, s = math.cos(math.radians(state.angle)), math.sin(math.radians(state.angle))
    dx, dy = x - w / 2, y - h / 2
    return c * dx - s * dy - (left - w / 2), s * dx + c * dy - (top - h / 2)


def to_source(point, state, full):
    w, h = _turn((0, 0), state.ops, full)[1]
    left, top = state.crop[:2] if state.crop else (0.0, 0.0)
    c, s = math.cos(math.radians(state.angle)), math.sin(math.radians(state.angle))
    u, v = point[0] + left - w / 2, point[1] + top - h / 2
    turned = (w / 2 + c * u + s * v, h / 2 - s * u + c * v)
    return _turn(turned, [_BACK[op] for op in reversed(state.ops)], (w, h))[0]


def polylines(points, width, shape):
    """The stroke itself plus its arrow heads, as lists of points."""
    lines = [list(points)]
    ends = 2 if shape.endswith("_double") else 1 if shape.endswith("_arrow") else 0
    for path in (points, points[::-1])[:ends]:
        tip = path[-1]
        length = width * 4
        # aim from a point far enough back that a shaky hand does not twist the head
        tail = next((p for p in reversed(path) if math.dist(p, tip) >= length), path[0])
        if tail == tip:
            continue
        angle = math.atan2(tail[1] - tip[1], tail[0] - tip[0])
        a, b = ((tip[0] + length * math.cos(angle + d), tip[1] + length * math.sin(angle + d)) for d in (0.5, -0.5))
        lines.append([a, tip, b])
    return lines


def _distance(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def hit(stroke: Stroke, point, slack: float) -> bool:
    reach = stroke.width / 2 + slack
    return any(_distance(point, a, b) <= reach
               for line in polylines(stroke.points, stroke.width, stroke.shape)
               for a, b in zip(line, line[1:] or line))


def draw(image: Image.Image, strokes, state, full) -> Image.Image:
    """`image` (the edited picture, at any scale) with `strokes` on it. The input is not changed."""
    if not strokes:
        return image
    result = image.copy() if image.mode in ("RGB", "RGBA") else image.convert("RGB")
    scale = result.width / max(output_size(state, full)[0], 1.0)
    for stroke in strokes:
        width = max(1.0, stroke.width * scale)
        points = [tuple(v * scale for v in to_output(p, state, full)) for p in stroke.points]
        lines = polylines(points, width, stroke.shape)
        xs, ys = zip(*(p for line in lines for p in line))
        x0, y0 = max(0, int(min(xs) - width)), max(0, int(min(ys) - width))
        x1, y1 = min(result.width, int(max(xs) + width) + 1), min(result.height, int(max(ys) + width) + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        k = 2 if (x1 - x0) * (y1 - y0) < 4_000_000 else 1  # supersampled for smooth edges
        mask = Image.new("L", ((x1 - x0) * k, (y1 - y0) * k), 0)
        pen, r = ImageDraw.Draw(mask), width * k / 2
        for line in lines:
            local = [((x - x0) * k, (y - y0) * k) for x, y in line]
            pen.line(local, fill=255, width=max(1, round(width * k)), joint="curve")
            for x, y in (local[0], local[-1]):
                pen.ellipse((x - r, y - r, x + r, y + r), fill=255)
        mask = mask.resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
        if stroke.highlight:
            mask = mask.point(lambda v: round(v * HIGHLIGHT_ALPHA))
        color = ImageColor.getrgb(stroke.color) + ((255,) if result.mode == "RGBA" else ())
        result.paste(color, (x0, y0, x1, y1), mask)
    return result
