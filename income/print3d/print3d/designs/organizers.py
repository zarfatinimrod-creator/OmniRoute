"""D10 cable clips, D11 desk-edge clips, D12 headphone hooks, D14 cord wraps, D15 cable dock.

All are 2D profiles extruded straight, printed on their side (profile on the bed), so
nothing overhangs. `display` stands them up in use pose (profile y -> up).
"""
import math

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from .. import solid
from . import Part

USE = solid.mat_rot("x", 90.0)  # profile (x, y) on the bed -> (x, depth, up)


def _round(g, r):
    """Round convex and concave corners of a profile by r."""
    return g.buffer(-r, join_style="round").buffer(2 * r, join_style="round").buffer(-r)


def _annulus(cx, cy, ri, ro):
    return Point(cx, cy).buffer(ro, quad_segs=24).difference(Point(cx, cy).buffer(ri, quad_segs=24))


def _profile_part(stem, design, title, prof, depth, bridges=(), meta=None):
    man = solid.extrude(prof, 0.0, depth)
    return Part(stem=stem, design=design, title=title, man=man, display=USE.copy(),
                bridges=list(bridges), meta=meta or {})


# ------------------------------------------------------------------ D10

def cable_clip(d):
    ri = (d + 0.3) / 2
    ro = ri + 1.6
    base = box(-9.0, 0.0, 9.0, 2.0)
    cy = 2.0 + ri
    ring = _annulus(0.0, cy, ri, ro).difference(box(-0.75 * d / 2, cy, 0.75 * d / 2, cy + ro + 1))
    prof = unary_union([base, ring]).difference(Point(0, cy).buffer(ri, quad_segs=24))
    return _profile_part("cable-clip-%gmm" % d, "D10", "Adhesive cable clip for %g mm cables" % d,
                         prof, 18.0, meta=dict(cable=d))


# ------------------------------------------------------------------ D11 / D12 jaws

def _jaws(desk, jaw_len):
    g = desk - 0.5
    t = 4.0
    shape = unary_union([box(0, -t, jaw_len, 0), box(0, g, jaw_len, g + t), box(-t, -t, 0, g + t)])
    return _round(shape, 1.0), g, t


def desk_clip(desk):
    shape, g, t = _jaws(desk, 25.0)
    ri, wall = 3.15, 1.6
    rings = []
    for cy in (g * 0.22, g * 0.78):
        cx = -t - ri + 0.6
        ring = _annulus(cx, cy, ri, ri + wall).difference(
            box(cx - ri - wall - 1, cy - 4.5 / 2, cx, cy + 4.5 / 2))
        rings.append(ring)
    prof = unary_union([shape] + rings)
    for cy in (g * 0.22, g * 0.78):
        prof = prof.difference(Point(-t - ri + 0.6, cy).buffer(ri, quad_segs=24))
    return _profile_part("desk-edge-cable-clip-%gmm-desk" % desk, "D11",
                         "Desk-edge cable clip for a %g mm desk" % desk, prof, 20.0,
                         meta=dict(desk=desk, gap=g))


def _j_hook(x_arm, y_top):
    """Arm from y_top down 45 mm at x_arm..x_arm+4, then a J (inner r 15) toward +x."""
    ri, ro = 15.0, 19.0
    y_c = y_top - 45.0
    cx = x_arm + ro
    arm = box(x_arm, y_c, x_arm + 4.0, y_top)
    lower = _annulus(cx, y_c, ri, ro).intersection(box(cx - ro - 1, y_c - ro - 1, cx + ro + 1, y_c))
    lip = box(cx + ri, y_c - 0.01, cx + ro, y_c + 8.0)
    end = Point(cx + (ri + ro) / 2, y_c + 8.0).buffer(2.0, quad_segs=16)
    return unary_union([arm, lower, lip, end])


def _teardrop_xz(cx, cz, r):
    """Teardrop (point up) in the (x, z) plane for a horizontal hole printed without support."""
    c = Point(cx, cz).buffer(r, quad_segs=24)
    tip = Polygon([(cx - r * math.cos(math.radians(45)), cz + r * math.sin(math.radians(45))),
                   (cx + r * math.cos(math.radians(45)), cz + r * math.sin(math.radians(45))),
                   (cx, cz + r * math.sqrt(2))])
    return c.union(tip)


def hook_screw():
    plate = box(0.0, -4.0, 60.0, 0.0)
    prof = _round(unary_union([plate, _j_hook(56.0, -4.0 + 0.01)]), 0.8)
    man = solid.extrude(prof, 0.0, 25.0)
    for x in (12.0, 44.0):
        td = _teardrop_xz(x, 12.5, 2.0)
        cut = solid.extrude(td, 0.0, 10.0)  # (x, z) section along +z'
        cut = solid.apply_mat(cut, solid.mat_rot("x", 90.0)).translate([0.0, 3.0, 0.0])
        man = man - cut
    return Part(stem="headphone-hook-screw", design="D12", title="Under-desk headphone hook, screw-on",
                man=man, display=USE.copy(), meta=dict(mount="screw"))


def hook_clamp(desk):
    shape, g, t = _jaws(desk, 30.0)
    prof = _round(unary_union([shape, _j_hook(-t, -t + 0.01)]), 0.8)
    return _profile_part("headphone-hook-clamp-%gmm-desk" % desk, "D12",
                         "Headphone hook that clamps on a %g mm desk" % desk, prof, 25.0,
                         meta=dict(mount="clamp", desk=desk, gap=g))


# ------------------------------------------------------------------ D14

def cord_wrap(length):
    e = {70: 10.0, 55: 9.0, 40: 8.0}[length]
    half = length / 2.0
    shape = unary_union([box(-half, -12.5, -half + e, 12.5), box(half - e, -12.5, half, 12.5),
                         box(-half, -6.0, half, 6.0)])
    shape = _round(shape, 2.0)
    slit = box(-half + e / 2 - 1.2, 4.5, -half + e / 2 + 1.2, 13.0)
    slit = slit.union(Point(-half + e / 2, 4.5).buffer(1.2, quad_segs=12))
    key = box(half - e / 2 - 1.4, -13.0, half - e / 2 + 1.4, -6.5)
    key = key.union(Point(half - e / 2, -6.5).buffer(2.5, quad_segs=16))
    prof = shape.difference(slit).difference(key)
    return _profile_part("cord-wrap-%dmm" % length, "D14", "Cord wrap, %d mm" % length, prof, 3.0,
                         meta=dict(length=length))


# ------------------------------------------------------------------ D15

DOCK_SLOTS = (3.5, 4.5, 5.5, 4.5, 3.5)


def cable_dock():
    shape = _round(box(-45.0, 0.0, 45.0, 20.0), 3.0)
    for i, d in enumerate(DOCK_SLOTS):
        x = -36.0 + 18.0 * i
        dh = d + 0.4
        cy = 20.0 - 3.0 - dh / 2
        shape = shape.difference(Point(x, cy).buffer(dh / 2, quad_segs=24))
        shape = shape.difference(box(x - 0.375 * d, cy, x + 0.375 * d, 21.0))
    prof = _round(shape, 0.4)
    return _profile_part("cable-dock-5-slots", "D15", "Cable dock, 5 keyhole slots", prof, 25.0,
                         meta=dict(slots=DOCK_SLOTS))


def clips():
    return [cable_clip(d) for d in (3, 5, 7)]


def make_all():
    return (clips() + [desk_clip(18), desk_clip(25), hook_screw(), hook_clamp(18), hook_clamp(25)]
            + [cord_wrap(n) for n in (70, 55, 40)] + [cable_dock()])
