"""D7: mezuzah case for 7, 10, 12 and 15 cm scrolls (scroll not included).

Print-pose axes: x across, y along the case (top end at +y), z out from the wall (back at
z = 0). The back plate (cover) is screwed or taped to the door frame first; the body slides
down onto it along a 45 degree dovetail until the cover's end cap closes the bottom end, and
a small detent bump on each side of the cap clicks into the body.
"""
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .. import solid, strokes
from . import Part

SCROLLS = (7, 10, 12, 15)
CLEAR = 0.30
DETENT = 0.4
COVER_T = 2.4  # channel depth; the plate is COVER_T - CLEAR thick
WALL_END = 3.0
FRONT = 2.4
CEILING_SPAN = 14.0
CHAMFER = 1.5
SHIN = 16.0  # band height of the raised shin
SHIN_W = 2.6
SHIN_H = 1.2
HOLE_D, HEAD_D = 3.5, 7.0


def spec(scroll):
    small = scroll in (7, 10)
    d = 15.0 if small else 18.0
    return dict(scroll=scroll, cavity_len=scroll * 10 + 6.0, d=d,
                width=24.0 if small else 28.0, depth=22.0 if small else 26.0)


def sections(s):
    """Cross-sections in the (x, z) plane: channel trapezoid and cavity outline."""
    w0 = s["d"] + 0.2
    w1 = w0 + 2 * COVER_T
    ceil = s["depth"] - FRONT
    c = (w1 - CEILING_SPAN) / 2
    channel = Polygon([(-w0 / 2, -1.0), (w0 / 2, -1.0), (w0 / 2, 0.0), (w1 / 2, COVER_T),
                       (-w1 / 2, COVER_T), (-w0 / 2, 0.0)])
    cavity = Polygon([(-w1 / 2, COVER_T), (w1 / 2, COVER_T), (w1 / 2, ceil - c),
                      (w1 / 2 - c, ceil), (-w1 / 2 + c, ceil), (-w1 / 2, ceil - c)])
    # one outline for the hollow: the channel's top corners meet the cavity's bottom corners
    hollow = unary_union([channel, cavity])
    return dict(w0=w0, w1=w1, ceil=ceil, channel=channel, cavity=cavity, hollow=hollow)


def _along_y(section_xz, y0, y1):
    """Extrude an (x, z) section along +y from y0 to y1."""
    man = solid.extrude(section_xz, 0.0, y1 - y0)  # section in (x, y'), extruded along z
    m = solid.mat_rot("x", 90.0)  # (x, y', z) -> (x, -z, y')
    return solid.apply_mat(man, m).translate([0.0, y1, 0.0])


BUMP_R = 1.0


def _detent_spots(s, sec):
    """Centres of the two detent bumps in the installed position. A bump stands
    CLEAR + DETENT out of the cap's side face, so it presses DETENT into the body wall while
    the body slides on, then sits in a recess BUMP_R + 0.2 round."""
    y = -_length(s) / 2 + WALL_END / 2
    z = COVER_T + 3.0
    x = sec["w1"] / 2 - CLEAR - BUMP_R + CLEAR + DETENT
    return [(-x, y, z), (x, y, z)]


def _length(s):
    return s["cavity_len"] + 2 * WALL_END


def body(scroll):
    s = spec(scroll)
    sec = sections(s)
    L = _length(s)
    W, D = s["width"], s["depth"]
    import manifold3d as m3
    outer2d = solid.rounded_rect(W, L, 3.0)
    shell = solid.prism_hull([(outer2d, 0.0), (outer2d, D - CHAMFER),
                              (outer2d.buffer(-CHAMFER, join_style="mitre"), D)])
    y_open = -L / 2 - 1.0
    y_top = L / 2 - WALL_END
    man = shell - _along_y(sec["hollow"], y_open, y_top)
    for x, y, z in _detent_spots(s, sec):
        man = man - m3.Manifold.sphere(BUMP_R + 0.2, 32).translate([x, y, z])
    shin = strokes.letter_shape("ש", SHIN, SHIN_W)
    minx, miny, maxx, maxy = shin.bounds
    from shapely.affinity import translate
    shin = translate(shin, -(minx + maxx) / 2, L / 2 - 6.0 - SHIN - (-SHIN_W / 2))
    man = man + solid.extrude(shin, D - 0.2, D + SHIN_H)
    return Part(stem="mezuzah-case-%dcm-body" % scroll, design="D7",
                title="Mezuzah case body for a %d cm scroll" % scroll, man=man,
                bridges=[(sec["ceil"], 20.0)],
                meta=dict(scroll=scroll, cavity_len=s["cavity_len"], cavity_d=s["d"],
                          outer=(W, D, L)))


def cover(scroll):
    s = spec(scroll)
    sec = sections(s)
    L = _length(s)
    w0c = sec["w0"] - 2 * CLEAR * 2 ** 0.5
    t = COVER_T - CLEAR
    plate_xz = Polygon([(-w0c / 2, 0.0), (w0c / 2, 0.0), (w0c / 2 + t, t), (-w0c / 2 - t, t)])
    y0 = -L / 2
    y1 = L / 2 - WALL_END - CLEAR
    import manifold3d as m3
    plate = _along_y(plate_xz, y0, y1)
    trap_ext = Polygon([(-w0c / 2, 0.0), (w0c / 2, 0.0), (w0c / 2 + COVER_T, COVER_T),
                        (-w0c / 2 - COVER_T, COVER_T)])
    hw = sec["w1"] / 2 - CLEAR
    cap_xz = unary_union([trap_ext, sec["cavity"].buffer(-CLEAR, join_style="mitre"),
                          box(-hw, COVER_T - 0.05, hw, COVER_T + CLEAR + 0.05)]).intersection(
        box(-50, t - 0.01, 50, 100))
    cap = _along_y(cap_xz, y0, y0 + WALL_END)
    man = plate + cap
    for x, y, z in _detent_spots(s, sec):
        man = man + m3.Manifold.sphere(BUMP_R, 32).translate([x, y, z])
    holes = []
    for y in (y0 + WALL_END + 12.0, y1 - 12.0):
        holes.append(m3.Manifold.cylinder(t + 2, HOLE_D / 2, HOLE_D / 2, 32).translate([0, y, -1]))
        sink = (HEAD_D - HOLE_D) / 2
        holes.append(m3.Manifold.cylinder(sink + 0.01, HOLE_D / 2, HEAD_D / 2, 48)
                     .translate([0, y, t - sink]))
        holes.append(m3.Manifold.cylinder(1.0, HEAD_D / 2, HEAD_D / 2, 48).translate([0, y, t]))
    man = man - solid.union(holes)
    return Part(stem="mezuzah-case-%dcm-back" % scroll, design="D7",
                title="Mezuzah case back plate for a %d cm scroll" % scroll, man=man,
                meta=dict(scroll=scroll))


def make_all():
    out = []
    for sc in SCROLLS:
        out += [body(sc), cover(sc)]
    return out
