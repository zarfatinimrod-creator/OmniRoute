"""PG Pressed Garden: botanical line-art seamless patterns, 4000 x 4000.

Plants are drawn from formulas (rose curves, golden-angle spirals, a parametric L-system,
logarithmic spirals, polar leaf curves, branching rules), scattered on a torus so the file
tiles without a seam."""
import math

from shapely.geometry import Polygon
from shapely.ops import unary_union

from .. import geom as G
from ..layers import Layers as _Layers
from ..palettes import PG as P
from ..registry import Art, design
from ..svg import Doc

W = H = 4000
SIZE = (W, H)
TAU = math.tau


def Layers():
    return _Layers(P, W, H, tiled=True)


def leaf(x, y, angle, length, width, bend=0.0, n=14):
    """A pointed leaf from its base at (x, y) along `angle`."""
    ca, sa = math.cos(angle), math.sin(angle)
    left = G.quad((0, 0), (length * 0.42, width * (1 + bend)), (length, 0), n)
    right = G.quad((length, 0), (length * 0.42, -width * (1 - bend)), (0, 0), n)
    pts = left + right[1:-1]
    return Polygon([(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts])


def vein(x, y, angle, length, w):
    return G.thick([(x + math.cos(angle) * length * 0.12, y + math.sin(angle) * length * 0.12),
                    (x + math.cos(angle) * length * 0.82, y + math.sin(angle) * length * 0.82)], w)


def along(points, t):
    """Point and direction at fraction t of a polyline."""
    pts = G.resample(points, 4)
    i = min(len(pts) - 2, max(0, int(t * (len(pts) - 1))))
    (x0, y0), (x1, y1) = pts[i], pts[i + 1]
    return x0, y0, math.atan2(y1 - y0, x1 - x0)


# ------------------------------------------------------------------ PG01


@design("PG01", "rose-curve-blossoms", "pattern", SIZE, 8)
def rose_curve_blossoms(rng):
    L = Layers()
    doc = Doc(W, H).background(P["paper"])
    pts = G.poisson(rng, W, H, 400)
    for (x, y) in pts:
        R = rng.uniform(150, 205)
        k = rng.choice([3, 4, 5, 5, 6])
        rot = rng.random() * TAU
        span = math.pi if k % 2 else TAU
        n = 720 if k % 2 == 0 else 480
        outer = G.polar_curve(lambda t: R * math.cos(k * t), x, y, n, 0, span, rot)
        inner = G.polar_curve(lambda t: 0.52 * R * math.cos(k * t), x, y, n, 0, span, rot + math.pi / (2 * k))
        # two leaves under each blossom
        for side in (-1, 1):
            a = rot + side * rng.uniform(0.6, 1.1) + math.pi / 2
            bx, by = x + math.cos(a) * R * 0.75, y + math.sin(a) * R * 0.75
            ln = R * rng.uniform(0.75, 0.95)
            L.add("leaves", "moss", leaf(bx, by, a, ln, ln * 0.3, side * 0.25))
            L.add("leaf-veins", "paper", vein(bx, by, a, ln, 5))
        L.add("blossom-lines", "rust", G.thick(outer, 12))
        L.add("blossom-centres", "ochre", G.thick(inner, 9))
        L.add("blossom-centres", "ochre", G.circle(x, y, R * 0.1))
    # sprinkles of three dots in the gaps
    for (x, y) in G.poisson(rng, W, H, 160):
        if min(G.torus_dist((x, y), p, W, H) for p in pts) < 270:
            continue
        a = rng.random() * TAU
        for j in range(3):
            L.add("sprinkles", "dark green", G.circle(x + math.cos(a + j * TAU / 3) * 20, y + math.sin(a + j * TAU / 3) * 20, 11))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG02


@design("PG02", "golden-seed-heads", "pattern", SIZE, 8)
def golden_seed_heads(rng):
    L = Layers()
    doc = Doc(W, H).background(P["dark green"])
    golden = math.pi * (3 - math.sqrt(5))
    heads = G.poisson(rng, W, H, 540)
    for (x, y) in heads:
        Rh = rng.uniform(85, 125)
        n = rng.choice([110, 130, 150])
        c = Rh / math.sqrt(n)
        rot = rng.random() * TAU
        for i in range(1, n + 1):
            r = c * math.sqrt(i)
            a = i * golden + rot
            dot = c * (0.36 + 0.12 * i / n)
            L.add("seeds", "ochre" if i < n * 0.55 else "rust", G.circle(x + r * math.cos(a), y + r * math.sin(a), dot, 12))
        m = rng.choice([13, 21])
        plen = Rh * rng.uniform(0.85, 1.05)
        for j in range(m):
            a = rot + j * TAU / m
            bx, by = x + math.cos(a) * Rh * 1.08, y + math.sin(a) * Rh * 1.08
            pw = TAU * Rh / m * 0.34
            L.add("petals", "paper", leaf(bx, by, a, plen, pw))
            L.add("petal-ribs", "pale sage", vein(bx, by, a, plen, 4))
    for (x, y) in G.poisson(rng, W, H, 200):
        if min(G.torus_dist((x, y), p, W, H) for p in heads) < 330:
            continue
        a = rng.random() * TAU
        L.add("small-leaves", "moss", leaf(x, y, a, 70, 22))
        L.add("small-leaves", "moss", leaf(x, y, a + 2.4, 55, 18))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG03


def lsystem_fern(length, bend, rng, iterations=14):
    """A parametric L-system. Modules: ('A', l) frond axis, ('B', l) pinna, ('F', l) draw,
    ('+', a) / ('-', a) turn, '[' and ']' push and pop. Rules:
        A(l) -> F(0.09 l) [ + B(0.34 l) ] F(0.09 l) [ - B(0.34 l) ] A(0.9 l)   while l > lmin
        B(l) -> F(0.14 l) [ + F(0.3 l) ] [ - F(0.3 l) ] B(0.82 l)               while l > bmin
    Returns the drawn segments as polylines with their order (0 axis, 1 pinna, 2 pinnule)."""
    lmin, bmin = length * 0.08, length * 0.03
    word = [("A", length, 0)]
    for _ in range(iterations):
        out = []
        changed = False
        for m in word:
            if m[0] == "A":
                l = m[1]
                if l > lmin:
                    a = rng.uniform(52, 62)
                    out += [("F", 0.09 * l, 0), ("[",), ("+", a), ("B", 0.34 * l, 1), ("]",), ("F", 0.09 * l, 0),
                            ("[",), ("-", a), ("B", 0.34 * l, 1), ("]",), ("A", 0.9 * l, 0)]
                else:
                    out.append(("F", l, 0))
                changed = True
            elif m[0] == "B":
                l = m[1]
                if l > bmin:
                    out += [("F", 0.14 * l, 1), ("[",), ("+", 48), ("F", 0.3 * l, 2), ("]",), ("[",), ("-", 48),
                            ("F", 0.3 * l, 2), ("]",), ("B", 0.82 * l, 1)]
                else:
                    out.append(("F", l, 1))
                changed = True
            else:
                out.append(m)
        word = out
        if not changed:
            break
    # turtle
    x, y, h = 0.0, 0.0, 0.0
    stack = []
    lines = {0: [], 1: [], 2: []}
    current = {}
    for m in word:
        if m[0] == "F":
            l, order = m[1], m[2]
            steps = max(1, int(l / 8))
            seg = [(x, y)]
            for _ in range(steps):
                h += bend * (l / steps) / length * (1.0 if order == 0 else 1.6)
                x += math.cos(h) * l / steps
                y += math.sin(h) * l / steps
                seg.append((x, y))
            lines[order].append(seg)
        elif m[0] == "+":
            h += math.radians(m[1])
        elif m[0] == "-":
            h -= math.radians(m[1])
        elif m[0] == "[":
            stack.append((x, y, h))
        elif m[0] == "]":
            x, y, h = stack.pop()
    return lines


@design("PG03", "fern-fronds", "pattern", SIZE, 8)
def fern_fronds(rng):
    L = Layers()
    doc = Doc(W, H).background(P["paper"])
    for idx, (x, y) in enumerate(G.poisson(rng, W, H, 615)):
        length = rng.uniform(620, 820)
        lines = lsystem_fern(length, rng.uniform(-0.9, 0.9), rng)
        rot = rng.random() * TAU
        colour = "dark green" if idx % 3 else "moss"
        # centre the frond on its point
        allp = [p for o in lines.values() for l in o for p in l]
        cx = sum(p[0] for p in allp) / len(allp)
        cy = sum(p[1] for p in allp) / len(allp)
        for order, w in ((0, 13), (1, 8), (2, 6)):
            pl = [G.move_pts(G.rot_pts([(px - cx, py - cy) for px, py in l], rot), x, y) for l in lines[order]]
            L.add("fronds-" + colour.replace(" ", "-"), colour, G.thick_many(pl, w))
    for (x, y) in G.poisson(rng, W, H, 260):
        L.add("spores", "ochre", G.circle(x, y, 9))
    # keep spores off the fronds
    fr = [k for k in L.order if k[0].startswith("fronds")]
    block = unary_union([g for k in fr for g in L.geo[k]]).buffer(30)
    L.geo[("spores", "ochre")] = [g for g in L.geo[("spores", "ochre")] if not g.intersects(block)]
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG04


@design("PG04", "round-leaf-sprigs", "pattern", SIZE, 8)
def round_leaf_sprigs(rng):
    L = Layers().declare(("stems", "dark green"), ("leaves-moss", "moss"), ("leaves-pale-sage", "pale sage"), ("leaf-ribs", "paper"))
    doc = Doc(W, H).background(P["paper"])
    for (x, y) in G.poisson(rng, W, H, 470):
        ln = rng.uniform(520, 650)
        a = rng.random() * TAU
        bend = rng.uniform(-0.35, 0.35) * ln
        p0 = (x - math.cos(a) * ln / 2, y - math.sin(a) * ln / 2)
        p2 = (x + math.cos(a) * ln / 2, y + math.sin(a) * ln / 2)
        p1 = (x - math.sin(a) * bend, y + math.cos(a) * bend)
        stem = G.quad(p0, p1, p2, 40)
        L.add("stems", "dark green", G.thick(stem, 13))
        k = 0
        t = 0.12
        while t <= 1.0:
            sx, sy, h = along(stem, t)
            side = 1 if k % 2 else -1
            r = rng.uniform(48, 62) * (1.1 - 0.4 * t)
            na = h + side * rng.uniform(0.9, 1.25)
            cx, cy = sx + math.cos(na) * (r + 16), sy + math.sin(na) * (r + 16)
            L.add("stems", "dark green", G.thick([(sx, sy), (cx - math.cos(na) * r * 0.9, cy - math.sin(na) * r * 0.9)], 7))
            col = "moss" if k % 3 else "pale sage"
            L.add("leaves-" + col.replace(" ", "-"), col, G.ellipse(cx, cy, r, r * 0.86, na, 40))
            L.add("leaf-ribs", "paper", G.thick([(cx - math.cos(na) * r * 0.6, cy - math.sin(na) * r * 0.6),
                                                  (cx + math.cos(na) * r * 0.5, cy + math.sin(na) * r * 0.5)], 5))
            k += 1
            t += rng.uniform(0.13, 0.17)
        L.add("leaves-moss", "moss", G.ellipse(p2[0] + math.cos(a) * 30, p2[1] + math.sin(a) * 30, 34, 29, a, 36))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG05


@design("PG05", "dandelion-clocks", "pattern", SIZE, 8)
def dandelion_clocks(rng):
    L = Layers()
    doc = Doc(W, H).background(P["dark green"])

    def seed(x, y, a, ln, w):
        tip = (x + math.cos(a) * ln, y + math.sin(a) * ln)
        L.add("filaments", "paper", G.thick([(x, y), tip], w))
        rays = []
        for j in range(7):
            ra = a + (j - 3) * 0.2
            rl = ln * 0.24
            rays.append([tip, (tip[0] + math.cos(ra) * rl, tip[1] + math.sin(ra) * rl)])
        L.add("filaments", "paper", G.thick_many(rays, w * 0.8))

    for (x, y) in G.poisson(rng, W, H, 600):
        R = rng.uniform(150, 200)
        stem_a = rng.uniform(1.2, 1.9)
        sl = R * rng.uniform(1.4, 1.9)
        stem = G.quad((x, y), (x + math.cos(stem_a + 0.4) * sl * 0.5, y + math.sin(stem_a + 0.4) * sl * 0.5),
                      (x + math.cos(stem_a) * sl, y + math.sin(stem_a) * sl), 30)
        L.add("stems", "moss", G.thick(stem, 10))
        n = rng.choice([40, 46, 52])
        missing = set(rng.sample(range(n), rng.randint(0, 6)))
        for j in range(n):
            if j in missing:
                continue
            a = j * TAU / n + rng.uniform(-0.03, 0.03)
            seed(x + math.cos(a) * R * 0.12, y + math.sin(a) * R * 0.12, a, R * 0.66, 4.5)
        L.add("centres", "ochre", G.circle(x, y, R * 0.13))
    for (x, y) in G.poisson(rng, W, H, 420):
        if rng.random() < 0.35:
            seed(x, y, rng.random() * TAU, 70, 4.5)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG06


@design("PG06", "spiral-vines", "pattern", SIZE, 8)
def spiral_vines(rng):
    L = Layers()
    doc = Doc(W, H).background(P["paper"])
    for (x, y) in G.poisson(rng, W, H, 520):
        ln = rng.uniform(620, 760)
        a = rng.random() * TAU
        off = rng.uniform(0.18, 0.3) * ln
        ca, sa = math.cos(a), math.sin(a)
        p0 = (x - ca * ln / 2, y - sa * ln / 2)
        p3 = (x + ca * ln / 2, y + sa * ln / 2)
        p1 = (x - ca * ln / 6 - sa * off, y - sa * ln / 6 + ca * off)
        p2 = (x + ca * ln / 6 + sa * off, y + sa * ln / 6 - ca * off)
        stem = G.bezier(p0, p1, p2, p3, 50)
        L.add("vines", "dark green", G.thick(stem, 12))
        for k, t in enumerate((0.3, 0.62, 1.0)):
            sx, sy, h = along(stem, min(t, 0.999))
            if t >= 1.0:
                sx, sy = p3
            side = 1 if k % 2 else -1
            # logarithmic spiral r = r0 * exp(b * theta), wound towards its centre
            b = 0.2
            r0 = rng.uniform(80, 105)
            turns = rng.uniform(2.2, 2.9) * math.pi
            pts = []
            start = h + side * 0.9
            for i in range(80):
                th = turns * i / 79
                r = r0 * math.exp(-b * th)
                ang = start + side * (th + math.pi / 2)
                pts.append((r * math.cos(ang), r * math.sin(ang)))
            ox, oy = pts[0]
            spiral = [(sx + px - ox, sy + py - oy) for px, py in pts]
            L.add("tendrils", "dark green", G.thick(spiral, 8))
        for t in (0.18, 0.45, 0.78):
            sx, sy, h = along(stem, t)
            for side in (-1, 1):
                if rng.random() < 0.25:
                    continue
                la = h + side * rng.uniform(0.7, 1.1)
                ll = rng.uniform(115, 150)
                L.add("leaves", "moss", leaf(sx, sy, la, ll, ll * 0.28, side * 0.2))
                L.add("leaf-veins", "paper", vein(sx, sy, la, ll, 4.5))
        bx, by = p0
        for j in range(3):
            L.add("berries", "ochre", G.circle(bx + math.cos(a + 2.6 + j * 0.8) * 34, by + math.sin(a + 2.6 + j * 0.8) * 34, 19))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG07


@design("PG07", "meadow-grass", "pattern", SIZE, 8)
def meadow_grass(rng):
    L = Layers().declare(("blades-pale-sage", "pale sage"), ("blades-ochre", "ochre"), ("blades-moss", "moss"),
                         ("blades-dark-green", "dark green"), ("seed-heads", "rust"))
    doc = Doc(W, H).background(P["paper"])
    rows, cols = 8, 7
    colours = ["moss", "dark green", "ochre", "pale sage"]
    for r in range(rows):
        for c in range(cols):
            bx = (c + 0.5 * (r % 2) + rng.uniform(-0.15, 0.15)) * W / cols
            by = (r + 1 + rng.uniform(-0.1, 0.1)) * H / rows
            blades = rng.randint(5, 8)
            for k in range(blades):
                x0 = bx + rng.uniform(-45, 45)
                ang = -math.pi / 2 + rng.uniform(-0.55, 0.55)
                ln = rng.uniform(260, 480)
                curl = rng.uniform(-0.45, 0.45)
                tip = (x0 + math.cos(ang) * ln, by + math.sin(ang) * ln)
                ctrl = (x0 + math.cos(ang - curl) * ln * 0.55, by + math.sin(ang - curl) * ln * 0.55)
                pts = G.quad((x0, by), ctrl, tip, 24)
                col = colours[rng.randrange(len(colours))]
                L.add("blades-" + col.replace(" ", "-"), col, G.tapered(pts, rng.uniform(18, 26), 2.5))
                if rng.random() < 0.18:
                    for j in range(5):
                        t = 0.72 + j * 0.06
                        px, py, h = along(pts, min(t, 0.99))
                        for side in (-1, 1):
                            sa = h + side * 0.55
                            L.add("seed-heads", "rust", G.ellipse(px + math.cos(sa) * 16, py + math.sin(sa) * 16, 15, 7, sa, 16))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG08


def trefoil(cx, cy, R, rot):
    """Three notched leaflets as one polar curve, period 120 degrees."""

    def r(t):
        psi = ((t + math.pi / 3) % (TAU / 3)) - math.pi / 3
        c = max(0.0, math.cos(1.5 * psi))
        return R * (c ** 0.7) * (0.8 + 0.32 * math.sin(3 * abs(psi)))

    return Polygon(G.polar_curve(r, cx, cy, 540, 0, TAU, rot)[:-1]).buffer(0)


@design("PG08", "clover-leaves", "pattern", SIZE, 8)
def clover_leaves(rng):
    L = Layers().declare(("stems", "dark green"), ("leaves-moss", "moss"), ("leaves-pale-sage", "pale sage"),
                         ("chevrons", "paper"), ("veins", "dark green"), ("flower-heads", "rust"), ("flower-lines", "paper"))
    doc = Doc(W, H).background(P["paper"])
    for (x, y) in G.poisson(rng, W, H, 440):
        R = rng.uniform(150, 185)
        rot = rng.random() * TAU
        sa = rot + math.pi / 3 + math.pi  # the stem leaves between two leaflets
        sl = R * rng.uniform(1.3, 1.7)
        stem = G.quad((x, y), (x + math.cos(sa + 0.3) * sl * 0.5, y + math.sin(sa + 0.3) * sl * 0.5),
                      (x + math.cos(sa) * sl, y + math.sin(sa) * sl), 24)
        L.add("stems", "dark green", G.thick(stem, 9))
        if rng.random() < 0.25:
            L.add("flower-heads", "rust", G.circle(x, y, R * 0.55))
            rays = [[(x + math.cos(a) * R * 0.15, y + math.sin(a) * R * 0.15),
                     (x + math.cos(a) * R * 0.47, y + math.sin(a) * R * 0.47)] for a in [i * TAU / 14 + rot for i in range(14)]]
            L.add("flower-lines", "paper", G.thick_many(rays, 6))
            continue
        col = "moss" if rng.random() < 0.6 else "pale sage"
        L.add("leaves-" + col.replace(" ", "-"), col, trefoil(x, y, R, rot))
        marks = []
        for j in range(3):
            a = rot + j * TAU / 3
            marks.append([(x + math.cos(a) * R * 0.1, y + math.sin(a) * R * 0.1), (x + math.cos(a) * R * 0.66, y + math.sin(a) * R * 0.66)])
            # the pale chevron across each leaflet
            mid = (x + math.cos(a) * R * 0.42, y + math.sin(a) * R * 0.42)
            arm = R * 0.22
            L.add("chevrons", "paper", G.thick([
                (mid[0] + math.cos(a + 2.3) * arm, mid[1] + math.sin(a + 2.3) * arm),
                mid,
                (mid[0] + math.cos(a - 2.3) * arm, mid[1] + math.sin(a - 2.3) * arm)], 7))
        L.add("veins", "dark green", G.thick_many(marks, 5))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG09


@design("PG09", "seed-pod-twigs", "pattern", SIZE, 8)
def seed_pod_twigs(rng):
    L = Layers().declare(("twigs", "dark green"), ("pods-ochre", "ochre"), ("pods-rust", "rust"), ("pod-seams", "dark green"))
    doc = Doc(W, H).background(P["mist"])

    def branch(x, y, a, ln, w, depth):
        bend = rng.uniform(-0.25, 0.25)
        tip = (x + math.cos(a) * ln, y + math.sin(a) * ln)
        ctrl = (x + math.cos(a + bend) * ln * 0.5, y + math.sin(a + bend) * ln * 0.5)
        pts = G.quad((x, y), ctrl, tip, 16)
        L.add("twigs", "dark green", G.tapered(pts, w, w * 0.7))
        end_a = math.atan2(tip[1] - ctrl[1], tip[0] - ctrl[0])
        if depth == 0:
            pl = rng.uniform(100, 135)
            pw = pl * rng.uniform(0.32, 0.4)
            col = "ochre" if rng.random() < 0.65 else "rust"
            pod = leaf(tip[0], tip[1], end_a, pl, pw, 0.0)
            pod = pod.union(G.circle(tip[0] + math.cos(end_a) * pl * 0.4, tip[1] + math.sin(end_a) * pl * 0.4, pw * 0.85))
            L.add("pods-" + col, col, pod)
            L.add("pod-seams", "dark green", G.thick([(tip[0] + math.cos(end_a) * pl * 0.12, tip[1] + math.sin(end_a) * pl * 0.12),
                                                       (tip[0] + math.cos(end_a) * pl * 0.82, tip[1] + math.sin(end_a) * pl * 0.82)], 5))
            return
        kids = rng.choice([2, 2, 3])
        for k in range(kids):
            da = (k - (kids - 1) / 2) * rng.uniform(0.45, 0.65)
            branch(tip[0], tip[1], end_a + da, ln * rng.uniform(0.55, 0.7), w * 0.72, depth - 1)

    for (x, y) in G.poisson(rng, W, H, 560):
        a = rng.random() * TAU
        branch(x - math.cos(a) * 240, y - math.sin(a) * 240, a, rng.uniform(250, 310), 17, 2)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ PG10


@design("PG10", "ditsy-florets", "pattern", SIZE, 8)
def ditsy_florets(rng):
    L = Layers().declare(("leaflets", "moss"), ("petals-paper", "paper"), ("petals-ochre", "ochre"), ("petals-rust", "rust"),
                         ("petals-pale-sage", "pale sage"), ("centres-ochre", "ochre"), ("centres-rust", "rust"), ("centres-paper", "paper"))
    doc = Doc(W, H).background(P["dark green"])
    petal_cols = ["paper"] * 5 + ["ochre"] * 3 + ["rust"] * 2 + ["pale sage"] * 2
    centre_of = {"paper": "ochre", "ochre": "rust", "rust": "paper", "pale sage": "ochre"}
    for (x, y) in G.poisson(rng, W, H, 108):
        if rng.random() < 0.2:
            a = rng.random() * TAU
            L.add("leaflets", "moss", leaf(x, y, a, 46, 15))
            L.add("leaflets", "moss", leaf(x, y, a + 2.2, 38, 13))
            continue
        pr = rng.uniform(14, 19)
        col = petal_cols[rng.randrange(len(petal_cols))]
        rot = rng.random() * TAU
        petals = unary_union([G.circle(x + math.cos(rot + j * TAU / 5) * pr * 1.05, y + math.sin(rot + j * TAU / 5) * pr * 1.05, pr, 20) for j in range(5)])
        L.add("petals-" + col.replace(" ", "-"), col, petals)
        cc = centre_of[col]
        L.add("centres-" + cc.replace(" ", "-"), cc, G.circle(x, y, pr * 0.5, 16))
    L.write(doc)
    return Art(doc)
