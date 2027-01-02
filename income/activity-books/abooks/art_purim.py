"""Purim drawings: masks, groggers, hamantaschen, crowns, scrolls, gifts and the party.
Same rules as art.py: objects and places only, nobody drawn, Haman never drawn."""
import math

from .art import (OUT, apple, clip_lines, cloud, flower, leaf, note, pattern_parts, plate, ring,
                  wavy)
from .shapes import (Drawing, arc, blob, circle, curve, diff, ellipse, line, mirror, move, place,
                     poly, rect, rot, rrect, spline_points, star, union)


def mask_shape():
    """A party mask: two rounded lobes, a dip at the top, a notch for the nose."""
    outer = blob([(4, 60), (10, 76), (28, 84), (44, 78), (50, 72), (56, 78), (72, 84), (90, 76),
                  (96, 60), (90, 40), (74, 30), (58, 34), (50, 42), (42, 34), (26, 30), (10, 40)])
    holes = union(ellipse(30, 58, 12, 8, 8), ellipse(70, 58, 12, 8, -8))
    return outer, holes


def mask(pattern="dots", fill="purple", stick=True):
    d = Drawing()
    outer, holes = mask_shape()
    if stick:
        d.o(rot(rrect(84, -18, 92, 46, 4), -16, (88, 40)), "gold", OUT)
    d.o(diff(outer, holes), fill, OUT)
    if pattern != "stars":
        d.l(diff(outer.buffer(-6), holes.buffer(5)).boundary, 0.8)
    if pattern == "dots":
        for x, y in ((50, 54), (16, 52), (84, 52), (40, 72), (60, 72)):
            d.p(circle(x, y, 2.6), "k", 0.4)
    elif pattern == "stars":
        for x in (28, 72):
            d.p(star(x, 40, 8, 3.6), "gold", 0.8)
    elif pattern == "diamonds":
        for x, y in ((50, 56), (18, 50), (82, 50)):
            d.p(poly([(x, y + 6), (x + 4, y), (x, y - 6), (x - 4, y)]), "k", 0.5)
    return d


def feather_plume(angle, fill="pink"):
    d = Drawing()
    g = poly(spline_points([(0, 0), (8, 14), (10, 34), (4, 52), (0, 58), (-4, 52), (-10, 34),
                            (-8, 14)], True, 8))
    d.p(rot(g, angle, (0, 0)), fill, 1.0)
    d.l(rot(line([(0, 0), (0, 52)]), angle, (0, 0)), 0.8)
    for y in (28, 40):
        d.l(rot(line([(0, y), (6, y + 6)]), angle, (0, 0)), 0.6)
        d.l(rot(line([(0, y), (-6, y + 6)]), angle, (0, 0)), 0.6)
    return d


def mask_feather():
    d = Drawing()
    for a in (36, 6, -24):                               # one bunch, fanned from one point
        d.extend_from(feather_plume(a, "pink"), dx=22, dy=76)
    d.extend_from(mask(None, "purple", stick=True))
    d.p(circle(22, 78, 8), "gold", 1.0)
    return d


def mask_star():
    return mask("stars", "blue", stick=True)


def two_masks():
    d = Drawing()
    d.l(curve([(4, 22), (30, 8), (62, 20), (92, 6), (124, 18)]), 1.4)
    d.extend_from(place(mask(None, "blue", stick=False), 34, 70, 62, 12))
    d.extend_from(place(mask(None, "purple", stick=True), 92, 46, 66, -10))
    return d


def cog(cx, cy, r_out, r_in, teeth):
    """A ratchet wheel: square teeth between r_in and r_out."""
    pts = []
    step = 2 * math.pi / teeth
    for k in range(teeth):
        a = k * step
        for da, r in ((-0.5, r_in), (-0.22, r_in), (-0.18, r_out), (0.18, r_out), (0.22, r_in)):
            pts.append((cx + r * math.cos(a + da * step), cy + r * math.sin(a + da * step)))
    return poly(pts)


def grogger():
    """A ratchet grogger: a handle, the toothed wheel at its top and the wooden arm that
    swings round it (the swing shown by three short arcs)."""
    d = Drawing()
    for k in range(3):                                   # the arm's swing
        d.l(arc(50, 55, 54 + 6 * k, -4, 34), 1.0)
    d.o(rrect(44, 2, 56, 46, 6), "brown", OUT)            # handle
    for y in (12, 22, 32):
        d.l(line([(44, y), (56, y)]), 0.8)
    arm = rot(rrect(46, 46, 96, 64, 6), 10, (50, 55))
    d.o(arm, "red", OUT)                                  # the swinging arm
    d.l(rot(line([(66, 55), (90, 55)]), 10, (50, 55)), 1.0)
    d.o(cog(50, 55, 15, 11, 8), "gold", OUT)              # the ratchet wheel
    d.p(circle(50, 55, 5), "w", 1.0)                      # its axle
    return d


def hamantasch(fill="wine", angle=0.0):
    d = Drawing()
    tri = poly([(50, 94), (8, 18), (92, 18)])
    soft = tri.buffer(-10).buffer(10)
    d.o(rot(soft, angle, (50, 50)), "beige", OUT)
    filling = poly([(50, 64), (34, 36), (66, 36)]).buffer(3)
    d.p(rot(filling, angle, (50, 50)), fill, 1.0)
    for a, b in (((50, 66), (50, 80)), ((32, 34), (22, 27)), ((68, 34), (78, 27))):
        d.l(rot(line([a, b]), angle, (50, 50)), 0.9)
    return d


def hamantaschen_plate():
    d = Drawing()
    d.o(ellipse(50, 34, 55, 23), "lightblue", OUT)
    for x, y, a, s in ((26, 44, 10, 34), (52, 50, -6, 36), (78, 44, 14, 34), (38, 30, -12, 34),
                       (66, 30, 4, 34)):
        d.extend_from(place(hamantasch(("wine", "brown", "red")[int(x) % 3], 0), x, y, s, a))
    return d


def crown(fill="gold", plain=False):
    """`plain` (the coloring page): bigger balls and three big jewels, nothing small."""
    d = Drawing()
    tips = [(8, 78), (29, 92), (50, 98), (71, 92), (92, 78)]
    top = [(6, 30)]
    for k, (x, y) in enumerate(tips):
        top.append((x, y))
        if k < len(tips) - 1:
            top.append(((x + tips[k + 1][0]) / 2, 50))
    top.append((94, 30))
    d.o(poly(top), fill, OUT)
    for x, y in tips:
        d.o(circle(x, y + 3, 7.5 if plain else 5.5), fill, OUT)
    d.o(rrect(4, 14, 96, 34, 3), fill, OUT)
    if plain:
        for x in (22, 50, 78):
            d.p(poly([(x, 32), (x + 9, 24), (x, 16), (x - 9, 24)]), "red", 1.0)
        return d
    for x in (20, 50, 80):
        d.p(poly([(x, 30), (x + 6, 24), (x, 18), (x - 6, 24)]), "red", 1.0)
    for x in (35, 65):
        d.p(circle(x, 24, 3.5), "blue", 0.8)
    d.p(poly([(50, 76), (56, 66), (50, 56), (44, 66)]), "blue", 1.0)
    return d


def scroll_open():
    d = Drawing()
    sheet = poly([(18, 14)] + [(18 + 64 * k / 8, 14 + (2 if k % 2 else -1)) for k in range(9)]
                 + [(82, 86)] + [(82 - 64 * k / 8, 86 + (1 if k % 2 else -2)) for k in range(9)])
    d.o(sheet, "beige", OUT)
    for col in (26, 54):
        for y in range(26, 80, 8):
            d.l(line([(col, y), (col + 20 - (y % 3) * 3, y)]), 0.8)
    for x in (12, 88):
        d.o(rrect(x - 6, 8, x + 6, 92, 5), "brown", OUT)
        d.o(rrect(x - 3, -2, x + 3, 10, 2), "gold", OUT)
        d.o(rrect(x - 3, 90, x + 3, 102, 2), "gold", OUT)
    return d


def scroll_rolled():
    d = Drawing()
    d.o(rrect(10, 34, 90, 66, 16), "beige", OUT)
    d.p(ellipse(80, 50, 9, 16), "beige", 1.0)
    d.p(ellipse(80, 50, 4, 8), "w", 0.8)
    d.o(rect(42, 32, 54, 68), "red", OUT)
    d.o(poly([(44, 36), (36, 14), (44, 18), (48, 12), (48, 36)]), "red", OUT)
    d.o(poly([(52, 36), (52, 12), (56, 18), (64, 14), (56, 36)]), "red", OUT)
    return d


def candy():
    d = Drawing()
    d.o(poly([(30, 50), (10, 66), (10, 34)]), "pink", OUT)
    d.o(poly([(70, 50), (90, 66), (90, 34)]), "pink", OUT)
    d.o(circle(50, 50, 22), "pink", OUT)
    d.l(arc(50, 50, 13, 100, 250), 1.0)
    return d


def cookie(chips=True):
    d = Drawing()
    d.o(blob([(50, 94), (74, 86), (92, 62), (90, 36), (72, 12), (48, 6), (24, 14), (8, 38),
              (10, 64), (28, 86)]), "beige", OUT)
    for x, y in (((34, 62), (60, 70), (66, 40), (40, 32), (52, 50), (76, 56)) if chips else ()):
        d.p(ellipse(x, y, 4.2, 3.4), "brown", 0.7)
    return d


def pear():
    d = Drawing()
    d.l(curve([(50, 84), (52, 94)]), 1.4)
    d.o(blob([(50, 84), (60, 76), (66, 56), (78, 34), (70, 12), (50, 6), (30, 12), (22, 34),
              (34, 56), (40, 76)]), "lightgreen", OUT)
    return d


def grapes(big=False):
    """`big` (the coloring pages): six large grapes instead of thirteen small ones."""
    d = Drawing()
    d.l(curve([(50, 84), (50, 96), (56, 100)]), 1.4)
    d.p(leaf(50, 90, 32, 17, 20) if big else leaf(50, 88, 22, 12, 20), "green", 1.0)
    rows = ((3, 68), (2, 50), (1, 32)) if big else ((4, 74), (3, 58), (3, 42), (2, 27), (1, 13))
    for n, y in rows:
        for k in range(n):
            x = 50 + (k - (n - 1) / 2) * (20 if big else 15)
            d.o(circle(x, y, 12.5 if big else 8.6), "purple", 1.2)
    return d


def bottle():
    d = Drawing()
    d.o(union(rrect(30, 4, 70, 62, 8), rect(42, 60, 58, 86), rect(40, 84, 60, 94)), "wine", OUT)
    d.p(rrect(34, 18, 66, 44, 3), "w", 1.0)
    return d


def gift_basket(pattern=None, fill="brown", band=False):
    """`band` (the coloring page): the handle is a band wide enough to color; a thick line
    there printed as solid black. Elsewhere it stays a line, so a dot-to-dot follows the
    basket and its contents, not a dome round them."""
    d = Drawing()
    if band:
        d.o(ring(50, 52, 36, 42).intersection(rect(0, 52, 100, 100)), fill, OUT)
    else:
        d.l(arc(50, 52, 38, 0, 180), 2.6)
    d.p(circle(50, 90, 5), "red", 1.0)
    d.p(ellipse(40, 90, 8, 5, 20), "red", 1.0)
    d.p(ellipse(60, 90, 8, 5, -20), "red", 1.0)
    d.extend_from(place(apple(), 30, 60, 26))
    d.extend_from(place(bottle(), 52, 64, 36))
    d.extend_from(place(hamantasch(), 72, 64, 26))
    body = union(poly([(8, 52), (92, 52), (80, 8), (20, 8)]))
    d.o(body, fill, OUT)
    d.p(rrect(4, 48, 96, 58, 3), fill, 1.2)
    if pattern:
        for part in pattern_parts(pattern, body.buffer(-4).intersection(rect(0, 10, 100, 46))):
            d.append(part)
    else:
        inner = body.buffer(-2)
        for y in (20, 32, 44):
            d.l(clip_lines(wavy(0, 100, y, 1.6, 8), inner), 0.8)
    return d


def tower(dome_fill="gold"):
    d = Drawing()
    d.o(rect(20, 4, 80, 70), "beige", OUT)
    dome = poly(spline_points([(16, 70), (84, 70), (78, 86), (62, 96), (52, 108), (50, 116),
                               (48, 108), (38, 96), (22, 86)], False, 6))
    d.o(dome, dome_fill, OUT)
    d.l(line([(50, 116), (50, 128)]), 1.2)
    d.p(poly([(50, 128), (70, 121), (50, 114)]), "red", 0.8)
    d.p(union(rect(40, 4, 60, 30), circle(50, 30, 10)), "brown", 1.2)
    for x in (30, 70):
        d.p(union(rect(x - 5, 42, x + 5, 56), circle(x, 56, 5)), "lightblue", 1.0)
    return d


def palace():
    """The palace of Shushan: one bold outline of a hall between two towers, cone roofs
    with flags, a dome, two merlons a side and arched windows, every space big enough to
    color."""
    d = Drawing()
    for x in (16, 104):
        d.l(line([(x, 106), (x, 122)]), 1.2)                              # flag pole
        d.p(poly([(x, 122), (x + 18, 116), (x, 110)]), "red", 1.0)          # flag
        d.o(poly([(x - 16, 84), (x + 16, 84), (x, 108)]), "gold", OUT)      # cone roof
    d.o(union(rect(20, 4, 100, 60), rect(4, 4, 28, 84), rect(92, 4, 116, 84)), "beige", OUT)
    for x in (30, 80):
        d.o(rect(x, 60, x + 10, 70), "beige", OUT)                         # merlons
    d.o(diff(circle(60, 60, 16), rect(40, 40, 80, 60)), "gold", OUT)        # dome
    for x, y in ((16, 44), (104, 44), (16, 16), (104, 16), (42, 34), (78, 34)):
        d.p(union(rect(x - 5, y, x + 5, y + 10), circle(x, y + 10, 5)), "lightblue", 1.0)
    d.p(union(rect(50, 4, 70, 30), circle(60, 30, 10)), "brown", 1.2)       # gate
    return d


def heart(cx, cy, r):
    """A heart about 2r wide, centred on (cx, cy)."""
    lobes = union(circle(cx - r * 0.5, cy + r * 0.3, r * 0.55), circle(cx + r * 0.5, cy + r * 0.3,
                                                                     r * 0.55))
    tip = poly([(cx - r * 1.02, cy + r * 0.12), (cx + r * 1.02, cy + r * 0.12), (cx, cy - r)])
    return union(lobes, tip)


def tzedakah_box():
    d = Drawing()
    d.o(poly([(14, 70), (34, 86), (94, 86), (74, 70)]), "blue", OUT)
    d.o(poly([(74, 70), (94, 86), (94, 20), (74, 4)]), "blue", OUT)
    d.o(rect(14, 4, 74, 70), "blue", OUT)
    d.p(poly([(34, 74), (40, 80), (74, 80), (68, 74)]), "w", 1.0)        # the slot
    d.p(heart(44, 40, 15), "red", 1.2)
    for x, y in ((54, 98), (72, 104)):
        d.p(circle(x, y, 8), "gold", 1.2, tag="x")
    return d


def party_hat(fill="pink", plain=False):
    d = Drawing()
    cone = poly([(50, 92), (16, 12), (84, 12)])
    d.o(cone, fill, OUT)
    for y in (32, 54, 74):
        d.l(clip_lines(wavy(0, 100, y, 2.5, 4), cone), 1.0)
    for x, y in (() if plain else ((42, 22), (60, 44), (46, 64), (56, 22))):
        if cone.buffer(-3).contains(circle(x, y, 2.6)):
            d.p(circle(x, y, 2.6), "k", 0.4)
    d.o(ellipse(50, 12, 36, 6), fill, OUT)
    d.o(union(*[circle(50 + 7 * math.cos(math.radians(a)), 96 + 7 * math.sin(math.radians(a)), 5)
                for a in range(0, 360, 60)], circle(50, 96, 5)), "w", 1.2)
    return d


def balloon(fill="red", tail=30):
    d = Drawing()
    d.l(curve([(50, 27), (46, 30 - tail * 0.4), (54, 30 - tail * 0.7), (50, 30 - tail)]), 1.0,
        tag="x")
    d.o(poly([(44, 40), (56, 40), (60, 27), (40, 27)]), fill, 1.2)   # the knot
    d.o(blob([(50, 96), (70, 90), (78, 70), (70, 48), (50, 36), (30, 48), (22, 70), (30, 90)]),
        fill, OUT)
    d.l(curve([(36, 78), (34, 70), (36, 62)]), 1.0)
    return d


def balloons_confetti():
    d = Drawing()
    d.extend_from(place(balloon("red", 50), 30, 66, 70, 10))
    d.extend_from(place(balloon("blue", 60), 64, 74, 80, -4))
    d.extend_from(place(balloon("yellow", 40), 94, 62, 64, -14))
    for k, (x, y) in enumerate(((8, 14), (44, 10), (80, 14), (112, 10), (6, 46), (118, 26))):
        if k % 3 == 0:
            d.p(star(x, y, 9, 4), "gold", 0.8)
        elif k % 3 == 1:
            d.p(rot(rect(x - 7, y - 4.5, x + 7, y + 4.5), k * 25, (x, y)), "pink", 0.8)
        else:
            d.p(circle(x, y, 6), "green", 0.8)
    return d


def scepter(plain=False):
    """`plain` (the coloring page): one wide band and bigger stars, nothing small."""
    d = Drawing()
    rod = rot(rrect(46, 0, 54, 74, 3), -28, (50, 40))
    d.o(rod, "gold", OUT)
    for y in ((18,) if plain else (16, 24)):
        d.o(rot(rrect(43, y, 57, y + (10 if plain else 5), 2), -28, (50, 40)), "gold", 1.2)
    top = rot(union(circle(50, 82, 12)), -28, (50, 40))
    d.o(top, "gold", OUT)
    cx, cy = top.centroid.x, top.centroid.y
    d.p(star(cx, cy, 9.5, 4.3) if plain else star(cx, cy, 8, 3.6), "red", 0.9)
    tip = star(50, 106, 11, 5) if plain else star(50, 100, 8, 3.6)
    d.o(rot(tip, -28, (50, 40)), "gold", 1.2)
    return d


def ring_signet():
    d = Drawing()
    d.o(ring(50, 40, 22, 32), "gold", OUT)
    d.o(rrect(34, 66, 66, 90, 6), "gold", OUT)
    d.p(rrect(40, 71, 60, 85, 4), "red", 1.0)
    d.p(star(50, 78, 5, 2.2), "gold", 0.7)
    return d


def drum():
    d = Drawing()
    d.o(union(rect(14, 16, 86, 62), ellipse(50, 16, 36, 9)), "red", OUT)
    d.p(ellipse(50, 62, 36, 9), "w", 1.2)
    pts = [(14 + 72 * k / 6, 22 if k % 2 == 0 else 54) for k in range(7)]
    d.l(line(pts), 1.0)
    return d


def horn():
    d = Drawing()
    d.o(poly([(60, 50), (96, 76), (96, 24)]), "gold", OUT)
    d.o(rrect(8, 44, 66, 56, 5), "gold", OUT)
    d.o(rrect(2, 38, 14, 62, 3), "gold", OUT)
    d.p(ellipse(96, 50, 7, 26), "gold", 1.2)
    return d


def parade():
    d = Drawing()
    for y in (100, 92):
        d.l(curve([(0, y), (30, y - 10), (60, y), (90, y - 10), (124, y)]), 1.2)
    for k in range(5):
        x = 10 + 26 * k
        d.p(poly([(x, 97 - (k % 2) * 6), (x + 12, 97 - (k % 2) * 6), (x + 6, 82 - (k % 2) * 6)]),
            ("red", "gold", "blue")[k % 3], 1.0)
    d.extend_from(place(drum(), 30, 34, 58))
    d.extend_from(place(horn(), 92, 56, 48, 18))
    d.extend_from(note(58, 58, 1.3, "w"))
    d.extend_from(note(78, 14, 1.3, "w"))
    return d


def costume_rack():
    d = Drawing()
    for x in (8, 112):
        d.o(rect(x - 3, 6, x + 3, 96), "brown", OUT)
        d.o(rrect(x - 12, 2, x + 12, 8, 3), "brown", OUT)
    d.o(rrect(4, 92, 116, 98, 3), "brown", OUT)
    for x in (32, 60, 90):
        d.l(curve([(x, 92), (x + 4, 88), (x, 84)]), 1.2)
        d.p(poly([(x - 11, 74), (x, 84), (x + 11, 74), (x + 11, 72), (x - 11, 72)]), "brown", 1.0)
    d.p(poly([(18, 74), (46, 74), (54, 16), (10, 16)]), "red", 1.2)                  # cape
    d.p(poly([(18, 74), (32, 66), (46, 74)]), "gold", 1.0)
    d.p(poly([(48, 74), (72, 74), (76, 50), (70, 46), (82, 12), (38, 12), (50, 46), (44, 50)]),
        "blue", 1.2)                                                                 # dress
    d.p(star(60, 32, 9, 4), "gold", 0.8)
    d.p(poly([(78, 74), (102, 74), (104, 30), (76, 30)]), "green", 1.2)            # robe
    for y in (64, 52, 40):
        d.p(circle(90, y, 4.5), "gold", 0.6)
    return d


def festive_table():
    """The Purim feast: a garland, then a table with a hamantasch on a plate, grapes and a
    bottle, each big enough to color."""
    d = Drawing()
    d.l(curve([(0, 108), (60, 104), (124, 108)]), 1.2)
    for k in range(6):                                   # garland, over its string
        x0 = 4 + k * 20
        d.p(poly([(x0, 110), (x0 + 14, 110), (x0 + 7, 96)]), ("red", "gold", "blue")[k % 3], 1.0)
    edge = [(0, 52)] + [(120 * k / 10, 40 if k % 2 == 0 else 34) for k in range(11)] + [(120, 52)]
    d.p(rect(10, 0, 16, 40), "brown", 1.2)
    d.p(rect(104, 0, 110, 40), "brown", 1.2)
    d.o(poly(edge), "lightblue", OUT)
    d.p(ellipse(32, 56, 28, 7), "w", 1.2)                # plate
    d.extend_from(place(hamantasch(), 32, 70, 30))
    d.extend_from(place(grapes(big=True), 74, 74, 40))
    d.extend_from(place(bottle(), 104, 74, 40))
    return d


def fruit_cookie_plate():
    d = Drawing()
    d.o(ellipse(52, 30, 58, 24), "w", OUT)               # plate
    d.extend_from(place(apple(), 24, 50, 34))
    d.extend_from(place(pear(), 52, 54, 36))
    d.extend_from(place(grapes(big=True), 78, 52, 38))
    d.extend_from(place(cookie(chips=False), 36, 28, 26))
    d.extend_from(place(hamantasch(), 66, 28, 28))
    tag = rot(rrect(96, 66, 120, 84, 3), -18, (108, 75))
    d.l(curve([(84, 54), (92, 66), (98, 72)]), 1.0)
    d.p(tag, "w", 1.2)
    return d


def gift_box(fill="red"):
    d = Drawing()
    d.o(rect(12, 4, 88, 64), fill, OUT)
    d.o(rect(6, 64, 94, 80), fill, OUT)
    d.p(rect(44, 4, 56, 80), "gold", 1.0)
    d.p(ellipse(38, 88, 12, 7, 20), "gold", 1.2)
    d.p(ellipse(62, 88, 12, 7, -20), "gold", 1.2)
    d.p(circle(50, 84, 5), "gold", 1.2)
    return d


def garland(width=120):
    d = Drawing()
    d.l(curve([(0, 20), (width / 2, 10), (width, 20)]), 1.2)
    n = int(width // 20)
    for k in range(n):
        x0 = 4 + k * 20
        y = 20 - 10 * math.sin(math.pi * (x0 + 7) / width)
        d.p(poly([(x0, y), (x0 + 14, y), (x0 + 7, y - 12)]), ("red", "gold", "blue")[k % 3], 1.0)
    return d
