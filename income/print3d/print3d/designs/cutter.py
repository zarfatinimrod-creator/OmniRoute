"""D1: Hebrew letter cookie cutters, 27 letters in sizes L and M.

Built in use pose (blade tip at z = 0, lip on top), then turned 180 degrees about X for
printing (lip on the bed, blade up). The inner face of the blade follows the letter
footprint D exactly, so the cookie is D; the blade grows outward from D.
"""
from shapely.affinity import translate
from shapely.geometry import Polygon, box
from shapely.ops import nearest_points, unary_union

from .. import solid, strokes
from . import Part

SIZES = {
    # band height (545 units), stroke width W, total height
    "L": dict(size=70.0, width=14.0, height=14.0),
    "M": dict(size=50.0, width=10.0, height=12.0),
}
TIP_T = 1.0  # blade thickness over the last 2 mm
TIP_H = 2.0
BLADE_T = 1.6  # blade thickness above the tip
LIP_T = 2.0  # lip thickness
LIP_OUT = 4.0  # lip width outward from the blade
LIP_IN = 2.5  # lip width inward inside a counter
COUNTER_MIN = 150.0  # mm2; smaller counters are filled
BRIDGE_W = 4.0
SIMPLIFY = 0.02


def footprint(ch, size):
    """Centred letter footprint D for size "L"/"M" with small counters filled, plus the list of
    kept counters (as polygons)."""
    p = SIZES[size]
    d0 = strokes.letter_shape(ch, p["size"], p["width"])
    minx, miny, maxx, maxy = d0.bounds
    d0 = translate(d0, -(minx + maxx) / 2, -(miny + maxy) / 2)
    polys, holes = [], []
    for poly in strokes.as_polygons(d0):
        keep = []
        for ring in poly.interiors:
            h = Polygon(ring)
            if h.area >= COUNTER_MIN:
                keep.append(ring)
                holes.append(h)
        polys.append(Polygon(poly.exterior, keep))
    return unary_union(polys), holes


def _connect(region):
    """Join separate parts of a footprint with 4 mm bridges between nearest points."""
    parts = strokes.as_polygons(region)
    extra = []
    while len(parts) > 1:
        a = parts[0]
        rest = unary_union(parts[1:])
        p, q = nearest_points(a, rest)
        from shapely.geometry import LineString
        extra.append(LineString([p, q]).buffer(BRIDGE_W / 2, cap_style="flat").buffer(0.6))
        parts = strokes.as_polygons(unary_union([region] + extra))
        region = unary_union(parts)
    return region, extra


def regions(ch, size):
    """2D regions (use pose): tip ring, upper blade ring, lip area, and D itself."""
    d, holes = footprint(ch, size)
    outer = unary_union([Polygon(p.exterior) for p in strokes.as_polygons(d)])
    tip = d.buffer(TIP_T, quad_segs=8).difference(d).simplify(SIMPLIFY / 2)
    upper = d.buffer(BLADE_T, quad_segs=8).difference(d).simplify(SIMPLIFY)
    lip = outer.buffer(BLADE_T + LIP_OUT, quad_segs=8).difference(outer)
    bridges = []
    for h in holes:
        lip = lip.union(h.difference(h.buffer(-(BLADE_T + LIP_IN), join_style="mitre")))
        c = h.centroid
        minx, miny, maxx, maxy = outer.bounds
        band = box(minx - 10, c.y - BRIDGE_W / 2, maxx + 10, c.y + BRIDGE_W / 2)
        br = band.intersection(outer.buffer(BLADE_T + LIP_OUT)).difference(
            h.buffer(-(BLADE_T + LIP_IN), join_style="mitre"))
        bridges.append(br)
    lip = unary_union([lip, upper] + bridges)
    lip, joins = _connect(lip)
    lip = lip.simplify(SIMPLIFY)
    return dict(d=d, holes=holes, tip=tip, upper=upper, lip=lip, bridges=bridges + joins)


def make(ch, size):
    p = SIZES[size]
    h = p["height"]
    r = regions(ch, size)
    use = solid.union([
        solid.extrude(r["tip"], 0.0, TIP_H),
        solid.extrude(r["upper"], TIP_H, h),
        solid.extrude(r["lip"], h - LIP_T, h),
    ])
    flip = solid.mat_rot_x180()
    flip[2, 3] = h  # print = R * use + (0, 0, h)
    printed = solid.apply_mat(use, flip)
    display = solid.mat_translate(0, 0, h) @ solid.mat_rot_x180()
    name = strokes.slug(ch)
    return Part(stem="cutter-%s-%s" % (size, name), design="D1",
                title="Hebrew letter %s (%s) cookie cutter, size %s" % (name, ch, size),
                man=printed, display=display,
                meta=dict(letter=ch, size=size, height=h, band_mm=p["size"], width=p["width"],
                          counters=len(r["holes"])))


def make_all(sizes=("L", "M")):
    return [make(ch, s) for s in sizes for ch in strokes.ORDER]
