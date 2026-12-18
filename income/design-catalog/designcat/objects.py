"""Drawn objects shared by the Pencil and Paper set and the puzzle t-shirts: a pencil,
an eraser, a sharpener, wood shavings and graph paper. All built from geometry here."""
import math

from shapely.affinity import rotate, translate
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from . import geom as G


def _place(poly, x, y, angle_deg):
    return translate(rotate(poly, angle_deg, origin=(0, 0)), x, y)


def pencil_parts(x, y, angle_deg, length, width, col):
    """A pencil lying with its point at (x, y), pointing at `angle_deg` from the +x axis
    reversed (the body extends towards angle_deg). Returns [(colour, polygon)] in
    drawing order. `col` maps paint, shade, wood, lead, metal, rubber to colours."""
    w = width
    cone = 1.7 * w
    tip = 0.38 * cone
    rubber = 0.75 * w
    ferrule = 0.7 * w
    body_end = length - rubber - ferrule
    parts = []
    # wood cone with a scalloped paint edge, then the lead tip
    parts.append((col["wood"], Polygon([(0, 0), (cone, -w / 2), (cone, w / 2)])))
    parts.append((col["lead"], Polygon([(0, 0), (tip, -w / 2 * tip / cone), (tip, w / 2 * tip / cone)])))
    edge = []
    for k in range(3):
        y0 = -w / 2 + k * w / 3
        for i in range(9):
            t = i / 8
            yy = y0 + t * w / 3
            edge.append((cone - 0.22 * w * math.sin(math.pi * t), yy))
    body = Polygon([(body_end, w / 2), (body_end, -w / 2)] + edge)
    parts.append((col["paint"], body.buffer(0)))
    shade = body.intersection(box(-10, w / 6, length, w))
    parts.append((col["shade"], shade))
    parts.append((col["metal"], box(body_end, -w / 2 - 0.03 * w, body_end + ferrule, w / 2 + 0.03 * w)))
    for k in (0.3, 0.6):
        xx = body_end + ferrule * k
        parts.append((col["lead"], box(xx - 0.035 * w, -w / 2 - 0.03 * w, xx + 0.035 * w, w / 2 + 0.03 * w)))
    end = Polygon(
        [(body_end + ferrule, -w / 2)]
        + G.arc(length - 0.25 * w, -w / 2 + 0.25 * w, 0.25 * w, -math.pi / 2, 0, 8)
        + G.arc(length - 0.25 * w, w / 2 - 0.25 * w, 0.25 * w, 0, math.pi / 2, 8)
        + [(body_end + ferrule, w / 2)]
    )
    parts.append((col["rubber"], end))
    return [(c, _place(p, x, y, angle_deg)) for c, p in parts if not p.is_empty]


def pencil_outline(x, y, angle_deg, length, width):
    """The same pencil as line art: (fill polygon of the painted body, outline lines)."""
    w = width
    cone = 1.7 * w
    tip = 0.38 * cone
    rubber = 0.75 * w
    ferrule = 0.7 * w
    body_end = length - rubber - ferrule
    lines = []
    outline = [(cone, -w / 2), (0, 0), (cone, w / 2)]
    lines.append(outline)
    lines.append([(tip, -w / 2 * tip / cone), (tip, w / 2 * tip / cone)])
    edge = []
    for k in range(3):
        y0 = -w / 2 + k * w / 3
        for i in range(9):
            t = i / 8
            edge.append((cone - 0.22 * w * math.sin(math.pi * t), y0 + t * w / 3))
    lines.append(edge)
    lines.append([(cone, -w / 2), (length - 0.25 * w, -w / 2)])
    lines.append([(cone, w / 2), (length - 0.25 * w, w / 2)])
    lines.append([(cone, -w / 6), (body_end, -w / 6)])
    lines.append([(cone, w / 6), (body_end, w / 6)])
    for xx in (body_end, body_end + ferrule * 0.5, body_end + ferrule):
        lines.append([(xx, -w / 2), (xx, w / 2)])
    lines.append(
        G.arc(length - 0.25 * w, -w / 2 + 0.25 * w, 0.25 * w, -math.pi / 2, 0, 8)
        + G.arc(length - 0.25 * w, w / 2 - 0.25 * w, 0.25 * w, 0, math.pi / 2, 8)
    )
    body = Polygon([(body_end, w / 2), (body_end, -w / 2)] + edge)
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def tr(pts):
        return [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]

    return _place(body, x, y, angle_deg), [tr(l) for l in lines]


def eraser_parts(x, y, angle_deg, length, height, col):
    """A block eraser with a paper sleeve: [(colour, polygon)]."""
    r = 0.12 * height
    block = box(-length / 2, -height / 2, length / 2, height / 2).buffer(-r).buffer(r)
    sleeve = box(-length * 0.05, -height / 2 - 0.02 * height, length * 0.42, height / 2 + 0.02 * height)
    worn = box(-length / 2, -height / 2, -length * 0.28, height / 2).intersection(block)
    parts = [(col["rubber"], block), (col["rubber-shade"], worn), (col["sleeve"], sleeve)]
    stripe = box(length * 0.05, -height * 0.12, length * 0.32, height * 0.12)
    parts.append((col["sleeve-mark"], stripe))
    return [(c, _place(p, x, y, angle_deg)) for c, p in parts]


def sharpener_parts(x, y, angle_deg, size, col):
    """A small metal sharpener seen from above: body, cone hole, blade and screw."""
    s = size
    body = Polygon([(-s / 2, -s * 0.36), (s / 2, -s * 0.36), (s * 0.42, s * 0.36), (-s * 0.42, s * 0.36)])
    body = body.buffer(-0.05 * s).buffer(0.05 * s)
    hole = Polygon([(-s / 2 + 0.02 * s, -s * 0.14), (s * 0.18, -0.02 * s), (s * 0.18, 0.02 * s), (-s / 2 + 0.02 * s, s * 0.14)])
    blade = box(-s * 0.3, -s * 0.33, s * 0.32, -s * 0.2)
    screw = G.circle(s * 0.1, -s * 0.265, s * 0.045, 24)
    grip = unary_union([box(-s * 0.3 + i * s * 0.09, s * 0.12, -s * 0.3 + i * s * 0.09 + s * 0.035, s * 0.3) for i in range(7)])
    parts = [
        (col["metal"], body),
        (col["metal-dark"], grip),
        (col["metal-dark"], hole),
        (col["blade"], blade),
        (col["metal-dark"], screw),
    ]
    return [(c, _place(p, x, y, angle_deg)) for c, p in parts]


def shaving(x, y, r, angle_deg, rng, col):
    """A curled wood shaving: a frilled ring segment with a painted outer rim."""
    n = rng.randint(9, 13)
    sweep = rng.uniform(4.2, 5.4)
    outer, rim, inner = [], [], []
    for i in range(60 + 1):
        t = sweep * i / 60
        frill = 1 + 0.07 * math.sin(n * t)
        outer.append((r * frill * math.cos(t), r * frill * math.sin(t)))
        rim.append((r * 0.86 * math.cos(t), r * 0.86 * math.sin(t)))
        inner.append((r * 0.42 * math.cos(t), r * 0.42 * math.sin(t)))
    wood = Polygon(rim + inner[::-1]).buffer(0)
    paint = Polygon(outer + rim[::-1]).buffer(0)
    parts = [(col["wood"], wood), (col["paint"], paint)]
    return [(c, _place(p, x, y, angle_deg)) for c, p in parts]


def graph_paper(width, height, step, minor, major, every=5, x0=0.0, y0=0.0):
    """Thin filled rectangles of a graph-paper grid, cut at the page: (minor, major)."""
    mins, majs = [], []
    k = 0
    x = x0
    while x <= width + 1:
        target = majs if k % every == 0 else mins
        w = major if k % every == 0 else minor
        target.append(box(x - w / 2, 0, x + w / 2, height))
        x += step
        k += 1
    k = 0
    y = y0
    while y <= height + 1:
        target = majs if k % every == 0 else mins
        w = major if k % every == 0 else minor
        target.append(box(0, y - w / 2, width, y + w / 2))
        y += step
        k += 1
    frame = box(0, 0, width, height)
    return unary_union(mins).intersection(frame), unary_union(majs).intersection(frame)
