"""A small SVG 1.1 writer for stock vector files.

Rules it enforces, because the stock site refuses files that break them:
- absolute path commands, numbers rounded to 2 decimals (byte-stable output);
- flat #rrggbb colours only, no opacity, gradients, filters, masks, clip paths, text or images;
- every filled subpath closed with Z; open lines are drawn with fill="none";
- top-level groups carry an id; empty groups are dropped.
"""
import re

from shapely.geometry import GeometryCollection, LineString, MultiPolygon, Polygon
from shapely.geometry.polygon import orient

from . import curves

HEX = re.compile(r"^#[0-9a-f]{6}$")


def fmt(value):
    """A number rounded to 2 decimals, without trailing zeros: 12.5, 100, -3.25."""
    text = "%.2f" % value
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("-0", ""):
        text = "0"
    return text


def colour(value):
    value = value.lower()
    if not HEX.match(value):
        raise ValueError("colours are #rrggbb: %r" % value)
    return value


def _emit(start, segs, closed):
    first = (fmt(start[0]), fmt(start[1]))
    out = ["M%s %s" % first]
    prev = first
    for s in segs:
        if s[0] == "L":
            cur = (fmt(s[1][0]), fmt(s[1][1]))
            if cur != prev:
                out.append("L%s %s" % cur)
                prev = cur
        else:
            _, c1, c2, p = s
            cur = (fmt(p[0]), fmt(p[1]))
            out.append("C%s %s %s %s %s %s" % ((fmt(c1[0]), fmt(c1[1]), fmt(c2[0]), fmt(c2[1])) + cur))
            prev = cur
    if closed:
        if len(out) > 1 and out[-1] == "L%s %s" % first:
            out.pop()
        out.append("Z")
    return out


def _ring_d(coords, bounds=None):
    """A closed subpath: smooth runs as cubic Beziers (designcat.curves), corners kept,
    never past `bounds`."""
    pts = list(coords)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return ""
    start, segs = curves.fit(pts, closed=True, bounds=bounds)
    out = _emit(start, segs, True)
    if len(out) < 3 or (len(out) < 4 and not any(o.startswith("C") for o in out)):
        return ""
    return "".join(out)


def polygons(geom):
    """The polygons inside any shapely geometry."""
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for part in geom.geoms:
            out.extend(polygons(part))
        return out
    return []


def poly_d(geom, bounds=None):
    """Path data of a polygonal geometry: outer rings counter-clockwise in screen terms,
    holes the other way, each subpath closed. bounds: the artboard (x0, y0, x1, y1)."""
    parts = []
    for poly in polygons(geom):
        if poly.area <= 0.01:
            continue
        poly = orient(poly, 1.0)
        d = _ring_d(poly.exterior.coords, bounds)
        if not d:
            continue
        parts.append(d)
        for hole in poly.interiors:
            hd = _ring_d(hole.coords, bounds)
            if hd:
                parts.append(hd)
    return "".join(parts)


def line_d(points, closed=False, bounds=None):
    """An open (or closed) polyline; long smooth runs are written as cubic Beziers."""
    pts = [tuple(p) for p in points]
    if len(pts) <= 3:
        f = [(fmt(x), fmt(y)) for x, y in pts]
        out = ["M%s %s" % f[0]] + ["L%s %s" % p for p in f[1:]]
        if closed:
            out.append("Z")
        return "".join(out)
    start, segs = curves.fit(pts, closed=closed, bounds=bounds)
    return "".join(_emit(start, segs, closed))


def cubic_d(points):
    """A smooth open curve through `points` (Catmull-Rom converted to cubic Beziers)."""
    pts = list(points)
    if len(pts) < 3:
        return line_d(pts)
    out = ["M%s %s" % (fmt(pts[0][0]), fmt(pts[0][1]))]
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        out.append(
            "C%s %s %s %s %s %s"
            % (fmt(c1[0]), fmt(c1[1]), fmt(c2[0]), fmt(c2[1]), fmt(p2[0]), fmt(p2[1]))
        )
    return "".join(out)


def cubic_closed_d(points):
    """A smooth closed curve through `points` (closed Catmull-Rom as cubic Beziers)."""
    pts = list(points)
    if len(pts) > 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    n = len(pts)
    out = ["M%s %s" % (fmt(pts[0][0]), fmt(pts[0][1]))]
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        out.append(
            "C%s %s %s %s %s %s"
            % (fmt(c1[0]), fmt(c1[1]), fmt(c2[0]), fmt(c2[1]), fmt(p2[0]), fmt(p2[1]))
        )
    out.append("Z")
    return "".join(out)


class Group:
    def __init__(self, gid):
        if not re.match(r"^[a-z][a-z0-9-]*$", gid):
            raise ValueError("group ids are lowercase words with hyphens: %r" % gid)
        self.id = gid
        self.items = []
        self.colours = set()
        self.min_stroke = None
        self.bounds = None  # the artboard, set by Doc.group

    def fill(self, geom, fill, pid=None, line_width=None):
        """One path element for a polygonal geometry (pass one shape or a union: parts
        must not overlap, the path uses the even-odd rule). line_width: when the fill draws
        lines (grid bars, graph-paper rules), their width, so min_stroke counts them."""
        d = poly_d(geom, self.bounds)
        if not d:
            return self
        fill = colour(fill)
        self.colours.add(fill)
        if line_width is not None and (self.min_stroke is None or line_width < self.min_stroke):
            self.min_stroke = line_width
        ident = ' id="%s"' % pid if pid else ""
        self.items.append('<path%s d="%s" fill="%s" fill-rule="evenodd"/>' % (ident, d, fill))
        return self

    def stroke(self, points, stroke, width, closed=False, smooth=False, pid=None, cap="round"):
        """An open (or closed) line with fill="none". Only for geometry well inside the
        artboard: stroke ends are not cut at the edge."""
        pts = [tuple(p) for p in points]
        if len(pts) < 2:
            return self
        stroke = colour(stroke)
        self.colours.add(stroke)
        if self.min_stroke is None or width < self.min_stroke:
            self.min_stroke = width
        if smooth and closed:
            d = cubic_closed_d(pts)
        elif smooth:
            d = cubic_d(pts)
        else:
            d = line_d(pts, closed=closed, bounds=self.bounds)
        ident = ' id="%s"' % pid if pid else ""
        self.items.append(
            '<path%s d="%s" fill="none" stroke="%s" stroke-width="%s" '
            'stroke-linecap="%s" stroke-linejoin="round"/>' % (ident, d, stroke, fmt(width), cap)
        )
        return self

    def strokes(self, lines, stroke, width, pid=None, cap="round", smooth=False, closed=False):
        """Several lines in one path element."""
        lines = [list(l) for l in lines if len(l) >= 2]
        if not lines:
            return self
        stroke = colour(stroke)
        self.colours.add(stroke)
        if self.min_stroke is None or width < self.min_stroke:
            self.min_stroke = width
        if smooth and closed:
            d = "".join(cubic_closed_d(l) for l in lines)
        elif smooth:
            d = "".join(cubic_d(l) for l in lines)
        else:
            d = "".join(line_d(l, closed=closed, bounds=self.bounds) for l in lines)
        ident = ' id="%s"' % pid if pid else ""
        self.items.append(
            '<path%s d="%s" fill="none" stroke="%s" stroke-width="%s" '
            'stroke-linecap="%s" stroke-linejoin="round"/>' % (ident, d, stroke, fmt(width), cap)
        )
        return self


class Doc:
    def __init__(self, width, height):
        self.width = int(width)
        self.height = int(height)
        self.groups = []

    def group(self, gid):
        for g in self.groups:
            if g.id == gid:
                return g
        g = Group(gid)
        g.bounds = (0, 0, self.width, self.height)
        self.groups.append(g)
        return g

    def background(self, fill, gid="background"):
        from shapely.geometry import box

        self.group(gid).fill(box(0, 0, self.width, self.height), fill)
        return self

    @property
    def colours(self):
        out = set()
        for g in self.groups:
            if g.items:
                out |= g.colours
        return out

    @property
    def min_stroke(self):
        vals = [g.min_stroke for g in self.groups if g.items and g.min_stroke is not None]
        return min(vals) if vals else None

    def to_string(self):
        w, h = self.width, self.height
        out = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="%d" height="%d" '
            'viewBox="0 0 %d %d">' % (w, h, w, h),
        ]
        for g in self.groups:
            if not g.items:
                continue
            out.append('<g id="%s">' % g.id)
            out.extend(g.items)
            out.append("</g>")
        out.append("</svg>")
        return "\n".join(out) + "\n"


def as_line(geom):
    """Coordinates of a LineString, for drawing helpers."""
    if isinstance(geom, LineString):
        return list(geom.coords)
    raise TypeError(type(geom))
