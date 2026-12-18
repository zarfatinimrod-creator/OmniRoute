"""Hebrew letter footprints built from the clean-room stroke centre lines.

The only source of Hebrew geometry is `income/tracing-font/data/strokes.json`: straight
segments and sampled arcs on a 1000-unit grid (letter band 0..545, lamed to 710, finals to
-160). A letter shape D is the union of its strokes buffered by W/2 with round caps and joins.
No font file is opened anywhere in this package.
"""
import hashlib
import json
import os

from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PATH = os.path.normpath(os.path.join(HERE, "..", "..", "tracing-font", "data", "strokes.json"))

BAND = 545.0  # units of the letter band (0..545)
TOP = 710.0  # lamed mast
BOTTOM = -160.0  # descenders of the finals

# alphabetical order, each final form right after its letter
ORDER = ["א", "ב", "ג", "ד", "ה", "ו", "ז", "ח", "ט", "י", "כ", "ך", "ל", "מ", "ם",
         "נ", "ן", "ס", "ע", "פ", "ף", "צ", "ץ", "ק", "ר", "ש", "ת"]

_cache = {}


def strokes_path():
    return os.environ.get("PRINT3D_STROKES") or DEFAULT_PATH


def load(path=None):
    """The parsed strokes.json (cached per path)."""
    path = path or strokes_path()
    if path not in _cache:
        with open(path, "rb") as f:
            raw = f.read()
        data = json.loads(raw.decode("utf-8"))
        if len(data["glyphs"]) != 27:
            raise ValueError("strokes.json must hold 27 letters")
        _cache[path] = (data, hashlib.sha256(raw).hexdigest())
    return _cache[path][0]


def sha256(path=None):
    path = path or strokes_path()
    load(path)
    return _cache[path][1]


def name(ch):
    """English name of a letter, e.g. 'final kaf'."""
    return load()["glyphs"][ch]["name"]


def slug(ch):
    return name(ch).replace(" ", "-")


def strokes(ch):
    """The centre lines of one letter: a list of [(x, y), ...] in font units."""
    return [[(float(x), float(y)) for x, y in s] for s in load()["glyphs"][ch]["strokes"]]


def as_polygons(geom):
    """A list of Polygons from any shapely area geometry."""
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon) and not g.is_empty]


def letter_shape(ch, size_mm, width_mm, quad_segs=8, simplify=0.01):
    """Footprint D of a letter in mm: `size_mm` is the height of the 545-unit band, `width_mm`
    the stroke width W. Coordinates keep the strokes' origin (x right, y up, baseline y=0)."""
    s = size_mm / BAND
    parts = []
    for line in strokes(ch):
        pts = [(x * s, y * s) for x, y in line]
        parts.append(LineString(pts).buffer(width_mm / 2.0, quad_segs=quad_segs,
                                            cap_style="round", join_style="round"))
    d = unary_union(parts)
    if simplify:
        d = d.simplify(simplify, preserve_topology=True)
    if not d.is_valid:
        d = d.buffer(0)
    return d


def stroke_lines(ch, size_mm):
    """Centre lines scaled to mm (for engraving outlines)."""
    s = size_mm / BAND
    return [[(x * s, y * s) for x, y in line] for line in strokes(ch)]


def word_shape(text, size_mm, width_mm, gap_mm=None, space_mm=None):
    """Hebrew text (logical order, first letter on the right) as one footprint, centred on
    x by its bounding box and on y by the letter band (0..545 units)."""
    from shapely.affinity import translate as _tr
    gap = width_mm * 0.9 if gap_mm is None else gap_mm
    space = size_mm * 0.45 if space_mm is None else space_mm
    x = 0.0  # right edge of the next letter
    shapes = []
    for ch in text:
        if ch == " ":
            x -= space
            continue
        d = letter_shape(ch, size_mm, width_mm)
        minx, _, maxx, _ = d.bounds
        shapes.append(_tr(d, x - maxx, 0.0))
        x -= (maxx - minx) + gap
    word = unary_union(shapes)
    minx, _, maxx, _ = word.bounds
    return _tr(word, -(minx + maxx) / 2, -size_mm / 2)
