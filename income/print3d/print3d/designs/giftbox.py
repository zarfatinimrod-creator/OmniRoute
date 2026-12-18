"""D9: mishloach manot gift box (for wrapped sweets) with a flat lid reading "פורים שמח"."""

from .. import solid, strokes
from . import Part

L, W, H = 120.0, 80.0, 50.0
WALL = 2.0
FLOOR = 2.0
LEDGE = 1.5  # ledge width, its underside chamfered at 45 degrees
LID_T = 2.0
CLEAR = 0.30
TEXT = "פורים שמח"
TEXT_BAND = 13.0
TEXT_W = 2.4
TEXT_H = 1.0
NOTCH_R = 9.0


def box_part():
    outer = solid.rounded_rect(L, W, 6.0)
    inner = solid.rounded_rect(L - 2 * WALL, W - 2 * WALL, 4.0)
    man = solid.extrude(outer, 0.0, H) - solid.extrude(inner, FLOOR, H + 1)
    z_top = H - LID_T
    ring = solid.extrude(inner, z_top - LEDGE, z_top) - solid.prism_hull(
        [(inner, z_top - LEDGE - 0.001), (inner.buffer(-LEDGE, join_style="mitre"), z_top)])
    man = man + ring
    import manifold3d as m3
    notch = m3.Manifold.cylinder(WALL * 4, NOTCH_R, NOTCH_R, 64).rotate([90, 0, 0]).translate(
        [0.0, -W / 2 + WALL * 2, H])
    man = man - notch
    return Part(stem="mishloach-manot-box", design="D9", title="Mishloach manot gift box",
                man=man, meta=dict(inner=(L - 2 * WALL, W - 2 * WALL, H - FLOOR - LID_T)))


def lid_part():
    plate = solid.rounded_rect(L - 2 * WALL - 2 * CLEAR, W - 2 * WALL - 2 * CLEAR, 4.0 - CLEAR)
    word = strokes.word_shape(TEXT, TEXT_BAND, TEXT_W)
    man = solid.extrude(plate, 0.0, LID_T) + solid.extrude(word, LID_T - 0.2, LID_T + TEXT_H)
    return Part(stem="mishloach-manot-lid", design="D9", title="Lid reading Purim Sameach",
                man=man, meta=dict(text=TEXT))


def make_all():
    return [box_part(), lid_part()]
