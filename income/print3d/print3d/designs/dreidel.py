"""D5 / D6: dreidel with engraved letters, Israel (nun gimel he pe) and abroad (nun gimel he
shin). Built in use pose (tip down, handle up), printed handle-down.

Faces, in reading order going round to the reader's left (right to left): front (-y), left
(-x), back (+y), right (+x). Letters stand upright when the dreidel stands on its tip.
"""
import math

import numpy as np
from shapely.affinity import translate

from .. import solid, strokes
from . import Part

CUBE = 26.0
EDGE_R = 2.0
HANDLE_D, HANDLE_L = 7.0, 16.0
TIP_R = 2.0
LETTER = 16.0  # band height
LETTER_W = 2.4
DEPTH = 0.8
VERSIONS = {"israel": "נגהפ", "abroad": "נגהש"}
FACES = [(0.0, -1.0), (-1.0, 0.0), (0.0, 1.0), (1.0, 0.0)]  # outward normals, reading order


def dims():
    half = CUBE / 2
    corner = (half - EDGE_R) * math.sqrt(2) + EDGE_R
    shoulder = corner - HANDLE_D / 2  # 45 degrees at the corners, steeper elsewhere
    # the tip ball (centre TIP_R*sqrt2 above the 45 degree pyramid's apex) touches z = 0
    tip_low = TIP_R * (math.sqrt(2) - 1)
    z_body0 = half - tip_low
    z_body1 = z_body0 + CUBE
    z_handle0 = z_body1 + shoulder
    return dict(half=half, z_body0=z_body0, z_body1=z_body1, z_handle0=z_handle0,
                z_top=z_handle0 + HANDLE_L, ball_z=TIP_R)


def face_matrix(normal, d):
    """Local letter frame -> world: x to the reader's right, y up, z' into the body."""
    nx, ny = normal
    n = np.array([nx, ny, 0.0])
    right = np.cross([0.0, 0.0, 1.0], n)
    m = np.eye(4)
    m[:3, 0] = right
    m[:3, 1] = [0.0, 0.0, 1.0]
    m[:3, 2] = -n
    m[:3, 3] = n * (d["half"] + 1.0) + np.array([0.0, 0.0, (d["z_body0"] + d["z_body1"]) / 2])
    return m


H_CLOSE = 0.9  # horizontal gaps under 0.9 mm between strokes are filled (no thin ridge stands)


def letter_raw(ch):
    """Strokes footprint centred on its own width and on the letter band (the C10 reference)."""
    g = strokes.letter_shape(ch, LETTER, LETTER_W)
    minx, _, maxx, _ = g.bounds
    return translate(g, -(minx + maxx) / 2, -LETTER / 2)


def letter_local(ch):
    """The engraved footprint: the strokes footprint with horizontal gaps under 0.9 mm closed."""
    return solid.h_close(letter_raw(ch), H_CLOSE)


def make(version):
    d = dims()
    sq = solid.rounded_rect(CUBE, CUBE, EDGE_R)
    import manifold3d as m3
    # tip ball, pyramid, body and shoulder are convex: one hull, so no faces of separate solids
    # meet (coincident faces leave duplicate vertices in the mesh). The hull stops 0.5 mm into
    # the handle at a smaller circle, so the handle cylinder meets the shoulder on a slanted
    # surface, never on a shared face or edge. (A hull that took the handle's top circle too
    # would swallow the handle into one tall cone.)
    ball = m3.Manifold.sphere(TIP_R, 48).translate([0, 0, d["ball_z"]])
    pts = [ball.to_mesh().vert_properties[:, :3]]
    sqv = np.asarray(sq.exterior.coords)[:-1]
    for z in (d["z_body0"], d["z_body1"]):
        pts.append(np.column_stack([sqv, np.full(len(sqv), z)]))
    hv = np.asarray(solid.circle(HANDLE_D / 2 - 0.5, n=48).exterior.coords)[:-1]
    pts.append(np.column_stack([hv, np.full(len(hv), d["z_handle0"] + 0.5)]))
    body = m3.Manifold.hull_points(np.vstack(pts))
    handle = solid.extrude(solid.circle(HANDLE_D / 2, n=64), d["z_handle0"] - 1.5, d["z_top"])
    man = solid.union([body, handle])
    cuts = []
    for ch, normal in zip(VERSIONS[version], FACES):
        cut = solid.extrude(letter_local(ch), 0.0, 1.0 + DEPTH)
        cuts.append(solid.apply_mat(cut, face_matrix(normal, d)))
    man = man - solid.union(cuts)
    use = man
    zmin = use.bounding_box()[2]
    if abs(zmin) > 1e-3:
        raise ValueError("dreidel tip is not at z = 0 (%.4f)" % zmin)
    top = use.bounding_box()[5]
    flip = solid.mat_rot_x180()
    flip[2, 3] = top
    printed = solid.apply_mat(use, flip)
    display = solid.mat_translate(0, 0, top) @ solid.mat_rot_x180()
    label = "Israel" if version == "israel" else "abroad"
    return Part(stem="dreidel-%s" % version, design="D5" if version == "israel" else "D6",
                title="Dreidel, %s version (%s)" % (label, " ".join(VERSIONS[version])),
                man=printed, display=display,
                meta=dict(letters=VERSIONS[version], top=top))


def make_all():
    return [make("israel"), make("abroad")]
