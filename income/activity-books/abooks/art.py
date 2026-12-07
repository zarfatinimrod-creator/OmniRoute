"""The drawings: objects, animals and places, each a function returning a Drawing in a
box of about 100 x 100 units. No person, no face of a person, no figure from the Bible:
people in the stories appear only as names and as the things they hold.

Fill names are colour hints for the cover; the interior paints them white ("k" black).
Line weight 1 is a detail line, 1.5 an outer outline. Parts tagged "o" (added with
`.o`) make the outer outline that dot-to-dot pages turn into dots.
"""
import math

from .shapes import (Drawing, arc, arc_points, blob, circle, curve, diff, ellipse, line,
                     mirror, move, place, poly, rect, rot, rrect, scale, spline_points, star,
                     union)

OUT = 1.5  # weight of an outer outline


def ring(cx, cy, r_in, r_out):
    return diff(circle(cx, cy, r_out), circle(cx, cy, r_in))


def wavy(x0, x1, y, amp=3.0, waves=3, steps=40):
    return line([(x0 + (x1 - x0) * i / steps,
                  y + amp * math.sin(2 * math.pi * waves * i / steps)) for i in range(steps + 1)])


def leaf(cx, cy, length, width, angle):
    pts = [(0, 0), (length * 0.3, width / 2), (length * 0.75, width * 0.42), (length, 0),
           (length * 0.75, -width * 0.42), (length * 0.3, -width / 2)]
    g = poly(spline_points(pts, True, 8))
    return move(rot(g, angle, origin=(0, 0)), cx, cy)


def clip_lines(geom, area):
    return geom.intersection(area)


# ======================================================================= Passover


def matzah():
    d = Drawing()
    pts = []
    for i in range(24):
        a = 2 * math.pi * i / 24
        # a rounded square with a slightly uneven, hand-made edge
        r = 44 / max(abs(math.cos(a)), abs(math.sin(a))) ** 0.85
        r = min(r, 54) + (1.6 if i % 3 == 0 else -0.8)
        pts.append((50 + r * math.cos(a), 50 + r * math.sin(a)))
    body = blob(pts, 6)
    d.o(body, "beige", OUT)
    inner = body.buffer(-7)
    for y in (24, 40, 56, 72):
        d.l(clip_lines(line([(0, y), (100, y)]), inner), 0.8)
    for y in (32, 48, 64):              # the holes, as small crosses (never as dots)
        for k in range(8):
            x = 19 + k * 9 + (4 if y == 48 else 0)
            if inner.contains(circle(x, y, 2)):
                d.l(line([(x - 1.7, y - 1.7), (x + 1.7, y + 1.7)]), 0.8)
                d.l(line([(x - 1.7, y + 1.7), (x + 1.7, y - 1.7)]), 0.8)
    return d


def matzah_broken():
    whole = matzah()
    d = Drawing()
    cut = [(48, 105), (54, 80), (45, 62), (55, 45), (46, 25), (52, -5)]
    left_area = poly([(-10, -10)] + cut[::-1] + [(-10, 110)])
    for part in whole:
        g = part.geom.intersection(left_area)
        if not g.is_empty:
            d.append(type(part)(move(rot(g, 6, (50, 50)), -6, 0), part.fill, part.lw, "o"))
    right_area = poly([(110, -10), (110, 110)] + cut)
    for part in whole:
        g = part.geom.intersection(right_area)
        if not g.is_empty:
            d.append(type(part)(move(rot(g, -6, (50, 50)), 6, 0), part.fill, part.lw, ""))
    return d


def matzot_three():
    d = Drawing()
    for angle, dx, dy in ((14, -14, -6), (-10, 14, -2), (0, 0, 8)):
        d.extend_from(place(matzah(), 50 + dx, 50 + dy, 62, angle))
    return d


def goblet(top_w=64, bowl_h=42, fill="gold", band=True):
    """A cup on a stem: bowl, knob, stem and foot."""
    d = Drawing()
    w = top_w / 2
    top = 96
    bowl = poly(spline_points([(50 - w, top), (50 - w * 0.95, top - bowl_h * 0.45),
                               (50 - w * 0.55, top - bowl_h * 0.88), (50, top - bowl_h),
                               (50 + w * 0.55, top - bowl_h * 0.88),
                               (50 + w * 0.95, top - bowl_h * 0.45), (50 + w, top)], False, 8))
    stem_top = top - bowl_h + 2
    foot = union(ellipse(50, 10, 26, 6), poly([(30, 10), (70, 10), (57, 20), (43, 20)]))
    stem = rrect(44, 18, 56, stem_top + 1, 3)
    knob = ellipse(50, (18 + stem_top) / 2, 9, 5)
    d.o(foot, fill, OUT)
    d.o(union(stem, knob), fill, OUT)
    d.o(bowl, fill, OUT)
    d.p(ellipse(50, top, w, 4.5), "w", 1.0)
    if band:
        inner = bowl.buffer(-3)
        y = top - bowl_h * 0.35
        d.l(clip_lines(line([(0, y), (100, y)]), inner), 1.0)
        d.l(clip_lines(line([(0, y - 9), (100, y - 9)]), inner), 1.0)
    return d


def kiddush_cup():
    return goblet(64, 44, "gold")


def elijah_cup_door():
    d = Drawing()
    # wall and door frame
    d.p(rect(0, 0, 130, 120), "lightblue", 1.0)
    d.p(rect(58, 6, 122, 112), "brown", OUT)
    sky = rect(64, 6, 116, 106)
    d.p(sky, "navy", 1.0)
    d.p(diff(circle(98, 86, 12), circle(105, 91, 10)), "yellow", 1.0)    # a crescent moon
    for x, y in ((76, 92), (100, 62), (78, 64)):
        d.p(star(x, y, 8, 3.6), "yellow", 0.8)
    # the open door, swung into the room
    d.p(poly([(64, 6), (64, 106), (38, 116), (38, 0)]), "brown", OUT)
    d.p(poly([(59, 22), (59, 50), (44, 54), (44, 20)]), "brown", 0.8)
    d.p(poly([(59, 62), (59, 92), (44, 98), (44, 64)]), "brown", 0.8)
    # a small table with Elijah's cup
    d.p(rect(-4, 30, 36, 36), "brown", OUT)
    d.p(rect(6, 0, 12, 30), "brown", 1.0)
    d.p(rect(26, 0, 32, 30), "brown", 1.0)
    d.extend_from(place(goblet(60, 44, "gold", band=False), 18, 58, 44))
    return d


def frog(smile=True):
    d = Drawing()
    body = blob([(50, 70), (76, 62), (86, 40), (78, 18), (50, 12), (22, 18), (14, 40), (24, 62)])
    d.o(union(body, ellipse(20, 20, 17, 10, 20), ellipse(80, 20, 17, 10, -20)), "green", OUT)
    d.o(circle(34, 70, 13), "green", OUT)
    d.o(circle(66, 70, 13), "green", OUT)
    d.p(circle(35, 70, 2.6), "k", 0.5)                  # small pupils: the only black a
    d.p(circle(65, 70, 2.6), "k", 0.5)                  # coloring page keeps (checks.coloring)
    d.p(ellipse(50, 28, 20, 13), "lightgreen", 1.0)      # belly
    if smile:
        d.l(arc(50, 58, 12, 210, 330), 1.2)
    return d


def lily_pad(cx=50, cy=50, r=40):
    d = Drawing()
    pad = diff(circle(cx, cy, r), poly([(cx, cy), (cx - r * 1.3, cy - r * 0.45),
                                        (cx - r * 1.3, cy - r * 1.2)]))     # the notch low left
    d.o(pad, "green", OUT)
    for a in (250, 280, 310):                           # veins on the lower half, clear of a frog
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.l(line([(cx + r * 0.3 * c, cy + r * 0.3 * s_), (cx + r * 0.75 * c, cy + r * 0.75 * s_)]),
            0.8)
    return d


def frog_family():
    d = Drawing()
    """A big frog and a little one, each on a lily pad."""
    d.l(wavy(0, 130, 2, 2.5, 5), 1.0)
    d.extend_from(place(lily_pad(), 44, 40, 64))
    d.extend_from(place(lily_pad(), 106, 32, 48))
    d.extend_from(place(frog(), 44, 58, 56))
    d.extend_from(place(frog(), 106, 48, 42))
    d.extend_from(flower(102, 96, 14, 6, "pink"))
    return d


def egg():
    d = Drawing()
    d.o(poly(spline_points([(50, 96), (66, 88), (78, 62), (80, 36), (68, 12), (50, 5), (32, 12),
                            (20, 36), (22, 62), (34, 88)], True, 8)), "w", OUT)
    return d


def bone():
    """The roasted shank bone of the seder plate: a meaty end and one round knuckle,
    so it reads as a roast, not as a dog's bone."""
    d = Drawing()
    meat = poly(spline_points([(8, 52), (14, 72), (34, 80), (54, 70), (62, 56), (60, 44),
                               (50, 30), (28, 26), (12, 34)], True, 8))
    shaft = rrect(52, 44, 86, 58, 6)
    d.o(union(meat, shaft, circle(88, 51, 10)), "w", OUT)
    d.l(curve([(22, 60), (30, 54), (40, 56)]), 1.0)        # one roast mark
    return d


def parsley():
    d = Drawing()
    d.l(curve([(50, 4), (50, 30), (50, 62)]), 1.2)
    d.l(curve([(50, 28), (42, 38), (38, 46)]), 1.2)         # side stems end below the leaves
    d.l(curve([(50, 32), (58, 40), (62, 46)]), 1.2)
    leaves = union(*[circle(cx + 9 * math.cos(math.radians(a)), cy + 9 * math.sin(math.radians(a)),
                            8.5) for cx, cy in ((32, 74), (70, 72), (52, 84))
                     for a in range(0, 360, 72)])
    d.o(leaves.buffer(1.5).buffer(-1.5), "green", 1.2)     # one bunch, no pinholes
    return d


def lettuce():
    d = Drawing()
    d.o(blob([(50, 4), (70, 20), (82, 50), (74, 80), (58, 96), (42, 96), (26, 80), (18, 50),
              (30, 20)]), "lightgreen", OUT)
    d.l(line([(50, 12), (50, 74)]), 1.0)
    for y in (28, 46):
        d.l(curve([(50, y), (62, y + 10), (70, y + 18)]), 0.8)
        d.l(curve([(50, y), (38, y + 10), (30, y + 18)]), 0.8)
    return d


def maror_root():
    """Horseradish: a thick, knobbly root with its top cut flat and side roots, no leafy
    top (so it is not taken for a carrot)."""
    d = Drawing()
    body = poly(spline_points([(24, 80), (40, 86), (62, 84), (76, 78), (72, 60), (66, 44),
                               (70, 34), (60, 22), (54, 8), (46, 14), (40, 30), (30, 42),
                               (32, 58), (22, 66)], True, 8))
    d.o(body, "beige", OUT)
    for a, b, c in (((30, 44), (18, 38), (12, 30)), ((68, 40), (80, 34), (88, 36)),
                    ((48, 16), (40, 8), (36, 2))):
        d.l(curve([a, b, c]), 1.2)                          # side roots
    for y in (66, 52, 36):
        d.l(clip_lines(arc(50, y + 14, 24, 235, 305, 6), body.buffer(-3)), 0.9)
    return d


def charoset():
    d = Drawing()
    d.o(union(poly([(14, 46), (86, 46), (74, 14), (26, 14)]), ellipse(50, 14, 24, 6)), "w", OUT)
    d.p(blob([(16, 46), (26, 60), (44, 68), (60, 68), (76, 58), (84, 46)]), "brown", 1.2)
    return d


def bowl(water=True):
    d = Drawing()
    d.o(union(poly(spline_points([(8, 58), (20, 26), (40, 14), (60, 14), (80, 26), (92, 58)],
                                 False, 8)), ellipse(50, 12, 18, 5)), "w", OUT)
    d.p(ellipse(50, 58, 43, 10), "w", 1.2)
    if water:
        d.p(ellipse(50, 57, 35, 7), "lightblue", 1.0)
    return d


def salt_water_parsley():
    d = Drawing()
    d.extend_from(bowl())
    d.extend_from(place(parsley(), 70, 78, 48, -20))
    return d


def seder_plate(foods=True):
    d = Drawing()
    d.o(circle(50, 50, 48), "w", OUT)
    d.p(circle(50, 50, 39), "w", 1.0)
    if foods:
        items = [egg(), bone(), maror_root(), charoset(), parsley(), lettuce()]
        for k, item in enumerate(items):
            a = math.radians(90 + 60 * k)
            cx, cy = 50 + 24 * math.cos(a), 50 + 24 * math.sin(a)
            d.p(circle(cx, cy, 12.5), "w", 1.0)
            d.extend_from(place(item, cx, cy, 16))
    return d


def book_closed(fill="blue"):
    d = Drawing()
    d.o(rrect(14, 4, 86, 96, 4), fill, OUT)
    d.p(rect(14, 4, 24, 96), fill, 1.0)
    d.p(rrect(32, 12, 78, 88, 3), fill, 1.0)
    d.p(rrect(38, 54, 72, 74, 3), "gold", 1.0)           # a title plate, not a cup: a cup
    for y in (40, 30):                                   # here would be one more kiddush cup
        d.l(line([(42, y), (68, y)]), 1.0)                # on a find-the-cups page
    return d


def haggadah_open():
    d = Drawing()
    d.p(poly([(2, 20), (50, 14), (98, 20), (98, 26), (50, 20), (2, 26)]), "blue", OUT)
    left = poly(spline_points([(4, 24), (4, 84), (20, 90), (38, 88), (50, 82)], False, 8)
                + [(50, 18), (28, 22)])
    right = mirror(left, 50)
    d.o(left, "w", OUT)
    d.o(right, "w", OUT)
    d.l(line([(50, 18), (50, 82)]), 1.0)
    for i, y in enumerate((70, 62, 54, 46, 38)):
        d.l(line([(58, y + 2), (92 - (i % 2) * 8, y + 3)]), 0.8)
    for i, y in enumerate((36, 30)):
        d.l(line([(10, y + 3), (42 - (i % 2) * 6, y + 1)]), 0.8)
    d.extend_from(place(goblet(60, 44, "gold", band=False), 27, 62, 32))
    return d


def basket_reeds():
    d = Drawing()
    for clump in (((6, 80, 8), (14, 92, -4), (22, 70, 10)),
                  ((100, 84, -8), (108, 94, 4), (116, 74, -10))):
        d.p(union(*[leaf(x, 18, h, 9, 90 + a) for x, h, a in clump]), "green", 1.0)
    d.p(blob([(32, 56), (30, 70), (44, 82), (60, 86), (76, 82), (90, 70), (88, 56)]), "pink", 1.2)
    d.p(ellipse(58, 77, 12, 7), "lightblue", 1.2)
    body = union(poly(spline_points([(14, 62), (22, 34), (40, 22), (80, 22), (98, 34),
                                     (106, 62)], False, 8)))
    d.o(body, "brown", OUT)
    d.p(ellipse(60, 62, 46, 6), "brown", 1.2)
    inner = body.buffer(-2)
    for y in (32, 44):
        d.l(clip_lines(wavy(10, 110, y, 1.6, 9), inner), 0.8)
    for x in range(26, 100, 12):
        d.l(clip_lines(line([(x, 20), (x + 2, 64)]), inner), 0.8)
    d.l(wavy(0, 124, 14, 2.5, 6), 1.0)
    d.l(wavy(8, 116, 4, 2.5, 5), 1.0)
    return d


def wool(cx, cy, rx, ry, n=10, r=None):
    r = r or min(rx, ry) * 0.45
    return union(ellipse(cx, cy, rx * 0.86, ry * 0.86),
                 *[circle(cx + rx * math.cos(2 * math.pi * k / n),
                          cy + ry * math.sin(2 * math.pi * k / n), r) for k in range(n)])


def lamb():
    d = Drawing()
    for x in (34, 46, 64, 76):
        d.o(rrect(x - 5.5, 6, x + 5.5, 40, 3), "w", OUT)
    d.o(wool(56, 50, 30, 20, 11, 9), "w", OUT)
    d.o(circle(90, 54, 7), "w", OUT)
    d.o(ellipse(11, 72, 11, 6, 30), "w", OUT)                      # ear
    d.o(ellipse(24, 62, 13, 16, -20), "w", OUT)                    # head
    d.p(wool(23, 77, 9, 5.5, 7, 4.2), "w", 1.0)
    d.l(arc(20, 64, 3.5, 200, 340), 1.2)                          # closed, happy eye
    d.l(arc(18, 54, 2.4, 210, 330), 1.0)                          # nose, an open line
    return d


def sun(cx, cy, r):
    d = Drawing()
    for k in range(10):
        a = math.radians(36 * k)
        d.l(line([(cx + (r + 3) * math.cos(a), cy + (r + 3) * math.sin(a)),
                  (cx + (r + 9) * math.cos(a), cy + (r + 9) * math.sin(a))]), 1.2)
    d.p(circle(cx, cy, r), "yellow", 1.2)
    return d


def bloom(cx, cy, r, petals=6):
    """A flower head as one shape: the petals joined, so no petal is a space of its own
    too small to color."""
    return union(circle(cx, cy, r * 0.5),
                 *[ellipse(cx + r * 0.55 * math.cos(math.radians(360.0 * k / petals)),
                           cy + r * 0.55 * math.sin(math.radians(360.0 * k / petals)),
                           r * 0.46, r * 0.36, 360.0 * k / petals) for k in range(petals)])


def flower(cx, cy, r, petals=6, fill="pink", center=True):
    d = Drawing()
    d.p(bloom(cx, cy, r, petals), fill, 1.0)
    if center:
        d.p(circle(cx, cy, r * 0.46), "yellow", 1.0)
    return d


def tulip(x, y, h, fill="red"):
    d = Drawing()
    d.l(line([(x, y), (x, y + h)]), 1.2)
    d.p(leaf(x, y + h * 0.2, h * 0.5, h * 0.18, 60), "green", 1.0)
    d.p(poly(spline_points([(x - 8, y + h + 12), (x - 9, y + h), (x - 4, y + h - 5),
                            (x + 4, y + h - 5), (x + 9, y + h), (x + 8, y + h + 12),
                            (x + 4, y + h + 6), (x, y + h + 13), (x - 4, y + h + 6)], True, 6)),
        fill, 1.2)
    return d


def cloud(cx, cy, w):
    s = w / 60.0
    return union(ellipse(cx, cy, 28 * s, 12 * s), circle(cx - 12 * s, cy + 6 * s, 12 * s),
                 circle(cx + 8 * s, cy + 9 * s, 15 * s), circle(cx + 22 * s, cy + 2 * s, 9 * s))


def lamb_field():
    d = Drawing()
    d.extend_from(sun(104, 96, 10))
    d.p(cloud(30, 100, 40), "w", 1.2)
    d.p(poly(spline_points([(-6, 56), (30, 74), (70, 62), (130, 78)], False, 8)
             + [(130, 0), (-6, 0)]), "green", 1.2)
    d.extend_from(place(lamb(), 62, 44, 76))
    for x, y, f in ((10, 12, "pink"), (10, 38, "w"), (114, 12, "yellow"), (120, 40, "pink")):
        d.extend_from(flower(x, y, 10, 6, f))
    return d


def pillow(pattern="diamond", fill="red"):
    d = Drawing()
    body = blob([(4, 92), (50, 84), (96, 92), (90, 50), (96, 8), (50, 16), (4, 8), (10, 50)], 8)
    d.o(body, fill, OUT)
    d.l(blob([(14, 80), (50, 74), (86, 80), (81, 50), (86, 20), (50, 26), (14, 20), (19, 50)],
             8).exterior, 0.8)
    if pattern == "diamond":
        d.p(poly([(50, 64), (66, 50), (50, 36), (34, 50)]), "gold", 1.0)
    else:
        for x in (34, 50, 66):
            d.p(circle(x, 50, 5), "gold", 1.0)
    return d


def wash_cup():
    d = Drawing()
    # the handle openings stay 2 units clear of the body: an opening that grazed the body's
    # side made a long black wedge where the two lines ran together (dot-to-dot, coloring)
    for side in (-1, 1):
        d.o(ring(50 + side * 35, 56, 9, 17), "w", OUT)
    body = union(rect(26, 16, 74, 86), ellipse(50, 16, 24, 6))
    d.o(body, "w", OUT)
    d.p(ellipse(50, 86, 24, 6), "w", 1.2)
    d.l(clip_lines(arc(50, 66, 24, 180, 360, 5), body), 1.0)
    d.l(clip_lines(arc(50, 36, 24, 180, 360, 5), body), 1.0)
    return d


def flame(cx, base, h):
    return poly(spline_points([(cx, base + h), (cx + h * 0.3, base + h * 0.4),
                               (cx + h * 0.22, base + h * 0.1), (cx, base),
                               (cx - h * 0.22, base + h * 0.1), (cx - h * 0.3, base + h * 0.4)],
                              True, 8))


def candle(holder=True):
    d = Drawing()
    if holder:
        d.o(union(ellipse(50, 12, 32, 8), rect(18, 12, 82, 16)), "gold", OUT)
        d.p(ellipse(50, 16, 32, 7), "gold", 1.0)
    d.o(union(rect(36, 16, 64, 70), ellipse(50, 70, 14, 3.5)), "w", OUT)
    d.l(curve([(40, 70), (40, 62), (42, 58), (43, 64), (44, 70)]), 1.0)
    d.o(flame(50, 71, 24), "yellow", 1.2)
    d.p(flame(50, 74, 12), "orange", 0.8)
    d.l(line([(50, 71), (50, 77)]), 1.2)                           # wick
    return d


def feather():
    d = Drawing()
    d.o(poly(spline_points([(50, 98), (62, 80), (64, 50), (56, 24), (50, 16), (44, 24),
                            (36, 50), (38, 80)], True, 8)), "w", OUT)
    d.l(line([(50, 4), (50, 94)]), 1.2)
    for y in range(28, 88, 9):
        d.l(line([(50, y), (60, y + 6)]), 0.7)
        d.l(line([(50, y), (40, y + 6)]), 0.7)
    return d


def spoon():
    d = Drawing()
    d.o(union(ellipse(50, 78, 14, 20), rrect(46, 4, 54, 64, 4)), "brown", OUT)
    d.p(ellipse(50, 80, 9, 13), "brown", 0.8)
    return d


def chametz_search():
    d = Drawing()
    d.extend_from(place(spoon(), 30, 50, 80, 28))
    d.extend_from(place(feather(), 78, 60, 82, -24))
    d.extend_from(place(candle(), 52, 42, 64))
    return d


def tambourine():
    d = Drawing()
    for k, (a, l) in enumerate(((230, 40), (260, 46), (290, 38))):
        x0, y0 = 50 + 38 * math.cos(math.radians(a)), 50 + 38 * math.sin(math.radians(a))
        d.l(curve([(x0, y0), (x0 - 6 + k * 6, y0 - l * 0.5), (x0 + 6 - k * 4, y0 - l)]), 1.5)
    d.o(circle(50, 50, 44), "brown", OUT)
    d.p(circle(50, 50, 28), "beige", 1.0)
    d.p(star(50, 50, 17, 8, 6, 90), "w", 1.0)
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        d.p(circle(50 + 36 * math.cos(a), 50 + 36 * math.sin(a), 6), "gold", 1.0)     # jingles
    return d


def note(x, y, s=1.0, head="k"):
    """A musical note; a coloring page gives it an open head ("w") to color."""
    d = Drawing()
    d.p(ellipse(x, y, 5 * s, 3.6 * s, 20), head, 0.5 if head == "k" else 1.0)
    d.l(line([(x + 4.4 * s, y + 1 * s), (x + 4.4 * s, y + 20 * s)]), 1.2)
    d.l(curve([(x + 4.4 * s, y + 20 * s), (x + 9 * s, y + 15 * s), (x + 10 * s, y + 9 * s)]), 1.2)
    return d


def tambourine_music():
    d = Drawing()
    d.extend_from(place(tambourine(), 50, 46, 84))
    d.extend_from(note(4, 84, 1.4, "w"))
    d.extend_from(note(92, 88, 1.4, "w"))
    d.extend_from(note(96, 14, 1.4, "w"))
    return d


def afikoman_bag(fill="blue"):
    d = Drawing()
    corner = rot(rrect(34, 58, 72, 96, 3), -14, (52, 76))
    d.o(corner, "beige", OUT)                                       # matzah peeking out
    for x, y in ((46, 84), (56, 82), (51, 74), (61, 72)):
        d.p(circle(x, y, 1.8), "k", 0.4)
    body = blob([(24, 66), (14, 44), (16, 20), (32, 6), (68, 6), (84, 20), (86, 44), (76, 66),
                 (50, 62)])
    d.o(body, fill, OUT)
    d.o(rrect(20, 60, 80, 70, 4), fill, OUT)                         # gathered hem
    for x in (32, 44, 56, 68):
        d.l(line([(x, 60), (x - 2, 52)]), 0.8)
    d.l(curve([(78, 66), (90, 58), (94, 46)]), 1.4)                 # drawstring ends
    d.l(curve([(78, 64), (88, 52), (86, 40)]), 1.4)
    d.p(circle(94, 44, 3), "gold", 0.8)
    d.p(circle(86, 38, 3), "gold", 0.8)
    inner = body.buffer(-6)
    for y in (22, 36):
        d.l(clip_lines(wavy(10, 90, y, 2.2, 4), inner), 0.9)
    d.p(star(50, 29, 6, 2.6, 5), "gold", 0.8)
    return d


def door_open():
    d = Drawing()
    d.o(rect(30, 4, 90, 96), "brown", OUT)
    d.p(rect(36, 4, 84, 90), "navy", 1.0)
    d.o(poly([(36, 4), (36, 90), (8, 98), (8, -2)]), "brown", OUT)
    d.p(poly([(32, 18), (32, 44), (14, 48), (14, 14)]), "brown", 0.8)
    d.p(poly([(32, 54), (32, 82), (14, 87), (14, 58)]), "brown", 0.8)
    d.p(circle(30, 50, 2.6), "gold", 0.8)
    for x, y in ((52, 70), (70, 50), (60, 30)):
        d.p(star(x, y, 5.5, 2.4), "yellow", 0.8)
    return d


def bricks():
    d = Drawing()
    d.o(rect(4, 10, 96, 90), "red", OUT)
    for i, y in enumerate((26, 42, 58, 74)):
        d.l(line([(4, y), (96, y)]), 1.0)
    for row in range(5):
        y0, y1 = 10 + row * 16, 26 + row * 16
        off = 0 if row % 2 else 15
        for x in range(4 + off, 96, 30):
            if 4 < x < 96:
                d.l(line([(x, y0), (x, y1)]), 1.0)
    return d


def matzah_cover():
    d = Drawing()
    d.o(rrect(6, 10, 94, 90, 4), "lightblue", OUT)
    for x in range(10, 92, 6):
        d.l(line([(x, 10), (x, 3)]), 0.8)
    d.p(rrect(16, 20, 84, 80, 3), "w", 1.0)
    d.extend_from(place(matzah(), 50, 50, 34))
    for x, y in ((16, 20), (84, 20), (84, 80), (16, 80)):
        d.extend_from(flower(x, y, 9, 5, "gold"))
    return d


def spring_flowers():
    d = Drawing()
    d.p(poly(spline_points([(-4, 22), (40, 30), (80, 24), (124, 30)], False, 8)
             + [(124, 0), (-4, 0)]), "green", 1.2)
    for x, h, f in ((14, 46, "red"), (42, 60, "yellow"), (98, 52, "pink")):
        d.extend_from(tulip(x, 22, h, f))
    for x, y in ((70, 70), (116, 82)):
        d.l(line([(x, 22), (x, y - 10)]), 1.2)
        d.p(leaf(x, 34, 18, 7, 30), "green", 1.0)
        d.extend_from(flower(x, y, 14, 8, "w"))
    # a butterfly
    bx, by = 34, 104
    for side in (-1, 1):
        d.p(ellipse(bx + side * 9, by + 5, 9, 7, side * 20), "purple", 1.0)
        d.p(ellipse(bx + side * 7, by - 5, 6, 5, -side * 20), "purple", 1.0)
    d.p(ellipse(bx, by, 2.6, 9), "w", 1.0)
    d.l(curve([(bx, by + 8), (bx - 4, by + 15), (bx - 7, by + 16)]), 0.8)
    d.l(curve([(bx, by + 8), (bx + 4, by + 15), (bx + 7, by + 16)]), 0.8)
    return d


def fish(cx, cy, s=1.0, flip=False):
    d = Drawing()
    body = union(ellipse(cx, cy, 10 * s, 6 * s),
                 poly([(cx + 8 * s, cy), (cx + 16 * s, cy + 6 * s), (cx + 16 * s, cy - 6 * s)]))
    if flip:
        body = mirror(body, cx)
    d.p(body, "orange", 1.0)
    d.p(circle(cx + (5 if flip else -5) * s, cy + 1.5 * s, 1.4 * s), "k", 0.4)
    return d


def sea_path():
    d = Drawing()
    d.p(rect(0, 0, 120, 110), "lightblue", 1.0)
    d.extend_from(sun(60, 96, 8))
    d.p(poly([(48, 0), (72, 0), (64, 62), (56, 62)]), "beige", 1.0)            # dry path
    for side in (-1, 1):
        crest = [(0, 0), (0, 78), (14, 86), (30, 84), (40, 78), (44, 70), (38, 64), (32, 70),
                 (36, 74), (46, 62), (48, 0)]
        wall = poly(crest)
        if side == 1:
            wall = mirror(wall, 60)
        d.p(wall, "blue", OUT)
        for y in (20, 36, 52):
            x0, x1 = (4, 40) if side < 0 else (80, 116)
            d.l(clip_lines(wavy(x0, x1, y, 2, 3), wall.buffer(-2)), 0.8)
        d.extend_from(fish(22 if side < 0 else 98, 44, 0.9, side > 0))
        d.extend_from(fish(18 if side < 0 else 102, 12, 0.7, side < 0))
    return d


def cup_simple():
    d = Drawing()
    d.o(union(poly([(22, 92), (78, 92), (68, 10), (32, 10)]), ellipse(50, 10, 18, 4)), "w", OUT)
    d.p(ellipse(50, 92, 28, 5), "w", 1.0)
    return d


def drop():
    d = Drawing()
    d.o(union(circle(50, 34, 28), poly([(50, 98), (75.5, 45), (24.5, 45)])), "wine", OUT)
    return d


# -------------------------------------------------------------- the plagues, gently


def waves():
    d = Drawing()
    d.o(rrect(4, 14, 96, 86, 10), "lightblue", OUT)
    for y in (32, 50, 68):
        d.l(wavy(14, 86, y, 4, 2), 1.4)
    return d


def tiny_dots():
    d = Drawing()
    d.o(circle(50, 50, 44), "w", OUT)
    pts = [(30, 62), (48, 70), (64, 60), (38, 44), (56, 46), (70, 38), (34, 28), (52, 30),
           (66, 22), (26, 46), (60, 74), (44, 56)]
    for x, y in pts:
        d.p(circle(x, y, 2.6), "k", 0.4)
    return d


def paws():
    d = Drawing()
    for cx, cy, a in ((32, 32, -10), (66, 68, 10)):
        d.o(rot(union(ellipse(cx, cy, 12, 10)), a, (cx, cy)), "brown", OUT)
        for k, (dx, dy) in enumerate(((-12, 13), (-4, 19), (5, 19), (13, 13))):
            d.o(rot(ellipse(cx + dx, cy + dy, 4.4, 5.6), a, (cx, cy)), "brown", OUT)
    return d


def cow():
    d = Drawing()
    for x in (30, 40, 70, 80):
        d.o(rrect(x - 4.5, 6, x + 4.5, 40, 3), "w", OUT)
        d.p(rrect(x - 4.5, 6, x + 4.5, 11, 2.5), "k", 0.5)
    d.l(curve([(92, 56), (98, 44), (97, 32)]), 1.2)
    d.o(rrect(22, 30, 92, 66, 14), "w", OUT)
    d.p(blob([(40, 58), (52, 62), (56, 52), (46, 44), (38, 48)]), "k", 0.5)
    d.p(blob([(70, 44), (80, 48), (84, 40), (76, 34), (68, 38)]), "k", 0.5)
    d.o(ellipse(10, 74, 8, 4, 30), "w", OUT)
    d.o(ellipse(36, 76, 8, 4, -30), "w", OUT)
    d.o(rrect(10, 46, 36, 80, 10), "w", OUT)
    d.p(ellipse(23, 50, 11, 7), "pink", 1.0)
    d.p(circle(19, 50, 1.6), "k", 0.4)
    d.p(circle(27, 50, 1.6), "k", 0.4)
    d.p(circle(17, 66, 2.4), "k", 0.4)
    d.p(circle(29, 66, 2.4), "k", 0.4)
    return d


def bandage():
    d = Drawing()
    g = rrect(6, 34, 94, 66, 15)
    d.o(rot(g, 30, (50, 50)), "beige", OUT)
    d.p(rot(rrect(36, 37, 64, 63, 4), 30, (50, 50)), "w", 1.0)
    for dx, dy in ((-30, -12), (-24, -2), (24, 2), (30, 12), (-20, -14), (20, 14)):
        c = rot(circle(50 + dx, 50 + dy * 0.4, 1.8), 30, (50, 50))
        d.p(c, "k", 0.3)
    return d


def hail_cloud(stones=6):
    d = Drawing()
    d.o(cloud(50, 64, 80), "w", OUT)
    spots = [(26, 36), (44, 30), (62, 36), (78, 28), (34, 14), (54, 12), (70, 10), (20, 20)]
    for x, y in spots[:stones]:
        d.p(circle(x, y, 5), "lightblue", 1.2)
    return d


def grasshopper():
    d = Drawing()
    d.o(poly([(80, 78), (87, 74), (76, 16), (69, 18)]), "green", OUT)          # shin
    d.o(ellipse(66, 62, 22, 8, 38), "green", OUT)                          # thigh
    d.o(ellipse(50, 44, 34, 11, 8), "green", OUT)
    d.o(ellipse(18, 54, 12, 10, 10), "green", OUT)
    d.p(circle(15, 57, 3.4), "k", 0.4)
    d.l(curve([(16, 64), (10, 80), (0, 88)]), 1.2)
    d.l(curve([(22, 64), (24, 82), (18, 94)]), 1.2)
    for x in (30, 42):
        d.l(line([(x, 36), (x - 6, 18), (x - 1, 14)]), 1.4)
    for x in (46, 58):
        d.l(line([(x, 35), (x + 3, 46)]), 0.8)
    return d


def moon_stars():
    d = Drawing()
    d.o(diff(circle(42, 50, 34), circle(58, 60, 30)), "yellow", OUT)
    for x, y, r in ((74, 26, 11), (82, 74, 8), (60, 88, 6)):
        d.p(star(x, y, r, r * 0.45), "yellow", 1.0)
    return d


# ---------------------------------------------------------------- rooms and tables


def table(w=100, h=50, cloth=True, fill="w"):
    d = Drawing()
    d.p(rect(8, 0, 14, h - 6), "brown", 1.2)
    d.p(rect(w - 14, 0, w - 8, h - 6), "brown", 1.2)
    if cloth:
        edge = [(0, h)]
        n = 8
        for k in range(n + 1):
            x = w * k / n
            edge.append((x, h - 14 if k % 2 == 0 else h - 18))
        edge.append((w, h))
        d.o(poly(edge), fill, OUT)
        d.l(line([(0, h - 3), (w, h - 3)]), 0.8)
    else:
        d.o(rect(0, h - 6, w, h), "brown", OUT)
    return d


def chair(flip=False):
    d = Drawing()
    d.o(rrect(10, 40, 18, 100, 3), "brown", OUT)
    d.o(rrect(10, 40, 60, 48, 2), "brown", OUT)
    d.p(rect(12, 0, 18, 40), "brown", 1.2)
    d.p(rect(52, 0, 58, 40), "brown", 1.2)
    if flip:
        out = Drawing()
        for part in d:
            out.append(type(part)(mirror(part.geom, 35), part.fill, part.lw, part.tag))
        return out
    return d


def bookshelf():
    d = Drawing()
    d.o(rect(0, 0, 60, 100), "brown", OUT)
    d.p(rect(4, 4, 56, 96), "w", 1.0)
    rows = [(4, 30), (34, 62), (66, 96)]
    for i, (y0, y1) in enumerate(rows):
        d.p(rect(4, y0 - 4 if i else 0, 56, y0), "brown", 1.0)
        x = 6
        widths = [(8, 0.9), (6, 0.75), (9, 1.0), (7, 0.8), (6, 0.95), (8, 0.7)]
        k = i
        while x < 50:
            bw, hf = widths[k % len(widths)]
            bw = min(bw, 54 - x)
            if bw < 4:
                break
            d.p(rect(x, y0, x + bw, y0 + (y1 - y0) * hf), ("red", "blue", "green", "gold")[k % 4],
                1.0)
            x += bw
            k += 1
    return d


def plant():
    d = Drawing()
    for a, l in ((60, 50), (90, 60), (120, 50), (75, 40), (105, 42)):
        d.p(leaf(50, 30, l, 14, a), "green", 1.0)
    d.o(poly([(30, 34), (70, 34), (64, 0), (36, 0)]), "orange", OUT)
    d.p(rect(27, 30, 73, 38), "orange", 1.0)
    return d


def window():
    d = Drawing()
    d.o(rect(10, 10, 90, 90), "w", OUT)
    d.l(line([(50, 10), (50, 90)]), 1.0)
    d.l(line([(10, 50), (90, 50)]), 1.0)
    d.p(poly([(0, 96), (24, 96), (16, 40), (4, 4), (0, 4)]), "red", 1.0)
    d.p(poly([(100, 96), (76, 96), (84, 40), (96, 4), (100, 4)]), "red", 1.0)
    d.p(rect(-4, 94, 104, 100), "brown", 1.0)
    return d


def vase_flowers():
    d = Drawing()
    for x, y in ((36, 80), (50, 92), (64, 80)):
        d.l(line([(50, 40), (x, y)]), 1.0)
        d.extend_from(flower(x, y, 10, 6, "pink"))
    d.o(poly(spline_points([(38, 44), (62, 44), (66, 24), (58, 4), (42, 4), (34, 24)], True, 6)),
        "blue", OUT)
    return d


def jug():
    d = Drawing()
    d.o(ring(70, 52, 8, 16), "w", OUT)
    d.o(poly(spline_points([(30, 90), (66, 90), (70, 60), (66, 20), (60, 6), (36, 6), (30, 20),
                            (26, 60)], True, 6)), "w", OUT)
    d.p(poly([(30, 90), (18, 98), (30, 82)]), "w", 1.0)
    d.p(ellipse(48, 90, 18, 4), "w", 1.0)
    return d


def apple():
    d = Drawing()
    d.l(curve([(50, 74), (52, 86), (56, 92)]), 1.4)
    d.p(leaf(53, 88, 34, 17, 28), "green", 1.0)
    d.o(blob([(50, 74), (70, 80), (84, 60), (78, 26), (62, 10), (50, 14), (38, 10), (22, 26),
              (16, 60), (30, 80)]), "red", OUT)
    return d


def plate(fill="w"):
    d = Drawing()
    d.o(ellipse(50, 50, 48, 20), fill, OUT)
    d.p(ellipse(50, 50, 34, 13), fill, 1.0)
    return d


def house(pattern=None):
    d = Drawing()
    d.o(rect(14, 4, 86, 60), "w", OUT)
    d.o(poly([(4, 58), (50, 96), (96, 58)]), "red", OUT)
    d.p(rect(66, 74, 78, 92), "red", 1.0)
    door = rect(38, 4, 62, 42)
    d.p(door, "brown", 1.2)
    d.p(circle(57, 22, 1.8), "k", 0.4)
    d.p(rect(20, 30, 32, 44), "lightblue", 1.0)
    d.p(rect(68, 30, 80, 44), "lightblue", 1.0)
    if pattern:
        for part in pattern_parts(pattern, door.buffer(-2.5)):
            d.append(part)
    return d


def pattern_parts(kind, area):
    """Parts that fill `area` with one of four easy patterns: stripes, dots, stars, zigzag."""
    d = Drawing()
    x0, y0, x1, y1 = area.bounds
    w, h = x1 - x0, y1 - y0
    if kind == "stripes":
        for k in range(1, 4):
            y = y0 + h * k / 4
            d.l(line([(x0, y), (x1, y)]).intersection(area), 1.4)
    elif kind == "dots":
        r = min(w, h) * 0.11
        for fx, fy in ((0.3, 0.25), (0.7, 0.25), (0.5, 0.5), (0.3, 0.75), (0.7, 0.75)):
            c = circle(x0 + w * fx, y0 + h * fy, r)
            if area.contains(c):
                d.p(c, "k", 0.5)
    elif kind == "stars":
        r = min(w, h) * 0.2
        for fx, fy in ((0.5, 0.26), (0.5, 0.72)):
            s = star(x0 + w * fx, y0 + h * fy, r, r * 0.45)
            d.p(s, "k", 0.5)
    elif kind == "zigzag":
        for fy in (0.3, 0.65):
            pts = [(x0 + w * k / 6, y0 + h * fy + (h * 0.07 if k % 2 else -h * 0.07))
                   for k in range(7)]
            d.l(line(pts).intersection(area), 1.4)
    return d


def pencil(fill="yellow"):
    d = Drawing()
    d.o(poly([(12, 40), (70, 40), (88, 50), (70, 60), (12, 60)]), fill, OUT)
    d.p(poly([(70, 40), (88, 50), (70, 60)]), "beige", 1.0)
    d.p(poly([(82, 46.7), (88, 50), (82, 53.3)]), "k", 0.4)
    d.p(rrect(4, 40, 16, 60, 3), "pink", 1.0)
    return d


def star_shape(fill="gold"):
    d = Drawing()
    d.o(star(50, 50, 48, 21), fill, OUT)
    return d
