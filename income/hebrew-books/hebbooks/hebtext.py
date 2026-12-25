"""Hebrew text as vector paths: static font instances, HarfBuzz shaping, glyph outlines.

reportlab lays text out left to right with no shaping, so Hebrew is never drawn with its
text calls. Every Hebrew run is shaped with uharfbuzz (direction rtl, script Hebr,
language he); each glyph's outline is drawn from the static font into a reportlab path and
filled. The PDF therefore holds no Hebrew font, only paths.
"""
import os

import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from . import hebrew

# (name, variable font file in the data folder, axis values)
INSTANCES = {
    "sans-700": ("NotoSansHebrew-VF.ttf", {"wght": 700, "wdth": 100}),
    "sans-500": ("NotoSansHebrew-VF.ttf", {"wght": 500, "wdth": 100}),
    "sans-400": ("NotoSansHebrew-VF.ttf", {"wght": 400, "wdth": 100}),
    "serif-400": ("NotoSerifHebrew-VF.ttf", {"wght": 400, "wdth": 100}),
    "serif-600": ("NotoSerifHebrew-VF.ttf", {"wght": 600, "wdth": 100}),
}


class ShapeError(ValueError):
    pass


def static_instance(data_dir, name):
    """Path of the static instance `name`, cut from the pinned variable font once and
    cached in data_dir/static/. Overlapping contours are merged (skia-pathops), so an
    outlined tracing letter shows only its outer edge, never the inner seams where the
    font's strokes cross."""
    source, axes = INSTANCES[name]
    out_dir = os.path.join(data_dir, "static")
    path = os.path.join(out_dir, "NotoHebrew-%s-merged.ttf" % name)
    if not os.path.exists(path):
        os.makedirs(out_dir, exist_ok=True)
        font = instancer.instantiateVariableFont(TTFont(os.path.join(data_dir, source)), axes,
                                                 overlap=instancer.OverlapMode.REMOVE)
        font.save(path + ".part")
        os.replace(path + ".part", path)
    return path


class _PathPen(BasePen):
    """fontTools pen that writes into a reportlab path, scaled and moved."""

    def __init__(self, glyphset, path, scale, dx, dy):
        super().__init__(glyphset)
        self.path, self.scale, self.dx, self.dy = path, scale, dx, dy

    def _pt(self, p):
        return self.dx + p[0] * self.scale, self.dy + p[1] * self.scale

    def _moveTo(self, p):
        self.path.moveTo(*self._pt(p))

    def _lineTo(self, p):
        self.path.lineTo(*self._pt(p))

    def _curveToOne(self, p1, p2, p3):
        a, b, c = self._pt(p1), self._pt(p2), self._pt(p3)
        self.path.curveTo(a[0], a[1], b[0], b[1], c[0], c[1])

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        c1 = (p0[0] + 2.0 / 3 * (p1[0] - p0[0]), p0[1] + 2.0 / 3 * (p1[1] - p0[1]))
        c2 = (p2[0] + 2.0 / 3 * (p1[0] - p2[0]), p2[1] + 2.0 / 3 * (p1[1] - p2[1]))
        self._curveToOne(c1, c2, p2)

    def _closePath(self):
        self.path.close()

    def _endPath(self):
        pass


class Glyph:
    __slots__ = ("gid", "name", "x", "y", "advance", "cluster", "is_mark")

    def __init__(self, gid, name, x, y, advance, cluster, is_mark):
        self.gid, self.name, self.x, self.y = gid, name, x, y
        self.advance, self.cluster, self.is_mark = advance, cluster, is_mark


class HebFont:
    """One static Hebrew font: shaping, measuring and drawing."""

    def __init__(self, path, label=None):
        self.path = path
        self.label = label or os.path.basename(path)
        self.tt = TTFont(path)
        self.glyphset = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.upem = self.tt["head"].unitsPerEm
        classes = self.tt["GDEF"].table.GlyphClassDef.classDefs if "GDEF" in self.tt else {}
        self.marks = {name for name, cls in classes.items() if cls == 3}
        blob = hb.Blob.from_file_path(path)
        self.face = hb.Face(blob)
        self.hbfont = hb.Font(self.face)
        self.ascender = self.tt["hhea"].ascent
        self.descender = self.tt["hhea"].descent
        self._cache = {}

    def shape(self, text):
        """[Glyph] in visual order (left to right on the page), positions in font units.
        Raises ShapeError on a disallowed code point, a .notdef glyph or a mark that
        advances."""
        text = hebrew.check_run(hebrew.nfd(text))
        if text in self._cache:
            return self._cache[text]
        buf = hb.Buffer()
        buf.add_str(text)
        buf.direction = "rtl"
        buf.script = "Hebr"
        buf.language = "he"
        hb.shape(self.hbfont, buf, {})
        out, pen_x = [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = self.order[info.codepoint]
            if info.codepoint == 0:
                raise ShapeError(".notdef in %r (%s)" % (text, self.label))
            is_mark = name in self.marks
            if is_mark and pos.x_advance != 0:
                raise ShapeError("mark %s advances %d in %r" % (name, pos.x_advance, text))
            out.append(Glyph(info.codepoint, name, pen_x + pos.x_offset, pos.y_offset,
                             pos.x_advance, info.cluster, is_mark))
            pen_x += pos.x_advance
        self._cache[text] = out
        return out

    def advance(self, text):
        return sum(g.advance for g in self.shape(text))

    def width(self, text, size):
        return self.advance(text) * size / self.upem

    def ink_box(self, text, size):
        """(x0, y0, x1, y1) of the ink in points, relative to the run's left baseline."""
        from fontTools.pens.boundsPen import BoundsPen
        pen = BoundsPen(self.glyphset)
        for g in self.shape(text):
            pen_g = _OffsetPen(pen, g.x, g.y)
            self.glyphset[g.name].draw(pen_g)
        if pen.bounds is None:
            return (0, 0, 0, 0)
        s = size / self.upem
        x0, y0, x1, y1 = pen.bounds
        return (x0 * s, y0 * s, x1 * s, y1 * s)

    def draw(self, canvas, text, x, y, size, align="left", mode="fill"):
        """Fill (or, with mode="outline", stroke) the run's outlines at baseline y.
        align: left/right/center about x. Returns the left x actually used."""
        width = self.width(text, size)
        if align == "right":
            x -= width
        elif align == "center":
            x -= width / 2.0
        scale = size / self.upem
        path = canvas.beginPath()
        for g in self.shape(text):
            pen = _PathPen(self.glyphset, path, scale, x + g.x * scale, y + g.y * scale)
            self.glyphset[g.name].draw(pen)
        if mode == "outline":
            canvas.drawPath(path, stroke=1, fill=0)
        else:
            canvas.drawPath(path, stroke=0, fill=1, fillMode=1)  # TrueType outlines: nonzero
        return x

    def outline(self, char):
        """Contours of one letter's glyph in font units: [[(x, y), ...], ...], curves
        flattened. Used by the stroke checks."""
        glyphs = self.shape(char)
        contours = []
        for g in glyphs:
            rec = RecordingPen()
            self.glyphset[g.name].draw(rec)
            contours.extend(_flatten(rec.value, g.x, g.y))
        return contours


class _OffsetPen:
    def __init__(self, pen, dx, dy):
        self.pen, self.dx, self.dy = pen, dx, dy

    def _m(self, pts):
        return [(p[0] + self.dx, p[1] + self.dy) for p in pts]

    def moveTo(self, p):
        self.pen.moveTo(*self._m([p]))

    def lineTo(self, p):
        self.pen.lineTo(*self._m([p]))

    def curveTo(self, *pts):
        self.pen.curveTo(*self._m(pts))

    def qCurveTo(self, *pts):
        pts = list(pts)
        last = pts[-1]
        pts = self._m([p for p in pts[:-1]]) + ([None] if last is None else self._m([last]))
        self.pen.qCurveTo(*pts)

    def closePath(self):
        self.pen.closePath()

    def endPath(self):
        self.pen.endPath()

    def addComponent(self, name, transform):
        self.pen.addComponent(name, transform)


def _flatten(ops, dx, dy, steps=8):
    """Polylines from a RecordingPen value (quadratic and cubic curves sampled)."""
    contours, cur = [], []
    last = None
    for op, pts in ops:
        pts = [(p[0] + dx, p[1] + dy) if p is not None else None for p in pts]
        if op == "moveTo":
            cur = [pts[0]]
            last = pts[0]
        elif op == "lineTo":
            cur.append(pts[0])
            last = pts[0]
        elif op == "qCurveTo":
            if pts[-1] is None:  # closed contour of off-curve points only
                pts = pts[:-1]
                mid = ((pts[-1][0] + pts[0][0]) / 2.0, (pts[-1][1] + pts[0][1]) / 2.0)
                last = mid
                cur = [mid]
                pts = pts + [mid]
            ctrl = pts[:-1]
            on = pts[-1]
            segs = []
            for i, c in enumerate(ctrl):
                end = on if i == len(ctrl) - 1 else ((c[0] + ctrl[i + 1][0]) / 2.0,
                                                      (c[1] + ctrl[i + 1][1]) / 2.0)
                segs.append((c, end))
            for c, end in segs:
                for k in range(1, steps + 1):
                    t = k / float(steps)
                    x = (1 - t) ** 2 * last[0] + 2 * (1 - t) * t * c[0] + t * t * end[0]
                    y = (1 - t) ** 2 * last[1] + 2 * (1 - t) * t * c[1] + t * t * end[1]
                    cur.append((x, y))
                last = end
        elif op == "curveTo":
            c1, c2, end = pts
            for k in range(1, steps + 1):
                t = k / float(steps)
                x = ((1 - t) ** 3 * last[0] + 3 * (1 - t) ** 2 * t * c1[0] +
                     3 * (1 - t) * t * t * c2[0] + t ** 3 * end[0])
                y = ((1 - t) ** 3 * last[1] + 3 * (1 - t) ** 2 * t * c1[1] +
                     3 * (1 - t) * t * t * c2[1] + t ** 3 * end[1])
                cur.append((x, y))
            last = end
        elif op in ("closePath", "endPath"):
            if cur:
                contours.append(cur)
            cur = []
    if cur:
        contours.append(cur)
    return contours


def point_in(contours, x, y):
    """Nonzero winding test of (x, y) against flattened contours."""
    wind = 0
    for poly in contours:
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            if y0 <= y < y1 or y1 <= y < y0:
                t = (y - y0) / (y1 - y0)
                if x0 + t * (x1 - x0) > x:
                    wind += 1 if y1 > y0 else -1
    return wind != 0


class Fonts:
    """The static Hebrew instances the books use, cut from the pinned fonts."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self._fonts = {}

    def __getitem__(self, name):
        if name not in self._fonts:
            self._fonts[name] = HebFont(static_instance(self.data_dir, name), name)
        return self._fonts[name]
