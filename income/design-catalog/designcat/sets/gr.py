"""GR Guilloche and Rosettes: line ornaments on a transparent artboard, 4000 x 4000,
two or three inks per file (deep green, burgundy, gold). Nine are subjects drawn as fine
strokes well inside the artboard; GR05 is a seamless guilloche tile, filled line work cut at
the artboard. Curves: phase-shifted wave rings (woven bands), hypotrochoids and trochoid
loops."""
import math

import numpy as np

from .. import geom as G
from ..palettes import GR as P
from ..registry import Art, design
from ..svg import Doc

W = H = 4000
SIZE = (W, H)
TAU = math.tau
CX, CY = W / 2, H / 2


def wave_ring(cx, cy, rx, ry, amp, waves, phase, n=None, angle=0.0):
    """A closed ring whose radius swings by `amp`, `waves` times around (ellipse when rx != ry)."""
    n = n or max(720, waves * 24)
    pts = []
    ca, sa = math.cos(angle), math.sin(angle)
    for i in range(n):
        t = TAU * i / n
        k = 1 + amp * math.sin(waves * t + phase)
        x, y = rx * k * math.cos(t), ry * k * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


def woven_band(cx, cy, rx, ry, amp, waves, copies, angle=0.0, spread=1.0):
    """`copies` wave rings shifted evenly over one wavelength: a woven guilloche band."""
    return [wave_ring(cx, cy, rx, ry, amp, waves, spread * TAU * k / copies, angle=angle) for k in range(copies)]


def hypotrochoid(cx, cy, R, r, d, scale=1.0, angle=0.0, per_lobe=36):
    """A closed hypotrochoid (rolling circle r inside R, pen at distance d), integer R, r."""
    g = math.gcd(R, r)
    turns = r // g
    lobes = R // g
    n = max(400, lobes * per_lobe)
    pts = []
    for i in range(n):
        t = TAU * turns * i / n
        x = (R - r) * math.cos(t) + d * math.cos((R - r) / r * t)
        y = (R - r) * math.sin(t) - d * math.sin((R - r) / r * t)
        pts.append((x * scale, y * scale))
    return [(cx + x * math.cos(angle) - y * math.sin(angle), cy + x * math.sin(angle) + y * math.cos(angle)) for x, y in pts]


def offset_band(path, amp, waves, copies, spread=1.0):
    """Wave lines that follow a closed path (resampled evenly), swinging along its normal."""
    pts = G.resample(path + [path[0]], 4.0)[:-1]
    n = len(pts)
    normals = []
    for i in range(n):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        normals.append((-dy / L, dx / L))
    lines = []
    for k in range(copies):
        ph = spread * TAU * k / copies
        line = []
        for i in range(n):
            s = amp * math.sin(TAU * waves * i / n + ph)
            line.append((pts[i][0] + normals[i][0] * s, pts[i][1] + normals[i][1] * s))
        lines.append(line)
    return lines


def rounded_rect(x0, y0, x1, y1, r, per_corner=24):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -math.pi / 2), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, math.pi / 2), (x0 + r, y0 + r, math.pi)):
        pts += G.arc(cx, cy, r, a0, a0 + math.pi / 2, per_corner)
    return pts


def circle_pts(cx, cy, r, n=720):
    return [(cx + r * math.cos(TAU * i / n), cy + r * math.sin(TAU * i / n)) for i in range(n)]


def two_inks(rng, choices=(("deep green", "gold"), ("burgundy", "gold"), ("deep green", "burgundy"))):
    a, b = choices[rng.randrange(len(choices))]
    return P[a], P[b]


# ------------------------------------------------------------------ GR01


@design("GR01", "dense-rosette", "ornament", SIZE, 8)
def dense_rosette(rng):
    ink, ink2 = P["deep green"], P["gold"]
    doc = Doc(W, H)
    m = rng.choice((40, 44, 48))
    doc.group("outer-band").strokes(woven_band(CX, CY, 1640, 1640, 0.055, m, 18), ink, 6, closed=True)
    doc.group("outer-rims").strokes([circle_pts(CX, CY, 1790), circle_pts(CX, CY, 1500)], ink, 14, closed=True)
    R, r = rng.choice(((96, 35), (100, 37), (90, 31)))
    d = r * rng.uniform(0.95, 1.15)
    sc = 1180 / (R - r + d)
    doc.group("middle-rosette").strokes([hypotrochoid(CX, CY, R, r, d, sc)], ink2, 5, closed=True)
    m2 = rng.choice((18, 20, 22))
    doc.group("inner-band").strokes(woven_band(CX, CY, 520, 520, 0.16, m2, 10), ink, 5, closed=True)
    doc.group("centre").strokes([hypotrochoid(CX, CY, 24, 7, 6.5, 300 / 23.5)], ink2, 5, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR02


@design("GR02", "certificate-frame", "ornament", SIZE, 8)
def certificate_frame(rng):
    ink, ink2 = P["burgundy"], P["gold"]
    doc = Doc(W, H)
    m = 260
    outer = rounded_rect(320, 320, W - 320, H - 320, 160)
    mid = rounded_rect(420, 420, W - 420, H - 420, 110)
    inner = rounded_rect(640, 640, W - 640, H - 640, 60)
    doc.group("frame-rules").strokes([outer, inner, rounded_rect(700, 700, W - 700, H - 700, 40)], ink, 12, closed=True)
    doc.group("woven-border").strokes(offset_band(mid, 75, m, 8), ink, 5, closed=True)
    doc.group("inner-border").strokes(offset_band(rounded_rect(560, 560, W - 560, H - 560, 70), 28, 2 * m // 3, 5, spread=0.5), ink2, 4, closed=True)
    corners = []
    for cx, cy in ((530, 530), (W - 530, 530), (W - 530, H - 530), (530, H - 530)):
        corners.append(hypotrochoid(cx, cy, 30, 11, 9, 150 / 28))
    doc.group("corner-rosettes").strokes(corners, ink2, 5, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR03


@design("GR03", "four-corner-ornaments", "ornament", SIZE, 8)
def corner_ornaments(rng):
    ink, ink2 = P["deep green"], P["gold"]
    doc = Doc(W, H)
    fans, rims, roses = [], [], []
    waves = rng.choice((9, 10, 11))
    for k, (cx, cy) in enumerate(((300, 300), (W - 300, 300), (W - 300, H - 300), (300, H - 300))):
        a0 = k * math.pi / 2
        a1 = a0 + math.pi / 2
        for i in range(7):
            ph = TAU * i / 7
            for rr, amp in ((620, 0.11), (900, 0.07)):
                pts = []
                for j in range(361):
                    t = a0 + (a1 - a0) * j / 360
                    s = rr * (1 + amp * math.sin(waves * TAU * j / 360 + ph))
                    pts.append((cx + s * math.cos(t), cy + s * math.sin(t)))
                fans.append(pts)
        rims.append(G.arc(cx, cy, 1040, a0, a1, 120))
        rims.append(G.arc(cx, cy, 480, a0, a1, 80))
        mx = cx + 280 * math.cos(a0 + math.pi / 4)
        my = cy + 280 * math.sin(a0 + math.pi / 4)
        roses.append(hypotrochoid(mx, my, 28, 9, 8, 170 / 27))
    doc.group("corner-fans").strokes(fans, ink, 5)
    doc.group("corner-rims").strokes(rims, ink, 12)
    doc.group("corner-rosettes").strokes(roses, ink2, 5, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR04


def band_lines(x0, x1, yc, amp, waves, copies, rows=1, gap=0.0, spread=1.0):
    lines = []
    for row in range(rows):
        y = yc + (row - (rows - 1) / 2) * gap
        for k in range(copies):
            ph = spread * TAU * k / copies
            pts = []
            n = int((x1 - x0) / 5)
            for i in range(n + 1):
                x = x0 + (x1 - x0) * i / n
                pts.append((x, y + amp * math.sin(TAU * waves * i / n + ph)))
            lines.append(pts)
    return lines


@design("GR04", "three-divider-bands", "ornament", SIZE, 8)
def divider_bands(rng):
    ink, ink2 = P["burgundy"], P["gold"]
    doc = Doc(W, H)
    x0, x1 = 360, W - 360
    rules, waves_a, waves_b, ends = [], [], [], []
    # three lengths, long to short, so one set covers wide and narrow layouts
    # band 1: braided cord
    y = 1000
    waves_a += band_lines(x0 + 260, x1 - 260, y, 140, 34, 6)
    rules += [[(x0 + 260, y - 225), (x1 - 260, y - 225)], [(x0 + 260, y + 225), (x1 - 260, y + 225)]]
    ends += [hypotrochoid(x0 + 130, y, 30, 11, 10, 120 / 29), hypotrochoid(x1 - 130, y, 30, 11, 10, 120 / 29)]
    # band 2: double lattice
    y = 2000
    m0, m1 = x0 + 560, x1 - 560
    waves_b += band_lines(m0, m1, y - 125, 75, 38, 4, spread=0.5)
    waves_b += band_lines(m0, m1, y + 125, 75, 38, 4, spread=0.5)
    waves_a += band_lines(m0, m1, y, 215, 19, 3)
    rules += [[(m0, y - 300), (m1, y - 300)], [(m0, y + 300), (m1, y + 300)]]
    ends += [hypotrochoid(m0 - 150, y, 30, 11, 10, 120 / 29), hypotrochoid(m1 + 150, y, 30, 11, 10, 120 / 29)]
    # band 3: tapering wave
    y = 3000
    s0, s1 = x0 + 1040, x1 - 1040
    n = 900
    for k in range(9):
        ph = TAU * k / 9
        pts = []
        for i in range(n + 1):
            t = i / n
            env = math.sin(math.pi * t) ** 0.8
            pts.append((s0 + (s1 - s0) * t, y + 260 * env * math.sin(TAU * 14 * t + ph)))
        waves_a.append(pts)
    rules += [[(s0 - 140, y), (s0 + 120, y)], [(s1 - 120, y), (s1 + 140, y)]]
    doc.group("band-rules").strokes(rules, ink, 12)
    doc.group("band-waves").strokes(waves_a, ink, 5)
    doc.group("band-lattice").strokes(waves_b, ink2, 5)
    doc.group("band-ends").strokes(ends, ink2, 5, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR05


def rosette_centres(p, q):
    """The points of one tile where cos(2 pi p x / W) cos(2 pi q y / H) = -1: where the mesh
    of GR05 runs flattest. With p = q = 2 they form a diamond lattice of eight per tile."""
    out = []
    for i in range(2 * p):
        for j in range(2 * q):
            if (i + j) % 2:
                out.append((W * i / (2 * p), H * j / (2 * q)))
    return out


@design("GR05", "guilloche-mesh", "pattern", SIZE, 8)
def wave_mesh(rng):
    """A seamless guilloche tile: two families of crossing wave lines (a whole number of waves
    across the tile, a whole number of rows down it) whose swing is modulated by
    cos(2 pi p x / W) cos(2 pi q y / H), so the mesh opens into wide lenses and closes into
    near-straight runs in a diamond rhythm, with a gold rosette in a clearing at each flat
    point. Every term repeats every W x H, so the tile repeats exactly; it is drawn past the
    artboard, moved to where the fewest outlines run along the edges, and cut."""
    from shapely import affinity
    from shapely.geometry import box
    from shapely.ops import unary_union

    ink_a, ink_b, ink_c = P["deep green"], P["burgundy"], P["gold"]
    waves = rng.choice((10, 12))
    rows = rng.choice((36, 40))
    p = q = 2
    gap = H / rows
    swing = gap * rng.uniform(0.85, 0.95)
    reach, pad = 200.0, 600.0
    xs = np.linspace(-pad, W + pad, int((W + 2 * pad) / 6) + 1)
    extra = int(math.ceil(pad / gap)) + 2
    fam_a, fam_b = [], []
    for k in range(-extra, rows + extra):
        yb = (k + 0.5) * gap
        amp = swing * (0.6 + 0.4 * np.cos(TAU * p * xs / W) * math.cos(TAU * q * yb / H))
        wave = np.sin(TAU * waves * xs / W)
        fam_a.append(list(zip(xs.tolist(), (yb + amp * wave).tolist())))
        fam_b.append(list(zip(xs.tolist(), (yb - amp * wave).tolist())))
    R, r = rng.choice(((30, 11), (32, 13), (28, 9)))
    d = r * rng.uniform(0.85, 1.0)
    size = 230.0
    clear, roses, rings = [], [], []
    for cx, cy in rosette_centres(p, q):
        for kx in (-1, 0, 1):
            for ky in (-1, 0, 1):
                x, y = cx + kx * W, cy + ky * H
                if -pad - 400 < x < W + pad + 400 and -pad - 400 < y < H + pad + 400:
                    clear.append(G.circle(x, y, 320))
                    roses.append(hypotrochoid(x, y, R, r, d, size / (R - r + d)))
                    rings.append(circle_pts(x, y, 278, 360))
    clearing = unary_union(clear)
    line = 6.0
    layers = [
        ("mesh-a", G.thick_many(fam_a, line).difference(clearing), ink_a),
        ("mesh-b", G.thick_many(fam_b, line).difference(clearing), ink_b),
        ("rosettes", G.thick_many([pts + pts[:1] for pts in roses], 5.0).union(
            G.thick_many([pts + pts[:1] for pts in rings], 10.0)), ink_c),
    ]
    frame = box(0, 0, W, H)
    sx, sy = G.quiet_shift_cover([g for _, g, _ in layers], W, H, reach=reach)
    doc = Doc(W, H)
    for gid, g, ink in layers:
        doc.group(gid).fill(affinity.translate(g, sx, sy).intersection(frame).simplify(0.05), ink, line_width=5.0)
    return Art(doc)


# ------------------------------------------------------------------ GR06


@design("GR06", "scalloped-seal", "ornament", SIZE, 8)
def scalloped_seal(rng):
    ink, ink2 = P["burgundy"], P["gold"]
    doc = Doc(W, H)
    scallops = rng.choice((36, 40, 44))
    edge = []
    n = scallops * 30
    for i in range(n):
        t = TAU * i / n
        r = 1760 + 70 * abs(math.sin(scallops * t / 2))
        edge.append((CX + r * math.cos(t), CY + r * math.sin(t)))
    doc.group("scalloped-edge").strokes([edge, circle_pts(CX, CY, 1660), circle_pts(CX, CY, 900), circle_pts(CX, CY, 840)], ink, 12, closed=True)
    doc.group("seal-band").strokes(woven_band(CX, CY, 1280, 1280, 0.22, scallops, 12), ink, 5, closed=True)
    doc.group("seal-lattice").strokes(woven_band(CX, CY, 1580, 1580, 0.03, scallops * 2, 4), ink2, 4, closed=True)
    beads = []
    for i in range(scallops):
        t = TAU * (i + 0.5) / scallops
        beads.append(circle_pts(CX + 1760 * math.cos(t), CY + 1760 * math.sin(t), 26, 48))
    doc.group("seal-beads").strokes(beads, ink2, 8, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR07


@design("GR07", "layered-petal-lobes", "ornament", SIZE, 8)
def petal_lobes(rng):
    ink, ink2 = P["deep green"], P["gold"]
    doc = Doc(W, H)
    layers = []
    accents = []
    for lobes, R, depth, copies, target in ((12, 1800, 0.36, 9, layers), (8, 1250, 0.45, 7, accents), (6, 760, 0.5, 6, layers)):
        for k in range(copies):
            s = 1 - 0.035 * k
            pts = []
            n = lobes * 90
            for i in range(n):
                t = TAU * i / n
                r = R * s * (1 - depth + depth * abs(math.cos(lobes * t / 2)) ** 0.7)
                pts.append((CX + r * math.cos(t), CY + r * math.sin(t)))
            target.append(pts)
    doc.group("petal-layers").strokes(layers, ink, 6, closed=True)
    doc.group("petal-accents").strokes(accents, ink2, 6, closed=True)
    doc.group("centre-rosette").strokes([hypotrochoid(CX, CY, 21, 8, 7.5, 300 / 20.5)], ink2, 6, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR08


@design("GR08", "oval-guilloche-frame", "ornament", SIZE, 8)
def oval_frame(rng):
    ink, ink2 = P["burgundy"], P["deep green"]
    doc = Doc(W, H)
    rx, ry = 1260, 1630
    doc.group("oval-rules").strokes(
        [
            [(CX + (rx + 210) * math.cos(t), CY + (ry + 140) * math.sin(t)) for t in [TAU * i / 900 for i in range(900)]],
            [(CX + (rx - 190) * math.cos(t), CY + (ry - 190) * math.sin(t)) for t in [TAU * i / 900 for i in range(900)]],
        ],
        ink,
        12,
        closed=True,
    )
    oval = [(CX + rx * math.cos(TAU * i / 1600), CY + ry * math.sin(TAU * i / 1600)) for i in range(1600)]
    waves = rng.choice((60, 64, 68))
    doc.group("oval-band").strokes(offset_band(oval, 120, waves, 10), ink, 5, closed=True)
    oval2 = [(CX + (rx - 140) * math.cos(TAU * i / 1600), CY + (ry - 140) * math.sin(TAU * i / 1600)) for i in range(1600)]
    doc.group("oval-lattice").strokes(offset_band(oval2, 26, waves * 2, 4, spread=0.5), ink2, 4, closed=True)
    knots = [hypotrochoid(CX, CY - ry - 250, 28, 9, 8, 105 / 27), hypotrochoid(CX, CY + ry + 250, 28, 9, 8, 105 / 27)]
    doc.group("oval-knots").strokes(knots, ink2, 5, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR09


@design("GR09", "three-gear-rosettes", "ornament", SIZE, 8)
def three_rosettes(rng):
    ink, ink2 = P["deep green"], P["burgundy"]
    doc = Doc(W, H)
    specs = [((40, 13), 1.25), ((42, 17), 0.85), ((45, 19), 1.4)]
    centres = [(CX, 1150), (1150, 2850), (W - 1150, 2850)]
    roses, rims = [], []
    for ((R, r), dk), (cx, cy) in zip(specs, centres):
        d = r * dk
        sc = 900 / (R - r + d)
        roses.append(hypotrochoid(cx, cy, R, r, d, sc, angle=rng.uniform(0, TAU)))
        rims.append(circle_pts(cx, cy, 980))
        rims.append(circle_pts(cx, cy, 1010))
    doc.group("rosettes").strokes(roses, ink, 5, closed=True)
    doc.group("rosette-rims").strokes(rims, ink2, 8, closed=True)
    return Art(doc)


# ------------------------------------------------------------------ GR10


def looped_chain(path, rho, loops, sign=1, phase=0.0, taper=8.0):
    """A prolate trochoid that runs along an open path: a pen circle of radius rho turning
    `loops` times while its centre travels the path, tapered to nothing at both ends."""
    n = loops * 64
    pts = G.resample(path, G.length(path) / n)
    m = len(pts)
    out = []
    for i in range(m):
        t = i / (m - 1)
        x0, y0 = pts[max(i - 1, 0)]
        x1, y1 = pts[min(i + 1, m - 1)]
        L = math.hypot(x1 - x0, y1 - y0) or 1.0
        tx, ty = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -ty, tx
        psi = sign * TAU * loops * t + phase
        env = min(1.0, taper * t, taper * (1 - t))
        c, si = rho * env * math.cos(psi), rho * env * math.sin(psi)
        out.append((pts[i][0] + c * tx + si * nx, pts[i][1] + c * ty + si * ny))
    return out


def swag(xa, xb, y0, sag, n=160):
    return [(xa + (xb - xa) * i / n, y0 + sag * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]


@design("GR10", "looped-garland-swags", "ornament", SIZE, 8)
def looped_garland(rng):
    ink, ink2 = P["gold"], P["deep green"]
    doc = Doc(W, H)
    y0 = 1260
    hangs = [420 + (W - 840) * k / 3 for k in range(4)]
    # a shallow swag (about 0.4 of the span) reads as drapery; a deep one reads as a letter W
    sag = rng.uniform(0.38, 0.44) * (hangs[1] - hangs[0])
    loops = rng.choice((28, 30, 32))
    outer, inner, spines, drops, roses = [], [], [], [], []
    for xa, xb in zip(hangs, hangs[1:]):
        top = swag(xa + 70, xb - 70, y0, sag)
        low = swag(xa + 120, xb - 120, y0 + 50, sag + 230)
        spines.append(top)
        outer.append(looped_chain(top, 150, loops))
        inner.append(looped_chain(low, 80, loops + 10, sign=-1, phase=math.pi))
    for k, x in enumerate(hangs):
        length = 900 if k in (0, 3) else 1250
        drop = [(x, y0 + 120), (x, y0 + 120 + length)]
        drops.append(looped_chain(drop, 60, 12 if k in (0, 3) else 16, taper=5.0))
        spines.append(drop)
        roses.append(hypotrochoid(x, y0, 40, 13, 12, 130 / 39))
        roses.append(hypotrochoid(x, y0 + 120 + length + 70, 24, 7, 6, 64 / 23))
    doc.group("swag-loops").strokes(outer, ink, 6)
    doc.group("swag-inner-loops").strokes(inner + drops, ink2, 5)
    doc.group("swag-spines").strokes(spines, ink2, 10)
    doc.group("hang-rosettes").strokes(roses, ink, 5, closed=True)
    return Art(doc)
