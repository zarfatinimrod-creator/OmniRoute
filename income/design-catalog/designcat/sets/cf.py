"""CF Contour Fields, 4800 x 3200, navy, teal, sand, coral: eight seamless pattern tiles and
two scenes.

Adobe Stock takes generative-AI vectors only as editable scenes and subjects, simple icons on
transparent backgrounds, or patterns that tile seamlessly (spec section 2.1). So every
abstract field here is built as one tile of a periodic construction: a field that repeats
every 4800 x 3200 (periodic sums of bumps, integer-frequency waves, distances measured on the
torus), lattices whose period divides the tile, or motifs placed on the torus. CF03 (a sun
setting over layered sea waves, with a shore) and CF08 (paper-cut hills with a sun) are
landscapes, cut at the artboard."""
import math

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Polygon, box
from shapely.ops import polygonize, unary_union

from .. import geom as G
from ..palettes import CF as P
from ..registry import Art, design
from ..svg import Doc

W, H = 4800, 3200
SIZE = (W, H)
FRAME = box(0, 0, W, H)
TAU = math.tau


def cut(g):
    return g.intersection(FRAME).simplify(0.05)


# ------------------------------------------------------------------ tiling helpers


def torus_bumps(rng, n, smin, smax):
    """n Gaussian bumps (x, y, amplitude, sigma) with centres on the tile."""
    return [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(-1, 1), rng.uniform(smin, smax)) for _ in range(n)]


def _wrapped_gauss(t, c, s, period, copies=3):
    """A Gaussian of width s repeated every `period` (the copies past +-3 periods add
    nothing measurable)."""
    t = np.asarray(t, dtype=float)
    out = np.zeros_like(t)
    for k in range(-copies, copies + 1):
        out += np.exp(-((t - c - k * period) ** 2) / (2 * s * s))
    return out


def bump_value(bs, X, Y):
    """The sum of the bumps, each repeated every W x H, at points X, Y (broadcasting arrays).
    A Gaussian splits into an x part and a y part, so the periodic sum is one product."""
    v = 0.0
    for bx, by, a, s in bs:
        v = v + a * _wrapped_gauss(X, bx, s, W) * _wrapped_gauss(Y, by, s, H)
    return v


def periodic_grid(fn, step, pad):
    """Sample fn(xs, ys) -> 2-D array over one tile on a grid of `step` px (step divides W
    and H), then repeat it `pad` cells past every edge. The padded grid holds exactly the
    same numbers at x and x + W, so contours traced on it repeat exactly."""
    if W % step or H % step:
        raise ValueError("grid step must divide the tile")
    xs0 = np.arange(0, W, step, dtype=float)
    ys0 = np.arange(0, H, step, dtype=float)
    v = np.pad(fn(xs0, ys0), pad, mode="wrap")
    xs = np.arange(-pad, len(xs0) + pad, dtype=float) * step
    ys = np.arange(-pad, len(ys0) + pad, dtype=float) * step
    return xs, ys, v


def write_cover(doc, layers, reach):
    """Layers of a periodic construction drawn past the artboard by more than `reach` on
    every side: moved (by at most reach) to where the fewest outlines run along the tile
    edges, then cut at the artboard. The result is one exact tile."""
    sx, sy = G.quiet_shift_cover([g for _, g, _ in layers], W, H, reach=reach)
    for gid, g, colour in layers:
        doc.group(gid).fill(affinity.translate(g, sx, sy).intersection(FRAME).simplify(0.05), P[colour])
    return doc


def write_torus(doc, layers):
    """Layers of motifs placed on the torus (any extent): folded into one tile, moved to
    where the fewest outlines run along the tile edges, folded again."""
    folded = [(gid, G.wrap(g, W, H), colour) for gid, g, colour in layers]
    dx, dy = G.quiet_shift_torus([g for _, g, _ in folded], W, H)
    for gid, g, colour in folded:
        doc.group(gid).fill(G.wrap(affinity.translate(g, dx, dy), W, H).simplify(0.05), P[colour])
    return doc


def level_regions(xs, ys, v, fn):
    """The region where a periodic field is above zero, as polygons over the padded grid:
    the zero contours (closed by a negative border ring), smoothed, cut into faces, and
    each face kept when the exact field fn(x, y) is positive at a point inside it."""
    v = v.copy()
    v[0, :] = v[-1, :] = v[:, 0] = v[:, -1] = -1.0
    rings = []
    for line in G.marching_squares(v, xs, ys, 0.0):
        if len(line) > 4 and line[0] == line[-1]:
            pts = G.chaikin(line[:-1], 2, closed=True)
            rings.append(LineString(pts + [pts[0]]))
    keep = []
    for face in polygonize(unary_union(rings)):
        p = face.representative_point()
        if fn(np.array([p.x]), np.array([p.y]))[0] > 0:
            keep.append(face)
    return unary_union(keep)


def copies9(g):
    """g and its eight neighbouring repeats, so a motif near the tile covers the padding."""
    return unary_union([affinity.translate(g, kx * W, ky * H) for kx in (-1, 0, 1) for ky in (-1, 0, 1)])


# ------------------------------------------------------------------ CF01


@design("CF01", "topographic-lines", "pattern", SIZE, 8)
def topographic_lines(rng):
    step, pad = 16, 10
    bs = torus_bumps(rng, 14, 350, 1000)
    tf = G.TrigField(rng, W, H, terms=5, fmin=1, fmax=2, periodic=True)
    xs, ys, v = periodic_grid(lambda a, b: bump_value(bs, a[None, :], b[:, None]) + 0.25 * tf.grid(a, b), step, pad)
    core = v[pad:-pad, pad:-pad]
    lo, hi = np.percentile(core, 1), np.percentile(core, 99)
    nlev = rng.choice([30, 34, 38])
    thin, index = [], []
    for k in range(1, nlev):
        lev = lo + (hi - lo) * k / nlev
        for line in G.marching_squares(v, xs, ys, lev):
            if len(line) < 4:
                continue
            closed = line[0] == line[-1]
            pts = G.chaikin(line, 2, closed=closed)
            (index if k % 5 == 0 else thin).append(pts)
    doc = Doc(W, H).background(P["navy"])
    layers = [("contours", G.thick_many(thin, 7), "pale teal"),
              ("index-contours", G.thick_many(index, 15), "sand")]
    return Art(write_cover(doc, layers, reach=pad * step / 2))


# ------------------------------------------------------------------ CF02


@design("CF02", "flow-streamlines", "pattern", SIZE, 8)
def flow_streamlines(rng):
    """Evenly spaced streamlines of a periodic direction field, traced on the torus: a line
    that leaves one edge comes back on the opposite edge, and the spacing test measures
    distance around the torus, so no line crowds its own repeat."""
    tf = G.TrigField(rng, W, H, terms=6, fmin=1, fmax=2, periodic=True)
    base = rng.random() * TAU

    def angle(x, y):
        return base + math.pi * 1.1 * tf(x, y)

    dsep, dtest, step = 58, 25, 7.0
    cell = 25.0
    ncx, ncy = int(W // cell), int(H // cell)
    near_own = 12  # points of the line being traced that lie this many steps back are skipped
    grid = {}

    def key(x, y):
        return (int((x % W) // cell) % ncx, int((y % H) // cell) % ncy)

    def clear(store, x, y, d, idx=None):
        x, y = x % W, y % H
        gx, gy = int(x // cell), int(y // cell)
        r = int(math.ceil(d / cell))
        for ix in range(gx - r, gx + r + 1):
            for iy in range(gy - r, gy + r + 1):
                for (px, py, pidx) in store.get((ix % ncx, iy % ncy), ()):
                    if idx is not None and abs(pidx - idx) < near_own:
                        continue
                    dx = abs(px - x)
                    dy = abs(py - y)
                    dx, dy = min(dx, W - dx), min(dy, H - dy)
                    if dx * dx + dy * dy < d * d:
                        return False
        return True

    def trace(x0, y0):
        local = {}
        local.setdefault(key(x0, y0), []).append((x0 % W, y0 % H, 0))
        pts = [(x0, y0)]
        for direction in (1, -1):
            x, y = x0, y0
            seg = []
            for n in range(1, 900):
                a = angle(x, y)
                nx, ny = x + direction * step * math.cos(a), y + direction * step * math.sin(a)
                if abs(nx - x0) > 0.95 * W or abs(ny - y0) > 0.95 * H:
                    break
                idx = direction * n
                if not clear(grid, nx, ny, dtest) or not clear(local, nx, ny, dtest, idx):
                    break
                local.setdefault(key(nx, ny), []).append((nx % W, ny % H, idx))
                seg.append((nx, ny))
                x, y = nx, ny
            pts = (seg[::-1] + pts) if direction == -1 else (pts + seg)
        return pts

    lines = []
    queue = [(rng.uniform(0, W), rng.uniform(0, H)) for _ in range(30)]
    while queue:
        x, y = queue.pop(0)
        x, y = x % W, y % H
        if not clear(grid, x, y, dsep * 0.98):
            continue
        pts = trace(x, y)
        if len(pts) < 12:
            continue
        for (px, py) in pts:
            grid.setdefault(key(px, py), []).append((px % W, py % H, 0))
        lines.append(pts)
        for i in range(0, len(pts) - 1, 6):
            (ax, ay), (bx, by) = pts[i], pts[i + 1]
            a = math.atan2(by - ay, bx - ax)
            for side in (1, -1):
                queue.append((ax - math.sin(a) * dsep * side, ay + math.cos(a) * dsep * side))
        if len(lines) > 2500:
            break
    accent, normal, light = [], [], []
    for l in lines:
        pick = rng.random()
        (accent if pick < 0.08 else light if pick < 0.3 else normal).append(G.resample(l, 10))
    doc = Doc(W, H).background(P["deep navy"])
    layers = [("streamlines", G.thick_many(normal, 9), "teal"),
              ("light-streamlines", G.thick_many(light, 9), "pale teal"),
              ("accent-streamlines", G.thick_many(accent, 11), "coral")]
    return Art(write_torus(doc, layers), notes={"lines": len(lines)})


# ------------------------------------------------------------------ CF03


@design("CF03", "layered-wave-bands", "scene", SIZE, 8)
def layered_wave_bands(rng):
    """A seascape: a sun setting on a straight horizon, its reflection on the far water,
    rows of waves that grow taller and slower toward the viewer, and a sandy shore with a
    line of foam in the foreground."""
    doc = Doc(W, H).background(P["light sand"])
    horizon = H * rng.uniform(0.42, 0.47)
    sun_x, sun_r = W * rng.uniform(0.58, 0.72), rng.uniform(380, 460)
    sun_y = horizon - sun_r * rng.uniform(0.25, 0.45)
    sky = box(-10, -10, W + 10, horizon)
    doc.group("sun").fill(cut(G.circle(sun_x, sun_y, sun_r).intersection(sky)), P["coral"])
    xs = np.linspace(-10, W + 10, 400)
    tones = ["pale teal", "teal", "deep teal", "navy"]
    n = len(tones)
    shore_y = H * 0.84
    rows = []
    for k in range(n):
        # the far sea starts at the horizon; each nearer row starts lower and swells more
        base = horizon if k == 0 else horizon + (shore_y - horizon) * ((k + 0.7) / (n + 0.7)) ** 1.3
        amp = 0 if k == 0 else 18 + 34 * k
        terms = [(rng.uniform(2.5, 4.5) * (1.6 - 0.25 * k), rng.random() * TAU, amp * w) for w in (0.7, 0.3)]
        ys = base + sum(a * np.sin(TAU * f * xs / W + ph) for f, ph, a in terms)
        rows.append(Polygon(list(zip(xs.tolist(), ys.tolist())) + [(W + 10, H + 10), (-10, H + 10)]))
    for k, (tone, poly) in enumerate(zip(tones, rows)):
        doc.group("sea-" + tone.replace(" ", "-")).fill(cut(poly), P[tone])
        if k == 0:
            # the sun's reflection: short coral strokes under the sun, narrowing downward
            glints = []
            for j in range(5):
                y = horizon + 50 + j * 46
                half = sun_r * (0.85 - 0.15 * j) * rng.uniform(0.85, 1.0)
                glints.append([(sun_x - half, y), (sun_x + half, y)])
            doc.group("reflection").fill(cut(G.thick_many(glints, 22).difference(rows[1])), P["coral"])
    # the shore: sand rising from left to right, with foam along its edge
    shore = shore_y + 120 * np.sin(TAU * 0.6 * xs / W + rng.random() * TAU) - 180 * (xs / W)
    edge = list(zip(xs.tolist(), shore.tolist()))
    sand = Polygon(edge + [(W + 10, H + 10), (-10, H + 10)])
    # drawn whole under the sand (not as a thin strip beside it), so no hairline shows between
    foam = Polygon([(x, y - 46) for x, y in edge] + [(W + 10, H + 10), (-10, H + 10)])
    doc.group("foam").fill(cut(foam), P["light sand"])
    doc.group("shore").fill(cut(sand), P["sand"])
    return Art(doc)


# ------------------------------------------------------------------ CF04


def chord_distance(c):
    """A smooth distance from c on the torus: (W/pi) sin(pi dx / W) and (H/pi) sin(pi dy / H)
    combined. Near c it is the plain distance; it repeats every W x H with no crease, so the
    rings round c bend into the rings round its neighbouring repeats without a seam."""
    def f(X, Y):
        u = (W / math.pi) * np.sin(math.pi * (np.asarray(X, dtype=float) - c[0]) / W)
        v = (H / math.pi) * np.sin(math.pi * (np.asarray(Y, dtype=float) - c[1]) / H)
        return np.sqrt(u * u + v * v)
    return f


@design("CF04", "ring-interference", "pattern", SIZE, 8)
def ring_interference(rng):
    a = (W * rng.uniform(0.15, 0.4), H * rng.uniform(0.2, 0.8))
    b = ((a[0] + W * rng.uniform(0.3, 0.5)) % W, H * rng.uniform(0.2, 0.8))
    spacing = rng.choice([110, 124, 136])
    band = spacing / 2
    step, pad = 8, 12

    def rings(c):
        dist = chord_distance(c)

        def fn(X, Y):
            return np.sin(TAU * dist(X, Y) / spacing)

        xs, ys, v = periodic_grid(lambda p, q: fn(p[None, :], q[:, None]), step, pad)
        return level_regions(xs, ys, v, fn)

    pattern = rings(a).symmetric_difference(rings(b))
    centres = copies9(G.circle(a[0], a[1], band * 0.9).union(G.circle(b[0], b[1], band * 0.9)))
    doc = Doc(W, H).background(P["navy"])
    layers = [("interference", pattern, "teal"), ("centres", centres, "coral")]
    return Art(write_cover(doc, layers, reach=pad * step / 2))


# ------------------------------------------------------------------ CF05


@design("CF05", "halftone-dots", "pattern", SIZE, 8)
def halftone_dots(rng):
    """A hexagonal dot screen whose rows and columns divide the tile, with dot sizes from a
    periodic field. The tones are spread evenly over the whole range (rank order), so the
    tile reads as a full halftone at thumbnail size: about half of it dark, half light."""
    ncols, nrows = rng.choice([(72, 56), (64, 50)])
    s, rowh = W / ncols, H / nrows
    tf = G.TrigField(rng, W, H, terms=4, fmin=1, fmax=2, periodic=True)
    bs = torus_bumps(rng, 4, 600, 1100)
    pts = [(i * s + (j % 2) * s / 2, j * rowh) for j in range(nrows) for i in range(ncols)]
    X = np.array([p[0] for p in pts])
    Y = np.array([p[1] for p in pts])
    g = 0.6 * tf.at(X, Y) + bump_value(bs, X, Y)
    order = np.argsort(g, kind="stable")
    t = np.empty(len(g))
    t[order] = np.arange(len(g)) / (len(g) - 1)
    big, small = [], []
    for (x, y), tv in zip(pts, t):
        r = s * 0.5 * (0.22 + 0.72 * tv)
        (big if tv > 0.55 else small).append(G.circle(x, y, r, 28 if r > 12 else 16))
    doc = Doc(W, H).background(P["light sand"])
    layers = [("dots-teal", unary_union(small), "teal"), ("dots-navy", unary_union(big), "navy")]
    return Art(write_torus(doc, layers))


# ------------------------------------------------------------------ CF06


@design("CF06", "sunburst-arcs", "pattern", SIZE, 8)
def sunburst_arcs(rng):
    """Rows of rising suns: the tile holds two staggered rows of three square cells, and in
    each cell a half sun rises from the bottom edge with alternating rays and three
    concentric arcs, all cut at the cell. The cells repeat exactly, so the tile does too."""
    cols, rows = 3, 2
    cw, ch = W / cols, H / rows
    rays = rng.choice([14, 18, 22])
    phase = rng.uniform(0, 1) * math.pi / rays
    sun_r = ch * rng.uniform(0.18, 0.22)
    # arcs stay inside the cell (radius under half its width): whole half circles round the
    # sun, so the cells read as separate sunrise tiles, never as overlapping scales
    radii = [ch * f for f in (0.29, 0.37, 0.45)]
    wedges, arcs, suns, sun_rings = [], [], [], []
    far = 2.5 * ch
    for j in range(rows):
        for i in range(cols):
            x0 = i * cw + (j % 2) * cw / 2
            y0 = j * ch
            frame = box(x0, y0, x0 + cw, y0 + ch)
            cx, cy = x0 + cw / 2, y0 + ch
            for k in range(rays):
                if k % 2:
                    continue
                a0 = math.pi + phase + k * math.pi / rays
                a1 = a0 + math.pi / rays
                wedges.append(Polygon([(cx, cy), (cx + far * math.cos(a0), cy + far * math.sin(a0)),
                                       (cx + far * math.cos(a1), cy + far * math.sin(a1))]).intersection(frame))
            for n, r in enumerate(radii):
                arcs.append(G.ring(cx, cy, r, 22 if n % 2 else 12).intersection(frame))
            suns.append(G.circle(cx, cy, sun_r).intersection(frame))
            sun_rings.append(unary_union([G.ring(cx, cy, sun_r * f, 16) for f in (0.42, 0.62, 0.82)]).intersection(frame))
    doc = Doc(W, H).background(P["deep teal"])
    layers = [("rays", unary_union(wedges), "teal"), ("arcs", unary_union(arcs), "sand"),
              ("suns", unary_union(suns), "sand"), ("sun-rings", unary_union(sun_rings), "coral")]
    return Art(write_torus(doc, layers))


# ------------------------------------------------------------------ CF07


# the share of the tile (12 x 8 blocks) where the grid may dissolve; a block counts once more
# than 15 % of its grid lines are missing
MAX_DISSOLVE = 0.40


def iso_grid_layout(rng, attempts=10):
    """The CF07 lattice decisions: (side, height, dashes, triangles, dots, share).

    The grid dissolves where a periodic field is above a percentile of its values. A field
    that dissolves more than MAX_DISSOLVE of the tile is drawn again with the same rng (so the
    result stays fixed per seed), each new try with a higher percentile, which shrinks the
    patches; the try with the smallest share is kept if none fits (never seen in practice)."""
    ncols, nrows = rng.choice([(39, 30), (52, 40)])
    s, h = W / ncols, H / nrows
    nodes = [(i * s + (j % 2) * s / 2, j * h) for j in range(nrows) for i in range(ncols)]
    best = None
    for attempt in range(attempts):
        tf = G.TrigField(rng, W, H, terms=4, fmin=1, fmax=2, periodic=True)
        noise = G.TrigField(rng, W, H, terms=5, fmin=2, fmax=5, periodic=True)
        vals = tf.at(np.array([p[0] for p in nodes]), np.array([p[1] for p in nodes]))
        thr = float(np.percentile(vals, min(97, 70 + 3 * attempt)))
        top = float(vals.max())

        def density(x, y):
            d = min(1.0, max(0.0, (tf(x, y) - thr) / (0.55 * (top - thr))))
            return 1.12 - 1.3 * d + 0.12 * noise(x, y)

        bx, by = 12, 8
        tried = np.zeros((by, bx))
        drawn = np.zeros((by, bx))
        dashes, tris, dots = [], [], []
        for (x0, y0) in nodes:
            for (dx, dy) in ((s, 0), (s / 2, h), (-s / 2, h)):
                x1, y1 = x0 + dx, y0 + dy
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                p = density(mx, my)
                cell = (int((my % H) / H * by), int((mx % W) / W * bx))
                tried[cell] += 1
                if rng.random() < p:
                    drawn[cell] += 1
                    sh = 0.14 + 0.24 * (1 - min(1, max(0, p)))
                    dashes.append([(x0 + dx * sh, y0 + dy * sh), (x1 - dx * sh, y1 - dy * sh)])
            if rng.random() < 0.32 * max(0, density(x0 + s / 2, y0 + h / 3) - 0.7):
                tris.append([(x0, y0), (x0 + s, y0), (x0 + s / 2, y0 + h)])
            if rng.random() < max(0, density(x0, y0)) * 0.9:
                dots.append((x0, y0))
        share = float((drawn / tried < 0.85).mean())
        if best is None or share < best[-1]:
            best = (s, h, dashes, tris, dots, share)
        if share <= MAX_DISSOLVE:
            break
    return best


@design("CF07", "dissolving-iso-grid", "pattern", SIZE, 8)
def dissolving_iso_grid(rng):
    """An isometric grid whose lattice divides the tile (52 x 40 or 39 x 30 triangles, side
    to height 0.867), dissolving into dashes and gaps in a few soft patches driven by a
    periodic field. Each lattice edge is decided once per tile, so the repeat is exact."""
    s, h, dashes, tris, dots, share = iso_grid_layout(rng)
    fills = [Polygon(t).buffer(-s * 0.13, join_style=2) for t in tris]
    doc = Doc(W, H).background(P["light sand"])
    layers = [("filled-triangles", unary_union(fills), "pale teal"),
              ("grid-dashes", G.thick_many(dashes, s * 0.11), "deep teal"),
              ("grid-dots", unary_union([G.circle(x, y, s * 0.075) for x, y in dots]), "coral")]
    return Art(write_torus(doc, layers), notes={"dissolve_share": share})


# ------------------------------------------------------------------ CF08


@design("CF08", "paper-cut-hills", "scene", SIZE, 8)
def paper_cut_hills(rng):
    tones = ["sand", "pale teal", "teal", "deep teal", "navy", "deep navy"]
    doc = Doc(W, H).background(P["light sand"])
    sun_x = W * rng.uniform(0.6, 0.8)
    doc.group("sun").fill(G.circle(sun_x, H * rng.uniform(0.22, 0.3), 330), P["coral"])
    xs = np.linspace(-20, W + 20, 360)
    n = len(tones)
    for k, tone in enumerate(tones):
        base = H * (0.32 + 0.12 * k)
        ys = np.full_like(xs, base)
        for _ in range(3):
            cx = rng.uniform(-400, W + 400)
            amp = rng.uniform(160, 420) * (1 - 0.1 * k)
            width = rng.uniform(500, 1100)
            ys -= amp * np.exp(-((xs - cx) / width) ** 2)
        ys += 40 * np.sin(TAU * xs / W * rng.uniform(1, 3) + rng.random() * TAU)
        top = list(zip(xs.tolist(), ys.tolist()))
        layer = Polygon(top + [(W + 20, H + 20), (-20, H + 20)])
        if k > 0:
            shadow = Polygon([(x, y - 22) for x, y in top] + [(W + 20, H + 20), (-20, H + 20)]).difference(layer)
            doc.group("shadow-%d" % k).fill(cut(shadow), P["deep navy"] if tone != "deep navy" else P["navy"])
        doc.group("hill-%d" % (k + 1)).fill(cut(layer), P[tone])
    return Art(doc)


# ------------------------------------------------------------------ CF09


def _wrapped(d, period):
    """Offsets folded into [-period / 2, period / 2)."""
    return (np.asarray(d, dtype=float) + period / 2) % period - period / 2


@design("CF09", "bulge-lines", "pattern", SIZE, 8)
def bulge_lines(rng):
    """Parallel lines (a whole number per tile, a multiple of 7 so the accent rhythm repeats)
    pushed apart by bulges. Each bulge acts within radius R < H / 2 through a smooth kernel
    (1 - d^2 / R^2)^2 measured on the torus, so the bent lines repeat every tile."""
    n = rng.choice([77, 84])
    spacing = H / n
    bulges = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.45, 0.7) * rng.choice([-1, 1]), rng.uniform(950, 1500))
              for _ in range(rng.choice([2, 3]))]
    pad = 8 * spacing
    xs = np.linspace(-pad, W + pad, 700)
    plain, accent = [], []
    extra = int(math.ceil(pad / spacing)) + 8
    for k in range(-extra, n + extra):
        y0 = (k + 0.5) * spacing
        ys = np.full_like(xs, y0)
        for bx, by, a, r in bulges:
            dx = _wrapped(xs - bx, W)
            dy = float(_wrapped(y0 - by, H))
            u = (dx * dx + dy * dy) / (r * r)
            ys += np.where(u < 1, a * 0.9 * dy * (1 - u) ** 2, 0.0)
        pts = list(zip(xs.tolist(), ys.tolist()))
        (accent if k % 7 == 3 else plain).append(pts)
    doc = Doc(W, H).background(P["navy"])
    layers = [("lines", G.thick_many(plain, spacing * 0.28), "sand"),
              ("accent-lines", G.thick_many(accent, spacing * 0.34), "coral")]
    return Art(write_cover(doc, layers, reach=pad / 2))


# ------------------------------------------------------------------ CF10


@design("CF10", "flowing-capsules", "pattern", SIZE, 8)
def flowing_capsules(rng):
    """Rounded capsules in diagonal lanes. A lane runs along (W, -H) (or its mirror), so it
    closes on itself after one tile across and one tile down; the lanes are spaced so the set
    repeats every tile, and the capsules of each lane are laid once round its loop."""
    lanes = rng.choice([28, 32])
    sign = rng.choice([1, -1])
    span = math.hypot(W, H)
    ux, uy = W / span, -sign * H / span
    nx, ny = sign * H / span, W / span
    gap_n = W * H / span / lanes  # perpendicular distance between lanes
    width = gap_n * 0.56
    cols = ["coral"] * 2 + ["teal"] * 4 + ["pale teal"] * 3 + ["sand"] * 3 + ["deep teal"] * 3
    groups = {}
    phase = rng.uniform(0, gap_n)
    for k in range(lanes):
        c = phase + k * gap_n
        ox, oy = nx * c, ny * c
        t0 = rng.uniform(0, span)
        t, end = t0, t0 + span
        while True:
            room = end - t - width - 0.2 * gap_n
            if room < 0.6 * gap_n:
                break
            ln = min(rng.choice([1, 1, 2, 2, 3, 5]) * gap_n * rng.uniform(0.8, 1.2), room)
            a = (ox + ux * t, oy + uy * t)
            b = (ox + ux * (t + ln), oy + uy * (t + ln))
            groups.setdefault(cols[rng.randrange(len(cols))], []).append([a, b])
            t += ln + width + rng.uniform(0.2, 1.6) * gap_n
    doc = Doc(W, H).background(P["navy"])
    layers = [("capsules-" + c.replace(" ", "-"), G.thick_many(groups[c], width), c)
              for c in ("deep teal", "teal", "pale teal", "sand", "coral") if c in groups]
    return Art(write_torus(doc, layers))
