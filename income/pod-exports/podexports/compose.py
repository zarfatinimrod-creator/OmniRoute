"""Wall-art compositions: catalogue art (any generator's SVG) recoloured, placed inside a
shape (circle, arch, hexagon) on a flat background, so nothing but the background comes near
the edge of the print.

The wrapper SVG is only a render source (it is never uploaded), so it may use clip paths and
nested <svg> elements, which Chromium draws exactly."""
import math
import re

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
STROKE_W = re.compile(r'stroke-width="([0-9.]+)"')
OPEN_TAG = re.compile(r"<svg\b[^>]*>")


def fmt(v):
    text = "%.2f" % v
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def recolour(svg_text, cmap):
    """Every #rrggbb in the SVG replaced through cmap (lowercase keys). A colour missing from
    cmap is an error: every ink of a piece is chosen on purpose."""
    def sub(m):
        key = m.group(0).lower()
        if key not in cmap:
            raise KeyError("no colour given for %s" % key)
        return cmap[key]

    return HEX.sub(sub, svg_text)


def group_fill(svg_text, prefix, fill):
    """Every fill inside the groups whose id starts with `prefix` set to one colour (the
    catalogue writer puts each layer in its own <g id="...">)."""
    def sub(m):
        return re.sub(r'fill="#[0-9a-fA-F]{6}"', 'fill="%s"' % fill, m.group(0))

    return re.sub(r'<g id="%s[^"]*">.*?</g>' % re.escape(prefix), sub, svg_text, flags=re.S)


def scale_strokes(svg_text, factor):
    if factor == 1:
        return svg_text
    return STROKE_W.sub(lambda m: 'stroke-width="%s"' % fmt(float(m.group(1)) * factor), svg_text)


def colours_in(svg_text):
    return sorted({c.lower() for c in HEX.findall(svg_text)})


def art_size(svg_text):
    m = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', svg_text)
    return float(m.group(1)), float(m.group(2))


def nested(svg_text, box, view=None, align="xMidYMid slice", cmap=None, stroke=1.0, groups=None):
    """The art as a nested <svg> filling `box` (x, y, w, h). view: the part of the art to show
    (x, y, w, h in art units, default all of it). groups: {id prefix: colour} applied after
    cmap (a layer that shares a colour with another layer but must change alone)."""
    text = re.sub(r"^<\?xml[^>]*\?>\s*", "", svg_text)
    if cmap is not None:
        text = recolour(text, cmap)
    for prefix, fill in (groups or {}).items():
        text = group_fill(text, prefix, fill)
    text = scale_strokes(text, stroke)
    aw, ah = art_size(svg_text)
    vx, vy, vw, vh = view or (0, 0, aw, ah)
    x, y, w, h = box
    tag = '<svg x="%s" y="%s" width="%s" height="%s" viewBox="%s %s %s %s" preserveAspectRatio="%s" overflow="hidden">' % (
        fmt(x), fmt(y), fmt(w), fmt(h), fmt(vx), fmt(vy), fmt(vw), fmt(vh), align)
    return OPEN_TAG.sub(lambda m: tag, text, count=1).strip()


# ------------------------------------------------------------------ shapes (path data)


def circle_d(cx, cy, r):
    return "M%s %sA%s %s 0 1 0 %s %sA%s %s 0 1 0 %s %sZ" % (
        fmt(cx - r), fmt(cy), fmt(r), fmt(r), fmt(cx + r), fmt(cy), fmt(r), fmt(r), fmt(cx - r), fmt(cy))


def arch_d(x, y, w, h):
    """A window arch: a rectangle whose top is a half circle (the box is x, y, w, h)."""
    r = w / 2
    return "M%s %sL%s %sA%s %s 0 0 1 %s %sL%s %sZ" % (
        fmt(x), fmt(y + h), fmt(x), fmt(y + r), fmt(r), fmt(r), fmt(x + w), fmt(y + r), fmt(x + w), fmt(y + h))


def pill_d(x, y, w, h):
    """A tall pill: a rectangle with a half circle at the top and at the bottom."""
    r = w / 2
    return "M%s %sA%s %s 0 0 1 %s %sL%s %sA%s %s 0 0 1 %s %sZ" % (
        fmt(x), fmt(y + r), fmt(r), fmt(r), fmt(x + w), fmt(y + r), fmt(x + w), fmt(y + h - r),
        fmt(r), fmt(r), fmt(x), fmt(y + h - r))


def polygon_d(points):
    return "M" + "L".join("%s %s" % (fmt(px), fmt(py)) for px, py in points) + "Z"


def hexagon_points(cx, cy, r, pointy=True):
    off = -90 if pointy else 0
    return [(cx + r * math.cos(math.radians(off + 60 * k)), cy + r * math.sin(math.radians(off + 60 * k))) for k in range(6)]


def shape_bounds(kind, *a):
    """(x0, y0, x1, y1) of a shape given as in shape_d."""
    if kind == "circle":
        cx, cy, r = a
        return cx - r, cy - r, cx + r, cy + r
    if kind in ("arch", "pill"):
        x, y, w, h = a
        return x, y, x + w, y + h
    if kind in ("hexagon", "hexagon-flat"):
        pts = hexagon_points(*a, pointy=(kind == "hexagon"))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)
    raise ValueError(kind)


def shape_d(kind, *a):
    if kind == "circle":
        return circle_d(*a)
    if kind == "arch":
        return arch_d(*a)
    if kind == "pill":
        return pill_d(*a)
    if kind == "hexagon":
        return polygon_d(hexagon_points(*a))
    if kind == "hexagon-flat":
        return polygon_d(hexagon_points(*a, pointy=False))
    raise ValueError(kind)


# ------------------------------------------------------------------ the wrapper


class Canvas:
    def __init__(self, width, height, background):
        self.width, self.height = int(width), int(height)
        self.background = background.lower()
        self.defs = []
        self.body = []
        self._n = 0
        self.extent = []  # (x0, y0, x1, y1) of everything drawn, for the margin check

    def clipped(self, kind, shape_args, content, fill=None):
        """content (a string of SVG elements) clipped to a shape; fill: a flat colour drawn
        inside the shape first (the sky behind a landscape)."""
        self._n += 1
        cid = "clip%d" % self._n
        d = shape_d(kind, *shape_args)
        self.defs.append('<clipPath id="%s"><path d="%s"/></clipPath>' % (cid, d))
        inner = ('<path d="%s" fill="%s"/>' % (d, fill)) if fill else ""
        self.body.append('<g clip-path="url(#%s)">%s%s</g>' % (cid, inner, content))
        self.extent.append(shape_bounds(kind, *shape_args))
        return self

    def place(self, content, bounds):
        """Content drawn as is; bounds: its extent on the canvas (x0, y0, x1, y1)."""
        self.body.append(content)
        self.extent.append(tuple(bounds))
        return self

    def margin(self):
        """The smallest planned distance from any drawn shape to an edge of the canvas."""
        if not self.extent:
            return min(self.width, self.height) / 2
        x0 = min(e[0] for e in self.extent)
        y0 = min(e[1] for e in self.extent)
        x1 = max(e[2] for e in self.extent)
        y1 = max(e[3] for e in self.extent)
        return min(x0, y0, self.width - x1, self.height - y1)

    def to_string(self):
        w, h = self.width, self.height
        out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (w, h, w, h)]
        out.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' % (w, h, self.background))
        if self.defs:
            out.append("<defs>" + "".join(self.defs) + "</defs>")
        out.extend(self.body)
        out.append("</svg>")
        return "\n".join(out) + "\n"
