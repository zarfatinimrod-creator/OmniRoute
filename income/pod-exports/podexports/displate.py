"""Displate: 12 wall-art pieces drawn by the design-catalog generators with new seeds.

Displate's artist FAQ (read 2026-12-06): JPG/PNG/WEBP/AVIF up to 30 MB, at least 300 DPI,
shortest side at least 2900 px at 1.4:1 (4060 x 2900), no logos, watermarks or borders,
content at least 200 px from the edge, no near-copies of one image, tags that describe the
subject. So every piece is 4060 x 2900 or 2900 x 4060, has one flat background that reaches
every edge, and keeps all art inside a shape (circle, arch, hexagon, pill) at least
MARGIN px from each edge.

Sources of the art:
- paper-cut hills: catalogue generator CF08 (paper_cut_hills), new seeds;
- contour maps: catalogue generator CF01 (topographic_lines), new seeds;
- geometric pieces: catalogue generators QG04, QG01, QG08 and QG03, new seeds;
- medallions: the catalogue's guilloche curve functions (designcat.sets.gr: hypotrochoid,
  woven_band, wave_ring, offset_band, circle_pts) in new arrangements. The GR generators
  themselves hardly change with the seed (GR07 ignores it), so a new seed would redraw the
  Adobe Stock files; new arrangements of the same curves do not.
Every piece is recoloured with its own palette (below), so no piece reuses a stock palette.

Each piece is drawn from the build seed first. If its mask hash (whole image or drawn region,
at 256 px) comes within SPARE_BITS of the catalogue threshold against any Adobe Stock file,
the build sets that drawing aside and draws variant seed-v1, then seed-v2, and keeps the first
that is clear. The finished PNG is then checked again."""
import math
import random

from . import HONEST_LINE, generate
from . import compose as C

LANDSCAPE = (4060, 2900)
PORTRAIT = (2900, 4060)
MARGIN = 200  # Displate: content at least 200 px from the edge
PLAN_MARGIN = 260  # what the layouts below keep (60 px spare)
DPI = 300

# catalogue palettes, as the generators write them (lowercase hex)
CF = {
    "navy": "#14213d", "deep teal": "#1b5260", "teal": "#2a7f86", "pale teal": "#9cc9c2",
    "sand": "#e7d3ac", "light sand": "#f5ecd9", "coral": "#e4846c", "deep navy": "#0d1730",
}
QG = {
    "cream": "#efe7d8", "oat": "#d9c8a9", "clay": "#b8704f", "blush clay": "#dba383",
    "sage": "#8ca389", "deep sage": "#55705b", "ink": "#2c3539",
}

# hills, far to near, then sky and sun; CF08 draws sand, pale teal, teal, deep teal, navy,
# deep navy (shadows in deep navy, and navy under the last hill), sky light sand, sun coral
HILL_KEYS = ["sand", "pale teal", "teal", "deep teal", "navy", "deep navy"]


def hills_map(hills, sky, sun):
    m = {CF[k]: v for k, v in zip(HILL_KEYS, hills)}
    m[CF["light sand"]] = sky
    m[CF["coral"]] = sun
    return m


def stable_seed(seed, pid):
    return "%s/displate-%s" % (seed, pid)


def _path_points(item):
    """The on-curve points of one catalogue path element (segment end points)."""
    import re

    d = item.split(' d="')[1].split('"')[0]
    pts = []
    for cmd, body in re.findall(r"([MLCZ])([^MLCZ]*)", d):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", body)]
        if cmd in "ML":
            pts.extend(zip(nums[0::2], nums[1::2]))
        elif cmd == "C":
            pts.extend(zip(nums[4::6], nums[5::6]))
    return pts


def group_bounds(art, gid):
    """(x0, y0, x1, y1) of a group in a catalogue Art."""
    for g in art.doc.groups:
        if g.id == gid:
            pts = [p for item in g.items for p in _path_points(item)]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            return min(xs), min(ys), max(xs), max(ys)
    raise KeyError(gid)


def sun_visible(art):
    """The share of the sun disc that no hill covers (CF08 draws the sun first)."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    x0, y0, x1, y1 = group_bounds(art, "sun")
    sun = Point((x0 + x1) / 2, (y0 + y1) / 2).buffer((x1 - x0) / 2, 64)
    hills = []
    for g in art.doc.groups:
        if g.id.startswith("hill-") or g.id.startswith("shadow-"):
            for item in g.items:
                pts = _path_points(item)
                if len(pts) >= 3:
                    hills.append(Polygon(pts).buffer(0))
    return sun.difference(unary_union(hills)).area / sun.area


def hills_art(seed, pid, low=0.4, high=0.85, tries=40):
    """CF08 drawn from the piece's seed; when the hills hide most of the sun (or none of it),
    the next try seed is drawn ("<seed>/displate-<pid>", then "-2", "-3", ...). The try that
    was kept is returned with the art, so a build is reproducible."""
    for k in range(1, tries + 1):
        sd = stable_seed(seed, pid) + ("" if k == 1 else "-%d" % k)
        art = generate("CF08", sd)
        if low <= sun_visible(art) <= high:
            return art, k
    raise RuntimeError("no sun in %d tries for piece %s" % (tries, pid))


def sun_view(art, box_w, box_h, sky=0.0, art_w=4800, art_h=3200, place=0.62):
    """The part of a hills scene to show in a box of aspect box_w:box_h: the full height plus
    `sky` (a share of the height added above the artboard, painted with the sky colour), cut
    from the sides so the sun sits at `place` across the view."""
    vh = art_h * (1 + sky)
    vw = vh * box_w / box_h
    x0, _, x1, _ = group_bounds(art, "sun")
    sx = (x0 + x1) / 2
    vx = min(max(sx - place * vw, 0), art_w - vw)
    return (vx, art_h - vh, vw, vh)


def hills_layer(art, box, view, hills, sky, sun, edge):
    """The scene recoloured, with the thin shadow above each hill drawn in `edge`, so the
    layers read as cut paper with a light gap between them."""
    return C.nested(art.doc.to_string(), box, view, cmap=hills_map(hills, sky, sun), groups={"shadow-": edge})


# ------------------------------------------------------------------ the 12 pieces

M = PLAN_MARGIN
TRIES = {}  # piece id -> which seed try was kept (hills only)


def hills_circle(seed):
    """Paper-cut hills in a circle, dusk colours, on deep plum."""
    w, h = LANDSCAPE
    art, TRIES["01"] = hills_art(seed, "01")
    r = h / 2 - M
    cx, cy = w / 2, h / 2
    box = (cx - r, cy - r, 2 * r, 2 * r)
    content = hills_layer(art, box, sun_view(art, 1, 1, sky=0.08), ["#e9b8a2", "#cf8e8c", "#a6637a", "#7a4766", "#55324f", "#3b2440"], "#f7dccb", "#f6b35e", "#f7dccb")
    return C.Canvas(w, h, "#2a1b2e").clipped("circle", (cx, cy, r), content, fill="#f7dccb")


def hills_arch(seed):
    """Paper-cut hills seen through a tall arch, sage morning colours, on warm cream."""
    w, h = PORTRAIT
    art, TRIES["02"] = hills_art(seed, "02")
    bw, bh = w - 2 * M - 120, h - 2 * M
    x, y = (w - bw) / 2, (h - bh) / 2
    sky = "#d5e1da"
    content = hills_layer(art, (x, y, bw, bh), sun_view(art, bw, bh, sky=0.45), ["#c3cfae", "#9db390", "#77946f", "#557558", "#3a5541", "#253a2c"], sky, "#e8a052", "#f4efe4")
    return C.Canvas(w, h, "#efe8da").clipped("arch", (x, y, bw, bh), content, fill=sky)


def hills_triptych(seed):
    """Three arches side by side: dawn, day and night over paper-cut hills."""
    w, h = LANDSCAPE
    canvas = C.Canvas(w, h, "#1c2130")
    palettes = [
        (["#f0c3a8", "#de9a8a", "#bb6f78", "#8e4f6a", "#633a57", "#432944"], "#f9e0cd", "#f08c5a", "#fbe9da"),
        (["#cfe0c8", "#9cc6b4", "#62a099", "#3c7a7c", "#285a62", "#1a3f48"], "#dcedf0", "#f3c34f", "#eef7f8"),
        (["#5d6f96", "#465a82", "#34476d", "#263758", "#1a2944", "#111c33"], "#2f3d63", "#efe6c8", "#7d8db0"),
    ]
    gap = 150
    bh = h - 2 * M
    bw = (w - 2 * M - 2 * gap) / 3
    x0 = M
    y = M
    for k, (hills, sky, sun, edge) in enumerate(palettes):
        pid = "03-%d" % (k + 1)
        art, TRIES[pid] = hills_art(seed, pid)
        x = x0 + k * (bw + gap)
        content = hills_layer(art, (x, y, bw, bh), sun_view(art, bw, bh, sky=0.3, place=0.55), hills, sky, sun, edge)
        canvas.clipped("arch", (x, y, bw, bh), content, fill=sky)
    return canvas


def contour_circle(seed):
    """Contour lines of a topographic field filling a circle, on deep navy."""
    w, h = LANDSCAPE
    art = generate("CF01", stable_seed(seed, "07"))
    bg = "#0f1a2c"
    cmap = {CF["navy"]: "#16263f", CF["pale teal"]: "#7fb7b0", CF["sand"]: "#ecd9b0"}
    r = h / 2 - M
    cx, cy = w / 2, h / 2
    content = C.nested(art.doc.to_string(), (cx - r, cy - r, 2 * r, 2 * r), (800, 0, 3200, 3200), cmap=cmap, stroke=1.6)
    return C.Canvas(w, h, bg).clipped("circle", (cx, cy, r), content)


def contour_pill(seed):
    """Contour lines in a tall pill shape, terracotta and brown on sand."""
    w, h = PORTRAIT
    art = generate("CF01", stable_seed(seed, "08"))
    cmap = {CF["navy"]: "#f4ede0", CF["pale teal"]: "#b8653f", CF["sand"]: "#5c2f22"}
    bw, bh = w - 2 * M - 300, h - 2 * M
    x, y = (w - bw) / 2, (h - bh) / 2
    content = C.nested(art.doc.to_string(), (x, y, bw, bh), (1200, 0, 3200 * bw / bh, 3200), cmap=cmap, stroke=1.6)
    return C.Canvas(w, h, "#f4ede0").clipped("pill", (x, y, bw, bh), content)


def cubes_hexagon(seed):
    """Isometric stacked cubes inside a hexagon, mustard, teal and ink on charcoal."""
    w, h = PORTRAIT
    art = generate("QG04", stable_seed(seed, "09"))
    cmap = {QG["cream"]: "#f2e6cf", QG["oat"]: "#e9d9b8", QG["clay"]: "#d79a3a", QG["blush clay"]: "#efc46b",
            QG["sage"]: "#3f8a8a", QG["deep sage"]: "#245b5e", QG["ink"]: "#1d2a33"}
    r = (w / 2 - M) / math.cos(math.radians(30))
    cx, cy = w / 2, h / 2
    side = 2 * r
    content = C.nested(art.doc.to_string(), (cx - side / 2, cy - side / 2, side, side), (400, 400, 3200, 3200), cmap=cmap)
    return C.Canvas(w, h, "#22272b").clipped("hexagon", (cx, cy, r), content)


def weave_hexagon(seed):
    """Three sets of ribbons woven over and under each other (triaxial weave), inside a wide
    hexagon: copper, sand and sea green on dark teal."""
    w, h = LANDSCAPE
    art = generate("QG01", stable_seed(seed, "10"))
    cmap = {QG["cream"]: "#173038", QG["ink"]: "#e8d8b8", QG["clay"]: "#d9824f", QG["sage"]: "#7fb3a8"}
    r = (h / 2 - M) / math.cos(math.radians(30))
    cx, cy = w / 2, h / 2
    content = C.nested(art.doc.to_string(), (cx - r, cy - r, 2 * r, 2 * r), (400, 400, 3200, 3200), cmap=cmap)
    return C.Canvas(w, h, "#0e1d22").clipped("hexagon-flat", (cx, cy, r), content)


def arches_in_arch(seed):
    """Rows of nested rainbow arches seen through one big arch, on sand."""
    w, h = PORTRAIT
    art = generate("QG08", stable_seed(seed, "11"))
    cmap = {QG["cream"]: "#f6efe2", QG["oat"]: "#e4cfae", QG["clay"]: "#c4643e", QG["blush clay"]: "#e6a07c",
            QG["sage"]: "#8a9b6c", QG["deep sage"]: "#5f7a4f", QG["ink"]: "#3b2b26"}
    bw, bh = w - 2 * M - 120, h - 2 * M
    x, y = (w - bw) / 2, (h - bh) / 2
    content = C.nested(art.doc.to_string(), (x, y, bw, bh), (0, 0, 4000 * bw / bh, 4000), cmap=cmap)
    return C.Canvas(w, h, "#d8c3a0").clipped("arch", (x, y, bw, bh), content)


def truchet_circle(seed):
    """Truchet arc paths filling a circle, rose and plum on blush."""
    w, h = PORTRAIT
    art = generate("QG03", stable_seed(seed, "12"))
    cmap = {QG["cream"]: "#f7e3dc", QG["oat"]: "#f0d3c6", QG["clay"]: "#8c3b56", QG["blush clay"]: "#d98a8f",
            QG["sage"]: "#c98b8f", QG["deep sage"]: "#5a2a45", QG["ink"]: "#4a2238"}
    r = w / 2 - M
    cx, cy = w / 2, h / 2
    content = C.nested(art.doc.to_string(), (cx - r, cy - r, 2 * r, 2 * r), (0, 0, 4000, 4000), cmap=cmap)
    return C.Canvas(w, h, "#ead3cb").clipped("circle", (cx, cy, r), content)


# ------------------------------------------------------------------ medallions (gr curves)


def _gr():
    from designcat.sets import gr

    return gr


def _doc(size=4000):
    from designcat.svg import Doc

    return Doc(size, size)


def medallion_star(seed):
    """A radial guilloche sunburst: wavy rays drifting in phase round a centre rosette,
    inside a double rim with a ring of beads. Gold and cream on midnight blue."""
    gr = _gr()
    rng = random.Random(stable_seed(seed, "04"))
    gold, cream = "#d1a954", "#efe2c4"
    doc = _doc()
    c = 2000
    rays = []
    n = rng.choice((120, 132, 144))
    wl = rng.uniform(260, 340)
    for k in range(n):
        a0 = math.tau * k / n
        line = []
        for i in range(161):
            rad = 430 + i * 8
            a = a0 + 0.035 * math.sin(math.tau * rad / wl + 3 * a0) * (rad / 1700)
            line.append((c + rad * math.cos(a), c + rad * math.sin(a)))
        rays.append(line)
    doc.group("rays").strokes(rays, cream, 6)
    doc.group("rims").strokes([gr.circle_pts(c, c, 1700), gr.circle_pts(c, c, 1880), gr.circle_pts(c, c, 400)], gold, 12, closed=True)
    beads = rng.choice((36, 40, 44))
    doc.group("beads").strokes([gr.circle_pts(c + 1790 * math.cos(math.tau * i / beads), c + 1790 * math.sin(math.tau * i / beads), 40, 60) for i in range(beads)], gold, 9, closed=True)
    R, r = rng.choice(((30, 11), (33, 13), (36, 13)))
    doc.group("core").strokes([gr.hypotrochoid(c, c, R, r, r * 0.9, 330 / (R - r + r * 0.9))], gold, 6, closed=True)
    w, h = PORTRAIT
    s = (w / 2 - M) * 2 / (1922 / 2000)
    box = ((w - s) / 2, (h - s) / 2, s, s)
    canvas = C.Canvas(w, h, "#111a2e")
    canvas.place(*_compass(w, h, s * 1888 / 4000, gold, "#111a2e"))
    return canvas.place(C.nested(doc.to_string(), box, align="xMidYMid meet"), _box_bounds(box, 1922 / 2000))


def _compass(w, h, disc, ink, background):
    """A long compass star behind the medallion: nested outlines whose north and south points
    reach the safe margin; a disc in the background colour hides the part under the
    medallion. Returns (content, bounds); the bounds include the half stroke."""
    from designcat.svg import Doc

    doc = Doc(w, h)
    cx, cy = w / 2, h / 2
    stroke = 5
    reach = {-90: cy - M - stroke, 90: cy - M - stroke, 0: disc * 0.98, 180: disc * 0.98}
    for a in (-45, 45, 135, 225):
        reach[a] = disc * 1.32
    outlines = []
    for k in range(6):
        f = 1 - 0.045 * k
        pts = []
        for a in (-90, -45, 0, 45, 90, 135, 180, 225):
            for b, rad in ((a, reach[a] * f), (a + 22.5, disc * 0.42 * f)):
                pts.append((cx + rad * math.cos(math.radians(b)), cy + rad * math.sin(math.radians(b))))
        outlines.append(pts)
    doc.group("compass").strokes(outlines, ink, stroke, closed=True)
    doc.group("compass-mask").fill(_discs([(cx, cy, disc)]), background)
    xs = [p[0] for pts in outlines for p in pts]
    ys = [p[1] for pts in outlines for p in pts]
    bounds = (min(xs) - stroke, min(ys) - stroke, max(xs) + stroke, max(ys) + stroke)
    return C.nested(doc.to_string(), (0, 0, w, h), align="none"), bounds


def medallion_waves(seed):
    """Concentric wave rings that drift in phase, a guilloche disc, with a centre rosette.
    Deep green and gold on cream."""
    gr = _gr()
    rng = random.Random(stable_seed(seed, "05"))
    green, gold = "#1f4a3b", "#b48a3c"
    doc = _doc()
    c = 2000
    waves = rng.choice((20, 24, 28))
    drift = rng.uniform(0.9, 1.3)
    rings = []
    for k in range(34):
        rad = 520 + k * 38
        rings.append(gr.wave_ring(c, c, rad, rad, 0.05 * (1 - k / 60), waves, drift * k * 0.35))
    doc.group("wave-rings").strokes(rings, green, 6, closed=True)
    doc.group("rims").strokes([gr.circle_pts(c, c, 1880), gr.circle_pts(c, c, 1920)], gold, 10, closed=True)
    R, r = rng.choice(((50, 17), (54, 19), (48, 17)))
    doc.group("rosette").strokes([gr.hypotrochoid(c, c, R, r, r * 1.1, 460 / (R - r + r * 1.1))], gold, 5, closed=True)
    w, h = PORTRAIT
    s = (w / 2 - M) * 2 / (1925 / 2000)
    box = ((w - s) / 2, (h - s) / 2, s, s)
    canvas = C.Canvas(w, h, "#f2ead9")
    return canvas.place(C.nested(doc.to_string(), box, align="xMidYMid meet"), _box_bounds(box, 1925 / 2000))


def medallion_trio(seed):
    """A large rosette between two smaller ones, joined by a woven guilloche ribbon, like
    banknote work. Gold and rose on burgundy."""
    gr = _gr()
    rng = random.Random(stable_seed(seed, "06"))
    gold, rose, disc = "#d6b061", "#e3a4a0", "#5a1a28"
    from designcat.svg import Doc

    W, H = 6400, 4000
    doc = Doc(W, H)
    cy = H / 2
    big, small = 1700, 1000
    xs = [1150, W / 2, W - 1150]
    radii = [small, big, small]
    ribbon = gr.rounded_rect(300, cy - 330, W - 300, cy + 330, 330)
    doc.group("ribbon").strokes(gr.offset_band(ribbon, 90, 110, 8), rose, 7, closed=True)
    doc.group("ribbon-rules").strokes([gr.rounded_rect(200, cy - 430, W - 200, cy + 430, 430)], gold, 12, closed=True)
    doc.group("discs").fill(_discs([(x, cy, rad + 40) for x, rad in zip(xs, radii)]), disc)
    roses, rims, cores = [], [], []
    picks = [(40, 13), (42, 17), (45, 19)]
    rng.shuffle(picks)
    for x, rad, (R, r) in zip(xs, radii, picks):
        d = r * rng.uniform(1.05, 1.35)
        roses.append(gr.hypotrochoid(x, cy, R, r, d, (rad - 110) / (R - r + d), angle=rng.uniform(0, math.tau)))
        rims += [gr.circle_pts(x, cy, rad - 40), gr.circle_pts(x, cy, rad)]
        cores.append(gr.circle_pts(x, cy, rad * 0.12))
    band = gr.woven_band(W / 2, cy, big * 0.62, big * 0.62, 0.06, rng.choice((36, 40, 44)), 8)
    doc.group("rosettes").strokes(roses, gold, 7, closed=True)
    doc.group("inner-band").strokes(band, rose, 6, closed=True)
    doc.group("rims").strokes(rims, rose, 11, closed=True)
    doc.group("cores").strokes(cores, gold, 10, closed=True)
    w, h = LANDSCAPE
    # the drawing spans x 108..6292 (the small discs reach 1150 - 1040 = 110, plus their
    # anti-aliased edge) and y cy - 1742 .. cy + 1742 of the 6400 x 4000 doc
    ex, ey = 108, big + 42
    sc = min((w - 2 * M) / (W - 2 * ex), (h - 2 * M) / (2 * ey))
    bw, bh = W * sc, H * sc
    box = ((w - bw) / 2, (h - bh) / 2, bw, bh)
    ext = (box[0] + ex * sc, h / 2 - ey * sc, box[0] + (W - ex) * sc, h / 2 + ey * sc)
    canvas = C.Canvas(w, h, "#4a1521")
    return canvas.place(C.nested(doc.to_string(), box, align="xMidYMid meet"), ext)


def _discs(circles):
    from designcat import geom as G
    from shapely.ops import unary_union

    return unary_union([G.circle(x, y, r) for x, y, r in circles])


def _box_bounds(box, frac):
    """Bounds of a circle of radius frac * half the box, centred in the box."""
    x, y, w, h = box
    cx, cy, r = x + w / 2, y + h / 2, frac * w / 2
    return cx - r, cy - r, cx + r, cy + r


PIECES = [
    ("01", hills_circle),
    ("02", hills_arch),
    ("03", hills_triptych),
    ("04", medallion_star),
    ("05", medallion_waves),
    ("06", medallion_trio),
    ("07", contour_circle),
    ("08", contour_pill),
    ("09", cubes_hexagon),
    ("10", weave_hexagon),
    ("11", arches_in_arch),
    ("12", truchet_circle),
]


# ------------------------------------------------------------------ listings

# file stem, title, tags (7 to 20, each describing what the piece shows), one sentence
LISTINGS = {
    "01": ("dusk-hills-circle", "Dusk Hills in a Circle",
           ["landscape", "hills", "rolling hills", "sunset", "dusk", "sun", "paper cut", "layered", "circle",
            "minimalist", "pink", "purple", "plum", "nature"],
           "Layers of rolling hills under a low sun, cut into a circle, in dusk pinks and plums on a deep plum ground."),
    "02": ("morning-hills-arch", "Morning Hills Through an Arch",
           ["landscape", "hills", "rolling hills", "sunrise", "morning", "sun", "arch", "window", "paper cut",
            "layered", "green", "sage", "minimalist", "countryside", "nature"],
           "Green rolling hills and a rising sun seen through a tall arch, with light gaps between the layers like cut paper."),
    "03": ("dawn-day-night-arches", "Dawn, Day and Night Arches",
           ["landscape", "hills", "triptych", "arches", "dawn", "sunrise", "day", "night", "moon", "sun",
            "paper cut", "layered", "minimalist", "sky", "nature"],
           "Three arched windows onto rolling hills: a coral sun at dawn, a yellow sun by day and a pale moon at night."),
    "04": ("compass-star-medallion", "Compass Star Guilloche Medallion",
           ["compass", "compass rose", "sunburst", "star", "medallion", "guilloche", "ornament", "gold",
            "navy blue", "geometric", "rosette", "radial", "symmetry", "line art", "circle"],
           "A round guilloche medallion of fine wavy rays in a beaded rim, over a compass star with long north and south points, gold and cream on midnight blue."),
    "05": ("wave-ring-guilloche-disc", "Wave Ring Guilloche Disc",
           ["guilloche", "op art", "waves", "rings", "concentric circles", "circle", "medallion", "rosette",
            "geometric", "hypnotic", "line art", "green", "gold", "cream", "pattern"],
           "Thirty-four wavy rings drifting in phase around a gold rosette, a guilloche disc in deep green and gold on cream."),
    "06": ("three-rosettes-ribbon", "Three Rosettes on a Ribbon",
           ["rosette", "rosettes", "guilloche", "medallion", "ornament", "ribbon", "spirograph", "gold",
            "burgundy", "pink", "geometric", "symmetry", "line art", "circles", "filigree"],
           "A large spirograph rosette between two smaller ones on a woven ribbon, in gold and rose on burgundy."),
    "07": ("topographic-contour-circle", "Topographic Contour Circle",
           ["topographic", "contour lines", "topography", "map", "terrain", "elevation", "circle", "lines",
            "navy blue", "cartography", "geography", "minimalist", "abstract map"],
           "Contour lines of an imagined terrain filling a circle, in teal and sand on deep navy."),
    "08": ("terracotta-contour-lines", "Terracotta Contour Lines",
           ["topographic", "contour lines", "topography", "map", "terrain", "elevation", "lines", "terracotta",
            "brown", "cream", "cartography", "geography", "minimalist", "abstract map"],
           "Contour lines of an imagined terrain gathered in a tall rounded shape, terracotta and brown on cream."),
    "09": ("isometric-cube-hexagon", "Isometric Cube Hexagon",
           ["isometric", "cubes", "tumbling blocks", "hexagon", "geometric", "optical illusion", "3d",
            "blocks", "mustard", "teal", "pattern", "geometry", "minimalist"],
           "Stacked isometric cubes in mustard, teal and ink, cut into a tall hexagon on charcoal."),
    "10": ("triaxial-weave-hexagon", "Triaxial Weave Hexagon",
           ["weave", "woven", "triaxial weave", "basket weave", "hexagon", "geometric", "interlace", "ribbons",
            "lattice", "pattern", "geometry", "copper", "teal"],
           "Three sets of ribbons woven over and under each other, in copper, sand and sea green on dark teal, cut into a wide hexagon."),
    "11": ("rainbow-arches-window", "Rainbow Arches Window",
           ["arches", "nested arches", "rainbow", "arch", "window", "boho", "retro", "geometric", "pattern",
            "terracotta", "sage", "earth tones", "minimalist"],
           "Rows of nested rainbow arches in terracotta, sage and brown, seen through one tall arch on sand."),
    "12": ("truchet-arc-circle", "Truchet Arc Circle",
           ["truchet", "truchet tiles", "arcs", "curves", "paths", "circle", "geometric", "pattern", "pink",
            "plum", "rose", "abstract", "loops", "swirls"],
           "Truchet tiles of quarter-circle arcs joining into winding paths, filling a circle in plum and rose on blush."),
}


# ------------------------------------------------------------------ the build


def file_name(pid):
    return "displate-%s-%s.png" % (pid, LISTINGS[pid][0])


def description(pid):
    return "%s %s" % (LISTINGS[pid][3], HONEST_LINE)


def largest_size(w, h):
    # Displate FAQ: only portrait artworks print in XL; the largest landscape size is L
    return "XL" if h > w else "L"


MAX_VARIANTS = 8
SPARE_BITS = 10  # kept above the threshold when choosing, for the check on the finished file


def variant_seed(seed, k):
    """Variant k of a piece: the seed itself, then seed-v1, seed-v2..."""
    return seed if k == 0 else "%s-v%d" % (seed, k)


# upload order, 3 to 4 a week: each week one paper-cut piece, one medallion and two others
UPLOAD_WEEKS = [["01", "04", "07", "09"], ["02", "05", "08", "10"], ["03", "06", "11", "12"]]


def build(out_root, seed, catalog_dir, workers=3, log=print, notes=None):
    """Draw, render and check the 12 pieces into OUT/displate. Returns the manifest.
    notes: owner notes (owner.load_notes) for the Hebrew steps."""
    import csv
    import io
    import json
    import os
    import shutil
    import tempfile

    from PIL import Image

    from . import checks, owner, sheets
    from designcat import maskhash, render

    out = os.path.join(out_root, "displate")
    src = os.path.join(out, "src")
    os.makedirs(src, exist_ok=True)
    catalogue, cman = checks.catalog_hashes(catalog_dir)
    stock = {k: v for k, v in catalogue.items() if not k.startswith("TP")}
    tmp = tempfile.mkdtemp(prefix="pod-displate-")
    TRIES.clear()
    fns = dict(PIECES)
    need = maskhash.min_bits()
    try:
        # 1. choose: for each piece the first variant whose 256 px hashes (whole image and
        #    drawn region) keep SPARE_BITS above the threshold from every Adobe Stock file
        chosen, pending, k = {}, [pid for pid, _ in PIECES], 0
        while pending:
            if k >= MAX_VARIANTS:
                raise SystemExit("pieces %s: no variant clear of the stock files" % ", ".join(pending))
            jobs, drafts = [], {}
            for pid in pending:
                vseed = variant_seed(seed, k)
                canvas = fns[pid](vseed)
                if canvas.margin() < PLAN_MARGIN - 0.01:
                    raise SystemExit("piece %s: layout leaves %.1f px, plan is %d" % (pid, canvas.margin(), PLAN_MARGIN))
                svg_path = os.path.join(tmp, "%s-v%d.svg" % (pid, k))
                with open(svg_path, "w", encoding="utf-8", newline="") as fh:
                    fh.write(canvas.to_string())
                x0 = min(e[0] for e in canvas.extent)
                y0 = min(e[1] for e in canvas.extent)
                x1 = max(e[2] for e in canvas.extent)
                y1 = max(e[3] for e in canvas.extent)
                region = (x0, y0, x1 - x0, y1 - y0)
                tag = os.path.join(tmp, "%s-v%d" % (pid, k))
                bg = canvas.background
                jobs.append(dict(svg=svg_path, out=tag + "-hash.png", width=maskhash.SIZE, height=maskhash.SIZE, stretch=True, background=bg))
                jobs.append(dict(svg=svg_path, out=tag + "-region.png", width=maskhash.SIZE, height=maskhash.SIZE, stretch=True,
                                 viewBox="%s %s %s %s" % tuple(C.fmt(v) for v in region), background=bg))
                drafts[pid] = dict(canvas=canvas, svg=svg_path, tag=tag, variant=k, seed=vseed, tries=dict(TRIES))
            log("variant %d: drawn %s" % (k, " ".join(pending)))
            render.render(jobs, workers=workers)
            for pid in pending:
                d = drafts[pid]
                d["whole"] = checks.bits_of(d["tag"] + "-hash.png")
                d["region_bits"] = checks.bits_of(d["tag"] + "-region.png")
                dw = checks.closest(d["whole"], stock)
                dr = checks.closest(d["region_bits"], stock)
                if min(dw[0], dr[0]) >= need + SPARE_BITS:
                    chosen[pid] = d
                else:
                    log("variant %d of %s set aside: nearest stock %s %d / %s %d" % (k, pid, dw[1], dw[0], dr[1], dr[0]))
            pending = [p for p in pending if p not in chosen]
            k += 1
        # 2. render the chosen variants at full size and check the finished files
        jobs = []
        for pid, _fn in PIECES:
            d = chosen[pid]
            src_path = os.path.join(src, file_name(pid)[:-4] + ".svg")
            shutil.copyfile(d["svg"], src_path)
            canvas = d["canvas"]
            jobs.append(dict(svg=src_path, out=os.path.join(tmp, pid + ".png"), width=canvas.width, height=canvas.height, background=canvas.background))
        log("rendering %d images" % len(jobs))
        render.render(jobs, workers=workers)
        region_bits, whole_bits = {}, {}
        files = {}
        for pid, _fn in PIECES:
            d = chosen[pid]
            canvas = d["canvas"]
            path = os.path.join(out, file_name(pid))
            with Image.open(os.path.join(tmp, pid + ".png")) as im:
                checks.save_png_dpi(im.convert("RGB"), path, DPI)
            whole, region = d["whole"], d["region_bits"]
            whole_pil = checks.bits_of_image(path)
            region_bits[pid], whole_bits[pid] = region, whole
            near = {
                "whole": checks.closest(whole, stock),
                "whole_from_png": checks.closest(whole_pil, stock),
                "art_region": checks.closest(region, stock),
            }
            margin = checks.clear_margin(path, canvas.background)
            with Image.open(path) as im:
                size = im.size
            entry = {
                "file": file_name(pid),
                "title": LISTINGS[pid][1],
                "width": size[0],
                "height": size[1],
                "orientation": "portrait" if size[1] > size[0] else "landscape",
                "largest_size": largest_size(*size),
                "bytes": os.path.getsize(path),
                "sha256": checks.sha256(path),
                "dpi": checks.png_dpi(path),
                "background": canvas.background,
                "clear_margin_px": margin,
                "planned_margin_px": round(canvas.margin(), 1),
                "nearest_stock": {kk: {"distance": v[0], "file": v[1]} for kk, v in near.items()},
                "mask_hash": maskhash.to_hex(whole),
                "art_region_hash": maskhash.to_hex(region),
                "variant": d["variant"],
                "variant_seed_suffix": d["seed"][len(seed):],
                "seed_try": {kk: v for kk, v in d["tries"].items() if kk == pid or kk.startswith(pid + "-")},
            }
            problems = []
            if size not in (LANDSCAPE, PORTRAIT):
                problems.append("size %s" % (size,))
            if entry["bytes"] >= 30 * 1000 * 1000:
                problems.append("bytes %d" % entry["bytes"])
            if entry["dpi"] is None or min(entry["dpi"]) < DPI:
                problems.append("dpi %s" % (entry["dpi"],))
            if min(margin.values()) < MARGIN:
                problems.append("margin %s" % margin)
            for kk, (dist, fid) in near.items():
                if dist < need:
                    problems.append("near %s: %s at %d" % (kk, fid, dist))
            if problems:
                raise SystemExit("piece %s fails: %s" % (pid, "; ".join(problems)))
            files[pid] = entry
            log("ok %s %dx%d %.1f MB margin %d nearest stock %d/%d/%d variant %d" % (
                entry["file"], size[0], size[1], entry["bytes"] / 1e6, min(margin.values()),
                near["whole"][0], near["whole_from_png"][0], near["art_region"][0], d["variant"]))
        pr = checks.pairwise_min(region_bits)
        pw = checks.pairwise_min(whole_bits)
        if pr[0] < need:
            raise SystemExit("pieces %s and %s are too alike (art region distance %d)" % (pr[1], pr[2], pr[0]))
        manifest = {
            "seed": seed,
            "catalogue_seed": cman.get("seed"),
            "files": files,
            "threshold_bits": need,
            "closest_pair_art_region": {"distance": pr[0], "a": pr[1], "b": pr[2]},
            "closest_pair_whole": {"distance": pw[0], "a": pw[1], "b": pw[2]},
        }
        # listings
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["File", "Orientation", "Width", "Height", "Largest size", "Title", "Tags", "Tag count", "Description"])
        for pid, _fn in PIECES:
            e = files[pid]
            tags = LISTINGS[pid][2]
            w.writerow([e["file"], e["orientation"], e["width"], e["height"], e["largest_size"], e["title"], ", ".join(tags), len(tags), description(pid)])
        with open(os.path.join(out, "listings.csv"), "w", encoding="utf-8", newline="") as fh:
            fh.write(buf.getvalue())
        # contact sheet
        items = []
        for pid, _fn in PIECES:
            with Image.open(os.path.join(out, file_name(pid))) as im:
                t = im.convert("RGB")
                t.thumbnail((900, 900), Image.LANCZOS)
            items.append((t, "%s %s" % (pid, LISTINGS[pid][1]), (files[pid]["width"], files[pid]["height"])))
        sheets.wall_sheet(items, os.path.join(out, "contact-sheet.png"), "displate - 12 pieces for approval", MARGIN)
        with open(os.path.join(out, "owner-steps-he.md"), "w", encoding="utf-8", newline="") as fh:
            fh.write(owner.displate_steps([files[p] for p, _ in PIECES], [[file_name(p) for p in w] for w in UPLOAD_WEEKS], notes))
        with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8", newline="") as fh:
            fh.write(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
        return manifest
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
