"""Stroke data for the 27 print letters (data/strokes.json) and its machine checks.

Each letter has strokes numbered 1..n; a stroke is a polyline in font units of the static
Noto Sans Hebrew 700 instance (the big letter of Book 2), first point = where the pencil
starts. The convention printed on the grown-ups page: strokes start at the top or the
right, horizontals run right to left, verticals top to bottom, the top bar first.

Checks per letter (spec 4.3):
- >= 95% of the points sampled along every stroke lie inside the filled glyph;
- >= 90% of the glyph's ink lies within one stroke width of a stroke;
- strokes are numbered 1..n;
- every horizontal segment runs right to left (dx < 0) and every vertical one downward
  (dy < 0), unless the letter lists the stroke in `exceptions` with a reason.
"""
import json
import math
import os

from . import data, hebtext

PATH = os.path.join(data.CODE, "data", "strokes.json")
INSIDE_MIN = 0.95
COVER_MIN = 0.90
STEP = 10           # font units between sampled points
STEEP = 2.0         # a segment is horizontal when |dx| > 2|dy|, vertical when |dy| > 2|dx|


def load(path=PATH):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def sample(poly, step=STEP):
    pts = []
    for (x0, y0), (x1, y1) in zip(poly, poly[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        for k in range(n):
            t = k / float(n)
            pts.append((x0 + t * (x1 - x0), y0 + t * (y1 - y0)))
    pts.append(tuple(poly[-1]))
    return pts


def _seg_dist(px, py, a, b):
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def distance(px, py, strokes):
    best = 1e9
    for s in strokes:
        for a, b in zip(s, s[1:]):
            best = min(best, _seg_dist(px, py, a, b))
    return best


def ink_cells(contours, step=STEP):
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    cells = []
    y = min(ys) + step / 2.0
    while y < max(ys):
        x = min(xs) + step / 2.0
        while x < max(xs):
            if hebtext.point_in(contours, x, y):
                cells.append((x, y))
            x += step
        y += step
    return cells


def segment_kind(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) > STEEP * abs(dy):
        return "horizontal"
    if abs(dy) > STEEP * abs(dx):
        return "vertical"
    return "diagonal"


def check_letter(letter, entry, font):
    """(faults, stats) for one letter."""
    faults = []
    strokes = entry["strokes"]
    numbers = [s["n"] for s in strokes]
    if numbers != list(range(1, len(strokes) + 1)):
        faults.append("%s: strokes not numbered 1..n: %s" % (letter, numbers))
    contours = font.outline(letter)
    exceptions = {int(k): v for k, v in entry.get("exceptions", {}).items()}
    inside_worst = 1.0
    for s in strokes:
        pts = sample(s["points"])
        inside = sum(1 for x, y in pts if hebtext.point_in(contours, x, y)) / float(len(pts))
        inside_worst = min(inside_worst, inside)
        if inside < INSIDE_MIN:
            faults.append("%s stroke %d: only %.0f%% of its points inside the glyph" % (
                letter, s["n"], 100 * inside))
        if s["n"] in exceptions:
            if not exceptions[s["n"]].strip():
                faults.append("%s stroke %d: exception without a reason" % (letter, s["n"]))
            continue
        for a, b in zip(s["points"], s["points"][1:]):
            kind = segment_kind(a, b)
            if kind == "horizontal" and b[0] - a[0] >= 0:
                faults.append("%s stroke %d: horizontal segment %s->%s runs left to right" % (
                    letter, s["n"], a, b))
            if kind == "vertical" and b[1] - a[1] >= 0:
                faults.append("%s stroke %d: vertical segment %s->%s runs upward" % (
                    letter, s["n"], a, b))
    width = entry.get("width") or STROKE_WIDTH
    cells = ink_cells(contours)
    polys = [s["points"] for s in strokes]
    covered = sum(1 for x, y in cells if distance(x, y, polys) <= width) / float(len(cells))
    if covered < COVER_MIN:
        faults.append("%s: only %.0f%% of the ink within one stroke width of a stroke" % (
            letter, 100 * covered))
    return faults, {"inside_min": round(inside_worst, 3), "covered": round(covered, 3),
                    "strokes": len(strokes)}


STROKE_WIDTH = 150   # vertical stem of ו in Noto Sans Hebrew 700, measured by stem_width()


def stem_width(font):
    """Width of the stem of ו at half its height, in font units."""
    contours = font.outline("ו")
    xs = [x for x in range(0, 400, 2) if hebtext.point_in(contours, x, 300)]
    return max(xs) - min(xs) if xs else 0


def check_all(font, table=None):
    table = table or load()
    faults, stats = [], {}
    for letter, entry in table["letters"].items():
        f, s = check_letter(letter, entry, font)
        faults += f
        stats[letter] = s
    return faults, stats
