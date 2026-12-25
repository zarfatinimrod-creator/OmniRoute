"""QG Quiet Geometry: seamless geometric patterns, 4000 x 4000, muted clay, sage, ink, cream.

Every pattern is built as an infinite periodic construction (its period divides the artboard
exactly) and cut at the artboard edge, so the file is one seamless tile."""
import math

from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Polygon, box
from shapely.ops import polygonize, unary_union

from .. import geom as G
from ..palettes import QG as P
from ..registry import Art, design
from ..svg import Doc

W = H = 4000
SIZE = (W, H)
FRAME = box(0, 0, W, H)
BIG = box(-W * 0.25, -H * 0.25, W * 1.25, H * 1.25)


def cut(g):
    return g.intersection(FRAME)


class TileDoc:
    """Collects the periodic geometry of one pattern. finish() cuts every layer at the artboard
    (one exact tile), then moves the tile edges to where the fewest outlines run along them:
    the tile is shifted with wrap-around, which keeps a seamless tile seamless."""

    def __init__(self, width, height):
        self.doc = Doc(width, height)
        self.items = []

    def background(self, fill):
        self.doc.background(fill)
        return self

    def group(self, gid):
        return _Layer(self, gid)

    def finish(self):
        tiles = [(gid, cut(g), colour) for gid, g, colour in self.items]
        dx, dy = G.quiet_shift_torus([g for _, g, _ in tiles], W, H)
        for gid, g, colour in tiles:
            self.doc.group(gid).fill(G.wrap(affinity.translate(g, dx, dy), W, H), colour)
        return self.doc


class _Layer:
    def __init__(self, tile, gid):
        self.tile, self.gid = tile, gid

    def fill(self, g, colour):
        self.tile.items.append((self.gid, g, colour))
        return self


def shift_of(rng, period_x, period_y=None):
    """A random phase: moving a periodic pattern by any amount keeps it seamless."""
    period_y = period_x if period_y is None else period_y
    return rng.random() * period_x, rng.random() * period_y


# ------------------------------------------------------------------ QG01


@design("QG01", "triaxial-weave", "pattern", SIZE, 8)
def triaxial_weave(rng):
    nx, my = 7, 4
    q = W / nx
    p = H / (2 * my)
    sx, sy = shift_of(rng, q, 2 * p)
    perp = p
    w = perp * rng.uniform(0.2, 0.24)
    gap = w * 0.16
    k = q / (2 * p)
    span = W * 1.6

    def strip(p0, d):
        ux, uy = d
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        a = (p0[0] - ux * span, p0[1] - uy * span)
        b = (p0[0] + ux * span, p0[1] + uy * span)
        return LineString([a, b]).buffer(w / 2, cap_style=2)

    fam = {"a": [], "b": [], "c": []}
    for j in range(-3, 2 * my + 4):
        fam["a"].append(strip((0, (j + 0.5) * p + sy), (1, 0)))
    for i in range(-nx - 6, 2 * nx + 7):
        fam["b"].append(strip((i * q + sx, sy), (k, 1)))
        fam["c"].append(strip((i * q + sx, sy), (-k, 1)))
    U = {f: unary_union(v).intersection(BIG) for f, v in fam.items()}
    over = {"a": "c", "b": "a", "c": "b"}  # family -> the family that lies over it
    schemes = [
        ("clay", "deep sage", "ink", "cream"),
        ("clay", "sage", "ink", "cream"),
        ("blush clay", "deep sage", "ink", "cream"),
    ]
    ca, cb, cc, bg = schemes[rng.randrange(len(schemes))]
    cols = {"a": ca, "b": cb, "c": cc}
    doc = TileDoc(W, H).background(P[bg])
    stripe_w = w * rng.uniform(0.1, 0.13)
    stitches = []
    for f in "abc":
        vis = U[f].difference(U[over[f]].buffer(gap, cap_style=2, join_style=2))
        g = doc.group("ribbons-" + cols[f].replace(" ", "-"))
        g.fill(vis, P[cols[f]])
        # centre stitch line of each ribbon, cut where the ribbon passes under
        stitch = unary_union([
            LineString(_axis(s)).buffer(stripe_w / 2, cap_style=2) for s in fam[f]
        ]).intersection(vis.buffer(-gap * 0.6, join_style=2))
        stitches.append(stitch)
    doc.group("stitches").fill(unary_union(stitches), P[bg])
    return Art(doc.finish())


def _axis(rect):
    """Long axis of a buffered straight strip."""
    c = list(rect.exterior.coords)[:4]
    pairs = [(c[0], c[1]), (c[1], c[2]), (c[2], c[3]), (c[3], c[0])]
    pairs.sort(key=lambda e: -math.dist(*e))
    (a, b), (cc, d) = pairs[0], pairs[1]
    return [((a[0] + d[0]) / 2, (a[1] + d[1]) / 2), ((b[0] + cc[0]) / 2, (b[1] + cc[1]) / 2)]


# ------------------------------------------------------------------ QG02


@design("QG02", "pentagon-tiling", "pattern", SIZE, 8)
def pentagon_tiling(rng):
    n = 10
    u = W / n
    t = rng.uniform(0.48, 0.6)
    sx, sy = shift_of(rng, 2 * u)
    edges = []
    for i in range(-4, n + 4):
        for j in range(-4, n + 4):
            x0, y0 = i * u + sx, j * u + sy
            if (i + j) % 2 == 0:
                a = (x0 + u * (0.5 - t / 2), y0 + u / 2)
                b = (x0 + u * (0.5 + t / 2), y0 + u / 2)
                edges += [(a, b), (a, (x0, y0)), (a, (x0, y0 + u)), (b, (x0 + u, y0)), (b, (x0 + u, y0 + u))]
            else:
                a = (x0 + u / 2, y0 + u * (0.5 - t / 2))
                b = (x0 + u / 2, y0 + u * (0.5 + t / 2))
                edges += [(a, b), (a, (x0, y0)), (a, (x0 + u, y0)), (b, (x0, y0 + u)), (b, (x0 + u, y0 + u))]
    rnd = lambda pt: (round(pt[0], 6), round(pt[1], 6))
    uniq = {tuple(sorted((rnd(a), rnd(b)))) for a, b in edges}
    lines = [LineString(e) for e in uniq]
    faces = list(polygonize(lines))
    bg_name = "cream"
    doc = TileDoc(W, H).background(P[bg_name])
    tone = {True: "oat", False: "blush clay"} if rng.random() < 0.5 else {True: "oat", False: "sage"}
    edge_w = u * 0.05
    inset = u * 0.1
    fills = {True: [], False: []}
    insets = []
    for f in faces:
        if f.area < u * u * 0.3 or not f.intersects(FRAME):
            continue
        coords = list(f.exterior.coords)[:-1]
        longest = None
        # the short bar edge decides the orientation family
        sides = [(coords[i], coords[(i + 1) % len(coords)]) for i in range(len(coords))]
        horizontal = any(abs(a[1] - b[1]) < 1e-6 for a, b in sides)
        shrunk = f.buffer(-edge_w / 2, join_style=2)
        fills[horizontal].append(shrunk)
        ins = f.buffer(-inset, join_style=2)
        if not ins.is_empty:
            insets.append(ins.exterior)
    for key in (True, False):
        doc.group("tiles-" + tone[key].replace(" ", "-")).fill(unary_union(fills[key]), P[tone[key]])
    inner = unary_union([LineString(r.coords).buffer(u * 0.016) for r in insets])
    doc.group("inset-lines").fill(inner, P["clay"] if tone[False] != "blush clay" else P["deep sage"])
    dots = unary_union([G.circle(i * u + sx, j * u + sy, u * 0.045) for i in range(-3, n + 3) for j in range(-3, n + 3)])
    doc.group("nodes").fill(dots, P["ink"])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG03


@design("QG03", "arc-tile-paths", "pattern", SIZE, 8)
def arc_tile_paths(rng):
    n = rng.choice([10, 16])
    s = W / n
    band = s * rng.uniform(0.26, 0.32)
    line = band * 0.22
    schemes = [("cream", "clay", "ink"), ("oat", "deep sage", "cream"), ("cream", "ink", "blush clay")]
    bg, bc, lc = schemes[rng.randrange(len(schemes))]
    doc = TileDoc(W, H).background(P[bg])
    bands, lines = [], []
    for i in range(n):
        for j in range(n):
            x0, y0 = i * s, j * s
            o = rng.random() < 0.5
            centres = [(x0, y0, 0), (x0 + s, y0 + s, 2)] if o else [(x0 + s, y0, 1), (x0, y0 + s, 3)]
            for cx, cy, quad in centres:
                a0 = quad * math.pi / 2
                arcpts = G.arc(cx, cy, s / 2, a0, a0 + math.pi / 2, 40)
                bands.append(G.thick(arcpts, band, cap="flat"))
                lines.append(G.thick(arcpts, line, cap="flat"))
    # arcs leave a tile exactly at an edge midpoint, so cutting at the tile works
    doc.group("paths").fill(unary_union(bands), P[bc])
    doc.group("path-lines").fill(unary_union(lines), P[lc])
    dots = unary_union([G.circle(i * s, j * s, s * 0.07) for i in range(n + 1) for j in range(n + 1)])
    doc.group("corner-dots").fill(dots, P[bc])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG04


@design("QG04", "stacked-cubes", "pattern", SIZE, 8)
def stacked_cubes(rng):
    nx, my = rng.choice([(7, 4), (14, 8)])
    cs, r, syf = G.hex_lattice(nx, my, W, H)
    grout = r * 0.07
    schemes = [("oat", "clay", "ink"), ("cream", "sage", "deep sage"), ("blush clay", "clay", "ink")]
    top, left, right = schemes[rng.randrange(len(schemes))]
    sx, sy = shift_of(rng, W / nx, H / my)
    doc = TileDoc(W, H).background(P["cream"] if top != "cream" else P["oat"])
    faces = {"top": [], "left": [], "right": []}
    detail = []
    for x, y, i, j in cs:
        x += sx
        y += sy
        v = {}
        for deg in (-90, -30, 30, 90, 150, 210):
            a = math.radians(deg)
            v[deg] = (x + r * math.cos(a), y + r * math.sin(a) * syf)
        c = (x, y)
        faces["top"].append(Polygon([c, v[210], v[-90], v[-30]]))
        faces["left"].append(Polygon([c, v[210], v[150], v[90]]))
        faces["right"].append(Polygon([c, v[-30], v[30], v[90]]))
        # a small inset square on the top face gives the cubes a lid
        lid = Polygon([c, v[210], v[-90], v[-30]])
        detail.append(affinity.scale(lid, 0.56, 0.56, origin=lid.centroid))
    for name, colour in (("top", top), ("left", left), ("right", right)):
        geo = unary_union([f.buffer(-grout / 2, join_style=2) for f in faces[name]])
        doc.group("faces-" + name).fill(geo, P[colour])
    lid_col = "cream" if top != "cream" else "oat"
    doc.group("lids").fill(unary_union([d.exterior.buffer(r * 0.016, join_style=2) for d in detail]), P[lid_col])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG05


@design("QG05", "octagon-rings", "pattern", SIZE, 8)
def octagon_rings(rng):
    n = rng.choice([8, 10])
    s = W / n
    a = s / (1 + math.sqrt(2))
    grout = s * 0.035
    sx, sy = shift_of(rng, s)
    doc = TileDoc(W, H).background(P["cream"])
    octs, diams, rings, dots, ddots = [], [], [], [], []
    for i in range(-1, n + 2):
        for j in range(-1, n + 2):
            cx, cy = i * s + s / 2 + sx, j * s + s / 2 + sy
            h, k = s / 2, a / 2
            octs.append(Polygon([(cx + h, cy - k), (cx + h, cy + k), (cx + k, cy + h), (cx - k, cy + h),
                                 (cx - h, cy + k), (cx - h, cy - k), (cx - k, cy - h), (cx + k, cy - h)]))
            rings.append(G.ring(cx, cy, s * 0.3, s * 0.035))
            rings.append(G.ring(cx, cy, s * 0.2, s * 0.02))
            dots.append(G.circle(cx, cy, s * 0.07))
            dx, dy = i * s + sx, j * s + sy
            d = a / math.sqrt(2)
            diams.append(Polygon([(dx, dy - d), (dx + d, dy), (dx, dy + d), (dx - d, dy)]))
            ddots.append(G.circle(dx, dy, s * 0.04))
    oc, dc = ("sage", "clay") if rng.random() < 0.5 else ("deep sage", "blush clay")
    doc.group("octagons").fill(unary_union([o.buffer(-grout / 2, join_style=2) for o in octs]), P[oc])
    doc.group("squares").fill(unary_union([d.buffer(-grout / 2, join_style=2) for d in diams]), P[dc])
    doc.group("rings").fill(unary_union(rings), P["cream"])
    doc.group("centres").fill(unary_union(dots), P["ink"])
    doc.group("square-dots").fill(unary_union(ddots), P["cream"])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG06


@design("QG06", "overlapping-rings", "pattern", SIZE, 8)
def overlapping_rings(rng):
    n = rng.choice([8, 10])
    s = W / n
    R = s * rng.uniform(0.62, 0.68)
    lw = s * 0.03
    sx, sy = shift_of(rng, s)
    discs = []
    for i in range(-2, n + 3):
        for j in range(-2, n + 3):
            discs.append(G.circle(i * s + sx, j * s + sy, R, 240))
    discs = [d for d in discs if d.intersects(BIG)]
    # coverage: lens = covered twice, cushion = covered once
    lens = []
    for i in range(-2, n + 2):
        for j in range(-2, n + 2):
            c = G.circle(i * s + sx, j * s + sy, R, 240)
            for di, dj in ((1, 0), (0, 1)):
                lens.append(c.intersection(G.circle((i + di) * s + sx, (j + dj) * s + sy, R, 240)))
    lens_u = unary_union(lens)
    all_u = unary_union(discs)
    cushion = all_u.difference(lens_u)
    schemes = [("cream", "clay", "sage", "ink"), ("oat", "deep sage", "blush clay", "ink"), ("cream", "sage", "oat", "clay")]
    bg, cc, lc, ink = schemes[rng.randrange(len(schemes))]
    doc = TileDoc(W, H).background(P[bg])
    doc.group("cushions").fill(cushion, P[cc])
    doc.group("lenses").fill(lens_u, P[lc])
    outlines = unary_union([d.exterior.buffer(lw / 2) for d in discs])
    doc.group("ring-lines").fill(outlines, P[ink])
    centres = unary_union([G.circle(i * s + s / 2 + sx, j * s + s / 2 + sy, s * 0.05) for i in range(-1, n + 1) for j in range(-1, n + 1)])
    doc.group("gap-dots").fill(centres, P[ink])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG07


@design("QG07", "whirling-squares", "pattern", SIZE, 8)
def whirling_squares(rng):
    n = rng.choice([5, 8])
    s = W / n
    f = rng.uniform(0.15, 0.18)
    levels = 9
    lw = s * 0.011
    doc = Doc(W, H).background(P["cream"])
    lines, bands, cores = [], [], []
    for i in range(n):
        for j in range(n):
            x0, y0 = i * s, j * s
            m = s * 0.04
            sq = [(x0 + m, y0 + m), (x0 + s - m, y0 + m), (x0 + s - m, y0 + s - m), (x0 + m, y0 + s - m)]
            ff = f if (i + j) % 2 == 0 else 1 - f
            prev = sq
            for lev in range(levels):
                lines.append(LineString(prev + [prev[0]]).buffer(lw * (1.6 if lev == 0 else 1.0), join_style=2))
                nxt = [(prev[k][0] + (prev[(k + 1) % 4][0] - prev[k][0]) * ff,
                        prev[k][1] + (prev[(k + 1) % 4][1] - prev[k][1]) * ff) for k in range(4)]
                if lev % 2 == 0:
                    bands.append(Polygon(prev).difference(Polygon(nxt)))
                prev = nxt
            cores.append(Polygon(prev))
    bc, cc = ("oat", "clay") if rng.random() < 0.5 else ("oat", "blush clay")
    doc.group("bands").fill(unary_union(bands), P[bc])
    doc.group("cores").fill(unary_union(cores), P[cc])
    doc.group("lines").fill(unary_union(lines), P["deep sage"])
    return Art(doc)


# ------------------------------------------------------------------ QG08


@design("QG08", "nested-arches", "pattern", SIZE, 8)
def nested_arches(rng):
    n = rng.choice([8, 10])
    aw = W / n
    R = aw / 2
    leg = R * rng.uniform(0.5, 0.8)
    rows = n
    rh = H / rows
    seq = ["clay", "cream", "deep sage", "oat", "ink"]
    if rng.random() < 0.5:
        seq = ["deep sage", "cream", "clay", "oat", "ink"]
    radii = [R * f for f in (1.0, 0.8, 0.62, 0.44, 0.26)]
    doc = TileDoc(W, H).background(P["oat"])
    shapes = {c: [] for c in set(seq)}
    for row in range(-1, rows + 1):
        base = (row + 1) * rh
        off = (row % 2) * aw / 2
        for i in range(-1, n + 2):
            cx = i * aw + off + aw / 2
            top = base - leg
            for k, r in enumerate(radii):
                arch = Polygon(G.arc(cx, top, r, math.pi, 2 * math.pi, 60) + [(cx + r, base), (cx - r, base)])
                inner = None
                if k + 1 < len(radii):
                    r2 = radii[k + 1]
                    inner = Polygon(G.arc(cx, top, r2, math.pi, 2 * math.pi, 60) + [(cx + r2, base), (cx - r2, base)])
                shape = arch.difference(inner) if inner is not None else arch
                shapes[seq[k]].append(shape)
    for colour in seq:
        g = unary_union(shapes[colour])
        doc.group("arch-" + colour.replace(" ", "-")).fill(g, P[colour])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG09


@design("QG09", "trellis-diamonds", "pattern", SIZE, 8)
def trellis_diamonds(rng):
    nx = rng.choice([8, 10])
    ny = nx - 3 if nx == 8 else 6
    a, b = W / nx, H / ny
    gap = a * 0.05
    slat = a * 0.03
    sx, sy = shift_of(rng, a, b)
    doc = TileDoc(W, H).background(P["cream"] if rng.random() < 0.6 else P["oat"])
    slats, nodes, rings, flowers = [], [], [], []
    for k in range(-nx - ny - 2, nx + ny + 3):
        # x/a + y/b = k  and  x/a - y/b = k
        for sign in (1, -1):
            p0 = (k * a + sx, sy)
            d = (a, -sign * b)
            n = math.hypot(*d)
            ux, uy = d[0] / n, d[1] / n
            nx_, ny_ = -uy, ux
            for off in (-gap, gap):
                pa = (p0[0] - ux * W * 2 + nx_ * off, p0[1] - uy * W * 2 + ny_ * off)
                pb = (p0[0] + ux * W * 2 + nx_ * off, p0[1] + uy * W * 2 + ny_ * off)
                slats.append(LineString([pa, pb]).buffer(slat / 2, cap_style=2))
    for i in range(-1, 2 * nx + 2):
        for j in range(-1, 2 * ny + 2):
            if (i + j) % 2:
                continue
            x, y = i * a / 2 + sx, j * b / 2 + sy
            rings.append(G.circle(x, y, a * 0.12))
            nodes.append(G.circle(x, y, a * 0.08))
            fx, fy = x + a / 2, y
            petals = [G.ellipse(fx + math.cos(t) * a * 0.06, fy + math.sin(t) * a * 0.06 * b / a, a * 0.05, a * 0.035, t)
                      for t in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
            flowers.append(unary_union(petals))
    slat_u = unary_union(slats).intersection(BIG).difference(unary_union(rings))
    doc.group("slats").fill(slat_u, P["deep sage"])
    doc.group("nodes").fill(unary_union(nodes), P["clay"])
    doc.group("flowers").fill(unary_union(flowers), P["blush clay"])
    return Art(doc.finish())


# ------------------------------------------------------------------ QG10


@design("QG10", "zigzag-bands", "pattern", SIZE, 8)
def zigzag_bands(rng):
    teeth = rng.choice([16, 20])
    period = W / teeth
    amp = period * rng.uniform(0.3, 0.4)
    units = [1, 1, 2, 3, 1, 4, 1, 2, 3, 1, 2, 1]
    rng.shuffle(units)
    unit = (H / 2) / sum(units)
    palette = ["clay", "deep sage", "oat", "ink", "blush clay", "sage"]
    doc = TileDoc(W, H).background(P["cream"])

    def zig(y0):
        pts = []
        for k in range(-1, teeth + 2):
            pts.append((k * period, y0))
            pts.append((k * period + period / 2, y0 + amp))
        return pts

    bands = []
    y = -H / 2
    prev = None
    styles = []
    for idx, u in enumerate(units):
        if u == 1 and idx % 2 == 0:
            style = "cream"
        elif u == 1:
            style = "dots"
        else:
            choices = [c for c in palette if c != prev]
            style = choices[rng.randrange(len(choices))]
            prev = style
        styles.append((u, style))
    shapes, dots = {}, []
    for rep in range(3):
        for u, style in styles:
            top, bot = y, y + u * unit
            y = bot
            if style == "cream":
                continue
            if style == "dots":
                mid = (top + bot) / 2
                r = unit * 0.32
                for k in range(-1, 2 * teeth + 2):
                    x = k * period / 2
                    yy = mid + (amp if k % 2 else 0)
                    dots.append(G.circle(x, yy, r))
                continue
            poly = Polygon(zig(top) + zig(bot)[::-1])
            shapes.setdefault(style, []).append(poly)
    for colour in palette:
        if colour in shapes:
            doc.group("band-" + colour.replace(" ", "-")).fill(unary_union(shapes[colour]), P[colour])
    doc.group("dot-rows").fill(unary_union(dots), P["ink"])
    return Art(doc.finish())
