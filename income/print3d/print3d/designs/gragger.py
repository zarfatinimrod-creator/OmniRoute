"""D4: Purim gragger (ratchet noisemaker), print-in-place, two bodies, axis vertical.

Rotor (handle + axle + ratchet wheel) and frame (box with a leaf-spring tongue) are printed
together, 0.4 mm apart. The wheel stands on the bed; above it the rotor narrows in a 45 degree
cone to the axle. The frame's roof follows that cone (45 degrees), and a double cone (bicone)
on the axle sits in a matching groove in the frame's boss, so the frame is held both ways on
the axle with no overhang flatter than 45 degrees. The tongue is a straight leaf 1.2 mm thick
whose rounded tip reaches 3.0 mm inside the tooth tips; turning the frame anticlockwise (seen
from the handle end) makes it ride up the gentle flank and snap off each tooth.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box

from .. import solid
from . import Part

TEETH = 12
TIP_R = 22.0  # wheel d 44
ROOT_R = 18.0  # tooth 4
BAND_H = 11.0  # teeth band height
TONGUE_T = 1.2
TONGUE_H = 10.0
OVERLAP = 3.0  # radial overlap of the tongue tip with the tooth tips
CLEAR = 0.4
AXLE_R = 6.0  # axle d 12
HANDLE_R = 11.0  # handle d 22
HEIGHT = 150.0
FRAME_W, FRAME_D, FRAME_R = 60.0, 50.0, 6.0
FRAME_OX = 5.0  # frame centre offset along x (room for the tongue)
WALL = 2.4
FRAME_WALL_H = 12.5  # straight walls before the 45 degree roof
BOSS_R = 11.0
CAVITY_R = TIP_R + 0.6
# rotor profile heights
BICONE = (31.0, 33.5, 36.0, 8.5)  # z start, z equator, z end, equator radius
BOSS_TOP = 38.0
FLARE = (39.0, 44.0)
ANCHOR = (32.0, -19.0)  # end of the tongue's free length (then 4 mm into the wall)
TIP_ANGLE = -62.0  # degrees, polar angle of the tongue tip
TIP_PHASE = 3.5  # degrees past the radial flank where the tip rests at print time


def tooth_profile(phase=0.0, step=0.5):
    """Ratchet outline: per 30 degree pitch a root flat (4 deg), a gentle flank rising to the
    tip (24 deg), a tip flat (2 deg) and a radial drop."""
    pts = []
    pitch = 360.0 / TEETH
    for k in range(TEETH):
        a0 = phase + k * pitch
        seq = [(a0, ROOT_R), (a0 + 4, ROOT_R)]
        n = 24
        for i in range(1, n + 1):
            seq.append((a0 + 4 + 24 * i / n, ROOT_R + (TIP_R - ROOT_R) * i / n))
        seq.append((a0 + 30 - 1e-3, TIP_R))
        for a, r in seq:
            t = math.radians(a)
            pts.append((r * math.cos(t), r * math.sin(t)))
    return Polygon(pts)


def rotor_profile():
    """(r, z) half profile of the rotor above the teeth band."""
    z0, ze, z1, re = BICONE
    # the cone starts 0.3 inside the tooth tips and 1 mm down in the wheel, so no edge of the
    # revolved part lies exactly on the extruded teeth (that would pinch the mesh)
    r0 = TIP_R - 0.3
    return Polygon([(0, BAND_H - 1.0), (ROOT_R - 1.0, BAND_H - 1.0), (ROOT_R - 1.0, BAND_H),
                    (r0, BAND_H), (AXLE_R, BAND_H + r0 - AXLE_R), (AXLE_R, z0), (re, ze),
                    (AXLE_R, z1), (AXLE_R, FLARE[0]), (HANDLE_R, FLARE[1]),
                    (HANDLE_R, HEIGHT - 2.0), (HANDLE_R - 2.0, HEIGHT), (0, HEIGHT)])


def tongue_geometry():
    """Tip centre T, unit axis u (tip -> anchor), outward normal n, free length L."""
    t = math.radians(TIP_ANGLE)
    rc = TIP_R - OVERLAP + TONGUE_T / 2
    tip = np.array([rc * math.cos(t), rc * math.sin(t)])
    a = np.array(ANCHOR)
    u = (a - tip) / np.linalg.norm(a - tip)
    n = np.array([u[1], -u[0]])
    mid = tip + u * np.linalg.norm(a - tip) / 2
    if n @ mid < 0:
        n = -n
    return tip, u, n, float(np.linalg.norm(a - tip))


def tongue_poly():
    tip, u, n, length = tongue_geometry()
    end = tip + u * (length + 4.0)
    line = LineString([tuple(tip), tuple(end)])
    return line.buffer(TONGUE_T / 2, quad_segs=8, cap_style="flat").union(
        Point(tuple(tip)).buffer(TONGUE_T / 2, quad_segs=8))


def tip_zone(depth=6.0):
    """Region around the last `depth` mm of the tongue (for the engagement check)."""
    tip, u, n, length = tongue_geometry()
    return LineString([tuple(tip - u * 2), tuple(tip + u * depth)]).buffer(3.0, cap_style="flat")


def _pocket():
    tip, u, n, length = tongue_geometry()
    pts = [tip - u * 3 - n * 1.6, tip + u * (length - 3) - n * 1.6,
           tip + u * (length - 3) + n * 4.6, tip - u * 3 + n * 4.6]
    return Polygon([tuple(p) for p in pts])


def _hip(poly, z0, step=0.25, base=None):
    """Convex solid: the outline from `base` (default z0 - 1.5) up to z0, then sides rising
    inward at 45 degrees (a hip roof)."""
    layers = [(poly, z0 - 1.5 if base is None else base), (poly, z0)]
    d = step
    while True:
        g = poly.buffer(-d, join_style="mitre")
        if g.is_empty or g.area < 1e-3:
            break
        layers.append((g, z0 + d))
        d += step
    return solid.prism_hull(layers)


def make(phase=None):
    if phase is None:
        phase = TIP_ANGLE - TIP_PHASE
    wheel = solid.extrude(tooth_profile(phase), 0.0, BAND_H)
    rotor = wheel + solid.revolve(rotor_profile())

    outer2d = solid.rounded_rect(FRAME_W, FRAME_D, FRAME_R, FRAME_OX, 0.0)
    outer = solid.union([
        _hip(outer2d, FRAME_WALL_H, step=0.5, base=0.0),  # walls + 45 degree roof, one hull
        solid.extrude(solid.circle(BOSS_R, n=96), 20.0, BOSS_TOP),
    ])
    cav_profile = Polygon([(0, -1), (CAVITY_R, -1), (CAVITY_R, BAND_H),
                           (0, BAND_H + CAVITY_R)])
    pocket = _pocket()
    # pocket walls and 45 degree roof as one hull; its top edge (11.25) is kept off the cavity's
    # cylinder-to-cone edge (11.0) so the two never share an edge
    cavity = solid.union([
        solid.revolve(cav_profile),
        _hip(pocket, TONGUE_H + 1.25, base=-1.0),
    ])
    clearance = solid.revolve(rotor_profile().buffer(CLEAR, join_style="mitre", mitre_limit=5)
                              .intersection(box(0, BAND_H - 0.5, 40, HEIGHT + 5)))
    frame = outer - cavity - clearance
    frame = frame + (solid.extrude(tongue_poly(), 0.0, TONGUE_H)
                     ^ solid.extrude(outer2d.buffer(-0.5), -1, TONGUE_H + 1))
    both = rotor + frame
    tip, u, n, length = tongue_geometry()
    return Part(stem="gragger-print-in-place", design="D4",
                title="Purim gragger, print-in-place", man=both, bodies=2,
                meta=dict(phase=phase, tongue_length=round(length, 2), tongue_t=TONGUE_T,
                          frame_height=BOSS_TOP, height=HEIGHT),
                ), rotor, frame
