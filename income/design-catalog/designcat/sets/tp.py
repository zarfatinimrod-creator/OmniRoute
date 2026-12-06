"""TP t-shirt designs: 20 line-art pieces, 5000 x 5500, transparent, graphite plus at most
one accent colour, no words (digits from the stroke alphabet only, in the puzzle and number
designs).

Every stroke is at least MIN_STROKE wide at full size, so the print keeps its lines.
The SVG drawn here is rendered to the print PNG by the build."""
import math

from shapely.affinity import rotate, scale, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .. import geom as G
from .. import objects as O
from .. import puzzles as Z
from ..glyphs import digit_lines
from ..palettes import TP_ACCENTS as A
from ..palettes import TP_INK as INK
from ..registry import Art, design
from ..svg import Doc
from .gr import hypotrochoid, wave_ring
from .pp import hex_centre, jigsaw_edge  # noqa: F401  (shared drawing helpers)

W, H = 5000, 5500
SIZE = (W, H)
CX, CY = W / 2, H / 2
TAU = math.tau
MIN_STROKE = 16
LINE = 44
FINE = 24


def new_doc():
    return Doc(W, H)


def check(doc):
    ms = doc.min_stroke
    if ms is not None and ms < MIN_STROKE:
        raise ValueError("stroke %.1f below the %d px floor" % (ms, MIN_STROKE))
    return doc


def pencil(doc, x, y, angle, length, width, accent, gid="pencil"):
    body, lines = O.pencil_outline(x, y, angle, length, width)
    doc.group(gid + "-paint").fill(body, accent)
    doc.group(gid + "-lines").strokes(lines, INK, max(FINE, width * 0.12))


def circle_pts(cx, cy, r, n=360):
    return [(cx + r * math.cos(TAU * i / n), cy + r * math.sin(TAU * i / n)) for i in range(n)]


def outline_of(poly):
    out = []
    for p in ([poly] if poly.geom_type == "Polygon" else list(poly.geoms)):
        out.append(list(p.exterior.coords))
        out += [list(h.coords) for h in p.interiors]
    return out


# ------------------------------------------------------------------ TP01


@design("TP01", "solved-sudoku-pencil", "pod", SIZE, 0)
def tp_sudoku(rng):
    acc = A["mustard"]
    givens, solution = Z.sudoku_puzzle("TP01:%d" % rng.getrandbits(32), 2, 28, 32)
    doc = new_doc()
    cs = 470
    x0, y0 = (W - 9 * cs) / 2, 330
    grid = []
    for k in range(10):
        wdt = 64 if k % 3 == 0 else 22
        grid.append(box(x0 + k * cs - wdt / 2, y0 - 32, x0 + k * cs + wdt / 2, y0 + 9 * cs + 32))
        grid.append(box(x0 - 32, y0 + k * cs - wdt / 2, x0 + 9 * cs + 32, y0 + k * cs + wdt / 2))
    doc.group("grid").fill(unary_union(grid), INK, line_width=22)
    g1, g2 = doc.group("given-digits"), doc.group("solved-digits")
    for i, ch in enumerate(solution):
        r, c = divmod(i, 9)
        cx, cy = x0 + (c + 0.5) * cs, y0 + (r + 0.5) * cs
        cid = "r%dc%d" % (r + 1, c + 1)
        if givens[i] != "0":
            g1.strokes(digit_lines(ch, cx, cy, cs * 0.56), INK, 46, pid="given-%s-%s" % (cid, ch))
        else:
            g2.strokes(digit_lines(ch, cx, cy, cs * 0.5), acc, 32, pid="entry-%s-%s" % (cid, ch))
    pencil(doc, 1050, 4980, -4, 3300, 260, acc)
    return Art(check(doc), puzzle={"type": "sudoku-solved", "givens": givens, "solution": solution}, notes={"accent": "mustard"})


# ------------------------------------------------------------------ TP02


@design("TP02", "heart-maze", "pod", SIZE, 0)
def tp_heart_maze(rng):
    acc = A["rose"]
    m = Z.heart_maze(rng, n=19)
    maze, n = m["maze"], m["n"]
    s = 4500 / n
    x0, y0 = (W - n * s) / 2, (H - n * s) / 2 + 100
    cells = set(maze.cells)
    walls = []
    for r, c in maze.cells:
        x, y = x0 + c * s, y0 + r * s
        sides = {
            (r - 1, c): [(x, y), (x + s, y)],
            (r + 1, c): [(x, y + s), (x + s, y + s)],
            (r, c - 1): [(x, y), (x, y + s)],
            (r, c + 1): [(x + s, y), (x + s, y + s)],
        }
        for nb, seg in sides.items():
            if nb in cells:
                if nb > (r, c) and not maze.open((r, c), nb):
                    walls.append(seg)
            else:
                if (r, c) == m["entrance"] and nb == (r - 1, c):
                    continue
                if (r, c) == m["exit"] and nb == (r + 1, c):
                    continue
                walls.append(seg)
    doc = new_doc()
    doc.group("maze-walls").strokes(walls, INK, 46, cap="square")
    er, ec = m["entrance"]
    xr, xc = m["exit"]
    ex, ey = x0 + (ec + 0.5) * s, y0 + er * s
    zx, zy = x0 + (xc + 0.5) * s, y0 + (xr + 1) * s
    arrows = [[(ex, ey - 330), (ex, ey - 60)], [(ex - 90, ey - 160), (ex, ey - 60), (ex + 90, ey - 160)]]
    arrows += [[(zx, zy + 60), (zx, zy + 300)], [(zx - 90, zy + 200), (zx, zy + 300), (zx + 90, zy + 200)]]
    doc.group("openings").strokes(arrows, acc, 40)
    return Art(check(doc), puzzle={"type": "maze", **Z.maze_record(m)}, notes={"accent": "rose"})


# ------------------------------------------------------------------ TP03


@design("TP03", "nonogram-cat", "pod", SIZE, 0)
def tp_nonogram_cat(rng):
    from .pp import nonogram_drawing

    acc = A["terracotta"]
    pic = Z.CAT
    grid, rows, cols = Z.nonogram_data(pic)
    state = [[1 if v == 1 else -1 for v in row] for row in grid]
    doc = new_doc()
    cs = 236
    x0 = (W - 15 * cs + 3.0 * cs) / 2
    y0 = (H - 15 * cs + 2.4 * cs) / 2
    nonogram_drawing(doc, pic, state, x0, y0, cs, INK, acc, cs * 0.42, cross=False, line_w=18, frame_w=40, clue_w=20)
    return Art(check(doc), puzzle={"type": "nonogram", "picture": pic, "rows": rows, "cols": cols, "shown": state}, notes={"accent": "terracotta"})


# ------------------------------------------------------------------ TP04


@design("TP04", "tangram-swan", "pod", SIZE, 0)
def tp_tangram_swan(rng):
    acc = A["sky"]
    u = 540
    x0, y0 = (W - 8 * u) / 2, 1100 + 6 * u
    pieces = {k: [(x0 + x * u, y0 - y * u) for x, y in v] for k, v in Z.TANGRAM_SWAN.items()}
    doc = new_doc()
    g = doc.group("pieces")
    for name, pts in pieces.items():
        poly = Polygon(pts).buffer(-26, join_style=2)
        g.fill(poly, acc, pid="piece-" + name)
    doc.group("piece-outlines").strokes([p + [p[0]] for p in pieces.values()], INK, 40)
    ripples = []
    for k, (wx, ww) in enumerate(((x0 - 200, 3200), (x0 + 900, 2600), (x0 + 300, 1900))):
        y = y0 + 260 + k * 230
        n = 200
        ripples.append([(wx + ww * i / n, y + 40 * math.sin(TAU * 6 * i / n)) for i in range(n + 1)])
    doc.group("water").strokes(ripples, INK, 36)
    # the key: the same seven pieces as one square, small, in the empty upper left
    k = 190
    kx, ky = 620, 900
    key = [[(kx + x * k, ky + y * k) for x, y in v] for v in Z.TANGRAM.values()]
    doc.group("square-key").strokes([p + [p[0]] for p in key], INK, 22)
    rec = {k: [list(p) for p in v] for k, v in Z.TANGRAM_SWAN.items()}
    return Art(check(doc), puzzle={"type": "tangram", "pieces": rec}, notes={"accent": "sky"})


# ------------------------------------------------------------------ TP05


@design("TP05", "jigsaw-piece-graph", "pod", SIZE, 0)
def tp_jigsaw(rng):
    acc = A["teal"]
    size = 2900
    x0, y0 = (W - size) / 2, (H - size) / 2
    a, b, c, d = (x0, y0), (x0 + size, y0), (x0 + size, y0 + size), (x0, y0 + size)
    signs = [rng.choice((1, -1)) for _ in range(4)]
    signs[0], signs[2] = 1, -1
    pts = jigsaw_edge(a, b, signs[0], 40)[:-1] + jigsaw_edge(b, c, signs[1], 40)[:-1] + jigsaw_edge(c, d, signs[2], 40)[:-1] + jigsaw_edge(d, a, signs[3], 40)[:-1]
    piece = rotate(Polygon(pts), rng.uniform(-8, 8), origin="centroid")
    doc = new_doc()
    minor, major = O.graph_paper(W, H, 145, 16, 30, every=4, x0=x0 % 145, y0=y0 % 145)
    inner = piece.buffer(-30)
    doc.group("graph-lines").fill(unary_union([minor, major]).intersection(inner), acc, line_width=16)
    doc.group("piece-outline").strokes(outline_of(piece), INK, 60)
    return Art(check(doc), notes={"accent": "teal"})


# ------------------------------------------------------------------ TP06


@design("TP06", "magic-square-ring", "pod", SIZE, 0)
def tp_magic_ring(rng):
    acc = A["mustard"]
    sq = Z.magic_square_3(rng)
    doc = new_doc()
    R = 2300
    cs = 780
    x0, y0 = CX - 1.5 * cs, CY - 1.5 * cs
    doc.group("ring").strokes([circle_pts(CX, CY, R), circle_pts(CX, CY, R - 120)], INK, 44, closed=True)
    grid = []
    for k in range(4):
        grid.append([(x0 + k * cs, y0), (x0 + k * cs, y0 + 3 * cs)])
        grid.append([(x0, y0 + k * cs), (x0 + 3 * cs, y0 + k * cs)])
    doc.group("grid").strokes(grid, INK, 44, cap="square")
    g = doc.group("numbers")
    for i, v in enumerate(sq):
        r, c = divmod(i, 3)
        g.strokes(digit_lines(str(v), x0 + (c + 0.5) * cs, y0 + (r + 0.5) * cs, cs * 0.5), INK, 54, pid="n-r%dc%d-%d" % (r + 1, c + 1, v))
    sums = []
    for k in range(8):
        t = TAU * k / 8 - math.pi / 2
        rr = R - 330
        sums += digit_lines("15", CX + rr * math.cos(t), CY + rr * math.sin(t), 190)
    doc.group("sums").strokes(sums, acc, 30)
    return Art(check(doc), puzzle={"type": "magic-square", "square": sq}, notes={"accent": "mustard"})


# ------------------------------------------------------------------ TP07


@design("TP07", "round-crossword-grid", "pod", SIZE, 0)
def tp_round_crossword(rng):
    acc = A["teal"]
    doc = new_doc()
    rings, sectors = 5, 16
    r0, r1 = 700, 2300
    radii = [r0 + (r1 - r0) * k / rings for k in range(rings + 1)]
    black = set()
    for k in range(rings):
        for j in range(sectors // 2):
            if rng.random() < 0.18:
                black.add((k, j))
                black.add((k, j + sectors // 2))
    fills = []
    for k, j in sorted(black):
        a0, a1 = TAU * j / sectors - math.pi / 2, TAU * (j + 1) / sectors - math.pi / 2
        pts = G.arc(CX, CY, radii[k + 1], a0, a1, 24) + G.arc(CX, CY, radii[k], a1, a0, 24)
        fills.append(Polygon(pts))
    doc.group("shaded-cells").fill(unary_union(fills), INK)
    lines = [circle_pts(CX, CY, r, 480) for r in radii]
    spokes = []
    for j in range(sectors):
        a = TAU * j / sectors - math.pi / 2
        spokes.append([(CX + r0 * math.cos(a), CY + r0 * math.sin(a)), (CX + r1 * math.cos(a), CY + r1 * math.sin(a))])
    doc.group("grid").strokes(lines, INK, 36, closed=True)
    doc.group("spokes").strokes(spokes, INK, 36)
    # numbered like a crossword: a cell gets a number when a word starts in it, a word being
    # a run of two or more open cells clockwise round a ring or inward along a spoke; the
    # numbers then run in reading order, top to bottom and left to right
    def open_cell(k, j):
        return 0 <= k < rings and (k, j % sectors) not in black

    starts = []
    for k in range(rings):
        for j in range(sectors):
            if not open_cell(k, j):
                continue
            inward = not open_cell(k + 1, j) and open_cell(k - 1, j)
            around = not open_cell(k, j - 1) and open_cell(k, j + 1)
            if inward or around:
                a = TAU * (j + 0.22) / sectors - math.pi / 2
                rr = radii[k + 1] - 90
                starts.append((CX + rr * math.cos(a), CY + rr * math.sin(a)))
    starts.sort(key=lambda p: (round(p[1] / 150), p[0]))
    nums = []
    for n, (x, y) in enumerate(starts, 1):
        nums += digit_lines(str(n), x, y, 90 if n > 9 else 100)
    doc.group("numbers").strokes(nums, INK, 18)
    doc.group("centre").fill(G.circle(CX, CY, r0 - 140, 240), acc)
    return Art(check(doc), notes={"accent": "teal"})


# ------------------------------------------------------------------ TP08


@design("TP08", "pencil-and-eraser", "pod", SIZE, 0)
def tp_pencil_eraser(rng):
    acc = A["terracotta"]
    doc = new_doc()
    pencil(doc, CX - 1650, CY + 1650, -45, 4700, 420, acc)
    w, h = 1500, 720
    er = box(-w / 2, -h / 2, w / 2, h / 2).buffer(-80).buffer(80)
    er = translate(rotate(er, 45, origin=(0, 0)), CX + 900, CY + 900)
    sleeve = translate(rotate(box(-w * 0.08, -h / 2, w * 0.36, h / 2), 45, origin=(0, 0)), CX + 900, CY + 900)
    doc.group("eraser-sleeve").fill(sleeve, acc)
    doc.group("eraser-lines").strokes(outline_of(er) + outline_of(sleeve), INK, 44)
    ring = [circle_pts(CX, CY + 60, 2350, 480)]
    doc.group("badge-ring").strokes(ring, INK, 44, closed=True)
    dots = unary_union([G.circle(CX + 2350 * math.cos(t), CY + 60 + 2350 * math.sin(t), 46, 32) for t in [TAU * (k + 0.5) / 24 for k in range(24)]])
    doc.group("badge-dots").fill(dots, acc)
    return Art(check(doc), notes={"accent": "terracotta"})


# ------------------------------------------------------------------ TP09


@design("TP09", "sunflower", "pod", SIZE, 0)
def tp_sunflower(rng):
    acc = A["mustard"]
    doc = new_doc()
    for gid in ("stem", "leaves", "leaf-veins"):
        doc.group(gid)
    fx, fy = CX, 1900
    petals, outl = [], []
    for ring_k, (n, L, wdt, off) in enumerate(((21, 1150, 330, 0.0), (21, 1000, 300, 0.5))):
        for i in range(n):
            a = TAU * (i + off) / n
            pts = []
            for j in range(41):
                t = j / 40
                r = 620 + L * t
                half = wdt * math.sin(math.pi * t) ** 0.8 / 2
                pts.append((r, half))
            pts += [(x, -y) for x, y in pts[::-1]]
            poly = Polygon(G.rot_pts(pts, a, fx, fy))
            petals.append(poly)
    back = unary_union(petals[21:])
    front = unary_union(petals[:21])
    doc.group("petals").fill(unary_union([back, front]), acc)
    doc.group("petal-lines").strokes(outline_of(front) + [l for p in petals[21:] for l in outline_of(p.difference(front))], INK, 30)
    seeds = []
    golden = math.pi * (3 - math.sqrt(5))
    for k in range(1, 420):
        r = 31 * math.sqrt(k)
        if r > 640:
            break
        a = k * golden
        seeds.append(G.circle(fx + r * math.cos(a), fy + r * math.sin(a), 13 + 0.022 * r, 16))
    doc.group("seed-head").fill(unary_union(seeds), INK)
    doc.group("seed-rim").strokes([circle_pts(fx, fy, 690)], INK, 34, closed=True)
    stem = [(fx, fy + 690), (fx - 60, 3300), (fx + 40, 4300), (fx, 5200)]
    stem = G.catmull(stem, 20)
    leaves = []
    for (sx, sy, ang, L) in ((fx - 20, 4150, 205, 1050), (fx + 25, 4600, -25, 950)):
        pts = []
        for j in range(41):
            t = j / 40
            pts.append((L * t, 260 * math.sin(math.pi * t) ** 0.9))
        pts += [(x, -y * 0.9) for x, y in pts[::-1]]
        leaves.append(Polygon(G.rot_pts(pts, math.radians(ang), sx, sy)))
        leaves_mid = [G.rot_pts([(0, 0), (L * 0.85, 0)], math.radians(ang), sx, sy)]
        doc.group("leaf-veins").strokes(leaves_mid, INK, 26)
    doc.group("leaves").strokes([l for p in leaves for l in outline_of(p)], INK, 34)
    doc.group("stem").strokes([stem], INK, 44)
    return Art(check(doc), notes={"accent": "mustard"})


# ------------------------------------------------------------------ TP10


@design("TP10", "fern-frond", "pod", SIZE, 0)
def tp_fern(rng):
    acc = A["sage"]
    doc = new_doc()
    # the stem turns steadily to the right as it grows, so the frond arches over
    n, total = 240, 5600
    turn = rng.uniform(112, 120)
    rachis, x, y = [(0.0, 0.0)], 0.0, 0.0
    for i in range(n):
        h = math.radians(-100 + turn * (i / n) ** 1.6)
        x += math.cos(h) * total / n
        y += math.sin(h) * total / n
        rachis.append((x, y))
    leaflets, veins = [], []
    pairs = 21

    def pinna(Ls):
        # a fern pinna is cut into rounded lobes (pinnules) down both edges, the lobes
        # shrinking toward its tip; the two edges are offset by half a lobe
        m = max(4, int(Ls / 95))
        top, bottom = [], []
        for j in range(121):
            u = j / 120
            base = 0.135 * Ls * (1 - u) ** 0.65 * min(1.0, u / 0.06)
            lobe_t = 0.4 + 0.6 * abs(math.cos(math.pi * m * u))
            lobe_b = 0.4 + 0.6 * abs(math.sin(math.pi * m * u))
            top.append((Ls * u, base * lobe_t))
            bottom.append((Ls * u, -base * lobe_b))
        return top + bottom[::-1]

    for k in range(pairs):
        t = 0.04 + 0.92 * k / pairs
        idx = int(t * n)
        x, y = rachis[idx]
        x2, y2 = rachis[idx + 1]
        heading = math.atan2(y2 - y, x2 - x)
        # longest a little above the base, short at the base and toward the tip
        L = 1450 * math.sin(math.pi * (0.16 + 0.8 * (1 - t))) ** 0.7 * (1 - 0.55 * t)
        for side in (1, -1):
            # side 1 faces the inside of the arch, where pinnae crowd: shorter, more forward
            a = heading + side * math.radians(50 if side == 1 else 64)
            Ls = L * (0.62 if side == 1 else 1.0)
            leaflets.append(Polygon(G.rot_pts(pinna(Ls), a, x, y)).buffer(0))
            veins.append(G.rot_pts([(0, 0), (Ls * 0.85, 0)], a, x, y))
    stem = G.catmull(rachis[::8] + [rachis[-1]], 6)
    # fit the frond into the print area with room for the strokes
    leaf_u = unary_union(leaflets)
    bx0, by0, bx1, by1 = leaf_u.union(LineString(stem)).bounds
    k = min((W - 700) / (bx1 - bx0), (H - 700) / (by1 - by0))
    ox, oy = (W - k * (bx1 - bx0)) / 2 - k * bx0, (H - k * (by1 - by0)) / 2 - k * by0

    def fit(pts):
        return [(ox + k * px, oy + k * py) for px, py in pts]

    leaf_u = translate(scale(leaf_u, k, k, origin=(0, 0)), ox, oy)
    doc.group("leaflets").fill(leaf_u, acc)
    doc.group("leaflet-lines").strokes(outline_of(leaf_u), INK, 22)
    doc.group("veins").strokes([fit(v) for v in veins], INK, 18)
    doc.group("rachis").strokes([fit(stem)], INK, 40)
    # a young frond still coiled (a fiddlehead) beside the base: a short stem that rolls
    # into a shrinking spiral
    bx, by = fit([rachis[0]])[0]
    fx = bx + 1150
    shoot = G.catmull([(fx, by), (fx + 70, by - 450), (fx - 10, by - 900), (fx + 110, by - 1250)], 10)
    cx, cy, r0 = fx + 110 - 330, by - 1250, 330
    coil = [(cx + r0 * math.exp(-0.17 * a) * math.cos(a), cy - r0 * math.exp(-0.17 * a) * math.sin(a))
            for a in (2.3 * math.pi * i / 89 for i in range(90))]
    young = LineString(shoot + coil[1:]).buffer(58, quad_segs=12)
    doc.group("fiddlehead").fill(young.difference(leaf_u.buffer(60)), acc)
    doc.group("fiddlehead-lines").strokes(outline_of(young.difference(leaf_u.buffer(60))), INK, 22)
    return Art(check(doc), notes={"accent": "sage"})


# ------------------------------------------------------------------ TP11


@design("TP11", "dandelion-seeds", "pod", SIZE, 0)
def tp_dandelion(rng):
    acc = A["sky"]
    doc = new_doc()
    hx, hy = CX - 400, 2100
    rays, tips = [], []
    golden = math.pi * (3 - math.sqrt(5))
    count = 110
    for k in range(count):
        z = 1 - 2 * (k + 0.5) / count
        a = k * golden
        rxy = math.sqrt(1 - z * z)
        dx, dy = math.cos(a) * rxy, z
        if dy > 0.82:
            continue
        L = 1250
        ex, ey = hx + dx * L, hy - dy * L
        rays.append([(hx + dx * 140, hy - dy * 140), (ex, ey)])
        for s in (-1, 0, 1):
            ang = math.atan2(-dy, dx) + s * 0.32
            tips.append([(ex, ey), (ex + 120 * math.cos(ang), ey + 120 * math.sin(ang))])
    doc.group("seed-rays").strokes(rays, INK, 18)
    doc.group("seed-tufts").strokes(tips, INK, 18)
    doc.group("seed-head").fill(G.circle(hx, hy, 170, 64), acc)
    stem = G.catmull([(hx, hy + 170), (hx + 120, 3400), (hx + 40, 4500), (hx + 160, 5200)], 20)
    doc.group("stem").strokes([stem], INK, 46)
    flyers = []
    tuft = []
    for (fx, fy, ang) in ((3900, 900, -0.5), (4300, 1700, -0.9), (3700, 2950, -0.3), (3350, 4300, -0.7), (4250, 3800, -1.1)):
        L = 520
        ex, ey = fx + L * math.cos(ang), fy + L * math.sin(ang)
        flyers.append([(fx, fy), (ex, ey)])
        for s in range(-3, 4):
            a2 = ang + s * 0.28
            tuft.append([(ex, ey), (ex + 200 * math.cos(a2), ey + 200 * math.sin(a2))])
        doc.group("flying-seeds").fill(G.ellipse(fx, fy, 60, 26, ang, 32), acc)
    doc.group("flying-stalks").strokes(flyers + tuft, INK, 18)
    return Art(check(doc), notes={"accent": "sky"})


# ------------------------------------------------------------------ TP12


def rose_petals(cx, cy, R, k, angle=0.0):
    """Petals of the rose curve r = R cos(k t), each as its own polygon."""
    n_pet = k if k % 2 else 2 * k
    polys = []
    for j in range(n_pet):
        # odd k: k petals spread over the full turn; even k: 2k petals, pi/k apart
        c = j * 2 * math.pi / k if k % 2 else j * math.pi / k
        pts = []
        for i in range(41):
            t = c - math.pi / (2 * k) + (math.pi / k) * i / 40
            r = R * math.cos(k * (t - c))
            pts.append((cx + r * math.cos(t + angle), cy + r * math.sin(t + angle)))
        poly = Polygon(pts).buffer(0)
        if not poly.is_empty:
            polys.append(poly)
    return polys


@design("TP12", "rose-curve-bouquet", "pod", SIZE, 0)
def tp_rose_bouquet(rng):
    acc = A["rose"]
    doc = new_doc()
    R = 2350
    cx, cy = CX, CY
    flowers = [(cx - 950, cy - 1050, 640, 5), (cx + 600, cy - 1250, 600, 3), (cx + 1250, cy - 50, 560, 4), (cx - 1300, cy + 150, 520, 7), (cx - 50, cy - 150, 560, 6)]
    gather = (cx, cy + 1500)
    stems, petals, outlines, centres = [], [], [], []
    for fx, fy, fr, k in flowers:
        ps = rose_petals(fx, fy, fr, k, rng.uniform(0, TAU))
        petals += ps
        for p in ps:
            outlines += outline_of(p)
        centres.append(G.circle(fx, fy, 70, 32))
        stems.append(G.catmull([(fx, fy + fr * 0.2), ((fx + gather[0]) / 2 + (fy - gather[1]) * 0.05, (fy + gather[1]) / 2), gather], 16))
    stems.append(G.catmull([gather, (cx + 40, cy + 1900), (cx - 30, cy + 2150)], 12))
    doc.group("stems").strokes(stems, INK, 34)
    doc.group("petals").fill(unary_union(petals), acc)
    doc.group("petal-lines").strokes(outlines, INK, 24)
    doc.group("flower-centres").fill(unary_union(centres), INK)
    tie = [[(gather[0] - 180, gather[1] + 120), (gather[0] + 180, gather[1] + 40)], [(gather[0] - 180, gather[1] + 40), (gather[0] + 180, gather[1] + 120)]]
    doc.group("ribbon").strokes(tie, INK, 34)
    # an arched window frame: straight sides, a round top, a flat sill
    aw, top_c, sill = 2050, cy - 300, cy + R
    arch = [(cx - aw, sill), (cx + aw, sill)] + [(cx + aw * math.cos(t), top_c - aw * math.sin(t)) for t in (math.pi * i / 240 for i in range(241))]
    doc.group("frame").strokes([arch], INK, 44, closed=True)
    return Art(check(doc), notes={"accent": "rose"})


# ------------------------------------------------------------------ TP13


@design("TP13", "mushroom-cluster", "pod", SIZE, 0)
def tp_mushrooms(rng):
    acc = A["terracotta"]
    doc = new_doc()
    ground = 4700
    shrooms = [(CX - 900, 1500, 1000, 2.6), (CX + 700, 1100, 820, 3.4), (CX + 1650, 650, 520, 2.2), (CX - 1850, 600, 480, 4.0)]
    caps, lines, stems, spots = [], [], [], []
    for x, height, rad, ex in shrooms:
        top = ground - height
        stem = Polygon([(x - rad * 0.22, ground), (x - rad * 0.16, top + 60), (x + rad * 0.16, top + 60), (x + rad * 0.24, ground)])
        stems.append(stem)
        pts = []
        for i in range(61):
            t = math.pi + math.pi * i / 60
            c, s = math.cos(t), math.sin(t)
            px = rad * math.copysign(abs(c) ** (2 / ex), c)
            py = rad * 0.75 * math.copysign(abs(s) ** (2 / ex), s)
            pts.append((x + px, top + 80 + py))
        cap = Polygon(pts).buffer(0)
        caps.append(cap)
        for k in range(-4, 5):
            gx = x + k * rad * 0.18
            lines.append([(gx, top + 110), (x + k * rad * 0.06, top + 230)])
        for (sx, sy, sr) in ((-0.45, -0.38, 0.12), (0.1, -0.55, 0.09), (0.5, -0.25, 0.1), (-0.05, -0.2, 0.07)):
            spots.append(G.circle(x + sx * rad, top + 80 + sy * rad * 0.75, sr * rad, 32))
    doc.group("caps").fill(unary_union(caps).difference(unary_union(spots)), acc)
    doc.group("cap-lines").strokes([l for c in caps for l in outline_of(c)] + [l for s in spots for l in outline_of(s)], INK, 34)
    doc.group("gills").strokes(lines, INK, 22)
    doc.group("stems").strokes([l for s in stems for l in outline_of(s.difference(unary_union(caps)))], INK, 34)
    grass = [[(CX - 2300, ground), (CX + 2300, ground)]]
    for k in range(18):
        gx = CX - 2200 + k * 260 + rng.uniform(-40, 40)
        gh = rng.uniform(140, 300)
        grass.append([(gx, ground), (gx + rng.uniform(-60, 60), ground - gh)])
    doc.group("ground").strokes(grass, INK, 30)
    # a crescent moon over the cluster
    moon = G.circle(3950, 1150, 520, 96).difference(G.circle(3730, 1000, 450, 96))
    doc.group("moon").fill(moon, acc)
    doc.group("moon-line").strokes(outline_of(moon), INK, 34)
    return Art(check(doc), notes={"accent": "terracotta"})


# ------------------------------------------------------------------ TP14


@design("TP14", "eucalyptus-branch", "pod", SIZE, 0)
def tp_eucalyptus(rng):
    acc = A["sage"]
    doc = new_doc()
    branch = [(1100 + 2600 * t + 500 * math.sin(2.2 * t), 5150 - 4800 * t + 300 * math.sin(3.1 * t)) for t in [i / 100 for i in range(101)]]
    branch = [(x - 400, y) for x, y in branch]
    leaves, veins, stalks = [], [], []
    for k in range(15):
        t = 0.06 + 0.9 * k / 15
        idx = int(t * 100)
        x, y = branch[idx]
        side = 1 if k % 2 else -1
        x2, y2 = branch[min(idx + 1, 100)]
        heading = math.atan2(y2 - y, x2 - x)
        a = heading + side * math.radians(80)
        r = 430 * (1 - 0.45 * t)
        sx, sy = x + math.cos(a) * 140, y + math.sin(a) * 140
        lx, ly = x + math.cos(a) * (140 + r), y + math.sin(a) * (140 + r)
        leaves.append(G.ellipse(lx, ly, r, r * 0.86, a, 64))
        stalks.append([(x, y), (sx, sy)])
        veins.append([(sx, sy), (lx + math.cos(a) * r * 0.6, ly + math.sin(a) * r * 0.6)])
    doc.group("leaves").fill(unary_union(leaves), acc)
    doc.group("leaf-lines").strokes([l for p in leaves for l in outline_of(p)], INK, 30)
    doc.group("veins").strokes(veins, INK, 20)
    doc.group("branch").strokes([branch] + stalks, INK, 40)
    return Art(check(doc), notes={"accent": "sage"})


# ------------------------------------------------------------------ TP15


@design("TP15", "rosette-badge", "pod", SIZE, 0)
def tp_rosette_badge(rng):
    acc = A["teal"]
    doc = new_doc()
    spikes = 24
    star = []
    for i in range(spikes * 2):
        t = TAU * i / (spikes * 2) - math.pi / 2
        r = 2350 if i % 2 == 0 else 2050
        star.append((CX + r * math.cos(t), CY + r * math.sin(t)))
    doc.group("badge-edge").strokes([star], INK, 44, closed=True)
    doc.group("badge-rings").strokes([circle_pts(CX, CY, 1880, 480), circle_pts(CX, CY, 1760, 480)], INK, 30, closed=True)
    doc.group("rosette").strokes([hypotrochoid(CX, CY, 48, 17, 15, 1600 / 46)], acc, 18, closed=True)
    doc.group("rosette-core").strokes([hypotrochoid(CX, CY, 20, 7, 6, 520 / 19)], INK, 18, closed=True)
    return Art(check(doc), notes={"accent": "teal"})


# ------------------------------------------------------------------ TP16


@design("TP16", "isometric-cube-stack", "pod", SIZE, 0)
def tp_cubes(rng):
    acc = A["sky"]
    doc = new_doc()
    s = 760
    dx, dy = s * math.cos(math.radians(30)), s * math.sin(math.radians(30))
    base_x, base_y = CX, 3130

    def iso(i, j, k):
        return (base_x + (i - j) * dx, base_y + (i + j) * dy - k * s)

    cubes = [(i, j, 0) for i in range(3) for j in range(3) if i + j <= 2] + [(0, 0, 1), (1, 0, 1), (0, 1, 1), (0, 0, 2)]
    # front to back: a face shows only where no nearer cube already covers it
    visible_top, visible_right, edges = [], [], []
    covered = Polygon()
    for i, j, k in sorted(cubes, key=lambda c: (c[0] + c[1] + c[2], c[2]), reverse=True):
        top = Polygon([iso(i, j, k + 1), iso(i + 1, j, k + 1), iso(i + 1, j + 1, k + 1), iso(i, j + 1, k + 1)])
        right = Polygon([iso(i + 1, j, k + 1), iso(i + 1, j + 1, k + 1), iso(i + 1, j + 1, k), iso(i + 1, j, k)])
        left = Polygon([iso(i, j + 1, k + 1), iso(i + 1, j + 1, k + 1), iso(i + 1, j + 1, k), iso(i, j + 1, k)])
        for face, bucket in ((top, visible_top), (right, visible_right), (left, None)):
            vis = face.difference(covered)
            if vis.area < 1:
                continue
            if bucket is not None:
                bucket.append(vis)
            edges += outline_of(vis.buffer(0))
        covered = unary_union([covered, top, right, left]).buffer(0.5)
    doc.group("top-faces").fill(unary_union(visible_top), acc)
    hatch = []
    for k in range(-60, 60):
        y = k * 70
        hatch.append(LineString([(0, y), (W, y + W * 0.577)]))
    hatch_geom = unary_union(visible_right).buffer(-40)
    lines = []
    for h in hatch:
        cut = h.intersection(hatch_geom)
        for seg in ([cut] if cut.geom_type == "LineString" else list(getattr(cut, "geoms", []))):
            if seg.geom_type == "LineString" and seg.length > 40:
                lines.append(list(seg.coords))
    doc.group("side-hatching").strokes(lines, INK, 18)
    doc.group("cube-edges").strokes(edges, INK, 40)
    return Art(check(doc), notes={"accent": "sky"})


# ------------------------------------------------------------------ TP17


@design("TP17", "golden-ratio-spiral", "pod", SIZE, 0)
def tp_golden(rng):
    acc = A["mustard"]
    doc = new_doc()
    # a 34 x 55 Fibonacci rectangle (55 / 34 = 1.618, the golden ratio to three places)
    u = 4400 / 55
    x, y, w, h = (W - 34 * u) / 2, (H - 55 * u) / 2, 34 * u, 55 * u
    rects, arcs, labels = [], [], []
    rects.append([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    # cut squares from the top, right, bottom and left in turn (sides 34, 21, 13, 8, 5, 3, 2,
    # 1, 1); each square holds a quarter arc centred on one corner and the arcs join into one
    # spiral. Squares of side 5 and up carry their side, written by that corner.
    for k in range(9):
        direction = k % 4
        if direction == 0:
            s = w
            corner, inward = (x, y + s), (1, -1)
            arcs.append(G.arc(x, y + s, s, 1.5 * math.pi, 2 * math.pi, 60))
            rects.append([(x, y + s), (x + w, y + s)])
            y, h = y + s, h - s
        elif direction == 1:
            s = h
            corner, inward = (x + w - s, y), (1, 1)
            arcs.append(G.arc(x + w - s, y, s, 0, 0.5 * math.pi, 60))
            rects.append([(x + w - s, y), (x + w - s, y + h)])
            w = w - s
        elif direction == 2:
            s = w
            corner, inward = (x + s, y + h - s), (-1, 1)
            arcs.append(G.arc(x + s, y + h - s, s, 0.5 * math.pi, math.pi, 60))
            rects.append([(x, y + h - s), (x + w, y + h - s)])
            h = h - s
        else:
            s = h
            corner, inward = (x + s, y + s), (-1, -1)
            arcs.append(G.arc(x + s, y + s, s, math.pi, 1.5 * math.pi, 60))
            rects.append([(x + s, y), (x + s, y + h)])
            x, w = x + s, w - s
        side = round(s / u)
        if side >= 5:
            size = max(120.0, 0.14 * s)
            cx, cy = corner[0] + inward[0] * 0.3 * s, corner[1] + inward[1] * 0.3 * s
            labels.append((digit_lines(str(side), cx, cy, size), max(18.0, size * 0.1)))
    spiral = []
    for a in arcs:
        spiral += a if not spiral else a[1:]
    doc.group("squares").strokes(rects[1:], INK, 30)
    doc.group("frame").strokes([rects[0]], INK, 46, closed=True)
    g = doc.group("side-numbers")
    for lines, width in labels:
        g.strokes(lines, INK, width)
    doc.group("spiral").strokes([spiral], acc, 50)
    # ruler ticks one unit apart along the top and left sides, long at the Fibonacci numbers
    fx, fy = rects[0][0]
    fib = {1, 2, 3, 5, 8, 13, 21, 34, 55}
    ticks = [[(fx + i * u, fy - 70), (fx + i * u, fy - 70 - (150 if i in fib else 60))] for i in range(35)]
    ticks += [[(fx - 70, fy + i * u), (fx - 70 - (150 if i in fib else 60), fy + i * u)] for i in range(56)]
    doc.group("ruler-ticks").strokes(ticks, INK, 18, cap="butt")
    return Art(check(doc), notes={"accent": "mustard"})


# ------------------------------------------------------------------ TP18


@design("TP18", "wave-circle", "pod", SIZE, 0)
def tp_wave_circle(rng):
    acc = A["terracotta"]
    doc = new_doc()
    rings_ink, rings_acc = [], []
    for k in range(16):
        r = 260 + k * 125
        waves = 6 + 2 * k
        ring = wave_ring(CX, CY, r, r, 0.035 * (1 - k / 22), waves, k * 0.4, n=720)
        (rings_acc if k % 3 == 2 else rings_ink).append(ring)
    doc.group("wave-rings").strokes(rings_ink, INK, 30, closed=True)
    doc.group("accent-rings").strokes(rings_acc, acc, 40, closed=True)
    doc.group("rim").strokes([circle_pts(CX, CY, 2300, 480)], INK, 50, closed=True)
    doc.group("centre").fill(G.circle(CX, CY, 120, 64), acc)
    return Art(check(doc), notes={"accent": "terracotta"})


# ------------------------------------------------------------------ TP19


def _ridge_x(a, b, y):
    """x where the ridge segment a-b crosses height y."""
    t = (y - a[1]) / (b[1] - a[1])
    return a[0] + t * (b[0] - a[0])


def tp19_lines():
    """TP19's ridge, snow lines and sun arcs. Every snow line starts and ends on the ridge,
    and every sun arc runs until it meets the ridge line itself: its end lies on the ridge,
    under the ridge stroke (drawn on top), so the sun sets behind the mountain and no arc
    stops short in the open sky."""
    base = 4000
    ridge = [(500, base), (1500, 2500), (2050, 3050), (2900, 1500), (3800, 2650), (4500, base)]
    mountain = Polygon(ridge)
    sun_lines = []
    # radii keep clear of 760-900 px: the left slope passes 795 px from the sun centre and
    # the summit 851 px, so an arc there would graze the ridge in a thin sliver; the inner
    # three end on the right slope, the outer two rise over the summit
    for r in (400, 560, 720, 980, 1240):
        # the whole circle, so each arc runs on until it meets the mountain on both sides;
        # it starts at its lowest point, which lies inside the mountain, so no arc is split
        cut = LineString(G.arc(3450, 2150, r, math.pi / 2, math.pi / 2 + TAU, 480)).difference(mountain)
        for seg in ([cut] if cut.geom_type == "LineString" else list(getattr(cut, "geoms", []))):
            if seg.length > 30:
                sun_lines.append(list(seg.coords))
    p = ridge
    snow = [[(_ridge_x(p[2], p[3], 2100), 2100), (2760, 2250), (2900, 2050), (3060, 2280), (_ridge_x(p[3], p[4], 2100), 2100)],
            [(_ridge_x(p[0], p[1], 2920), 2920), (1500, 2750), (_ridge_x(p[1], p[2], 2830), 2830)]]
    return ridge, snow, sun_lines


@design("TP19", "mountain-sun-arcs", "pod", SIZE, 0)
def tp_mountain(rng):
    acc = A["terracotta"]
    doc = new_doc()
    ridge, snow, sun_lines = tp19_lines()
    doc.group("sun-arcs").strokes(sun_lines, acc, 40)
    doc.group("ridge").strokes([ridge] + snow, INK, 48)
    lines = []
    for k in range(5):
        y = 4000 + 180 + k * 170
        x0 = 600 + k * 260
        lines.append([(x0, y), (W - x0, y)])
    doc.group("ground-lines").strokes(lines, INK, 38)
    return Art(check(doc), notes={"accent": "terracotta"})


# ------------------------------------------------------------------ TP20


@design("TP20", "orbit-ellipses", "pod", SIZE, 0)
def tp_orbits(rng):
    acc = A["sky"]
    doc = new_doc()
    orbits, planets = [], []
    for k in range(6):
        a = 860 + k * 270
        b = a * 0.6
        ang = math.radians(-14)
        orbits.append([(CX + a * math.cos(t) * math.cos(ang) - b * math.sin(t) * math.sin(ang), CY + a * math.cos(t) * math.sin(ang) + b * math.sin(t) * math.cos(ang)) for t in [TAU * i / 480 for i in range(480)]])
        t = rng.uniform(0, TAU)
        px = CX + a * math.cos(t) * math.cos(ang) - b * math.sin(t) * math.sin(ang)
        py = CY + a * math.cos(t) * math.sin(ang) + b * math.sin(t) * math.cos(ang)
        planets.append(G.circle(px, py, 110 + 30 * (k % 3), 48))
    doc.group("orbits").strokes(orbits, INK, 30, closed=True)
    pl = unary_union(planets)
    doc.group("planets").fill(pl, acc)
    doc.group("planet-lines").strokes(outline_of(pl), INK, 26)
    doc.group("centre").fill(G.circle(CX, CY, 330, 96), INK)
    doc.group("centre-ring").strokes([circle_pts(CX, CY, 470)], acc, 34, closed=True)
    return Art(check(doc), notes={"accent": "sky"})
