"""Turn stroke polylines into glyph contours for the three styles (spec section 4.4).

A glyph layout is plain data: circles (cx, cy, r, kind) and polygons (exterior, holes),
already shifted so the stroke points start at the side bearing. Nothing here touches a font
file; fontbuild.py draws these contours into the OTF and TTF files.
"""

from shapely import set_precision
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from . import params as P
from .construct import load as load_strokes
from .digits import PUNCT, digit_strokes, label_strokes
from .geometry import dist, length, point_at, split_at_corners, unit

LETTER_KINDS = ("letter", "digit")


class LayoutError(Exception):
    pass


class Glyph:
    def __init__(self, char, kind, strokes, advance):
        self.char = char
        self.kind = kind
        self.strokes = strokes        # shifted polylines, writing direction
        self.advance = advance
        self.circles = []             # (cx, cy, r, kind) kind in dot/start/period
        self.polys = []               # (exterior, [holes]) exterior counter-clockwise
        self.starts = []              # start circle centres, in order
        self.labels = 0               # number of stroke labels drawn

    def bounds(self):
        xs, ys = [], []
        for cx, cy, r, _ in self.circles:
            xs += [cx - r, cx + r]
            ys += [cy - r, cy + r]
        for ext, _ in self.polys:
            xs += [p[0] for p in ext]
            ys += [p[1] for p in ext]
        if not xs:
            return (0, 0, 0, 0)
        return (min(xs), min(ys), max(xs), max(ys))


def source_strokes(strokes_data=None, q5=None):
    """{char: (kind, [polylines])} for every drawn character."""
    data = strokes_data or load_strokes()
    fixed = (q5 or data.get("variants", {}).get("q5", "fixed")) == "fixed"
    out = {}
    for ch, g in data["glyphs"].items():
        out[ch] = ("letter", [[tuple(p) for p in s] for s in g["strokes"]])
    for ch, polys in digit_strokes(fixed).items():
        out[ch] = ("digit", polys)
    for ch, polys in PUNCT.items():
        out[ch] = ("punct", polys)
    return out


def _shift(strokes):
    xs = [x for s in strokes for x, _ in s]
    dx = round(P.SB - min(xs))
    advance = int(round(max(xs) - min(xs))) + 2 * P.SB
    return [[(x + dx, y) for x, y in s] for s in strokes], advance


def _dots(strokes, starts):
    placed = []
    keep_from_start = P.START_R + P.DOT_R + P.START_CLEAR
    for s in strokes:
        for run in split_at_corners(s, P.CORNER_TURN):
            L = length(run)
            n = max(1, round(L / P.DOT_STEP))
            for i in range(n + 1):
                p = point_at(run, L * i / n)
                if any(dist(p, q) < P.DOT_MIN_GAP for q in placed):
                    continue
                if any(dist(p, c) < keep_from_start for c in starts):
                    continue
                placed.append(p)
    return [(int(round(x)), int(round(y))) for x, y in placed]


def _arrow_poly():
    sw, hw = P.ARROW_SHAFT_W / 2, P.ARROW_HEAD_W / 2
    a, b = P.ARROW_SHAFT_LEN, P.ARROW_SHAFT_LEN + P.ARROW_HEAD_LEN
    return [(0, -sw), (a, -sw), (a, -hw), (b, 0), (a, hw), (a, sw), (0, sw)]


def _label_geom(n):
    lines = MultiLineString([LineString(p) for p in label_strokes(n, P.LABEL_H)])
    return lines.buffer(P.LABEL_W / 2, quad_segs=6, cap_style="round", join_style="round")


def _place(geom, dx, dy):
    from shapely.affinity import translate
    return translate(geom, dx, dy)


def _candidates(g, k, centroid):
    """Arrow and label positions for stroke k. First the spec 4.4 order at the stroke start
    (away side, other side, before the start, above, below), then a fixed fallback search
    further along the stroke and further out. The order never changes, so builds repeat."""
    s = g.strokes[k]
    total = length(s)
    label = _label_geom(k + 1)
    minx, miny, maxx, maxy = label.bounds
    hx, hy = (maxx - minx) / 2, (maxy - miny) / 2
    arrow_len = P.ARROW_SHAFT_LEN + P.ARROW_HEAD_LEN
    hw = P.ARROW_HEAD_W / 2
    mid = P.ARROW_SHAFT_LEN / 2

    def frame(a0):
        a0 = min(a0, max(0.0, total - P.ARROW_DIR_LEN))
        p = point_at(s, a0)
        u = unit(p, point_at(s, a0 + P.ARROW_DIR_LEN))
        n = (-u[1], u[0])
        away = 1.0 if (n[0] * (p[0] - centroid[0]) + n[1] * (p[1] - centroid[1])) >= 0 else -1.0
        return p, u, n, away

    def make(o, u, label_c, name):
        n = (-u[1], u[0])
        pts = [(o[0] + u[0] * x + n[0] * y, o[1] + u[1] * x + n[1] * y) for x, y in _arrow_poly()]
        return name, Polygon(pts), _place(label, label_c[0], label_c[1])

    def labels(o, u, v):
        ext_u = abs(u[0]) * hx + abs(u[1]) * hy
        ext_v = abs(v[0]) * hx + abs(v[1]) * hy
        d = ext_u + 10
        out_d = hw + 10 + ext_v
        yield "label behind", (o[0] - u[0] * d, o[1] - u[1] * d)
        yield "label outside", (o[0] + u[0] * mid + v[0] * out_d, o[1] + u[1] * mid + v[1] * out_d)
        yield "label outside the tail", (o[0] + v[0] * out_d, o[1] + v[1] * out_d)

    def beside(a0, off, sides):
        p, u, n, away = frame(a0)
        for side_name, side in sides:
            side *= away
            v = (n[0] * side, n[1] * side)
            o = (p[0] + v[0] * off, p[1] + v[1] * off)
            for lname, c in labels(o, u, v):
                yield make(o, u, c, "%s side, %s, +%d, offset %d" % (side_name, lname, a0, off))

    away_first = (("away", 1.0), ("other", -1.0))
    yield from beside(0, P.ARROW_OFFSET, away_first[:1])
    yield from beside(0, P.ARROW_OFFSET, away_first[1:])
    p0, u, n, _ = frame(0)
    back = P.START_R + P.CLEAR + arrow_len
    o = (p0[0] - u[0] * back, p0[1] - u[1] * back)
    for lname, c in labels(o, u, n):
        yield make(o, u, c, "before the start, " + lname)
    for name, sign in (("above", 1), ("below", -1)):
        half_y = abs(u[1]) * arrow_len / 2 + abs(u[0]) * hw
        c = (p0[0], p0[1] + sign * (P.START_R + P.CLEAR + half_y))
        o = (c[0] - u[0] * arrow_len / 2, c[1] - u[1] * arrow_len / 2)
        for lname, lc in labels(o, u, (0.0, float(sign))):
            yield make(o, u, lc, "%s, %s" % (name, lname))
    for a0 in (40, 80, 120, 160):
        for off in (P.ARROW_OFFSET, P.ARROW_OFFSET + 30):
            yield from beside(a0, off, away_first)
    # the last resort, reached only when two strokes share one start (q5="as-drawn" 9)
    for a0 in (200, 240, 280):
        for off in (P.ARROW_OFFSET, P.ARROW_OFFSET + 30, P.ARROW_OFFSET + 60):
            yield from beside(a0, off, away_first)


def _poly_contours(geom):
    geom = set_precision(geom, 1.0)
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    out = []
    for poly in polys:
        poly = orient(poly, sign=1.0)
        ext = [(int(x), int(y)) for x, y in list(poly.exterior.coords)[:-1]]
        holes = [[(int(x), int(y)) for x, y in list(r.coords)[:-1]] for r in poly.interiors
                 if Polygon(r).area >= P.MIN_HOLE_AREA]
        out.append((ext, holes))
    return out


def layout_glyph(char, kind, strokes, style):
    shifted, advance = _shift(strokes)
    g = Glyph(char, kind, shifted, advance)
    traced = kind in LETTER_KINDS and style != "Dotted"
    if kind == "punct" and len(strokes) == 1 and len(strokes[0]) == 1:
        x, y = shifted[0][0]
        g.circles.append((int(round(x)), int(round(y)), P.PERIOD_R, "period"))
        return g
    if traced:
        for s in shifted:
            p = (int(round(s[0][0])), int(round(s[0][1])))
            if all(dist(p, c) >= P.START_MERGE for c in g.starts):
                g.starts.append(p)
    for x, y in _dots(shifted, g.starts if traced else []):
        g.circles.append((x, y, P.DOT_R, "dot"))
    for x, y in g.starts:
        g.circles.append((x, y, P.START_R, "start"))
    if style == "Arrows" and kind in LETTER_KINDS:
        _arrows(g)
    return g


def _arrows(g):
    others = [Point(cx, cy).buffer(r, quad_segs=16) for cx, cy, r, _ in g.circles]
    pts = [p for s in g.strokes for p in s]
    centroid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    labels = []
    for k in range(len(g.strokes)):
        chosen = None
        for name, arrow, label in _candidates(g, k, centroid):
            both = [arrow, label]
            minx = min(b.bounds[0] for b in both)
            maxx = max(b.bounds[2] for b in both)
            if minx < 0 or maxx > g.advance:
                continue
            if any(b.distance(o) < P.CLEAR - 1e-6 for b in both for o in others):
                continue
            if any(label.distance(q) < P.LABEL_GAP for q in labels):
                continue  # "1" beside "2" would read as "12"
            chosen = (name, arrow, label)
            break
        if chosen is None:
            raise LayoutError("no clear place for the arrow of stroke %d of %s (U+%04X)"
                              % (k + 1, g.char, ord(g.char)))
        labels.append(chosen[2])
        merged = unary_union([chosen[1], chosen[2]])
        g.polys.extend(_poly_contours(merged))
        others.append(merged)
        g.labels += 1


def layout_all(style, strokes_data=None):
    out = {}
    for ch, (kind, strokes) in source_strokes(strokes_data).items():
        out[ch] = layout_glyph(ch, kind, strokes, style)
    return out
