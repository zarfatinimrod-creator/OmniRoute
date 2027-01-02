"""Vector drawings for Book 2, all made in code: the 27 picture words, the connect-the-dots
outlines and small marks (arrows, start dots). Thick outlines (>= 1.5 pt) to color in.

A picture is drawn into a square box; its coordinates run 0..100 with y up.
"""
import math

MIN_LINE = 1.5


class Pen:
    """Draws a picture's shapes into a box (x, y, size) on a reportlab canvas."""

    def __init__(self, c, x, y, size, line=2.2):
        self.c, self.x, self.y, self.k = c, x, y, size / 100.0
        self.line = max(MIN_LINE, line)
        c.setLineWidth(self.line)
        c.setLineJoin(1)
        c.setLineCap(1)

    def p(self, x, y):
        return self.x + x * self.k, self.y + y * self.k

    def _path(self, pts, closed=True):
        path = self.c.beginPath()
        path.moveTo(*self.p(*pts[0]))
        for q in pts[1:]:
            path.lineTo(*self.p(*q))
        if closed:
            path.close()
        return path

    def poly(self, pts, closed=True, fill=False, paper=False):
        """paper=True fills the shape with white, hiding what was drawn behind it."""
        path = self._path(pts, closed)
        if paper:
            self.c.saveState()
            self.c.setFillColorCMYK(0, 0, 0, 0)
        self.c.drawPath(path, stroke=1, fill=1 if (fill or paper) else 0)
        if paper:
            self.c.restoreState()

    def clip(self, pts):
        """Later lines stop at the edge of the polygon pts, until unclip()."""
        self.c.saveState()
        self.c.clipPath(self._path(pts), stroke=0, fill=0)

    def unclip(self):
        self.c.restoreState()

    def line_(self, x0, y0, x1, y1):
        a, b = self.p(x0, y0), self.p(x1, y1)
        self.c.line(a[0], a[1], b[0], b[1])

    def circle(self, cx, cy, r, fill=False, paper=False):
        a = self.p(cx, cy)
        if paper:
            self.c.saveState()
            self.c.setFillColorCMYK(0, 0, 0, 0)
        self.c.circle(a[0], a[1], r * self.k, stroke=1, fill=1 if (fill or paper) else 0)
        if paper:
            self.c.restoreState()

    def dot(self, cx, cy, r=2.2):
        a = self.p(cx, cy)
        self.c.circle(a[0], a[1], r * self.k, stroke=0, fill=1)

    def ellipse(self, cx, cy, rx, ry, rot=0, fill=False, paper=False):
        self.poly(ellipse_pts(cx, cy, rx, ry, rot), True, fill, paper)

    def arc(self, cx, cy, r, a0, a1, closed=False):
        self.poly(arc_pts(cx, cy, r, a0, a1), closed)

    def bez(self, start, segs, closed=True):
        """start point and [(c1, c2, end), ...] cubic segments."""
        path = self.c.beginPath()
        path.moveTo(*self.p(*start))
        for c1, c2, end in segs:
            a, b, e = self.p(*c1), self.p(*c2), self.p(*end)
            path.curveTo(a[0], a[1], b[0], b[1], e[0], e[1])
        if closed:
            path.close()
        self.c.drawPath(path, stroke=1, fill=0)

    def rect(self, x, y, w, h, r=0):
        a = self.p(x, y)
        if r:
            self.c.roundRect(a[0], a[1], w * self.k, h * self.k, r * self.k, stroke=1, fill=0)
        else:
            self.c.rect(a[0], a[1], w * self.k, h * self.k, stroke=1, fill=0)


def arc_pts(cx, cy, r, a0, a1, n=None):
    n = n or max(8, int(abs(a1 - a0) / 6))
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def ellipse_pts(cx, cy, rx, ry, rot=0, n=48):
    t = math.radians(rot)
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        out.append((cx + x * math.cos(t) - y * math.sin(t), cy + x * math.sin(t) + y * math.cos(t)))
    return out


def cloud_pts(cx, cy, rx, ry, bumps=7, depth=0.28, n=12):
    """Outline of a cloud: bumps of arcs round an ellipse."""
    out = []
    for b in range(bumps):
        for i in range(n):
            t = (b + i / float(n)) / bumps * 2 * math.pi
            bump = math.sin(math.pi * i / float(n))
            k = 1 + depth * bump
            out.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
    return out


def wave_pts(x0, x1, y, amp, waves):
    n = 60
    return [(x0 + (x1 - x0) * i / n, y + amp * math.sin(2 * math.pi * waves * i / n))
            for i in range(n + 1)]


# ------------------------------------------------------------------ the 27 picture words


def watermelon(d):
    d.poly([(5, 58), (95, 58)] + arc_pts(50, 58, 45, 360, 180)[1:-1], True)
    d.poly(arc_pts(50, 58, 36, 360, 180), False)
    for x, y in ((34, 46), (50, 40), (66, 46), (42, 30), (58, 30), (50, 52)):
        d.ellipse(x, y, 2.4, 4, fill=True)


def house(d):
    d.poly([(20, 8), (80, 8), (80, 55), (20, 55)])
    d.poly([(10, 54), (50, 90), (90, 54)])
    d.poly([(64, 72), (64, 86), (74, 86), (74, 63)], False)
    d.rect(42, 8, 16, 26)
    d.rect(25, 30, 12, 12)
    d.line_(31, 30, 31, 42)
    d.line_(25, 36, 37, 36)
    d.rect(63, 30, 12, 12)
    d.line_(69, 30, 69, 42)
    d.line_(63, 36, 75, 36)


def ice_cream(d):
    # back to front: the top scoop, the two lower scoops, then the cone; each shape is filled
    # with paper white, so it hides the lines of the shapes behind it
    for cx, cy in ((50, 82), (40, 66), (60, 66)):
        d.circle(cx, cy, 13, paper=True)
    cone = [(33, 56), (67, 56), (50, 6)]
    d.poly(cone, paper=True)
    d.clip(cone)
    for k in range(-6, 7):            # the waffle lattice, cut off at the cone's edges
        d.line_(50 + k * 8 - 25, 6, 50 + k * 8 + 25, 56)
        d.line_(50 + k * 8 + 25, 6, 50 + k * 8 - 25, 56)
    d.unclip()
    d.poly(cone)


def fish(d):
    d.ellipse(44, 50, 32, 20)
    d.poly([(74, 50), (94, 68), (94, 32)])
    d.dot(25, 56, 3)
    d.poly([(40, 68), (52, 80), (58, 68)], False)
    d.poly([(44, 36), (52, 26), (58, 34)], False)
    d.arc(20, 46, 5, 200, 320)


def mountain(d):
    d.poly([(4, 12), (38, 74), (56, 44), (70, 62), (96, 12)])
    d.poly([(27, 54), (34, 58), (40, 52), (46, 59), (49, 54)], False)
    d.circle(80, 82, 9)


def rose(d):
    d.circle(50, 70, 17)
    d.arc(50, 70, 9, 30, 330)
    d.arc(52, 71, 4, 90, 380)
    d.line_(50, 53, 50, 6)
    d.bez((50, 28), [((40, 40), (28, 38), (24, 32)), ((32, 26), (42, 24), (50, 28))])
    d.bez((50, 22), [((60, 32), (72, 30), (76, 24)), ((68, 18), (58, 16), (50, 22))])


def zebra(d):
    # four legs, each a closed shape with a dark hoof, drawn first so the body hides their tops
    for x in (35, 45, 64, 74):
        d.poly([(x, 46), (x, 12), (x + 6, 12), (x + 6, 46)], paper=True)
        d.poly([(x, 12), (x + 6, 12), (x + 6, 16), (x, 16)], fill=True)
    d.ellipse(55, 52, 28, 15, paper=True)
    # neck and head, then the mane along the back of the neck
    d.poly([(31, 58), (20, 80), (12, 84), (6, 74), (16, 66), (27, 50)], False)
    d.dot(13, 77, 1.8)
    d.line_(18, 82, 20, 90)
    d.line_(22, 80, 26, 88)
    (ax, ay), (bx, by) = (31, 58), (20, 80)
    nx, ny = (by - ay), -(bx - ax)
    norm = math.hypot(nx, ny)
    nx, ny = nx / norm, ny / norm
    mane = []
    for i in range(9):
        t = 0.08 + 0.84 * i / 8.0
        out = 5.5 if i % 2 else 0.0
        mane.append((ax + t * (bx - ax) + out * nx, ay + t * (by - ay) + out * ny))
    d.poly(mane, False)
    for t in (0.35, 0.6):             # neck stripes
        d.line_(31 + t * (20 - 31), 58 + t * (80 - 58), 27 + t * (16 - 27), 50 + t * (66 - 50))
    # tail with a tuft
    d.poly([(82, 54), (92, 42), (91, 36)], False)
    d.ellipse(91, 33, 2.4, 4, fill=True)
    for x in (44, 54, 64):
        d.bez((x, 66), [((x - 4, 58), (x + 4, 48), (x, 38))], closed=False)


def cat(d):
    d.ellipse(50, 30, 22, 24)
    d.circle(50, 68, 16)
    d.poly([(37, 77), (36, 95), (48, 83)], False)
    d.poly([(52, 83), (64, 95), (63, 77)], False)
    d.dot(44, 71, 2.2)
    d.dot(56, 71, 2.2)
    d.poly([(48, 64), (52, 64), (50, 61)])
    for dy in (0, 5):
        d.line_(30, 62 + dy, 44, 63)
        d.line_(70, 62 + dy, 56, 63)
    d.bez((70, 14), [((90, 14), (92, 36), (82, 44))], closed=False)


def drop(d):
    d.bez((50, 94), [((58, 76), (78, 62), (78, 40)), ((78, 20), (64, 8), (50, 8)),
                     ((36, 8), (22, 20), (22, 40)), ((22, 62), (42, 76), (50, 94))])
    d.arc(50, 40, 18, 200, 250)


def moon(d):
    outer = [(50 + 38 * math.cos(math.radians(a)), 50 + 38 * math.sin(math.radians(a)))
             for a in range(60, 301, 6)]
    inner = [(66 + 30 * math.cos(math.radians(a)), 56 + 30 * math.sin(math.radians(a)))
             for a in range(250, 99, -6)]
    d.poly(outer + inner)
    d.circle(80, 82, 3)
    d.circle(88, 66, 2)


def ball(d):
    d.circle(50, 50, 40)
    d.ellipse(50, 50, 16, 40)
    d.bez((12, 60), [((30, 46), (70, 46), (88, 60))], closed=False)
    d.bez((14, 38), [((32, 28), (68, 28), (86, 38))], closed=False)


def heart(d):
    d.bez((50, 14), [((30, 30), (8, 44), (10, 64)), ((12, 86), (42, 90), (50, 70)),
                     ((58, 90), (88, 86), (90, 64)), ((92, 44), (70, 30), (50, 14))])


def umbrella(d):
    pts = arc_pts(50, 50, 42, 0, 180)
    for k in range(4):
        x0 = 8 + k * 21
        pts += arc_pts(x0 + 10.5, 50, 10.5, 180, 360)[1:]
    d.poly(pts)
    d.line_(50, 92, 50, 14)
    d.poly(arc_pts(43, 14, 7, 0, -180), False)
    d.line_(50, 92, 29, 50)
    d.line_(50, 92, 71, 50)


def candle(d):
    d.rect(38, 10, 24, 52, 2)
    d.bez((50, 92), [((58, 82), (60, 74), (56, 68)), ((53, 64), (47, 64), (44, 68)),
                     ((40, 74), (42, 82), (50, 92))])
    d.line_(50, 62, 50, 67)
    d.bez((38, 54), [((42, 50), (44, 44), (44, 40))], closed=False)
    d.ellipse(50, 8, 26, 5)


def book(d):
    d.poly([(50, 18), (8, 24), (8, 84), (50, 78)])
    d.poly([(50, 18), (92, 24), (92, 84), (50, 78)])
    for k in range(4):
        y = 66 - k * 11
        d.line_(16, y + 3, 42, y)
        d.line_(58, y, 84, y + 3)


def tree(d):
    d.poly([(44, 6), (56, 6), (55, 36), (45, 36)])
    d.poly(cloud_pts(50, 62, 30, 24, bumps=8, depth=0.22))


def pizza(d):
    d.poly([(18, 84), (82, 84), (50, 8)])
    d.bez((18, 84), [((30, 96), (70, 96), (82, 84))], closed=False)
    for x, y, r in ((50, 62, 7), (40, 46, 5), (58, 38, 5), (50, 24, 4)):
        d.circle(x, y, r)


def turtle(d):
    d.poly(arc_pts(52, 30, 32, 0, 180))
    d.poly([(28, 44), (40, 52), (52, 46), (64, 52), (76, 44)], False)
    d.line_(40, 52, 40, 30)
    d.line_(64, 52, 64, 30)
    d.line_(52, 46, 52, 30)
    d.ellipse(13, 36, 9, 7)
    d.dot(10, 38, 1.6)
    d.rect(28, 16, 10, 14, 4)
    d.rect(64, 16, 10, 14, 4)
    d.poly([(84, 32), (94, 28), (84, 26)], False)


def rainbow(d):
    for r in (42, 34, 26, 18):
        d.poly(arc_pts(50, 22, r, 0, 180), False)
    d.poly(cloud_pts(16, 22, 13, 8, bumps=5, depth=0.3))
    d.poly(cloud_pts(84, 22, 13, 8, bumps=5, depth=0.3))


def train(d):
    d.rect(12, 24, 58, 28, 3)
    d.rect(52, 52, 24, 26, 2)
    d.rect(58, 60, 12, 10)
    d.rect(22, 52, 10, 16)
    d.circle(24, 78, 5)
    d.circle(34, 88, 4)
    d.circle(30, 18, 9)
    d.circle(60, 18, 9)
    d.poly([(70, 24), (88, 24), (88, 40), (70, 52)], False)
    d.line_(88, 24, 94, 18)


def sun(d):
    d.circle(50, 50, 22)
    for k in range(12):
        a = math.radians(k * 30)
        d.line_(50 + 29 * math.cos(a), 50 + 29 * math.sin(a), 50 + 43 * math.cos(a),
                50 + 43 * math.sin(a))
    d.dot(43, 55, 2.4)
    d.dot(57, 55, 2.4)
    d.poly(arc_pts(50, 50, 10, 200, 340), False)


def apple(d):
    d.bez((50, 72), [((62, 84), (90, 78), (88, 50)), ((86, 24), (66, 6), (50, 14)),
                     ((34, 6), (14, 24), (12, 50)), ((10, 78), (38, 84), (50, 72))])
    d.line_(50, 72, 54, 90)
    d.bez((54, 84), [((60, 94), (74, 94), (78, 88)), ((70, 80), (60, 80), (54, 84))])


def crown(d):
    d.poly([(14, 22), (86, 22), (86, 66), (68, 46), (50, 74), (32, 46), (14, 66)])
    d.line_(14, 32, 86, 32)
    for x in (30, 50, 70):
        d.circle(x, 27, 3)
    for x, y in ((14, 70), (50, 78), (86, 70)):
        d.circle(x, y, 4)


def sea(d):
    d.poly([(28, 40), (72, 40), (64, 28), (36, 28)])
    d.line_(50, 40, 50, 86)
    d.poly([(52, 84), (52, 44), (76, 44)])
    d.poly(wave_pts(4, 96, 22, 3, 4), False)
    d.poly(wave_pts(4, 96, 10, 3, 4), False)


def cloud(d):
    d.poly(cloud_pts(50, 52, 34, 20, bumps=7, depth=0.3))


def spoon(d):
    d.ellipse(50, 70, 15, 21)
    d.rect(46, 8, 8, 42, 4)


def arrow(d):
    d.line_(14, 14, 74, 74)
    d.poly([(86, 86), (64, 78), (78, 64)], True, fill=True)
    for k in (0, 7):
        d.line_(14 + k, 14 + k, 6 + k, 28 + k)
        d.line_(14 + k, 14 + k, 28 + k, 6 + k)


PICTURES = {
    "watermelon": watermelon, "house": house, "ice cream": ice_cream, "fish": fish,
    "mountain": mountain, "rose": rose, "zebra": zebra, "cat": cat, "drop": drop,
    "moon": moon, "ball": ball, "heart": heart, "umbrella": umbrella, "candle": candle,
    "book": book, "tree": tree, "pizza": pizza, "turtle": turtle, "rainbow": rainbow,
    "train": train, "sun": sun, "apple": apple, "king": crown, "sea": sea, "cloud": cloud,
    "spoon": spoon, "arrow": arrow,
}


def draw(c, name, x, y, size, line=2.2):
    """Draw picture `name` (its English word) in the box with lower-left (x, y)."""
    c.saveState()
    PICTURES[name](Pen(c, x, y, size, line))
    c.restoreState()


# ------------------------------------------------------------------ connect the dots


def _dense(segments):
    """Polyline from a list of ('line', [pts]) / ('bez', start, [(c1, c2, end)])."""
    out = []
    for seg in segments:
        if seg[0] == "line":
            out.extend(seg[1])
        else:
            _, start, curves = seg
            cur = start
            out.append(cur)
            for c1, c2, end in curves:
                for i in range(1, 25):
                    t = i / 24.0
                    out.append(tuple(
                        (1 - t) ** 3 * cur[k] + 3 * (1 - t) ** 2 * t * c1[k] +
                        3 * (1 - t) * t * t * c2[k] + t ** 3 * end[k] for k in (0, 1)))
                cur = end
    return out


def resample(poly, n, corners=()):
    """n points spread by arc length along a closed polyline, each corner kept."""
    pts = list(poly) + [poly[0]]
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = lens[-1]

    def at(s):
        for i in range(len(lens) - 1):
            if lens[i] <= s <= lens[i + 1]:
                t = 0 if lens[i + 1] == lens[i] else (s - lens[i]) / (lens[i + 1] - lens[i])
                a, b = pts[i], pts[i + 1]
                return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        return pts[-1]

    def where(p):
        best = min(range(len(poly)), key=lambda i: math.hypot(poly[i][0] - p[0], poly[i][1] - p[1]))
        return lens[best]

    marks = sorted(where(c) for c in corners)
    if not marks:
        return [at(total * i / n) for i in range(n)]
    out = []
    spans = list(zip(marks, marks[1:] + [marks[0] + total]))
    share = [(b - a) / total * (n - len(marks)) for a, b in spans]
    counts = [int(math.floor(s)) for s in share]
    rest = sorted(range(len(spans)), key=lambda i: -(share[i] - counts[i]))
    for i in rest[:n - len(marks) - sum(counts)]:
        counts[i] += 1
    for (a, b), k in zip(spans, counts):
        for j in range(k + 1):
            out.append(at((a + (b - a) * j / (k + 1)) % total))
    return out


def _house_dots():
    """The house's 22 dots, placed so the set is mirror-symmetric about x = 50: the 7 corners
    and 3 evenly spaced dots on the floor, each wall and each roof slope (none on the short
    eaves, where they would crowd)."""
    def between(a, b):
        return [(a[0] + (b[0] - a[0]) * i / 4.0, a[1] + (b[1] - a[1]) * i / 4.0) for i in (1, 2, 3)]
    floor_l, floor_r, wall_r, eave_r = (14, 8), (86, 8), (86, 54), (94, 54)
    apex, eave_l, wall_l = (50, 92), (6, 54), (14, 54)
    return ([floor_l] + between(floor_l, floor_r) + [floor_r] + between(floor_r, wall_r) +
            [wall_r, eave_r] + between(eave_r, apex) + [apex] + between(apex, eave_l) +
            [eave_l, wall_l] + between(wall_l, floor_l))


HOUSE_DOTS = _house_dots()

DOT_PICTURES = [
    ("a fish", _dense([("bez", (8, 50), [((20, 74), (54, 78), (70, 56)), ((76, 64), (86, 72), (94, 74)),
                                       ((90, 60), (90, 40), (94, 26)), ((86, 28), (76, 36), (70, 44)),
                                       ((54, 22), (20, 26), (8, 50))])]),
     [(8, 50), (70, 56), (94, 74), (94, 26), (70, 44)], [("ring", 24, 54, 3.5)]),
    ("a house", HOUSE_DOTS,
     [(14, 8), (86, 8), (86, 54), (94, 54), (50, 92), (6, 54), (14, 54)], [("rect", 42, 8, 16, 24)]),
    ("a heart", _dense([("bez", (50, 12), [((30, 30), (6, 44), (8, 64)), ((10, 88), (42, 92), (50, 70)),
                                        ((58, 92), (90, 88), (92, 64)), ((94, 44), (70, 30), (50, 12))])]),
     [(50, 12), (50, 70)], []),
    ("an apple", _dense([("bez", (50, 70), [((62, 84), (92, 78), (90, 48)), ((88, 22), (66, 4), (50, 12)),
                                         ((34, 4), (12, 22), (10, 48)), ((8, 78), (38, 84), (50, 70))])]),
     [(50, 70)], [("line", 50, 70, 54, 88)]),
    ("a kite", _dense([("line", [(50, 96), (84, 62), (50, 24), (16, 62)])]),
     [(50, 96), (84, 62), (50, 24), (16, 62)],
     [("line", 50, 96, 50, 24), ("line", 16, 62, 84, 62), ("line", 50, 24, 42, 14),
      ("line", 42, 14, 54, 8), ("line", 54, 8, 46, 2)]),
    ("a star", _dense([("line", [(50 + (44 if i % 2 == 0 else 19) * math.cos(math.radians(90 + 36 * i)),
                                  48 + (44 if i % 2 == 0 else 19) * math.sin(math.radians(90 + 36 * i)))
                                 for i in range(10)])]),
     [(50 + (44 if i % 2 == 0 else 19) * math.cos(math.radians(90 + 36 * i)),
       48 + (44 if i % 2 == 0 else 19) * math.sin(math.radians(90 + 36 * i))) for i in range(10)], []),
]


def dot_points(index, n=22):
    """The n dots of a dot picture: its outline itself when it is already n points (placed
    by hand), else n points spread along it with every corner kept."""
    name, poly, corners, _ = DOT_PICTURES[index]
    if len(poly) == n:
        return [tuple(p) for p in poly]
    return resample(poly, n, corners)


def simple_polygon(pts):
    """True when no two edges of the closed polygon cross."""
    n = len(pts)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def hit(p1, p2, p3, p4):
        d1, d2 = cross(p3, p4, p1), cross(p3, p4, p2)
        d3, d4 = cross(p1, p2, p3), cross(p1, p2, p4)
        return (d1 * d2 < 0) and (d3 * d4 < 0)

    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) <= 1 or (i == 0 and j == n - 1):
                continue
            if hit(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                return False
    return True


# ------------------------------------------------------------------ marks


def arrowhead(c, x, y, angle, size):
    """Filled arrowhead with its tip at (x, y), pointing along `angle` (radians)."""
    a1, a2 = angle + math.radians(152), angle - math.radians(152)
    path = c.beginPath()
    path.moveTo(x, y)
    path.lineTo(x + size * math.cos(a1), y + size * math.sin(a1))
    path.lineTo(x + size * math.cos(a2), y + size * math.sin(a2))
    path.close()
    c.drawPath(path, stroke=0, fill=1)
