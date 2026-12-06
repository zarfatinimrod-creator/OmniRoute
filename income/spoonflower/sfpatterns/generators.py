"""Spoonflower variants of two design-catalog generators, drawn with that package's own pieces
(read-only). The motif drawing is the same; one placement or layering rule is added.

- fern_fronds_apart (c2, PG03): PG03 drops each frond at a Poisson point with a random turn, so
  fronds of the same colour cross and their leaflets knot together (measured on 100 seeds of
  the c2 stream: 4 to 17 touching pairs per tile, never 0, so rejecting whole attempts cannot
  work). Here each frond keeps its point but is re-drawn (new length, bend and turn) until it
  stays GAP units clear of every frond already placed, on the torus; a point that finds no
  clear frond is left empty.
- dandelion_clocks_backed (c7, PG05): PG05 draws the stems under the seed heads, but a head is
  only thin rays, so each stem shows through the gaps all the way to the centre. Here a disc of
  the ground colour sits between the stems and the rays of each head."""

import math

FERN_SPACING = 615  # PG03's Poisson distance between frond centres
GAP = 28.0  # units kept clear between two fronds (about 13 px on the 1800 px tile)
TRIES = 60  # re-draws of a frond before its point is left empty
PUFF = 0.94  # disc radius / head radius R: rays end at 0.12 R + 0.66 R * 1.24 = 0.94 R


def _torus_copies(geom, width, height):
    from shapely import affinity

    return [affinity.translate(geom, dx, dy) for dx in (-width, 0, width) for dy in (-height, 0, height)]


def fern_fronds_apart(rng):
    """PG03 (design-catalog designcat.sets.pg.fern_fronds) with no two fronds within GAP units
    of each other. A try is tested on its centre lines: two fronds are clear when their centre
    lines are GAP + PEN apart (PEN = the sum of the widest half-pens, 13 / 2 + 13 / 2), so the
    pen outline is only built for the frond kept. Art.notes holds the frond count, the empty
    points and the touching pairs of the drawn outlines (0; build.choose rejects an attempt
    otherwise)."""
    import shapely
    from shapely.geometry import MultiLineString
    from shapely.ops import unary_union

    from designcat import geom as G
    from designcat.registry import Art
    from designcat.sets import pg
    from designcat.svg import Doc

    W, H, P = pg.W, pg.H, pg.P
    PENS = ((0, 13), (1, 8), (2, 6))  # PG03's pen width per order (axis, pinna, pinnule)
    clear = GAP + max(w for _, w in PENS)
    L = pg.Layers()
    doc = Doc(W, H).background(P["paper"])
    placed = []  # (bounds, centre lines) of every torus copy of every frond kept
    fronds, empty = [], 0
    for x, y in G.poisson(rng, W, H, FERN_SPACING):
        for _ in range(TRIES):
            length = rng.uniform(620, 820)
            lines = pg.lsystem_fern(length, rng.uniform(-0.9, 0.9), rng)
            rot = rng.random() * math.tau
            allp = [p for o in lines.values() for line in o for p in line]
            cx = sum(p[0] for p in allp) / len(allp)
            cy = sum(p[1] for p in allp) / len(allp)
            moved = {
                order: [
                    G.move_pts(G.rot_pts([(px - cx, py - cy) for px, py in ln], rot), x, y)
                    for ln in lines[order]
                ]
                for order, _ in PENS
            }
            centre = MultiLineString([ln for order, _ in PENS for ln in moved[order] if len(ln) >= 2])
            x0, y0, x1, y1 = centre.bounds
            if any(
                b[0] - clear < x1
                and x0 < b[2] + clear
                and b[1] - clear < y1
                and y0 < b[3] + clear
                and shapely.dwithin(centre, g, clear)
                for b, g in placed
            ):
                continue
            colour = "dark green" if len(fronds) % 3 else "moss"
            parts = [G.thick_many(moved[order], w) for order, w in PENS]
            for g in parts:
                L.add("fronds-" + colour.replace(" ", "-"), colour, g)
            fronds.append(unary_union(parts))
            placed += [(c.bounds, c) for c in _torus_copies(centre, W, H)]
            break
        else:
            empty += 1
    for x, y in G.poisson(rng, W, H, 260):
        L.add("spores", "ochre", G.circle(x, y, 9))
    # keep spores off the fronds (as PG03 does)
    fr = [k for k in L.order if k[0].startswith("fronds")]
    block = unary_union([g for k in fr for g in L.geo[k]]).buffer(30)
    L.geo[("spores", "ochre")] = [g for g in L.geo[("spores", "ochre")] if not g.intersects(block)]
    L.write(doc)
    notes = {"fronds": len(fronds), "empty_points": empty, "touching": touching_pairs(fronds, W, H)}
    return Art(doc, notes=notes)


def touching_pairs(geoms, width, height, gap=0.0):
    """Pairs of geometries closer than gap (touching when gap is 0) on the torus."""
    import shapely

    n = 0
    for i, a in enumerate(geoms):
        for b in geoms[i + 1 :]:
            if any(
                shapely.dwithin(a, c, gap) if gap else a.intersects(c)
                for c in _torus_copies(b, width, height)
            ):
                n += 1
    return n


def dandelion_clocks_backed(rng):
    """PG05 (design-catalog designcat.sets.pg.dandelion_clocks), line for line and with the same
    random draws, plus a disc of the ground colour behind each head's rays."""
    from designcat import geom as G
    from designcat.registry import Art
    from designcat.sets import pg
    from designcat.svg import Doc

    W, H, P, TAU = pg.W, pg.H, pg.P, math.tau
    L = pg.Layers().declare(
        ("stems", "moss"), ("puff-backs", "dark green"), ("filaments", "paper"), ("centres", "ochre")
    )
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

    for x, y in G.poisson(rng, W, H, 600):
        R = rng.uniform(150, 200)
        stem_a = rng.uniform(1.2, 1.9)
        sl = R * rng.uniform(1.4, 1.9)
        stem = G.quad(
            (x, y),
            (x + math.cos(stem_a + 0.4) * sl * 0.5, y + math.sin(stem_a + 0.4) * sl * 0.5),
            (x + math.cos(stem_a) * sl, y + math.sin(stem_a) * sl),
            30,
        )
        L.add("stems", "moss", G.thick(stem, 10))
        L.add("puff-backs", "dark green", G.circle(x, y, R * PUFF))
        n = rng.choice([40, 46, 52])
        missing = set(rng.sample(range(n), rng.randint(0, 6)))
        for j in range(n):
            if j in missing:
                continue
            a = j * TAU / n + rng.uniform(-0.03, 0.03)
            seed(x + math.cos(a) * R * 0.12, y + math.sin(a) * R * 0.12, a, R * 0.66, 4.5)
        L.add("centres", "ochre", G.circle(x, y, R * 0.13))
    for x, y in G.poisson(rng, W, H, 420):
        if rng.random() < 0.35:
            seed(x, y, rng.random() * TAU, 70, 4.5)
    L.write(doc)
    return Art(doc)


VARIANTS = {"fern_fronds_apart": fern_fronds_apart, "dandelion_clocks_backed": dandelion_clocks_backed}
