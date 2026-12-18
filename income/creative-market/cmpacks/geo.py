"""New geometric pattern generators, written for these packs with design-catalog's own drawing
pieces (designcat.geom, designcat.layers, designcat.svg; imported read-only).

design-catalog's QG lattices hardly change with the seed: drawn again with new seeds they land
within the near-duplicate distance of the Adobe Stock files (checked on 3 seeds each: QG01,
QG02, QG05-QG10 fail). These generators are other constructions. Each is one tile of a
periodic construction with a period that divides the 4000-unit artboard, so every file tiles.

Every generator draws in the role colours of ROLES (greys from light to dark); the build maps
them to a pack palette like any design-catalog generator. Shapes that meet a shape of another
colour edge to edge are grown by BLEED units, so no renderer shows a hairline of the ground
between them; the painter's order hides the overlap."""

import math

ROLES = {
    "ground": "#f4f4f4",
    "pale": "#dcdcdc",
    "soft": "#b8b8b8",
    "mid": "#8c8c8c",
    "accent": "#5c5c5c",
    "ink": "#2a2a2a",
}
W = H = 4000
TAU = math.tau
BLEED = 2.0
INKS = ["pale", "soft", "mid", "accent", "ink"]


def _dc():
    from designcat import geom as G
    from designcat.layers import Layers
    from designcat.registry import Art
    from designcat.svg import Doc

    return G, Layers, Art, Doc


def _start(ground="ground"):
    G, Layers, Art, Doc = _dc()
    L = Layers(ROLES, W, H, tiled=True)
    doc = Doc(W, H).background(ROLES[ground])
    return L, doc


def _finish(L, doc, notes=None):
    _, _, Art, _ = _dc()
    L.write(doc)
    return Art(doc, notes=notes or {})


def _bleed(g, d=BLEED):
    return g.buffer(d, join_style=2, mitre_limit=2.0)


def _choice_w(rng, items):
    total = sum(w for _, w in items)
    x = rng.random() * total
    for it, w in items:
        x -= w
        if x <= 0:
            return it
    return items[-1][0]


# ------------------------------------------------------------------ bauhaus tiles


def bauhaus_tiles(rng):
    """A grid of square cells; each cell has a flat colour and one bold shape: a quarter disc
    in a corner, a half disc on a side, a disc, a ring, a half-square triangle or a lens."""
    from shapely.geometry import Point, Polygon, box

    n = rng.choice([5, 8, 10])
    s = W / n
    L, doc = _start()
    cell_cols = [("ground", 4), ("pale", 3), ("soft", 2)]
    shape_cols = ["ink", "accent", "mid", "soft", "pale"]
    for c in ["pale", "soft"]:
        L.declare(("cells-" + c, c))
    for c in ["pale", "soft", "mid", "accent", "ink"]:
        L.declare(("shapes-" + c, c))
    kinds = [("quarter", 4), ("half", 3), ("disc", 2), ("ring", 1), ("triangle", 2), ("lens", 2), ("none", 1)]
    for i in range(n):
        for j in range(n):
            x0, y0 = i * s, j * s
            cell = box(x0, y0, x0 + s, y0 + s)
            bg = _choice_w(rng, cell_cols)
            if bg != "ground":
                L.add("cells-" + bg, bg, _bleed(cell))
            kind = _choice_w(rng, kinds)
            col = rng.choice([c for c in shape_cols if c != bg])
            corners = [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s), (x0, y0 + s)]
            k = rng.randrange(4)
            clipc = _bleed(cell)
            if kind == "quarter":
                cx, cy = corners[k]
                g = Point(cx, cy).buffer(s, 96).intersection(clipc)
            elif kind == "half":
                mids = [(x0 + s / 2, y0), (x0 + s, y0 + s / 2), (x0 + s / 2, y0 + s), (x0, y0 + s / 2)]
                cx, cy = mids[k]
                g = Point(cx, cy).buffer(s / 2, 96).intersection(clipc)
            elif kind == "disc":
                g = Point(x0 + s / 2, y0 + s / 2).buffer(s * 0.36, 96)
            elif kind == "ring":
                c = Point(x0 + s / 2, y0 + s / 2)
                g = c.buffer(s * 0.38, 96).difference(c.buffer(s * 0.2, 96))
            elif kind == "triangle":
                a, b, c = corners[k], corners[(k + 1) % 4], corners[(k + 2) % 4]
                g = Polygon([a, b, c]).buffer(BLEED, join_style=2).intersection(clipc)
            elif kind == "lens":
                a, c = corners[k], corners[(k + 2) % 4]
                g = Point(*a).buffer(s, 96).intersection(Point(*c).buffer(s, 96)).intersection(clipc)
            else:
                continue
            L.add("shapes-" + col, col, g)
    return _finish(L, doc, {"cells": n})


# ------------------------------------------------------------------ triangle mosaic


def triangle_mosaic(rng):
    """Square cells cut along a random diagonal; every triangle takes one of five colours."""
    from shapely.geometry import Polygon

    n = rng.choice([8, 10])
    s = W / n
    L, doc = _start()
    cols = [("ground", 3), ("pale", 3), ("soft", 3), ("mid", 2), ("accent", 2), ("ink", 1)]
    for c in INKS:
        L.declare(("tri-" + c, c))
    for i in range(n):
        for j in range(n):
            x0, y0 = i * s, j * s
            a, b, c, d = (x0, y0), (x0 + s, y0), (x0 + s, y0 + s), (x0, y0 + s)
            tris = [(a, b, c), (a, c, d)] if rng.random() < 0.5 else [(a, b, d), (b, c, d)]
            first = None
            for t in tris:
                col = _choice_w(rng, cols)
                if col == first:
                    col = _choice_w(rng, cols)
                first = col
                if col != "ground":
                    L.add("tri-" + col, col, _bleed(Polygon(t)))
    return _finish(L, doc, {"cells": n})


# ------------------------------------------------------------------ scallops


def scallops(rng):
    """Fish-scale scallops: rows of discs, each row lying over the row above, with one or
    two inner arcs and a dot."""
    from shapely import affinity
    from shapely.geometry import Point
    from shapely.ops import unary_union

    n = rng.choice([4, 6, 8])
    R = W / (2 * n)
    m = 2 * n
    rings = rng.choice([1, 2])
    scheme = rng.choice(["rows", "pairs"])
    L, doc = _start()
    # the colour cycle divides the column count, so the colours meet again across the wrap
    body_cols = ["pale", "soft", "mid"][: 3 if n % 3 == 0 else 2]
    for c in INKS:
        L.declare(("scales-" + c, c))
    for c in INKS:
        L.declare(("arcs-" + c, c))
    for c in INKS:
        L.declare(("dots-" + c, c))

    def row(j, extra):
        y = j * R
        off = R if j % 2 else 0.0
        return [(i, i * 2 * R + off, y) for i in range(-extra, n + extra)]

    # each row lies over the one above; the covering row reaches two discs further out than
    # the drawn row, so the discs past the edges (folded back by the wrap) are cut as well
    discs = {}
    for j in range(m + 1):
        discs[j] = unary_union([Point(x, y).buffer(R, 64) for _, x, y in row(j, 3)])
    for j in range(m):
        over = discs[j + 1]
        if j == m - 1:
            over = affinity.translate(discs[0], 0, H)
        for i, x, y in row(j, 1):
            if scheme == "rows":
                bc = body_cols[j % len(body_cols)]
            else:
                bc = body_cols[(j // 2 + i) % len(body_cols)]
            ac = "ink"
            disc = Point(x, y).buffer(R, 64)
            vis = disc.difference(over)
            L.add("scales-" + bc, bc, _bleed(vis, 1.0))
            for q in range(rings):
                r0 = R * (0.72 - 0.26 * q)
                band = Point(x, y).buffer(r0, 64).difference(Point(x, y).buffer(r0 - R * 0.07, 64))
                L.add("arcs-" + ac, ac, band.difference(over.buffer(R * 0.04)))
            dot = Point(x, y - R * 0.18).buffer(R * 0.1, 24)
            if not dot.intersects(over):
                L.add("dots-" + ac, ac, dot)
    return _finish(L, doc, {"columns": n, "rings": rings, "scheme": scheme})


# ------------------------------------------------------------------ basketweave


def basketweave(rng):
    """Square cells of parallel bars, turned a quarter turn from one cell to the next."""
    from shapely.geometry import box

    n = rng.choice([4, 5, 8])
    k = rng.choice([3, 4])
    s = W / n
    gap = s * rng.uniform(0.04, 0.07)
    L, doc = _start()
    two = rng.random() < 0.5
    for c in ["soft", "mid", "accent"]:
        L.declare(("bars-" + c, c))
    L.declare(("stitch", "ink"))
    for i in range(n):
        for j in range(n):
            x0, y0 = i * s, j * s
            horiz = (i + j) % 2 == 0
            col = "mid" if (not two or horiz) else "soft"
            bw = (s - (k + 1) * gap) / k
            for b in range(k):
                o = gap + b * (bw + gap)
                if horiz:
                    r = box(x0 + gap, y0 + o, x0 + s - gap, y0 + o + bw)
                else:
                    r = box(x0 + o, y0 + gap, x0 + o + bw, y0 + s - gap)
                L.add("bars-" + col, col, r)
                if horiz:
                    st = box(x0 + gap * 2, y0 + o + bw / 2 - gap * 0.18, x0 + s - gap * 2, y0 + o + bw / 2 + gap * 0.18)
                else:
                    st = box(x0 + o + bw / 2 - gap * 0.18, y0 + gap * 2, x0 + o + bw / 2 + gap * 0.18, y0 + s - gap * 2)
                L.add("stitch", "ink", st)
    return _finish(L, doc, {"cells": n, "bars": k})


# ------------------------------------------------------------------ gingham


def gingham(rng):
    """Gingham check: crossing bands in one colour, darker where they cross, with an optional
    fine line through every band (a simple plaid)."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    n = rng.choice([5, 8, 10])
    p = W / n
    f = rng.uniform(0.38, 0.55)
    bw = p * f
    lines = rng.random() < 0.5
    L, doc = _start()
    L.declare(("bands", "soft"), ("crossings", "accent"), ("lines", "ink"))
    big = W * 0.1
    vs = unary_union([box(i * p, -big, i * p + bw, H + big) for i in range(n)])
    hs = unary_union([box(-big, j * p, W + big, j * p + bw) for j in range(n)])
    L.add("bands", "soft", vs.symmetric_difference(hs))
    L.add("crossings", "accent", _bleed(vs.intersection(hs)))
    if lines:
        lw = p * 0.035
        lv = unary_union([box(i * p + bw / 2 - lw / 2, -big, i * p + bw / 2 + lw / 2, H + big) for i in range(n)])
        lh = unary_union([box(-big, j * p + bw / 2 - lw / 2, W + big, j * p + bw / 2 + lw / 2) for j in range(n)])
        L.add("lines", "ink", unary_union([lv, lh]))
    return _finish(L, doc, {"repeats": n, "lines": lines})


# ------------------------------------------------------------------ chevron


def chevron(rng):
    """Zigzag bands across the tile in a repeating run of colours."""
    from shapely.geometry import Polygon

    k = rng.choice([4, 5, 8])
    q = W / k
    a = q * rng.uniform(0.22, 0.42)
    m = rng.choice([8, 10, 16])
    p = H / m
    seq_len = rng.choice([3, 4])
    seq = rng.sample(["ground", "pale", "soft", "mid", "accent", "ink"], seq_len)
    if "ground" not in seq:
        seq[0] = "ground"
    while m % seq_len:
        seq_len -= 1
        seq = seq[:seq_len]
    L, doc = _start()
    for c in INKS:
        L.declare(("bands-" + c, c))

    def zig(x):
        t = (x / q) % 1.0
        return a * (1 - abs(2 * t - 1))

    xs = [i * q / 2 for i in range(-2, 2 * k + 3)]
    for j in range(-1, m + 1):
        col = seq[j % seq_len]
        if col == "ground":
            continue
        top = [(x, zig(x) + j * p) for x in xs]
        bot = [(x, zig(x) + (j + 1) * p) for x in reversed(xs)]
        L.add("bands-" + col, col, _bleed(Polygon(top + bot)))
    return _finish(L, doc, {"zigzags": k, "bands": m})


# ------------------------------------------------------------------ honeycomb


def honeycomb(rng):
    """A honeycomb of hexagon outlines; some cells filled, some with a dot."""
    from shapely import affinity
    from shapely.geometry import Point

    G, _, _, _ = _dc()
    nx = rng.choice([6, 8])
    ny = nx // 2 + (nx // 2) % 2
    cs, r, sy = G.hex_lattice(nx, ny, W, H)
    wall = rng.uniform(0.08, 0.14)
    L, doc = _start()
    L.declare(("fill-soft", "soft"), ("fill-pale", "pale"), ("walls", "mid"), ("dots", "accent"))
    seen = set()
    for x, y, i, j in cs:
        key = (i % nx, j % (2 * ny))
        if key in seen:
            continue
        seen.add(key)
        outer = G.regular_polygon(x, y, r, 6, angle=math.pi / 6)
        inner = G.regular_polygon(x, y, r * (1 - wall), 6, angle=math.pi / 6)
        outer = affinity.scale(outer, 1, sy, origin=(x, y))
        inner = affinity.scale(inner, 1, sy, origin=(x, y))
        L.add("walls", "mid", outer.difference(inner))
        u = rng.random()
        if u < 0.22:
            L.add("fill-soft", "soft", _bleed(inner))
        elif u < 0.4:
            L.add("fill-pale", "pale", _bleed(inner))
        elif u < 0.62:
            L.add("dots", "accent", Point(x, y).buffer(r * 0.22, 32))
    return _finish(L, doc, {"columns": nx})


# ------------------------------------------------------------------ plus grid


def plus_grid(rng):
    """Plus signs on a staggered grid with small dots between them."""
    from shapely.geometry import Point, box
    from shapely.ops import unary_union

    n = rng.choice([5, 8])
    s = W / n
    arm = s * rng.uniform(0.26, 0.36)
    t = arm * rng.uniform(0.32, 0.45)
    L, doc = _start()
    L.declare(("plus-a", "ink"), ("plus-b", "mid"), ("dots", "soft"))
    for j in range(n):
        for i in range(n):
            x = i * s + (s / 2 if j % 2 else 0)
            y = j * s
            plus = unary_union([box(x - arm, y - t / 2, x + arm, y + t / 2), box(x - t / 2, y - arm, x + t / 2, y + arm)])
            if j % 2:
                L.add("plus-b", "mid", plus)
            else:
                L.add("plus-a", "ink", plus)
            L.add("dots", "soft", Point(x + s / 2, y + s / 2).buffer(t * 0.45, 24))
    return _finish(L, doc, {"cells": n})


# ------------------------------------------------------------------ wavy checkerboard


def wavy_checker(rng):
    """A checkerboard bent by sine waves with whole-number frequencies, so it still tiles."""
    from shapely.geometry import Polygon

    n = rng.choice([6, 8, 10])
    s = W / n
    A = s * rng.uniform(0.12, 0.2)
    kx, ky = rng.choice([1, 2]), rng.choice([1, 2])
    phx, phy = rng.random() * TAU, rng.random() * TAU
    three = rng.random() < 0.4
    L, doc = _start()
    L.declare(("checks-a", "mid"), ("checks-b", "soft"))

    def warp(x, y):
        return (x + A * math.sin(TAU * ky * y / H + phy), y + A * math.sin(TAU * kx * x / W + phx))

    step = 16
    for i in range(n):
        for j in range(n):
            if (i + j) % 2:
                continue
            x0, y0 = i * s, j * s
            pts = []
            for e in range(4):
                for u in range(step):
                    f = u / step
                    if e == 0:
                        pts.append((x0 + f * s, y0))
                    elif e == 1:
                        pts.append((x0 + s, y0 + f * s))
                    elif e == 2:
                        pts.append((x0 + s - f * s, y0 + s))
                    else:
                        pts.append((x0, y0 + s - f * s))
            poly = Polygon([warp(x, y) for x, y in pts])
            if three and (i // 1 + j) % 4 == 2:
                L.add("checks-b", "soft", poly)
            else:
                L.add("checks-a", "mid", poly)
    return _finish(L, doc, {"cells": n, "three": three})


# ------------------------------------------------------------------ diagonal stripes


def diagonal_stripes(rng):
    """Stripes at 45 degrees in a repeating run of widths and colours."""
    from shapely.geometry import Polygon

    n = rng.choice([4, 5, 8])
    p = W / n
    parts = rng.choice([3, 4, 5])
    cuts = sorted(rng.uniform(0.08, 0.92) for _ in range(parts - 1))
    edges = [0.0] + cuts + [1.0]
    cols = rng.sample(["pale", "soft", "mid", "accent", "ink"], min(parts - 1, 3))
    seq = ["ground"] + [cols[i % len(cols)] for i in range(parts - 1)]
    L, doc = _start()
    for c in INKS:
        L.declare(("stripes-" + c, c))
    for k in range(-n - 2, 2 * n + 3):
        for e in range(parts):
            col = seq[e]
            if col == "ground":
                continue
            c0, c1 = k * p + edges[e] * p, k * p + edges[e + 1] * p
            # the band c0 <= x + y < c1 across the tile and a margin
            lo, hi = -W * 0.2, W * 1.2
            poly = Polygon([(lo, c0 - lo), (hi, c0 - hi), (hi, c1 - hi), (lo, c1 - lo)])
            L.add("stripes-" + col, col, _bleed(poly))
    return _finish(L, doc, {"repeats": n, "stripes": parts})


# ------------------------------------------------------------------ polka grid


def polka_grid(rng):
    """Classic spots on a staggered grid; every other row a ring or a smaller spot."""
    from shapely.geometry import Point

    n = rng.choice([5, 8, 10])
    s = W / n
    r = s * rng.uniform(0.16, 0.26)
    alt = rng.choice(["ring", "small", "same"])
    L, doc = _start()
    L.declare(("spots", "ink"), ("alt", "mid"))
    for j in range(n):
        for i in range(n):
            x = i * s + (s / 2 if j % 2 else 0)
            y = j * s
            if j % 2 == 0 or alt == "same":
                L.add("spots", "ink", Point(x, y).buffer(r, 48))
            elif alt == "ring":
                c = Point(x, y)
                L.add("alt", "mid", c.buffer(r, 48).difference(c.buffer(r * 0.6, 48)))
            else:
                L.add("alt", "mid", Point(x, y).buffer(r * 0.6, 48))
    return _finish(L, doc, {"cells": n, "alt": alt})


# ------------------------------------------------------------------ memphis shapes


def memphis(rng):
    """Small playful shapes scattered on the torus: triangles, squiggles, rings, zigzags,
    crosses, half discs and dot clusters, each turned at random."""
    from shapely import affinity
    from shapely.geometry import Point, Polygon, box
    from shapely.ops import unary_union

    G, _, _, _ = _dc()
    L, doc = _start()
    cols = ["pale", "soft", "mid", "accent", "ink"]
    weights = [("soft", 3), ("mid", 3), ("accent", 2), ("ink", 2), ("pale", 1)]
    for c in cols:
        L.declare(("shapes-" + c, c))
    scale = rng.uniform(0.85, 1.15)
    placed = G.scatter(rng, W, H, lambda r, x, y: scale * (120 + 110 * r.random()), attempts=9000, gap=1.35)
    kinds = ["triangle", "squiggle", "ring", "zigzag", "cross", "half", "dots", "bar"]
    mix = rng.sample(kinds, rng.choice([4, 5, 6]))
    for x, y, R in placed:
        kind = rng.choice(mix)
        col = _choice_w(rng, weights)
        a = rng.random() * TAU
        w = R * 0.22
        if kind == "triangle":
            tri = G.regular_polygon(0, 0, R, 3)
            g = tri.difference(G.regular_polygon(0, 0, R - w * 1.6, 3)) if rng.random() < 0.5 else tri
        elif kind == "squiggle":
            pts = [(-R + 2 * R * t / 30, R * 0.3 * math.sin(t / 30 * TAU * 1.5)) for t in range(31)]
            g = G.thick(pts, w)
        elif kind == "ring":
            g = Point(0, 0).buffer(R * 0.8, 48).difference(Point(0, 0).buffer(R * 0.8 - w, 48))
        elif kind == "zigzag":
            pts = [(-R + i * R / 2.5, (R * 0.3) * (1 if i % 2 else -1)) for i in range(6)]
            g = G.thick(pts, w, join="mitre")
        elif kind == "cross":
            g = unary_union([box(-R * 0.7, -w / 2, R * 0.7, w / 2), box(-w / 2, -R * 0.7, w / 2, R * 0.7)])
        elif kind == "half":
            g = Point(0, 0).buffer(R * 0.8, 48).intersection(box(-R, 0, R, R))
        elif kind == "dots":
            g = unary_union([Point(dx * R * 0.55, dy * R * 0.55).buffer(w * 0.7, 16) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx + dy) % 2 == 0])
        else:
            g = box(-R * 0.75, -w * 0.6, R * 0.75, w * 0.6)
        g = affinity.rotate(g, a, origin=(0, 0), use_radians=True)
        L.add("shapes-" + col, col, affinity.translate(g, x, y))
    return _finish(L, doc, {"shapes": len(placed), "kinds": mix})


# ------------------------------------------------------------------ stars


def stars(rng):
    """Five-point stars of three sizes, turned at random, with small dots between."""
    from shapely import affinity
    from shapely.geometry import Point, Polygon

    G, _, _, _ = _dc()
    L, doc = _start()
    L.declare(("dots", "soft"), ("stars-mid", "mid"), ("stars-accent", "accent"), ("stars-ink", "ink"))
    inner = rng.uniform(0.38, 0.48)
    placed = G.scatter(rng, W, H, lambda r, x, y: 60 + 170 * r.random() ** 1.5, attempts=12000, gap=1.5)

    def star(R):
        pts = []
        for k in range(10):
            rr = R if k % 2 == 0 else R * inner
            a = -math.pi / 2 + k * math.pi / 5
            pts.append((rr * math.cos(a), rr * math.sin(a)))
        return Polygon(pts).buffer(R * 0.04, join_style=1)

    for x, y, R in placed:
        if R < 95:
            L.add("dots", "soft", Point(x, y).buffer(R * 0.3, 16))
            continue
        col = rng.choice(["mid", "accent", "ink", "ink"])
        g = affinity.rotate(star(R), rng.uniform(-0.5, 0.5), origin=(0, 0), use_radians=True)
        L.add("stars-" + col, col, affinity.translate(g, x, y))
    return _finish(L, doc, {"placed": len(placed)})


# ------------------------------------------------------------------ stepped diamonds


def kilim(rng):
    """Stepped diamonds built from small squares, like a woven kilim. Every square takes the
    colour of its ring: its Manhattan distance to the nearest centre of a staggered lattice
    (centres every s, rows every s / 2), so the rings are diamonds that meet point to point."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    n = rng.choice([4, 5])
    s = W / n
    per = rng.choice([12, 16])
    g = s / per
    run = rng.sample(["ground", "pale", "soft", "mid", "accent", "ink"], rng.choice([3, 4]))
    if "ground" not in run:
        run[-1] = "ground"
    width = rng.choice([1, 2])
    L, doc = _start()
    for c in INKS:
        L.declare(("steps-" + c, c))
    cells = {c: [] for c in INKS}

    def fold(t):
        t = t % s
        return min(t, s - t)

    N = per * n
    for u in range(N):
        for v in range(N):
            x, y = (u + 0.5) * g, (v + 0.5) * g
            d = min(fold(x) + fold(y), fold(x - s / 2) + fold(y - s / 2))
            ring = int(round(d / g - 1) // width) % len(run)
            col = run[ring]
            if col != "ground":
                cells[col].append(box(u * g, v * g, (u + 1) * g, (v + 1) * g))
    for c, sq in cells.items():
        if sq:
            L.add("steps-" + c, c, _bleed(unary_union(sq), 0.5))
    return _finish(L, doc, {"cells": n, "run": run})


# ------------------------------------------------------------------ argyle


def argyle(rng):
    """Argyle: a diamond check (rows of diamonds that meet at their points) in two colours,
    with thin crossing lines through the diamond centres."""
    from shapely.geometry import Polygon

    G, _, _, _ = _dc()
    n = rng.choice([4, 5, 8])
    s = W / n
    rows = rng.choice([n, max(2, round(n * 0.6))])
    h = H / rows
    L, doc = _start()
    L.declare(("diamonds-a", "soft"), ("diamonds-b", "mid"), ("lines", "ink"))
    for j in range(-1, 2 * rows + 2):
        for i in range(-1, n + 2):
            cx, cy = i * s + (s / 2 if j % 2 else 0.0), j * h / 2
            d = Polygon([(cx, cy - h / 2), (cx + s / 2, cy), (cx, cy + h / 2), (cx - s / 2, cy)])
            if j % 2 == 0:
                L.add("diamonds-a", "soft", _bleed(d))
            elif (i + j // 2) % 2 == 0:
                L.add("diamonds-b", "mid", _bleed(d))
    lw = s * 0.022
    dash = rng.random() < 0.6
    for k in range(n):
        x0 = k * s
        for sign in (1, -1):
            pts = [(x0 + sign * t * s, t * h) for t in (-1, rows + 1)]
            if dash:
                for seg in G.dashes(G.resample(pts, 25), s * 0.11, s * 0.07):
                    if len(seg) >= 2:
                        L.add("lines", "ink", G.thick(seg, lw, cap="flat"))
            else:
                L.add("lines", "ink", G.thick(pts, lw, cap="flat"))
    return _finish(L, doc, {"cells": n, "rows": rows, "dashed": dash})


GENERATORS = {
    "GEO-bauhaus": bauhaus_tiles,
    "GEO-mosaic": triangle_mosaic,
    "GEO-scallops": scallops,
    "GEO-basket": basketweave,
    "GEO-gingham": gingham,
    "GEO-chevron": chevron,
    "GEO-honeycomb": honeycomb,
    "GEO-plus": plus_grid,
    "GEO-wavycheck": wavy_checker,
    "GEO-diagonal": diagonal_stripes,
    "GEO-polka": polka_grid,
    "GEO-memphis": memphis,
    "GEO-stars": stars,
    "GEO-kilim": kilim,
    "GEO-argyle": argyle,
}
