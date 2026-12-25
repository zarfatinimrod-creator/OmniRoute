"""Geometry helpers on top of shapely: thick lines as closed outlines, circles, the
seamless wrap of a motif on a torus, smooth curves, scatter on a torus, periodic noise."""
import math

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

TAU = 2 * math.pi


def rng_np(rng):
    """A numpy generator seeded from a random.Random, so one seed drives both."""
    return np.random.default_rng(rng.getrandbits(63))


# ------------------------------------------------------------------ shapes


def circle(cx, cy, r, n=None):
    if n is None:
        n = max(24, min(720, int(TAU * r / 6)))
    return Polygon(
        [(cx + r * math.cos(TAU * i / n), cy + r * math.sin(TAU * i / n)) for i in range(n)]
    )


def ellipse(cx, cy, rx, ry, angle=0.0, n=None):
    if n is None:
        n = max(24, min(720, int(TAU * max(rx, ry) / 6)))
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for i in range(n):
        t = TAU * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return Polygon(pts)


def ring(cx, cy, r, width, n=None):
    """A circular band of the given width centred on radius r."""
    outer = circle(cx, cy, r + width / 2, n)
    inner_r = r - width / 2
    if inner_r <= 0:
        return outer
    return outer.difference(circle(cx, cy, inner_r, n))


def thick(points, width, cap="round", join="round"):
    """A polyline drawn with a pen of `width`, as a closed outline."""
    pts = [tuple(p) for p in points]
    if len(pts) < 2:
        return Polygon()
    caps = {"round": 1, "flat": 2, "square": 3}[cap]
    joins = {"round": 1, "mitre": 2, "bevel": 3}[join]
    return LineString(pts).buffer(width / 2.0, cap_style=caps, join_style=joins, quad_segs=6)


def thick_many(lines, width, cap="round", join="round"):
    lines = [[tuple(p) for p in l] for l in lines if len(l) >= 2]
    if not lines:
        return Polygon()
    caps = {"round": 1, "flat": 2, "square": 3}[cap]
    joins = {"round": 1, "mitre": 2, "bevel": 3}[join]
    return MultiLineString(lines).buffer(width / 2.0, cap_style=caps, join_style=joins, quad_segs=6)


def tapered(points, w0, w1, n_cap=6):
    """A stroke whose width goes from w0 at the start to w1 at the end, as a polygon."""
    pts = np.asarray(points, dtype=float)
    if len(pts) < 2:
        return Polygon()
    seg = np.diff(pts, axis=0)
    lens = np.hypot(seg[:, 0], seg[:, 1])
    s = np.concatenate([[0], np.cumsum(lens)])
    total = s[-1] if s[-1] > 0 else 1.0
    tang = np.zeros_like(pts)
    tang[1:-1] = pts[2:] - pts[:-2]
    tang[0] = pts[1] - pts[0]
    tang[-1] = pts[-1] - pts[-2]
    norm = np.hypot(tang[:, 0], tang[:, 1])
    norm[norm == 0] = 1
    tang /= norm[:, None]
    nrm = np.stack([-tang[:, 1], tang[:, 0]], axis=1)
    w = (w0 + (w1 - w0) * (s / total)) / 2.0
    left = pts + nrm * w[:, None]
    right = pts - nrm * w[:, None]
    poly = Polygon(list(map(tuple, left)) + list(map(tuple, right[::-1])))
    if not poly.is_valid:
        poly = poly.buffer(0)
    caps = [Point(pts[0]).buffer(w[0], quad_segs=n_cap), Point(pts[-1]).buffer(w[-1], quad_segs=n_cap)]
    return unary_union([poly] + [c for c in caps if w0 > 0 or w1 > 0])


def varwidth(points, widths):
    """A stroke with a width per point (filled outline with round ends)."""
    pts = np.asarray(points, dtype=float)
    widths = np.asarray(widths, dtype=float)
    tang = np.zeros_like(pts)
    tang[1:-1] = pts[2:] - pts[:-2]
    tang[0] = pts[1] - pts[0]
    tang[-1] = pts[-1] - pts[-2]
    norm = np.hypot(tang[:, 0], tang[:, 1])
    norm[norm == 0] = 1
    tang /= norm[:, None]
    nrm = np.stack([-tang[:, 1], tang[:, 0]], axis=1)
    half = widths[:, None] / 2.0
    left = pts + nrm * half
    right = pts - nrm * half
    poly = Polygon(list(map(tuple, left)) + list(map(tuple, right[::-1])))
    if not poly.is_valid:
        poly = poly.buffer(0)
    ends = [Point(pts[0]).buffer(widths[0] / 2, quad_segs=6), Point(pts[-1]).buffer(widths[-1] / 2, quad_segs=6)]
    return unary_union([poly] + ends)


def regular_polygon(cx, cy, r, n, angle=0.0):
    return Polygon(
        [(cx + r * math.cos(angle + TAU * i / n), cy + r * math.sin(angle + TAU * i / n)) for i in range(n)]
    )


def rounded(geom, r):
    """Round the corners of a polygon by r (shrink then grow)."""
    if r <= 0:
        return geom
    return geom.buffer(-r, quad_segs=4).buffer(r, quad_segs=4)


def superellipse(cx, cy, a, b, n, angle=0.0, pts=72):
    ca, sa = math.cos(angle), math.sin(angle)
    out = []
    for i in range(pts):
        t = TAU * i / pts
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2.0 / n), c)
        y = b * math.copysign(abs(s) ** (2.0 / n), s)
        out.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return Polygon(out)


def polar_curve(fn, cx, cy, n=720, t0=0.0, t1=TAU, angle=0.0):
    """Points of r = fn(t) around (cx, cy)."""
    out = []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        r = fn(t)
        out.append((cx + r * math.cos(t + angle), cy + r * math.sin(t + angle)))
    return out


def transform(geom, angle=0.0, scale=1.0, dx=0.0, dy=0.0, origin=(0, 0)):
    g = geom
    if scale != 1.0:
        g = affinity.scale(g, scale, scale, origin=origin)
    if angle:
        g = affinity.rotate(g, angle, origin=origin, use_radians=True)
    if dx or dy:
        g = affinity.translate(g, dx, dy)
    return g


def rot_pts(points, angle, cx=0.0, cy=0.0):
    ca, sa = math.cos(angle), math.sin(angle)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in points]


def move_pts(points, dx, dy, scale=1.0):
    return [(dx + x * scale, dy + y * scale) for x, y in points]


# ------------------------------------------------------------------ the artboard


def clip(geom, width, height):
    return geom.intersection(box(0, 0, width, height))


def wrap(geom, width, height):
    """The motif repeated on a torus and cut at the artboard: whatever leaves one edge comes
    back on the opposite edge, so the artboard tiles without a seam."""
    if geom.is_empty:
        return geom
    frame = box(0, 0, width, height)
    minx, miny, maxx, maxy = geom.bounds
    parts = []
    # every whole-tile shift that brings part of the motif onto the artboard (one tile either
    # way for motifs near the artboard; more for long lines traced on the torus)
    for kx in range(math.floor(-maxx / width), math.ceil((width - minx) / width) + 1):
        dx = kx * width
        if maxx + dx <= 0 or minx + dx >= width:
            continue
        for ky in range(math.floor(-maxy / height), math.ceil((height - miny) / height) + 1):
            dy = ky * height
            if maxy + dy <= 0 or miny + dy >= height:
                continue
            g = affinity.translate(geom, dx, dy) if (dx or dy) else geom
            piece = g.intersection(frame)
            if not piece.is_empty:
                parts.append(piece)
    if not parts:
        return Polygon()
    return unary_union(parts)


def outline_segments(geoms):
    """Every outline segment of the polygons in geoms as an (n, 4) array x1 y1 x2 y2."""
    import shapely

    rings = []
    for g in geoms:
        if g is None or g.is_empty:
            continue
        parts = shapely.get_parts(g)
        polys = parts[shapely.get_type_id(parts) == 3]
        if len(polys):
            rings.append(shapely.get_rings(polys))
    if not rings:
        return np.zeros((0, 4))
    xy, idx = shapely.get_coordinates(np.concatenate(rings), return_index=True)
    same = idx[1:] == idx[:-1]
    return np.hstack([xy[:-1][same], xy[1:][same]])


def band_length(seg, pos, axis, band=6.0):
    """Outline length running inside the band |coord - pos| <= band (axis 0: a vertical band
    around x = pos, axis 1: a horizontal band around y = pos)."""
    if not len(seg):
        return 0.0
    a, c = seg[:, axis], seg[:, 2 + axis]
    lo, hi = np.minimum(a, c), np.maximum(a, c)
    seg_len = np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1])
    overlap = np.clip(np.minimum(hi, pos + band) - np.maximum(lo, pos - band), 0.0, None)
    span = hi - lo
    inside = (lo >= pos - band) & (lo <= pos + band)
    frac = np.where(span > 1e-9, overlap / np.where(span > 1e-9, span, 1.0), inside.astype(float))
    return float((seg_len * frac).sum())


def _pick(costs, cands):
    best = min(range(len(cands)), key=lambda i: (round(costs[i], 3), abs(cands[i]), cands[i]))
    return cands[best]


def quiet_shift_torus(geoms, width, height, steps=32):
    """A shift (dx, dy) for motifs placed on a torus that puts the tile edges where the fewest
    outlines run along them. Moving a seamless tile never breaks the repeat; it only keeps
    a shape edge from lying exactly on the cut, where renderers draw it harder than the same
    edge inside the tile."""
    seg = outline_segments(geoms)
    out = []
    for axis, size in ((0, width), (1, height)):
        cands = [size * k / steps for k in range(-steps // 2 + 1, steps // 2 + 1)]
        costs = [sum(band_length(seg, -t + k * size, axis) for k in (-1, 0, 1, 2)) for t in cands]
        out.append(_pick(costs, cands))
    return tuple(out)


def quiet_shift_cover(geoms, width, height, reach, steps=16):
    """The same for a periodic construction drawn past the artboard by at least `reach` on
    every side: candidate shifts stay within +-reach."""
    seg = outline_segments(geoms)
    out = []
    for axis, size, other in ((0, width, height), (1, height, width)):
        mid = (seg[:, 1 - axis] + seg[:, 3 - axis]) / 2 if len(seg) else np.zeros(0)
        part = seg[(mid >= 0) & (mid < other)] if len(seg) else seg
        cands = [reach * k / steps for k in range(-steps, steps + 1)]
        costs = [band_length(part, -t, axis) + band_length(part, size - t, axis) for t in cands]
        out.append(_pick(costs, cands))
    return tuple(out)


def torus_dist(a, b, width, height):
    dx = abs(a[0] - b[0])
    dy = abs(a[1] - b[1])
    dx = min(dx, width - dx)
    dy = min(dy, height - dy)
    return math.hypot(dx, dy)


# ------------------------------------------------------------------ curves


def catmull(points, per_seg=8, closed=False):
    """A dense polyline through `points` (uniform Catmull-Rom)."""
    pts = [tuple(p) for p in points]
    n = len(pts)
    if n < 3:
        return pts
    out = []
    rng_ = range(n) if closed else range(n - 1)
    for i in rng_:
        if closed:
            p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        else:
            p0 = pts[i - 1] if i > 0 else pts[i]
            p1, p2 = pts[i], pts[i + 1]
            p3 = pts[i + 2] if i + 2 < n else p2
        for k in range(per_seg):
            t = k / per_seg
            t2, t3 = t * t, t * t * t
            out.append(
                tuple(
                    0.5
                    * (
                        2 * p1[j]
                        + (-p0[j] + p2[j]) * t
                        + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3
                    )
                    for j in range(2)
                )
            )
    if not closed:
        out.append(pts[-1])
    return out


def taubin(points, rounds=12, lam=0.5, mu=-0.53):
    """Smooth a closed ring without shrinking it (Taubin's lambda/mu smoothing). Each step
    only looks at a vertex and its two neighbours, so the result does not depend on where
    the ring starts or which way it runs."""
    p = np.asarray(points, dtype=float)
    for _ in range(rounds):
        for f in (lam, mu):
            p = p + f * ((np.roll(p, 1, axis=0) + np.roll(p, -1, axis=0)) / 2.0 - p)
    return [tuple(q) for q in p]


def chaikin(points, rounds=2, closed=False):
    pts = [tuple(p) for p in points]
    for _ in range(rounds):
        if len(pts) < 3:
            return pts
        out = [] if closed else [pts[0]]
        n = len(pts)
        rng_ = range(n) if closed else range(n - 1)
        for i in rng_:
            a, b = pts[i], pts[(i + 1) % n]
            out.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            out.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        if not closed:
            out.append(pts[-1])
        pts = out
    return pts


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(
            (
                u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
            )
        )
    return out


def quad(p0, p1, p2, n=20):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return out


def arc(cx, cy, r, a0, a1, n=None):
    if n is None:
        n = max(8, int(abs(a1 - a0) * r / 8))
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def resample(points, step):
    """Points every `step` along a polyline."""
    pts = np.asarray(points, dtype=float)
    seg = np.hypot(*np.diff(pts, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    if s[-1] == 0:
        return [tuple(pts[0])]
    n = max(2, int(s[-1] / step) + 1)
    t = np.linspace(0, s[-1], n)
    x = np.interp(t, s, pts[:, 0])
    y = np.interp(t, s, pts[:, 1])
    return list(zip(x.tolist(), y.tolist()))


def length(points):
    pts = np.asarray(points, dtype=float)
    return float(np.hypot(*np.diff(pts, axis=0).T).sum())


def dashes(points, dash, gap, offset=0.0):
    """Split a polyline into dash pieces (lists of points)."""
    pts = resample(points, min(dash, gap) / 4.0)
    out, cur, s, on = [], [], -offset, True
    period = dash + gap
    prev = pts[0]
    for p in pts:
        s += math.hypot(p[0] - prev[0], p[1] - prev[1])
        prev = p
        phase = s % period
        now = phase < dash
        if now:
            cur.append(p)
        elif cur:
            if len(cur) >= 2:
                out.append(cur)
            cur = []
        on = now
    if len(cur) >= 2:
        out.append(cur)
    return out


# ------------------------------------------------------------------ scatter


def scatter(rng, width, height, radius_fn, attempts=20000, gap=1.0, torus=True, limit=None, margin=0.0):
    """Dart throwing: circles of radius radius_fn(rng, x, y) that keep `gap` x (ri + rj)
    apart, on a torus (or inside the frame with `margin`). Returns [(x, y, r)]."""
    placed = []
    cell = None
    grid = {}
    probe = []
    for _ in range(64):
        probe.append(radius_fn(rng, rng.random() * width, rng.random() * height))
    rmax = max(probe) * 1.6
    cell = max(rmax * gap, 1.0)
    gw, gh = max(1, int(width // cell)), max(1, int(height // cell))
    cw, ch = width / gw, height / gh
    misses = 0
    for _ in range(attempts):
        if limit and len(placed) >= limit:
            break
        if torus:
            x, y = rng.random() * width, rng.random() * height
        else:
            x = margin + rng.random() * (width - 2 * margin)
            y = margin + rng.random() * (height - 2 * margin)
        r = radius_fn(rng, x, y)
        gx, gy = int(x // cw) % gw, int(y // ch) % gh
        reach = int(math.ceil((r + rmax) * gap / min(cw, ch))) + 1
        ok = True
        for ix in range(gx - reach, gx + reach + 1):
            for iy in range(gy - reach, gy + reach + 1):
                kx, ky = (ix % gw, iy % gh) if torus else (ix, iy)
                for (px, py, pr) in grid.get((kx, ky), ()):
                    d = torus_dist((x, y), (px, py), width, height) if torus else math.hypot(x - px, y - py)
                    if d < (r + pr) * gap:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            placed.append((x, y, r))
            grid.setdefault((gx, gy), []).append((x, y, r))
            misses = 0
        else:
            misses += 1
    return placed


def poisson(rng, width, height, r, k=30, torus=True):
    """Bridson's Poisson-disc sampling with minimum distance r (on a torus by default)."""
    cell = r / math.sqrt(2)
    gw, gh = int(math.ceil(width / cell)), int(math.ceil(height / cell))
    grid = [[None] * gh for _ in range(gw)]
    pts, active = [], []

    def put(p):
        pts.append(p)
        active.append(p)
        grid[int(p[0] / cell) % gw][int(p[1] / cell) % gh] = p

    put((rng.random() * width, rng.random() * height))
    while active:
        i = int(rng.random() * len(active))
        base = active[i]
        found = False
        for _ in range(k):
            a = rng.random() * TAU
            d = r * (1 + rng.random())
            x, y = base[0] + d * math.cos(a), base[1] + d * math.sin(a)
            if torus:
                x %= width
                y %= height
            elif not (0 <= x < width and 0 <= y < height):
                continue
            gx, gy = int(x / cell), int(y / cell)
            ok = True
            for ix in range(gx - 2, gx + 3):
                for iy in range(gy - 2, gy + 3):
                    if torus:
                        q = grid[ix % gw][iy % gh]
                    elif 0 <= ix < gw and 0 <= iy < gh:
                        q = grid[ix][iy]
                    else:
                        q = None
                    if q is not None:
                        dd = torus_dist((x, y), q, width, height) if torus else math.hypot(x - q[0], y - q[1])
                        if dd < r:
                            ok = False
                            break
                if not ok:
                    break
            if ok:
                put((x, y))
                found = True
                break
        if not found:
            active[i] = active[-1]
            active.pop()
    return pts


# ------------------------------------------------------------------ fields


class TrigField:
    """A smooth field as a sum of sine waves. With integer frequencies it is periodic over
    the artboard, so it can drive seamless patterns."""

    def __init__(self, rng, width, height, terms=6, fmin=1, fmax=4, periodic=True, amp_decay=1.0):
        self.w, self.h = width, height
        self.terms = []
        for _ in range(terms):
            if periodic:
                kx = rng.randint(-fmax, fmax)
                ky = rng.randint(fmin if kx == 0 else -fmax, fmax)
                if kx == 0 and ky == 0:
                    ky = fmin
            else:
                kx = rng.uniform(-fmax, fmax)
                ky = rng.uniform(-fmax, fmax)
            f = math.hypot(kx, ky) or 1.0
            amp = 1.0 / (f ** amp_decay)
            self.terms.append((kx, ky, rng.random() * TAU, amp))
        self.norm = sum(t[3] for t in self.terms)

    def __call__(self, x, y):
        v = 0.0
        for kx, ky, ph, amp in self.terms:
            v += amp * math.sin(TAU * (kx * x / self.w + ky * y / self.h) + ph)
        return v / self.norm

    def at(self, X, Y):
        """The field at many points at once (numpy arrays of the same shape)."""
        X, Y = np.asarray(X, dtype=float), np.asarray(Y, dtype=float)
        v = np.zeros_like(X)
        for kx, ky, ph, amp in self.terms:
            v += amp * np.sin(TAU * (kx * X / self.w + ky * Y / self.h) + ph)
        return v / self.norm

    def grid(self, xs, ys):
        X, Y = np.meshgrid(xs, ys)
        v = np.zeros_like(X, dtype=float)
        for kx, ky, ph, amp in self.terms:
            v += amp * np.sin(TAU * (kx * X / self.w + ky * Y / self.h) + ph)
        return v / self.norm


def marching_squares(values, xs, ys, level):
    """Contour lines of a grid of values at `level` as polylines (lists of points)."""
    v = np.asarray(values, dtype=float)
    ny, nx = v.shape
    segs = []

    def interp(p1, p2, v1, v2):
        t = (level - v1) / (v2 - v1) if v2 != v1 else 0.5
        return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))

    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, c, d = v[j, i], v[j, i + 1], v[j + 1, i + 1], v[j + 1, i]
            idx = (a > level) | ((b > level) << 1) | ((c > level) << 2) | ((d > level) << 3)
            if idx == 0 or idx == 15:
                continue
            pa, pb, pc, pd = (xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])
            e = {
                "t": lambda: interp(pa, pb, a, b),
                "r": lambda: interp(pb, pc, b, c),
                "b": lambda: interp(pd, pc, d, c),
                "l": lambda: interp(pa, pd, a, d),
            }
            table = {
                1: ["lt"], 2: ["tr"], 3: ["lr"], 4: ["rb"], 5: None, 6: ["tb"], 7: ["lb"],
                8: ["bl"], 9: ["tb"], 10: None, 11: ["rb"], 12: ["rl"], 13: ["tr"], 14: ["lt"],
            }
            pairs = table[idx]
            if pairs is None:
                centre = (a + b + c + d) / 4.0
                if idx == 5:
                    pairs = ["lb", "tr"] if centre > level else ["lt", "rb"]
                else:
                    pairs = ["lt", "rb"] if centre > level else ["tr", "bl"]
            for p in pairs:
                segs.append(((j, i, p[0]), (j, i, p[1]), e[p[0]](), e[p[1]]()))
    # key each edge point by the grid edge it sits on, then chain segments
    def key(j, i, side):
        if side == "t":
            return ("h", j, i)
        if side == "b":
            return ("h", j + 1, i)
        if side == "l":
            return ("v", j, i)
        return ("v", j, i + 1)

    adj = {}
    pts = {}
    for k1, k2, p1, p2 in segs:
        a, b = key(*k1), key(*k2)
        pts[a], pts[b] = p1, p2
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen = set()
    lines = []
    starts = [k for k, n in adj.items() if len(n) == 1] + list(adj.keys())
    for s in starts:
        if s in seen:
            continue
        line = [s]
        seen.add(s)
        cur = s
        while True:
            nxt = [n for n in adj[cur] if n not in seen]
            if not nxt:
                if len(line) > 2 and s in adj[cur]:
                    line.append(s)
                break
            cur = nxt[0]
            seen.add(cur)
            line.append(cur)
        lines.append([pts[k] for k in line])
    return lines


def union(geoms):
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return Polygon()
    return unary_union(geoms)


def hex_lattice(nx, ny_pairs, width, height):
    """Centres of pointy-top hexagons that tile the artboard: nx across, 2 * ny_pairs rows.
    Rows are stretched a little so the repeat closes; returns (centres, r, sy)."""
    r = width / (nx * math.sqrt(3))
    row = height / (2 * ny_pairs)
    sy = row / (1.5 * r)
    cs = []
    for j in range(-2, 2 * ny_pairs + 2):
        for i in range(-2, nx + 2):
            x = (i + 0.5 * (j % 2)) * math.sqrt(3) * r
            y = j * row
            cs.append((x, y, i, j))
    return cs, r, sy
