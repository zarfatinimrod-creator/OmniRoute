"""SS Soft Shapes: organic seamless patterns, 4000 x 4000, terracotta, blush, olive, cream.

Shapes are scattered on a torus (or come from periodic fields), so every file tiles."""
import math

import numpy as np
from shapely import affinity
from shapely import STRtree
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from .. import geom as G
from ..layers import Layers as _Layers
from ..palettes import SS as P
from ..registry import Art, design
from ..svg import Doc, polygons

W = H = 4000
SIZE = (W, H)
TAU = math.tau


def Layers():
    return _Layers(P, W, H, tiled=True)


def pick(rng, weights):
    total = sum(w for _, w in weights)
    x = rng.random() * total
    for name, w in weights:
        x -= w
        if x <= 0:
            return name
    return weights[-1][0]


# ------------------------------------------------------------------ SS01


@design("SS01", "terrazzo-chips", "pattern", SIZE, 8)
def terrazzo_chips(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    cols = [("terracotta", 3), ("blush", 3), ("olive", 2), ("sand", 3), ("mustard", 2), ("cocoa", 1)]
    for c, _ in cols:
        L.declare(("chips-" + c, c))
    placed = G.scatter(rng, W, H, lambda r, x, y: 24 + 120 * r.random() ** 2, attempts=26000, gap=1.3)
    for (x, y, r) in placed:
        n = rng.randint(5, 8)
        angs = sorted(rng.random() * TAU for _ in range(n))
        pts = [(x + math.cos(a) * r * rng.uniform(0.65, 1.0), y + math.sin(a) * r * rng.uniform(0.65, 1.0)) for a in angs]
        chip = Polygon(pts).convex_hull
        chip = G.rounded(chip, r * 0.12)
        c = pick(rng, cols)
        L.add("chips-" + c, c, chip)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS02


@design("SS02", "superellipse-pebbles", "pattern", SIZE, 8)
def superellipse_pebbles(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    cols = [("terracotta", 3), ("blush", 4), ("sand", 4), ("olive", 2), ("mustard", 2), ("cocoa", 1)]
    for c, _ in cols:
        L.declare(("pebbles-" + c, c))
    placed = G.scatter(rng, W, H, lambda r, x, y: 55 + 120 * r.random() ** 2, attempts=40000, gap=1.03)
    for (x, y, r) in placed:
        a = r * rng.uniform(0.86, 0.98)
        b = r * rng.uniform(0.6, 0.86)
        n = rng.uniform(2.3, 3.4)
        peb = G.superellipse(x, y, a, b, n, rng.random() * TAU, 80)
        c = pick(rng, cols)
        L.add("pebbles-" + c, c, peb)
    # a few tiny pebbles in the gaps
    L.declare(("grains", "cocoa"))
    big = unary_union([G.circle(x, y, r, 24) for x, y, r in placed])
    for (x, y) in G.poisson(rng, W, H, 120):
        dot = G.circle(x, y, 9, 12)
        if not dot.buffer(12).intersects(big):
            L.add("grains", "cocoa", dot)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS03


@design("SS03", "confetti-dashes", "pattern", SIZE, 8)
def confetti_dashes(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    cols = [("terracotta", 3), ("mustard", 3), ("olive", 3), ("blush", 2), ("cocoa", 1)]
    for c, _ in cols:
        L.declare(("dashes-" + c, c))
    placed = G.scatter(rng, W, H, lambda r, x, y: r.uniform(48, 66), attempts=30000, gap=1.35)
    for (x, y, r) in placed:
        a = rng.random() * math.pi
        ln = r * rng.uniform(0.7, 1.0)
        w = rng.uniform(22, 28)
        c = pick(rng, cols)
        L.add("dashes-" + c, c, G.thick([(x - math.cos(a) * ln, y - math.sin(a) * ln), (x + math.cos(a) * ln, y + math.sin(a) * ln)], w))
    L.write(doc)
    return Art(doc)


MIN_HOLE = 40000
MIN_GAP = 50
MIN_NECK = 90


def blob_parts(lines):
    """Blob polygons from the closed contour lines of one level, or None when the level
    gives a messy drawing: two contours closer than MIN_GAP, or a neck narrower than
    MIN_NECK. Holes smaller than MIN_HOLE are filled in."""
    region = Polygon()
    for line in lines:
        if len(line) > 6 and line[0] == line[-1]:
            pts = G.chaikin(G.taubin(line[:-1]), 2, closed=True)
            poly = Polygon(pts).buffer(0)
            if poly.area > 6000:
                region = region.symmetric_difference(poly)
    parts = []
    for p in polygons(region):
        holes = [h for h in p.interiors if Polygon(h).area >= MIN_HOLE]
        p = Polygon(p.exterior, holes)
        # round off the small kinks a 20 px contour grid leaves (closing, then opening)
        p = p.buffer(24, quad_segs=8).buffer(-48, quad_segs=8).buffer(24, quad_segs=8)
        parts += [q for q in polygons(p) if q.area > 6000]
    rings = [LineString(r.coords) for p in parts for r in [p.exterior] + list(p.interiors)]
    tree = STRtree(rings)
    a, b = tree.query(rings, predicate="dwithin", distance=MIN_GAP)
    if (a != b).any():
        return None
    for p in parts:
        opened = p.buffer(-MIN_NECK / 2)
        if len([q for q in polygons(opened) if q.area > 1.0]) > 1:
            return None
    return parts


# ------------------------------------------------------------------ SS04


def blob_field(px, py, centres):
    """The metaball field at points (px, py) on the torus: sum of (1 - (d/R)^2)^2."""
    px = np.asarray(px, dtype=float).reshape(-1, 1)
    py = np.asarray(py, dtype=float).reshape(-1, 1)
    c = np.asarray(centres, dtype=float)
    dx = np.abs(px - c[None, :, 0]) % W
    dx = np.minimum(dx, W - dx)
    dy = np.abs(py - c[None, :, 1]) % H
    dy = np.minimum(dy, H - dy)
    u = 1.0 - (dx * dx + dy * dy) / (c[None, :, 2] ** 2)
    return np.where(u > 0, u * u, 0.0).sum(axis=1)


def prune_pairs(centres, level, below=0.12, above=0.20):
    """Drop centres until no two overlapping blobs meet in a saddle close to the level:
    such a pair draws either a hairline neck or two outlines almost touching. Of each
    such pair the smaller blob goes."""
    cs = list(centres)
    t = np.linspace(0.05, 0.95, 19)
    while True:
        hit = None
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                dx = cs[j][0] - cs[i][0]
                dy = cs[j][1] - cs[i][1]
                dx -= W * round(dx / W)
                dy -= H * round(dy / H)
                if math.hypot(dx, dy) >= cs[i][2] + cs[j][2]:
                    continue
                low = blob_field(cs[i][0] + dx * t, cs[i][1] + dy * t, cs).min()
                if level - below < low < level + above:
                    hit = (i, j)
                    break
            if hit:
                break
        if hit is None:
            return cs
        i, j = hit
        cs.pop(j if cs[j][2] <= cs[i][2] else i)


@design("SS04", "metaball-blobs", "pattern", SIZE, 8)
def metaball_blobs(rng):
    # compact kernel (1 - (d/R)^2)^2 on the torus: blobs merge only with near neighbours
    centres = [(x, y, rng.uniform(220, 320)) for (x, y) in G.poisson(rng, W, H, 300)]
    level0 = rng.uniform(0.40, 0.46)
    centres = prune_pairs(centres, level0)
    step, pad = 20, 600
    xs = np.arange(-pad, W + pad + step, step, dtype=float)
    ys = np.arange(-pad, H + pad + step, step, dtype=float)
    X, Y = np.meshgrid(xs, ys)
    f = blob_field(X.ravel(), Y.ravel(), centres).reshape(X.shape)
    # the field repeats every W x H, so the grid holds identical values at x and x + W; zero
    # its outer ring so every contour closes far outside the artboard
    f[0, :] = f[-1, :] = f[:, 0] = f[:, -1] = 0.0
    # step away from the drawn level until the contours are clean
    for k in range(17):
        level = level0 + 0.005 * ((k + 1) // 2) * (1 if k % 2 else -1)
        parts = blob_parts(G.marching_squares(f, xs, ys, level))
        if parts is not None:
            break
    else:
        raise RuntimeError("no clean contour level")
    region = unary_union(parts)
    outline = []
    inner = []
    for p in parts:
        for ring in [p.exterior] + list(p.interiors):
            outline.append(G.thick(list(ring.coords), 20))
        # the inner line follows the outside edge only, and only where the blob is wide
        # enough for it to stay one clean loop
        inset = p.buffer(-55)
        if inset.geom_type == "Polygon" and inset.area > 0.25 * p.area:
            inset = inset.buffer(30, quad_segs=8).buffer(-30, quad_segs=8)
            inner.append(LineString(inset.exterior.coords).buffer(5))
    layers = [("blobs", region, "blush"), ("blob-outlines", unary_union(outline), "terracotta"),
              ("inner-lines", unary_union(inner), "olive")]
    sx, sy = G.quiet_shift_cover([g for _, g, _ in layers], W, H, reach=pad / 2)
    frame = box(0, 0, W, H)
    doc = Doc(W, H).background(P["cream"])
    for gid, g, colour in layers:
        g = affinity.translate(g, sx, sy).intersection(frame)
        doc.group(gid).fill(g.simplify(0.05), P[colour])
    return Art(doc)


# ------------------------------------------------------------------ SS05


@design("SS05", "wavy-brush-strokes", "pattern", SIZE, 8)
def wavy_brush_strokes(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    cols = ["terracotta", "olive", "mustard", "cocoa", "blush"]
    for c in cols:
        L.declare(("strokes-" + c, c))
    rows = 16
    rh = H / rows
    for r in range(rows):
        # the row wraps round the tile: its last stroke must end a gap before the first
        # stroke starts again at x0 + W
        x0 = x = rng.uniform(0, 300)
        y0 = (r + 0.5) * rh
        row = []
        last = False
        while not last:
            ln = rng.uniform(520, 900)
            gap = rng.uniform(60, 180)
            if x + ln + gap > x0 + W:
                ln = x0 + W - gap - x
                last = True
                if ln < 300:
                    break
            amp = rng.uniform(40, 70)
            # a shortened last stroke keeps the wavelength, not the number of waves
            waves = rng.uniform(1.0, 1.6) * min(1.0, ln / 520)
            ph = rng.random() * TAU
            n = 60
            pts, widths = [], []
            for i in range(n + 1):
                t = i / n
                pts.append((x + ln * t, y0 + amp * math.sin(TAU * waves * t + ph) + rng.uniform(-0.5, 0.5)))
                widths.append(16 + 56 * math.sin(math.pi * t) ** 0.8 * (0.75 + 0.25 * math.sin(TAU * 2 * t + ph)))
            c = cols[rng.randrange(len(cols))]
            stroke = G.varwidth(pts, widths)
            row.append(stroke)
            L.add("strokes-" + c, c, stroke)
            x += ln + gap
        # no two strokes of a row may touch once the row is wrapped onto the tile
        wrapped = [G.wrap(st, W, H) for st in row]
        if sum(g.area for g in wrapped) - unary_union(wrapped).area > 1.0:
            raise ValueError("SS05 row %d: strokes overlap across the tile edge" % r)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS06


@design("SS06", "irregular-polka-dots", "pattern", SIZE, 8)
def irregular_polka_dots(rng):
    L = Layers()
    bg = "cream" if rng.random() < 0.6 else "sand"
    doc = Doc(W, H).background(P[bg])
    cols = [("terracotta", 6), ("blush", 2), ("olive", 2)]
    for c, _ in cols:
        L.declare(("dots-" + c, c))
    placed = G.scatter(rng, W, H, lambda r, x, y: 34 + 52 * r.random() ** 1.5, attempts=22000, gap=1.9)
    for (x, y, r) in placed:
        p1, p2, p3 = (rng.random() * TAU for _ in range(3))
        a1, a2 = rng.uniform(0.03, 0.07), rng.uniform(0.02, 0.05)
        dot = Polygon(G.polar_curve(lambda t: r * (1 + a1 * math.sin(2 * t + p1) + a2 * math.sin(3 * t + p2) + 0.02 * math.sin(5 * t + p3)), x, y, 90)[:-1])
        c = pick(rng, cols)
        L.add("dots-" + c, c, dot)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS07


@design("SS07", "wobbly-grid", "pattern", SIZE, 8)
def wobbly_grid(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    n = rng.choice([8, 10])
    s = W / n
    L.declare(("cell-dots", "terracotta"), ("grid-lines", "olive"), ("cross-marks", "mustard"))

    def wobble():
        terms = [(k, rng.uniform(6, 16) / k ** 0.5, rng.random() * TAU) for k in rng.sample(range(2, 12), 3)]
        return lambda t: sum(a * math.sin(TAU * k * t + ph) for k, a, ph in terms)

    for i in range(n):
        for vertical in (True, False):
            wf = wobble()
            wd = wobble()
            pts, widths = [], []
            for j in range(161):
                t = j / 160
                along = -40 + (W + 80) * t
                off = i * s + s / 2 + wf((along % W) / W)
                pts.append((off, along) if vertical else (along, off))
                widths.append(15 + 0.45 * wd((along % W) / W))
            L.add("grid-lines", "olive", G.varwidth(pts, widths))
    for i in range(n):
        for j in range(n):
            x, y = (i + 1) * s, (j + 1) * s
            roll = rng.random()
            if roll < 0.35:
                L.add("cell-dots", "terracotta", G.circle(x, y, rng.uniform(26, 40)))
            elif roll < 0.5:
                a = rng.random() * math.pi
                arm = 26
                L.add("cross-marks", "mustard", G.thick_many([
                    [(x - math.cos(a) * arm, y - math.sin(a) * arm), (x + math.cos(a) * arm, y + math.sin(a) * arm)],
                    [(x + math.sin(a) * arm, y - math.cos(a) * arm), (x - math.sin(a) * arm, y + math.cos(a) * arm)]], 12))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS08


@design("SS08", "squiggle-lines", "pattern", SIZE, 8)
def squiggle_lines(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    cols = ["terracotta", "mustard", "olive", "cocoa", "blush"]
    for c in cols:
        L.declare(("squiggles-" + c, c))
    placed = G.scatter(rng, W, H, lambda r, x, y: r.uniform(230, 290), attempts=20000, gap=0.78)
    for (x, y, r) in placed:
        ln = r * 2.3
        h0 = rng.random() * TAU
        A = rng.uniform(0.9, 1.25)
        lam = rng.uniform(190, 250)
        pts = [(0.0, 0.0)]
        hx, hy, h = 0.0, 0.0, h0
        steps = 80
        ph = rng.random() * TAU
        for k in range(steps):
            s = ln * (k + 1) / steps
            h = h0 + A * math.sin(TAU * s / lam + ph)
            hx += math.cos(h) * ln / steps
            hy += math.sin(h) * ln / steps
            pts.append((hx, hy))
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        pts = [(x + px - cx, y + py - cy) for px, py in pts]
        c = cols[rng.randrange(len(cols))]
        L.add("squiggles-" + c, c, G.thick(pts, 34))
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS09


def sparkle(cx, cy, r, angle=0.0, n=64):
    """A four-point star with concave sides (an astroid)."""
    pts = []
    for i in range(n):
        t = TAU * i / n
        x, y = r * math.cos(t) ** 3, r * math.sin(t) ** 3
        pts.append((x, y))
    pts = G.rot_pts(pts, angle)
    return Polygon([(cx + x, cy + y) for x, y in pts])


@design("SS09", "night-sparkles", "pattern", SIZE, 8)
def night_sparkles(rng):
    L = Layers()
    doc = Doc(W, H).background(P["night"])
    L.declare(("dust", "sand"), ("sparkles-cream", "cream"), ("sparkles-mustard", "mustard"), ("sparkles-blush", "blush"))
    placed = G.scatter(rng, W, H, lambda r, x, y: 28 + 90 * r.random() ** 2.2, attempts=16000, gap=2.1)
    for (x, y, r) in placed:
        c = pick(rng, [("cream", 4), ("mustard", 3), ("blush", 2)])
        L.add("sparkles-" + c, c, sparkle(x, y, r, rng.choice([0.0, 0.0, math.pi / 4])))
    taken = unary_union([G.circle(x, y, r * 1.3, 24) for x, y, r in placed])
    for (x, y) in G.poisson(rng, W, H, 90):
        d = G.circle(x, y, rng.uniform(5, 11), 12)
        if not d.intersects(taken):
            L.add("dust", "sand", d)
    L.write(doc)
    return Art(doc)


# ------------------------------------------------------------------ SS10


@design("SS10", "arches-and-suns", "pattern", SIZE, 8)
def arches_and_suns(rng):
    L = Layers()
    doc = Doc(W, H).background(P["cream"])
    L.declare(("arches-terracotta", "terracotta"), ("arches-blush", "blush"), ("arches-mustard", "mustard"),
              ("half-circles", "olive"), ("suns", "mustard"), ("sun-rays", "terracotta"), ("dots", "cocoa"))
    placed = G.scatter(rng, W, H, lambda r, x, y: r.uniform(120, 170), attempts=14000, gap=1.12)
    kinds = ["arch", "half", "sun"]
    for idx, (x, y, r) in enumerate(placed):
        kind = kinds[(idx + rng.randrange(3)) % 3]
        if kind == "arch":
            base = y + r * 0.5
            bands = [("terracotta", 0.95), ("blush", 0.72), ("mustard", 0.49)]
            for k, (c, f) in enumerate(bands):
                ro, ri = r * f, r * (f - 0.17)
                band = Polygon(G.arc(x, base, ro, math.pi, TAU, 48) + G.arc(x, base, ri, TAU, math.pi, 40))
                L.add("arches-" + c, c, band)
        elif kind == "half":
            base = y + r * 0.35
            hr = r * 0.85
            L.add("half-circles", "olive", Polygon(G.arc(x, base, hr, math.pi, TAU, 60)))
            L.add("dots", "cocoa", G.thick([(x - hr, base + 26), (x + hr, base + 26)], 12))
        else:
            L.add("suns", "mustard", G.circle(x, y, r * 0.42))
            rays = []
            for k in range(12):
                a = k * TAU / 12
                rays.append([(x + math.cos(a) * r * 0.58, y + math.sin(a) * r * 0.58), (x + math.cos(a) * r * 0.82, y + math.sin(a) * r * 0.82)])
            L.add("sun-rays", "terracotta", G.thick_many(rays, 16))
    taken = unary_union([G.circle(x, y, r * 1.05, 24) for x, y, r in placed])
    for (x, y) in G.poisson(rng, W, H, 110):
        d = G.circle(x, y, 10, 12)
        if not d.intersects(taken):
            L.add("dots", "cocoa", d)
    L.write(doc)
    return Art(doc)
