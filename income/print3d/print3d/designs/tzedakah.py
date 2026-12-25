"""D8: tzedakah (charity) box with raised Hebrew front text and a slide-out bottom panel.

Built in use pose (bottom at z = 0, coin slot on top, text on the front face y = -35), then
printed top-down. The panel slides in through a slot in the bottom of the front wall and
rests on two 45 degree rails; a small ridge on it clicks behind the front wall.
"""
from shapely.geometry import Polygon, box

from .. import solid, strokes
from . import Part

SIZE = 70.0
HEIGHT = 90.0
WALL = 2.0
COIN_SLOT = (32.0, 4.5)
TEXT = "צדקה"
TEXT_BAND = 14.0
TEXT_W = 2.4
TEXT_H = 1.2
TEXT_Z = 52.0  # centre of the letter band on the front
PANEL_T = 2.4
RAIL = 4.0  # rail width at z = 0 (45 degree slope up to the wall)
CLEAR = 0.30
DETENT = 0.4
RIDGE_R = 0.8


def _along_y(section_xz, y0, y1):
    man = solid.extrude(section_xz, 0.0, y1 - y0)
    return solid.apply_mat(man, solid.mat_rot("x", 90.0)).translate([0.0, y1, 0.0])


def panel_section():
    inner = SIZE / 2 - WALL
    a = inner - RAIL - CLEAR * 2 ** 0.5  # half width at the panel's bottom face
    return Polygon([(-a, 0.0), (a, 0.0), (a + PANEL_T, PANEL_T), (-a - PANEL_T, PANEL_T)]), a


def box_body():
    half = SIZE / 2
    inner = half - WALL
    outer2d = solid.rounded_rect(SIZE, SIZE, 4.0)
    inner2d = solid.rounded_rect(SIZE - 2 * WALL, SIZE - 2 * WALL, 2.0)
    man = solid.extrude(outer2d, 0.0, HEIGHT) - solid.extrude(inner2d, -1.0, HEIGHT - WALL)
    man = man - solid.extrude(solid.rounded_rect(COIN_SLOT[0], COIN_SLOT[1], COIN_SLOT[1] / 2),
                              HEIGHT - WALL - 1, HEIGHT + 1)
    # 45 degree rails on the left and right walls
    for sx in (-1.0, 1.0):
        tri = Polygon([(sx * inner, 0.0), (sx * (inner - RAIL), 0.0), (sx * inner, RAIL)])
        man = man + _along_y(tri.buffer(0.01, join_style="mitre").intersection(
            box(-half, 0, half, RAIL)), -half + 0.5, half - 1.0)
    sec, a = panel_section()
    slot = sec.buffer(CLEAR, join_style="mitre").intersection(box(-half, -1, half, PANEL_T + CLEAR))
    man = man - _along_y(slot.union(box(-a - PANEL_T - 0.4, -1, a + PANEL_T + 0.4, 0)),
                         -half - 1, -inner + 0.01)
    # ridge recess is not needed: the ridge clicks behind the inner face of the front wall
    # on a vertical face: drop horizontal chords under 0.9 mm (cap tips), so no slice of the
    # raised letters is thinner than a wall
    word = solid.h_open(strokes.word_shape(TEXT, TEXT_BAND, TEXT_W), 0.9)
    raised = solid.extrude(word, 0.0, TEXT_H + 0.2)  # in (x, z') then stood up on the front
    m = solid.mat_rot("x", 90.0)  # (x, y', z') -> (x, -z', y')
    raised = solid.apply_mat(raised, m).translate([0.0, -half + 0.2, TEXT_Z])
    return man + raised


def panel():
    half = SIZE / 2
    inner = half - WALL
    sec, a = panel_section()
    y0, y1 = -half, inner - CLEAR
    man = _along_y(sec, y0, y1)
    import manifold3d as m3
    ridge_y = -inner + CLEAR + RIDGE_R + 0.6
    ridge = m3.Manifold.cylinder(30.0, RIDGE_R, RIDGE_R, 32).rotate([0, 90, 0]).translate(
        [-15.0, ridge_y, PANEL_T + CLEAR + DETENT - RIDGE_R])
    man = (man + (ridge ^ solid.extrude(box(-20, -half, 20, half), PANEL_T - 0.01, 10)))
    notch = solid.extrude(solid.circle(7.0, 0.0, -half, n=48), -1.0, PANEL_T + 1.0)
    return man - notch


def make_all():
    use = box_body()
    flip = solid.mat_rot_x180()
    flip[2, 3] = HEIGHT
    printed = solid.apply_mat(use, flip)
    display = solid.mat_translate(0, 0, HEIGHT) @ solid.mat_rot_x180()
    p = panel()
    return [Part(stem="tzedakah-box", design="D8", title="Tzedakah box with Hebrew front",
                 man=printed, display=display, meta=dict(text=TEXT)),
            Part(stem="tzedakah-box-bottom-panel", design="D8",
                 title="Tzedakah box slide-out bottom panel", man=p)]
