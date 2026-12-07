"""Vector shapes for the drawings and how they are painted.

A drawing is a list of Parts in its own units (y up). A part is a shapely polygon
(filled, then outlined) or a line (outlined only). Fill names are colour hints: the
interior paints everything white except "k" (black); the cover maps them to colours.
Parts are painted in order, so a later white part hides what lies under it.
"""
import math

from shapely import affinity
from shapely.geometry import (GeometryCollection, LinearRing, LineString, MultiLineString,
                              MultiPolygon, Point, Polygon, box)
from shapely.ops import unary_union

QUAD = 16  # segments per quarter circle


class Part:
    __slots__ = ("geom", "fill", "lw", "tag")

    def __init__(self, geom, fill="w", lw=1.0, tag=""):
        self.geom, self.fill, self.lw, self.tag = geom, fill, lw, tag

    @property
    def is_line(self):
        return self.fill is None


class Drawing(list):
    """Parts in painting order, plus helpers to add them."""

    def p(self, geom, fill="w", lw=1.0, tag=""):
        """A filled, outlined shape."""
        if geom is not None and not geom.is_empty:
            self.append(Part(geom, fill, lw, tag))
        return self

    def o(self, geom, fill="w", lw=1.0):
        """A shape that forms the outline of the picture (dot-to-dot uses these)."""
        return self.p(geom, fill, lw, "o")

    def l(self, geom, lw=1.0, tag=""):
        """A line, outlined only."""
        if geom is not None and not geom.is_empty:
            self.append(Part(geom, None, lw, tag))
        return self

    def extend_from(self, other, dx=0, dy=0, s=1.0, angle=0.0, origin=(0, 0), tag=None):
        for part in other:
            g = part.geom
            if angle:
                g = affinity.rotate(g, angle, origin=origin)
            if s != 1.0:
                g = affinity.scale(g, s, s, origin=origin)
            g = affinity.translate(g, dx, dy)
            self.append(Part(g, part.fill, part.lw, part.tag if tag is None else tag))
        return self

    def bounds(self):
        geoms = [p.geom for p in self]
        return unary_union(geoms).bounds


def place(drawing, x, y, size, angle=0.0, tag=None):
    """A copy of `drawing` scaled so its larger side is `size`, centred on (x, y)."""
    x0, y0, x1, y1 = drawing.bounds()
    s = size / max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    out = Drawing()
    for part in drawing:
        g = affinity.translate(part.geom, -cx, -cy)
        g = affinity.scale(g, s, s, origin=(0, 0))
        if angle:
            g = affinity.rotate(g, angle, origin=(0, 0))
        g = affinity.translate(g, x, y)
        out.append(Part(g, part.fill, part.lw, part.tag if tag is None else tag))
    return out


def footprint(drawing):
    """Area the drawing covers (polygons only)."""
    return unary_union([p.geom for p in drawing if not p.is_line]).buffer(0)


# ------------------------------------------------------------------ primitives


def circle(cx, cy, r):
    return Point(cx, cy).buffer(r, quad_segs=QUAD)


def ellipse(cx, cy, rx, ry, angle=0.0):
    g = affinity.scale(Point(0, 0).buffer(1, quad_segs=QUAD), rx, ry)
    if angle:
        g = affinity.rotate(g, angle, origin=(0, 0))
    return affinity.translate(g, cx, cy)


def rect(x0, y0, x1, y1):
    return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def rrect(x0, y0, x1, y1, r):
    r = min(r, abs(x1 - x0) / 2 - 0.01, abs(y1 - y0) / 2 - 0.01)
    return rect(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=QUAD)


def poly(points):
    return Polygon(points).buffer(0)


def line(points):
    return LineString(points)


def arc_points(cx, cy, rx, a0, a1, ry=None, n=None):
    ry = rx if ry is None else ry
    n = n or max(6, int(abs(a1 - a0) / 6))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def arc(cx, cy, r, a0, a1, ry=None):
    return LineString(arc_points(cx, cy, r, a0, a1, ry))


def star(cx, cy, ro, ri, n=5, rot=90.0):
    pts = []
    for i in range(2 * n):
        r = ro if i % 2 == 0 else ri
        a = math.radians(rot + 180.0 * i / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return Polygon(pts)


def spline_points(points, closed=True, steps=10):
    """Catmull-Rom curve through the points."""
    pts = list(points)
    n = len(pts)
    out = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if closed else pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if closed else pts[min(i + 2, n - 1)]
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t
                                    + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                             for j in range(2)))
    if not closed:
        out.append(pts[-1])
    return out


def blob(points, steps=10):
    """A smooth closed shape through the points."""
    return Polygon(spline_points(points, True, steps)).buffer(0)


def curve(points, steps=10):
    """A smooth open line through the points."""
    return LineString(spline_points(points, False, steps))


def rot(g, angle, origin=(0, 0)):
    return affinity.rotate(g, angle, origin=origin)


def move(g, dx, dy):
    return affinity.translate(g, dx, dy)


def scale(g, sx, sy=None, origin=(0, 0)):
    return affinity.scale(g, sx, sx if sy is None else sy, origin=origin)


def mirror(g, cx=50):
    return affinity.scale(g, -1, 1, origin=(cx, 0))


def union(*geoms):
    return unary_union(list(geoms)).buffer(0)


def diff(a, b):
    return a.difference(b)


def lines_of(geom):
    """The outline of a polygon geometry as a list of coordinate rings."""
    if isinstance(geom, Polygon):
        return [list(geom.exterior.coords)] + [list(i.coords) for i in geom.interiors]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(lines_of(g))
        return out
    return []


def polygons(geom):
    if isinstance(geom, Polygon):
        return [geom] if not geom.is_empty else []
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(polygons(g))
        return out
    return []


def line_strings(geom):
    if isinstance(geom, (LineString, LinearRing)):
        return [list(geom.coords)]
    if isinstance(geom, (MultiLineString, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(line_strings(g))
        return out
    return []


# ------------------------------------------------------------------ painting

INK = "k"


def _colour(canvas, name, palette, stroke=False):
    value = palette.get(name, palette.get("w", (1, 1, 1))) if palette else None
    if value is None:
        value = 0.0 if name == INK else 1.0
    if isinstance(value, (int, float)):
        (canvas.setStrokeGray if stroke else canvas.setFillGray)(value)
    else:
        (canvas.setStrokeColorRGB if stroke else canvas.setFillColorRGB)(*value)


def paint(canvas, drawing, frame=None, lw=2.0, palette=None, silhouette=False, ink=None,
          min_lw=0.0, transform=None):
    """Paint a drawing. `frame` (x, y, w, h) fits the drawing inside, centred, keeping
    its shape; without a frame the drawing's own units are points. `lw` is the line
    weight in points of a part with weight 1 (never below `min_lw`)."""
    if transform is not None:
        s, ox, oy = transform
    elif frame is not None:
        x0, y0, x1, y1 = drawing.bounds()
        fx, fy, fw, fh = frame
        s = min(fw / max(x1 - x0, 1e-9), fh / max(y1 - y0, 1e-9))
        ox = fx + (fw - (x1 - x0) * s) / 2 - x0 * s
        oy = fy + (fh - (y1 - y0) * s) / 2 - y0 * s
    else:
        s, ox, oy = 1.0, 0.0, 0.0
    if not drawing:
        return s, ox, oy
    canvas.saveState()
    canvas.setLineJoin(1)
    canvas.setLineCap(1)
    for part in drawing:
        width = max(lw * part.lw, min_lw)
        if part.is_line:
            if ink is not None:
                _colour(canvas, ink, palette, stroke=True)
            else:
                canvas.setStrokeGray(0)
            canvas.setLineWidth(width)
            for pts in line_strings(part.geom):
                path = canvas.beginPath()
                path.moveTo(ox + pts[0][0] * s, oy + pts[0][1] * s)
                for x, y in pts[1:]:
                    path.lineTo(ox + x * s, oy + y * s)
                canvas.drawPath(path, stroke=1, fill=0)
            continue
        for g in polygons(part.geom):
            path = canvas.beginPath()
            for ring in lines_of(g):
                path.moveTo(ox + ring[0][0] * s, oy + ring[0][1] * s)
                for x, y in ring[1:]:
                    path.lineTo(ox + x * s, oy + y * s)
                path.close()
            if silhouette:
                canvas.setFillGray(0)
                canvas.drawPath(path, stroke=0, fill=1, fillMode=0)
                continue
            _colour(canvas, part.fill or "w", palette)
            if ink is not None:
                _colour(canvas, ink, palette, stroke=True)
            else:
                canvas.setStrokeGray(0)
            canvas.setLineWidth(width)
            canvas.drawPath(path, stroke=1 if width > 0 else 0, fill=1, fillMode=0)
    canvas.restoreState()
    return s, ox, oy


def painted_ink(drawing, transform, lw=2.0, min_lw=0.0):
    """The black area that paint(drawing, transform=...) leaves, in page units: a white
    fill hides what lies under it, then its outline is stroked (round caps and joins)."""
    s, ox, oy = transform
    ink = Polygon()
    for part in drawing:
        width = max(lw * part.lw, min_lw)
        g = transform_geom(part.geom, s, ox, oy)
        if part.is_line:
            ink = unary_union([ink, g.buffer(width / 2)])
            continue
        stroke = g.boundary.buffer(width / 2) if width > 0 else Polygon()
        if part.fill == INK:
            ink = unary_union([ink, g, stroke])
        else:
            ink = unary_union([ink.difference(g), stroke])
    return ink


def fit_transform(drawing, frame):
    """(scale, ox, oy) that `paint` uses for this frame."""
    x0, y0, x1, y1 = drawing.bounds()
    fx, fy, fw, fh = frame
    s = min(fw / max(x1 - x0, 1e-9), fh / max(y1 - y0, 1e-9))
    return s, fx + (fw - (x1 - x0) * s) / 2 - x0 * s, fy + (fh - (y1 - y0) * s) / 2 - y0 * s


def transform_geom(g, s, ox, oy):
    return affinity.translate(affinity.scale(g, s, s, origin=(0, 0)), ox, oy)
