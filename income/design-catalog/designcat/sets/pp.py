"""PP Pencil and Paper: puzzle graphics, 4000 x 4000, category 9.

Every puzzle is made and checked in designcat.puzzles first; the drawing only shows that
data. Digits come from the stroke alphabet (no fonts). The paper is its own group
("paper") so a buyer can delete it."""
import math

from shapely.geometry import LineString, Polygon, box
from shapely.ops import linemerge, unary_union

from .. import geom as G
from .. import objects as O
from .. import puzzles as Z
from ..glyphs import digit_lines
from ..palettes import PP as P
from ..registry import Art, design
from ..svg import Doc

W = H = 4000
SIZE = (W, H)
TAU = math.tau

PENCIL = {
    "paint": P["pencil yellow"],
    "shade": P["deep yellow"],
    "wood": P["wood"],
    "lead": P["graphite"],
    "metal": P["steel"],
    "rubber": P["eraser pink"],
}


def page(lines=False):
    doc = Doc(W, H).background(P["paper"], gid="paper")
    if lines:
        minor, major = O.graph_paper(W, H, 100, 4, 8, every=5, x0=0, y0=0)
        g = doc.group("graph-paper")
        g.fill(minor, P["graph blue"])
        g.fill(major, P["graph blue"])
    return doc


# every object keeps 3 % of the artboard clear at each edge (only the paper and the graph
# paper run to the edge)
MARGIN = round(0.03 * W)


def pencil_fits(x, y, angle, length=1500, width=130, margin=MARGIN):
    x0, y0, x1, y1 = unary_union([p for _, p in O.pencil_parts(x, y, angle, length, width, PENCIL)]).bounds
    return x0 >= margin and y0 >= margin and x1 <= W - margin and y1 <= H - margin


def add_pencil(doc, x, y, angle, length=1500, width=130, gid="pencil"):
    if not pencil_fits(x, y, angle, length, width):
        raise ValueError("pencil comes within %d px of the artboard edge" % MARGIN)
    g = doc.group(gid)
    for colour, poly in O.pencil_parts(x, y, angle, length, width, PENCIL):
        g.fill(poly, colour)


def cell_id(r, c):
    return "r%dc%d" % (r + 1, c + 1)


# ------------------------------------------------------------------ PP01


@design("PP01", "sudoku-in-progress", "puzzle", SIZE, 9)
def sudoku_in_progress(rng):
    data = Z.sudoku_in_progress("PP01:%d" % rng.getrandbits(32), rng, entered=16, marked=12)
    doc = page()
    cs = 360
    x0, y0 = (W - 9 * cs) / 2, 330
    grid = doc.group("grid")
    thin, thick_w = 7, 20
    for k in range(10):
        wdt = thick_w if k % 3 == 0 else thin
        grid.fill(box(x0 + k * cs - wdt / 2, y0 - thick_w / 2, x0 + k * cs + wdt / 2, y0 + 9 * cs + thick_w / 2), P["graphite"])
        grid.fill(box(x0 - thick_w / 2, y0 + k * cs - wdt / 2, x0 + 9 * cs + thick_w / 2, y0 + k * cs + wdt / 2), P["graphite"])
    givens = doc.group("given-digits")
    entries = doc.group("pencil-digits")
    marks = doc.group("candidate-marks")
    for i, ch in enumerate(data["givens"]):
        r, c = divmod(i, 9)
        cx, cy = x0 + (c + 0.5) * cs, y0 + (r + 0.5) * cs
        if ch != "0":
            givens.strokes(digit_lines(ch, cx, cy, cs * 0.56), P["graphite"], 24, pid="given-%s-%s" % (cell_id(r, c), ch))
    for key, d in data["entries"].items():
        r, c = divmod(int(key), 9)
        cx, cy = x0 + (c + 0.5) * cs, y0 + (r + 0.5) * cs
        lines = digit_lines(str(d), cx, cy, cs * 0.5)
        a = rng.uniform(-0.08, 0.08)
        lines = [G.rot_pts(G.move_pts(l, -cx, -cy), a, cx, cy) for l in lines]
        entries.strokes(lines, P["graphite"], 11, pid="entry-%s-%d" % (cell_id(r, c), d))
    for key, ds in data["marks"].items():
        r, c = divmod(int(key), 9)
        lines = []
        for d in ds:
            sr, sc = divmod(d - 1, 3)
            mx = x0 + c * cs + (sc + 0.5) * cs / 3
            my = y0 + r * cs + (sr + 0.5) * cs / 3
            lines += digit_lines(str(d), mx, my, cs * 0.23)
        marks.strokes(lines, P["graphite"], 7, pid="marks-%s-%s" % (cell_id(r, c), "".join(map(str, ds))))
    add_pencil(doc, 2300, 3800, -5, length=1300, width=120)
    return Art(doc, puzzle={"type": "sudoku-in-progress", **data})


# ------------------------------------------------------------------ PP02


def _circ_walls(m, cx, cy, u):
    maze, counts, rings = m["maze"], m["counts"], m["rings"]
    off = -math.pi / 2
    lines = []
    for k in range(1, rings):
        n = counts[k]
        for j in range(n):
            a = off + TAU * (j + 1) / n
            if n > 1 and not maze.open((k, j), (k, (j + 1) % n)):
                lines.append([(cx + k * u * math.cos(a), cy + k * u * math.sin(a)), (cx + (k + 1) * u * math.cos(a), cy + (k + 1) * u * math.sin(a))])
            inner = (0, 0) if k == 1 else (k - 1, j // (n // counts[k - 1]))
            if not maze.open(inner, (k, j)):
                lines.append(G.arc(cx, cy, k * u, off + TAU * j / n, off + TAU * (j + 1) / n, 24))
    n = counts[-1]
    for j in range(n):
        if (rings - 1, j) not in (m["entrance"], m["exit"]):
            lines.append(G.arc(cx, cy, rings * u, off + TAU * j / n, off + TAU * (j + 1) / n, 24))
    return lines


def _circ_centre(m, cell, u):
    k, j = cell
    if k == 0:
        return 0.0, 0.0
    return (k + 0.5) * u, -math.pi / 2 + TAU * (j + 0.5) / m["counts"][k]


def _circ_path(m, cx, cy, u):
    pts = []
    path = m["path"]
    r0, a0 = _circ_centre(m, path[0], u)
    pts.append((cx + (m["rings"] + 0.7) * u * math.cos(a0), cy + (m["rings"] + 0.7) * u * math.sin(a0)))
    for a, b in zip(path, path[1:]):
        ra, aa = _circ_centre(m, a, u)
        rb, ab = _circ_centre(m, b, u)
        if not pts or True:
            if a[0] == 0:
                aa = ab
            if b[0] == 0:
                ab = aa
            d = (ab - aa + math.pi) % TAU - math.pi
            if a[0] == b[0]:
                pts += G.arc(cx, cy, ra, aa, aa + d, 16)
            elif a[0] < b[0]:
                pts += G.arc(cx, cy, ra, aa, aa + d, 16)
                pts.append((cx + rb * math.cos(ab), cy + rb * math.sin(ab)))
            else:
                pts.append((cx + rb * math.cos(aa), cy + rb * math.sin(aa)))
                pts += G.arc(cx, cy, rb, aa, aa + d, 16)
    if path[-1][0] == m["rings"] - 1:
        rz, az = _circ_centre(m, path[-1], u)
        pts.append((cx + (m["rings"] + 0.7) * u * math.cos(az), cy + (m["rings"] + 0.7) * u * math.sin(az)))
    clean = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, clean[-1]) > 0.5:
            clean.append(p)
    return clean


@design("PP02", "circular-maze", "puzzle", SIZE, 9)
def circular_maze(rng):
    m = Z.circular_maze(rng, rings=10, base=6)
    doc = page()
    cx, cy = W / 2, H / 2 - 80
    u = 1600 / m["rings"]
    doc.group("maze-walls").strokes(_circ_walls(m, cx, cy, u), P["graphite"], 26)
    dash = G.dashes(_circ_path(m, cx, cy, u), 60, 44)
    doc.group("solution-line").strokes(dash, P["deep yellow"], 18)
    # the goal: a dot in the centre cell, where the solution line ends
    doc.group("goal").fill(G.circle(cx, cy, 0.3 * u, 64), P["graphite"])
    _r, az = _circ_centre(m, m["entrance"], u)
    ex = cx + (m["rings"] + 0.75) * u * math.cos(az)
    ey = cy + (m["rings"] + 0.75) * u * math.sin(az)
    # the pencil lies along the rim with its tip at the way in, on whichever side fits
    for turn in (100, -100, 125, -125, 150, -150):
        ang = math.degrees(az) + turn
        if pencil_fits(ex, ey, ang, length=1150, width=110):
            break
    add_pencil(doc, ex, ey, ang, length=1150, width=110)
    return Art(doc, puzzle={"type": "maze", **Z.maze_record(m)})


# ------------------------------------------------------------------ PP03


def nonogram_drawing(doc, picture, state, x0, y0, cs, ink, accent, clue_size, cross=True, ids=True, line_w=6, frame_w=16, clue_w=None):
    """Draw a nonogram: clue numbers above and left of the grid, cells in `state`
    (1 filled, 0 crossed, -1 blank)."""
    grid_rows, rows, cols = Z.nonogram_data(picture)
    n_r, n_c = len(rows), len(cols)
    g = doc.group("grid")
    for k in range(n_c + 1):
        wd = frame_w if k % 5 == 0 else line_w
        g.fill(box(x0 + k * cs - wd / 2, y0 - frame_w / 2, x0 + k * cs + wd / 2, y0 + n_r * cs + frame_w / 2), ink)
    for k in range(n_r + 1):
        wd = frame_w if k % 5 == 0 else line_w
        g.fill(box(x0 - frame_w / 2, y0 + k * cs - wd / 2, x0 + n_c * cs + frame_w / 2, y0 + k * cs + wd / 2), ink)
    fills = []
    crosses = []
    for r in range(n_r):
        for c in range(n_c):
            v = state[r][c]
            x, y = x0 + c * cs, y0 + r * cs
            if v == 1:
                fills.append(box(x + cs * 0.1, y + cs * 0.1, x + cs * 0.9, y + cs * 0.9))
            elif v == 0 and cross:
                q = cs * 0.32
                crosses.append([(x + q, y + q), (x + cs - q, y + cs - q)])
                crosses.append([(x + cs - q, y + q), (x + q, y + cs - q)])
    doc.group("filled-cells").fill(unary_union(fills), accent)
    if crosses:
        doc.group("crossed-cells").strokes(crosses, ink, max(6, line_w))
    clues = doc.group("clues")
    clue_w = clue_w or max(8, clue_size * 0.12)
    for r, clue in enumerate(rows):
        x = x0 - cs * 0.55
        for i, v in reversed(list(enumerate(clue))):
            pid = "clue-row-%d-%d-%d" % (r + 1, i + 1, v) if ids else None
            clues.strokes(digit_lines(str(v), x, y0 + (r + 0.5) * cs, clue_size), ink, clue_w, pid=pid)
            x -= cs * (0.55 + 0.32 * (len(str(v)) - 1)) + cs * 0.15
    for c, clue in enumerate(cols):
        y = y0 - cs * 0.55
        for i, v in reversed(list(enumerate(clue))):
            pid = "clue-col-%d-%d-%d" % (c + 1, i + 1, v) if ids else None
            clues.strokes(digit_lines(str(v), x0 + (c + 0.5) * cs, y, clue_size), ink, clue_w, pid=pid)
            y -= cs * 0.62
    return rows, cols


@design("PP03", "nonogram-half-solved", "puzzle", SIZE, 9)
def nonogram_half(rng):
    pic = Z.TEACUP
    state = Z.nonogram_partial(pic, 0.5)
    doc = page()
    cs = 180
    x0, y0 = 1000, 860
    rows, cols = nonogram_drawing(doc, pic, state, x0, y0, cs, P["graphite"], P["graphite"], cs * 0.42)
    add_pencil(doc, 2350, 3790, -4, length=1250, width=115)
    return Art(doc, puzzle={"type": "nonogram", "picture": pic, "rows": rows, "cols": cols, "shown": state})


# ------------------------------------------------------------------ PP04


@design("PP04", "blank-crossword-grid", "puzzle", SIZE, 9)
def crossword(rng):
    rows = Z.crossword_grid(rng)
    nums = Z.crossword_numbers(rows)
    doc = page()
    n = len(rows)
    cs = 216
    x0, y0 = (W - n * cs) / 2, 300
    blacks = unary_union([box(x0 + c * cs, y0 + r * cs, x0 + (c + 1) * cs, y0 + (r + 1) * cs) for r in range(n) for c in range(n) if rows[r][c] == "#"])
    doc.group("black-squares").fill(blacks, P["graphite"])
    lines = []
    for k in range(n + 1):
        lines.append(box(x0 + k * cs - 4, y0 - 4, x0 + k * cs + 4, y0 + n * cs + 4))
        lines.append(box(x0 - 4, y0 + k * cs - 4, x0 + n * cs + 4, y0 + k * cs + 4))
    lines.append(box(x0 - 14, y0 - 14, x0 + n * cs + 14, y0 + n * cs + 14).difference(box(x0, y0, x0 + n * cs, y0 + n * cs)))
    doc.group("grid-lines").fill(unary_union(lines), P["graphite"])
    g = doc.group("clue-numbers")
    for (r, c), k in sorted(nums.items()):
        s = str(k)
        size = cs * 0.24
        wdt = len(s) * 0.62 * size + (len(s) - 1) * 0.22 * size
        g.strokes(digit_lines(s, x0 + c * cs + 22 + wdt / 2, y0 + r * cs + 22 + size / 2, size), P["graphite"], 6, pid="num-%s-%d" % (cell_id(r, c), k))
    add_pencil(doc, 2740, 3720, -5, length=1100, width=110)
    return Art(doc, puzzle={"type": "crossword-grid", "rows": rows, "numbers": {"%d,%d" % rc: k for rc, k in nums.items()}})


# ------------------------------------------------------------------ PP05


def tangram_scatter(rng, unit, w, h, margin, avoid=None, tries=4000):
    """The seven pieces at random multiples of 45 degrees, apart from each other."""
    from shapely.affinity import rotate, translate

    placed = {}
    polys = []
    order = ["large-1", "large-2", "medium", "parallelogram", "square", "small-1", "small-2"]
    for name in order:
        base = Polygon([(x * unit, y * unit) for x, y in Z.TANGRAM[name]])
        c = base.centroid
        base = translate(base, -c.x, -c.y)
        for _ in range(tries):
            p = rotate(base, 45 * rng.randrange(8), origin=(0, 0))
            if name == "parallelogram" and rng.random() < 0.5:
                from shapely.affinity import scale

                p = scale(p, -1, 1, origin=(0, 0))
            p = translate(p, rng.uniform(margin, w - margin), rng.uniform(margin, h - margin))
            minx, miny, maxx, maxy = p.bounds
            if minx < margin or miny < margin or maxx > w - margin or maxy > h - margin:
                continue
            if avoid is not None and p.buffer(unit * 0.15).intersects(avoid):
                continue
            if all(p.distance(q) > unit * 0.18 for q in polys):
                polys.append(p)
                placed[name] = [tuple(xy) for xy in list(p.exterior.coords)[:-1]]
                break
        else:
            raise RuntimeError("could not place " + name)
    return placed


@design("PP05", "tangram-pieces", "puzzle", SIZE, 9)
def tangram_pieces(rng):
    doc = page(lines=True)
    unit = 400
    hint_unit = 110
    hx, hy = W - 260 - 4 * hint_unit, H - 260 - 4 * hint_unit
    hint = box(hx, hy, hx + 4 * hint_unit, hy + 4 * hint_unit)
    pieces = tangram_scatter(rng, unit, W, H, 240, avoid=hint.buffer(200))
    colours = {
        "large-1": P["pencil yellow"],
        "large-2": P["eraser pink"],
        "medium": P["deep yellow"],
        "parallelogram": P["wood"],
        "square": P["eraser pink"],
        "small-1": P["steel"],
        "small-2": P["deep yellow"],
    }
    g = doc.group("pieces")
    for name, pts in pieces.items():
        g.fill(Polygon(pts), colours[name], pid="piece-" + name)
    doc.group("piece-outlines").strokes([pts + [pts[0]] for pts in pieces.values()], P["graphite"], 16)
    # pieces share edges: draw every edge once, then dash it, so two dash patterns never
    # overlap and fill each other's gaps into a solid line
    rings = []
    for pts in Z.TANGRAM.values():
        ring_pts = [(hx + x * hint_unit, hy + y * hint_unit) for x, y in pts]
        rings.append(LineString(ring_pts + [ring_pts[0]]))
    merged = linemerge(unary_union(rings))
    hint_lines = []
    for line in getattr(merged, "geoms", [merged]):
        hint_lines += G.dashes(list(line.coords), 26, 18)
    doc.group("solution-hint").strokes(hint_lines, P["graphite"], 9)
    return Art(doc, puzzle={"type": "tangram", "pieces": {k: [list(p) for p in v] for k, v in pieces.items()}})


# ------------------------------------------------------------------ PP06


def jigsaw_edge(p, q, sign, n=20):
    """An edge from p to q with a round tab pushed to the left (sign 1) or right (-1)
    of the direction of travel; sign 0 is a straight edge."""
    if sign == 0:
        return [p, q]
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy * sign, ux * sign

    def at(t, s):
        return (x0 + ux * t * L + nx * s * L, y0 + uy * t * L + ny * s * L)

    ctrl = [
        [(0, 0), (0.25, 0.0), (0.38, -0.02), (0.38, 0.06)],
        [(0.38, 0.06), (0.38, 0.14), (0.30, 0.25), (0.5, 0.25)],
        [(0.5, 0.25), (0.70, 0.25), (0.62, 0.14), (0.62, 0.06)],
        [(0.62, 0.06), (0.62, -0.02), (0.75, 0.0), (1, 0)],
    ]
    pts = []
    for seg in ctrl:
        c = [at(t, s) for t, s in seg]
        pts += G.bezier(c[0], c[1], c[2], c[3], n)[(1 if pts else 0):]
    return pts


def jigsaw_pieces(x0, y0, size, nx, ny, signs_h, signs_v):
    """Outlines of an nx x ny block of pieces. signs_h[r][c]: sign of the vertical edge
    between (r, c) and (r, c+1); signs_v[r][c]: horizontal edge between (r, c), (r+1, c)."""
    out = {}
    for r in range(ny):
        for c in range(nx):
            a = (x0 + c * size, y0 + r * size)
            b = (x0 + (c + 1) * size, y0 + r * size)
            cc = (x0 + (c + 1) * size, y0 + (r + 1) * size)
            d = (x0 + c * size, y0 + (r + 1) * size)
            top = 0 if r == 0 else -signs_v[r - 1][c]
            right = 0 if c == nx - 1 else signs_h[r][c]
            bottom = 0 if r == ny - 1 else signs_v[r][c]
            left = 0 if c == 0 else -signs_h[r][c - 1]
            pts = jigsaw_edge(a, b, -top)[:-1] + jigsaw_edge(b, cc, -right)[:-1] + jigsaw_edge(cc, d, -bottom)[:-1] + jigsaw_edge(d, a, -left)[:-1]
            out[(r, c)] = pts
    return out


@design("PP06", "jigsaw-pieces", "puzzle", SIZE, 9)
def jigsaw(rng):
    from shapely.affinity import rotate, translate

    doc = page(lines=True)
    size = 1050
    signs_h = [[rng.choice((1, -1))] for _ in range(2)]
    signs_v = [[rng.choice((1, -1)) for _ in range(2)]]
    pieces = jigsaw_pieces(0, 0, size, 2, 2, signs_h, signs_v)
    cols = [P["pencil yellow"], P["eraser pink"], P["wood"], P["graph blue"]]
    order = [(0, 0), (0, 1), (1, 0), (1, 1)]
    rng.shuffle(cols)
    g = doc.group("pieces")
    outlines = []
    cx, cy = W / 2 - size, H / 2 - size
    lifted = order[rng.randrange(4)]
    for k, rc in enumerate(order):
        poly = Polygon(pieces[rc])
        dx = (rc[1] - 0.5) * 70
        dy = (rc[0] - 0.5) * 70
        if rc == lifted:
            poly = rotate(poly, rng.choice((-1, 1)) * rng.uniform(14, 22), origin="centroid")
            dx += (rc[1] - 0.5) * 520
            dy += (rc[0] - 0.5) * 420
        poly = translate(poly, cx + dx, cy + dy)
        g.fill(poly, cols[k], pid="piece-%d-%d" % rc)
        outlines.append(list(poly.exterior.coords))
    doc.group("piece-outlines").strokes(outlines, P["graphite"], 18)
    return Art(doc)


# ------------------------------------------------------------------ PP07


@design("PP07", "dots-and-boxes", "puzzle", SIZE, 9)
def dots_boxes(rng):
    data = Z.dots_and_boxes(rng, n=7, moves=rng.randint(60, 66))
    n = data["n"]
    doc = page()
    s = 500
    x0, y0 = (W - (n - 1) * s) / 2, 380
    owned = {0: [], 1: []}
    for r, c, p in data["boxes"]:
        owned[p].append(box(x0 + c * s + 40, y0 + r * s + 40, x0 + (c + 1) * s - 40, y0 + (r + 1) * s - 40).buffer(-20).buffer(20))
    doc.group("boxes-player-one").fill(unary_union(owned[0]), P["pencil yellow"])
    doc.group("boxes-player-two").fill(unary_union(owned[1]), P["eraser pink"])
    lines = []
    for item in data["lines"]:
        kind, r, c = item["line"]
        a = (x0 + c * s, y0 + r * s)
        b = (a[0] + s, a[1]) if kind == "h" else (a[0], a[1] + s)
        j = rng.uniform(-6, 6)
        lines.append([(a[0] + (b[0] - a[0]) * 0.1, a[1] + (b[1] - a[1]) * 0.1 + (j if kind == "h" else 0)), (a[0] + (b[0] - a[0]) * 0.9, a[1] + (b[1] - a[1]) * 0.9 - (j if kind == "h" else 0))])
    doc.group("drawn-lines").strokes(lines, P["graphite"], 22)
    dots = unary_union([G.circle(x0 + c * s, y0 + r * s, 30, 32) for r in range(n) for c in range(n)])
    doc.group("dots").fill(dots, P["graphite"])
    add_pencil(doc, 2780, 3720, -10, length=1050, width=105)
    return Art(doc, puzzle={"type": "dots-and-boxes", **data})


# ------------------------------------------------------------------ PP08


def tick(x, y, s):
    return [(x - s * 0.5, y), (x - s * 0.15, y + s * 0.38), (x + s * 0.55, y - s * 0.45)]


@design("PP08", "magic-square-sums", "puzzle", SIZE, 9)
def magic_square(rng):
    sq = Z.magic_square_4(rng)
    doc = page()
    cs = 600
    x0, y0 = 600, 520
    g = doc.group("grid")
    for k in range(5):
        wdt = 22 if k in (0, 4) else 10
        g.fill(box(x0 + k * cs - wdt / 2, y0 - 11, x0 + k * cs + wdt / 2, y0 + 4 * cs + 11), P["graphite"])
        g.fill(box(x0 - 11, y0 + k * cs - wdt / 2, x0 + 4 * cs + 11, y0 + k * cs + wdt / 2), P["graphite"])
    nums = doc.group("numbers")
    for i, v in enumerate(sq):
        r, c = divmod(i, 4)
        nums.strokes(digit_lines(str(v), x0 + (c + 0.5) * cs, y0 + (r + 0.5) * cs, cs * 0.42), P["graphite"], 26, pid="n-%s-%d" % (cell_id(r, c), v))
    sums = doc.group("pencil-sums")
    ticks = doc.group("ticks")
    size = cs * 0.22
    tl = []
    for r in range(4):
        y = y0 + (r + 0.5) * cs
        sums.strokes(digit_lines("34", x0 + 4 * cs + 190, y, size), P["graphite"], 10)
        tl.append(tick(x0 + 4 * cs + 400, y, 90))
    for c in range(4):
        x = x0 + (c + 0.5) * cs
        sums.strokes(digit_lines("34", x, y0 + 4 * cs + 170, size), P["graphite"], 10)
        tl.append(tick(x, y0 + 4 * cs + 330, 90))
    sums.strokes(digit_lines("34", x0 + 4 * cs + 190, y0 + 4 * cs + 170, size), P["graphite"], 10)
    tl.append(tick(x0 + 4 * cs + 400, y0 + 4 * cs + 170, 90))
    sums.strokes(digit_lines("34", x0 + 4 * cs + 190, y0 - 150, size), P["graphite"], 10)
    tl.append(tick(x0 + 4 * cs + 400, y0 - 150, 90))
    ticks.strokes(tl, P["deep yellow"], 18)
    diag = [[(x0 + 40, y0 + 40), (x0 + 4 * cs - 40, y0 + 4 * cs - 40)], [(x0 + 4 * cs - 40, y0 + 40), (x0 + 40, y0 + 4 * cs - 40)]]
    doc.group("diagonal-marks").strokes([d for l in diag for d in G.dashes(l, 50, 50)], P["steel"], 8)
    add_pencil(doc, 1400, 3720, -6, length=1150, width=110)
    return Art(doc, puzzle={"type": "magic-square", "square": sq})


# ------------------------------------------------------------------ PP09


def hex_centre(r, c, R, x0, y0):
    w = math.sqrt(3) * R
    return x0 + c * w + (w / 2 if r % 2 else 0) + w / 2, y0 + R + r * 1.5 * R


def hex_side(cx, cy, R, side):
    phi = math.radians(60 * side)
    a0, a1 = phi - math.radians(30), phi + math.radians(30)
    return [(cx + R * math.cos(a0), cy + R * math.sin(a0)), (cx + R * math.cos(a1), cy + R * math.sin(a1))]


@design("PP09", "hexagon-maze", "puzzle", SIZE, 9)
def hexagon_maze(rng):
    m = Z.hex_maze(rng, cols=14, rows=13)
    maze = m["maze"]
    rows, cols = m["rows"], m["cols"]
    R = 3300 / ((cols + 0.5) * math.sqrt(3))
    x0 = (W - (cols + 0.5) * math.sqrt(3) * R) / 2
    y0 = (H - (1.5 * rows + 0.5) * R) / 2 - 60
    doc = page()
    walls = []
    for r in range(rows):
        for c in range(cols):
            cx, cy = hex_centre(r, c, R, x0, y0)
            for side, (nr, nc) in enumerate(Z.hex_neighbours(r, c)):
                inside = 0 <= nr < rows and 0 <= nc < cols
                if inside:
                    if (nr, nc) > (r, c) and not maze.open((r, c), (nr, nc)):
                        walls.append(hex_side(cx, cy, R, side))
                else:
                    if (r, c) == m["entrance"] and side == 5:
                        continue
                    if (r, c) == m["exit"] and side == 1:
                        continue
                    walls.append(hex_side(cx, cy, R, side))
    doc.group("maze-walls").strokes(walls, P["graphite"], 22)
    path = [hex_centre(r, c, R, x0, y0) for r, c in m["path"]]
    ex, ey = hex_centre(*m["entrance"], R, x0, y0)
    zx, zy = hex_centre(*m["exit"], R, x0, y0)
    up = math.radians(-60)
    down = math.radians(60)
    path = [(ex + 1.6 * R * math.cos(up), ey + 1.6 * R * math.sin(up))] + path + [(zx + 1.6 * R * math.cos(down), zy + 1.6 * R * math.sin(down))]
    doc.group("solution-line").strokes(G.dashes(path, 55, 40), P["deep yellow"], 18)
    px, py = path[-1]
    # tip just past the exit, body pointing away from the maze on whichever side fits
    for ang in (35, 145, 0, 180, -25, -155):
        if pencil_fits(px + 30, py + 40, ang, length=900, width=100):
            break
    add_pencil(doc, px + 30, py + 40, ang, length=900, width=100)
    return Art(doc, puzzle={"type": "maze", **Z.maze_record(m)})


# ------------------------------------------------------------------ PP10


@design("PP10", "pencils-and-shavings", "puzzle", SIZE, 9)
def pencils_and_shavings(rng):
    doc = page()
    col = {
        "rubber": P["eraser pink"],
        "rubber-shade": P["steel"],
        "sleeve": P["graph blue"],
        "sleeve-mark": P["paper"],
    }
    ge = doc.group("eraser")
    for c, p in O.eraser_parts(1150, 950, rng.uniform(-24, -12), 1150, 520, col):
        ge.fill(p, c)
    gs = doc.group("sharpener")
    scol = {"metal": P["steel"], "metal-dark": P["graphite"], "blade": P["graph blue"]}
    for c, p in O.sharpener_parts(2950, 1000, rng.uniform(8, 20), 820, scol):
        gs.fill(p, c)
    lengths = [3000, 2450, 1900]
    ys = [1820, 2420, 3020]
    for k, (L, y) in enumerate(zip(lengths, ys)):
        x = rng.uniform(420, 560) + (3000 - L) * 0.3
        add_pencil(doc, x, y, rng.uniform(-5, 5), length=L, width=200, gid="pencil-%d" % (k + 1))
    gsh = doc.group("shavings")
    shcol = {"wood": P["wood"], "paint": P["pencil yellow"]}
    spots = G.scatter(rng, 2300, 650, lambda r, x, y: r.uniform(150, 210), attempts=3000, gap=1.0, torus=False, limit=9, margin=200)
    for x, y, r in spots:
        for c, p in O.shaving(1500 + x, 3180 + y, r, rng.uniform(0, 360), rng, shcol):
            gsh.fill(p, c)
    crumbs = unary_union([G.circle(rng.uniform(700, 1500), rng.uniform(1380, 1520), rng.uniform(14, 30), 16) for _ in range(16)])
    doc.group("eraser-crumbs").fill(crumbs, P["eraser pink"])
    return Art(doc)
