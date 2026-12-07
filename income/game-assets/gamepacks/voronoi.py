"""Periodic cell layouts: Voronoi (Worley) cells, bricks, herringbone, hex, slabs, panels.

Every layout returns a dict of per-pixel arrays for a square tile of `size` pixels:
  id    int64   cell id (same id = same stone/brick/plank)
  edge  float   distance to the cell border in pixels (0 on the border)
  u, v  float   position inside the cell, 0..1 (where it makes sense)
All layouts wrap around: the counts of cells per row/column divide the tile exactly.
"""

import numpy as np

from .noise import coords


def cells(size, nx, ny, offsets):
    """Voronoi over one point per grid cell, with toroidal distance.

    offsets: array (ny, nx, 2) with each point's position inside its grid cell
    (0..1 = inside; values a little outside are fine). Returns id, f1 (distance to the
    nearest point, px), f2, edge (exact distance to the nearest Voronoi border, px),
    cx, cy (nearest point coordinates, px, unwrapped near the pixel).
    """
    cw = size / nx
    ch = size / ny
    x, y = coords(size)
    gx = np.floor(x / cw).astype(np.int64)
    gy = np.floor(y / ch).astype(np.int64)
    rng_x = (-2, -1, 0, 1, 2)
    rng_y = (-1, 0, 1) if ny > 2 else (-1, 0, 1)
    best = np.full(x.shape, np.inf)
    second = np.full(x.shape, np.inf)
    bid = np.zeros(x.shape, dtype=np.int64)
    bpx = np.zeros(x.shape)
    bpy = np.zeros(x.shape)
    cand = []
    for dy in rng_y:
        for dx in rng_x:
            cx_i = gx + dx
            cy_i = gy + dy
            wx = cx_i % nx
            wy = cy_i % ny
            px = (cx_i + offsets[wy, wx, 0]) * cw
            py = (cy_i + offsets[wy, wx, 1]) * ch
            d = np.hypot(px - x, py - y)
            cand.append((px, py))
            closer = d < best
            second = np.where(closer, best, np.minimum(second, d))
            best = np.where(closer, d, best)
            bid = np.where(closer, wy * nx + wx, bid)
            bpx = np.where(closer, px, bpx)
            bpy = np.where(closer, py, bpy)
    # exact distance to the border = min over other points of the bisector distance
    edge = np.full(x.shape, np.inf)
    for px, py in cand:
        ex = px - bpx
        ey = py - bpy
        ln = np.hypot(ex, ey)
        same = ln < 1e-9
        ln = np.where(same, 1.0, ln)
        mx = (px + bpx) * 0.5
        my = (py + bpy) * 0.5
        dist = ((mx - x) * ex + (my - y) * ey) / ln
        dist = np.where(same, np.inf, dist)
        edge = np.minimum(edge, dist)
    return {"id": bid, "f1": best, "f2": second, "edge": np.maximum(edge, 0.0),
            "cx": bpx, "cy": bpy}


def jittered(size, n, rng, jitter=0.8, ny=None):
    """Voronoi with one randomly placed point per grid cell (n x ny grid)."""
    ny = ny or n
    off = 0.5 + (rng.random((ny, n, 2)) - 0.5) * jitter
    return cells(size, n, ny, off)


def hexagons(size, cols, rows):
    """Hexagonal cells (pointy-top). rows must be even. Hexes stretch a little to fit."""
    if rows % 2:
        raise ValueError("rows must be even for a periodic hex grid")
    off = np.zeros((rows, cols, 2))
    off[:, :, 0] = 0.5
    off[1::2, :, 0] = 1.0
    off[:, :, 1] = 0.5
    return cells(size, cols, rows, off)


def _rect_edge(x, y, x0, y0, x1, y1):
    return np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))


def bricks(size, rows, cols, rng, offset=0.5, width_jitter=0.0):
    """Running-bond bricks: `rows` courses, `cols` bricks per course.

    offset is the shift of each course in brick widths (rows * offset must be whole for
    the tile to wrap, so use an even row count with 0.5). width_jitter > 0 moves the
    joints a little per course while keeping the count.
    """
    if abs(rows * offset - round(rows * offset)) > 1e-9:
        raise ValueError("rows * offset must be a whole number")
    x, y = coords(size)
    bh = size / rows
    bw = size / cols
    r = np.floor(y / bh).astype(np.int64) % rows
    shift = (r * offset % 1.0) * bw
    if width_jitter:
        js = (rng.random(rows) - 0.5) * width_jitter * bw
        shift = shift + js[r]
    xs = (x - shift) % size
    c = np.floor(xs / bw).astype(np.int64) % cols
    x0 = c * bw
    y0 = r * bh
    edge = _rect_edge(xs, y, x0, y0, x0 + bw, y0 + bh)
    return {"id": r * cols + c, "edge": edge, "u": (xs - x0) / bw, "v": (y - y0) / bh,
            "row": r, "bw": bw, "bh": bh}


def courses(size, rows, rng, min_w=0.06, max_w=0.2, row_heights=None):
    """Ashlar / plank courses: each row is split into blocks of random width.

    Widths are fractions of the tile; each row gets a random circular shift so joints do
    not line up. row_heights (fractions summing to 1) gives uneven course heights.
    Returns id, edge, u, v, row, and per-pixel block width/height in px.
    """
    x, y = coords(size)
    if row_heights is None:
        row_heights = np.full(rows, 1.0 / rows)
    row_heights = np.asarray(row_heights, dtype=np.float64)
    row_heights = row_heights / row_heights.sum()
    ys = np.concatenate([[0.0], np.cumsum(row_heights)]) * size
    r = np.searchsorted(ys, y, side="right") - 1
    r = np.clip(r, 0, rows - 1)
    ids = np.zeros(x.shape, dtype=np.int64)
    edge = np.zeros(x.shape)
    u = np.zeros(x.shape)
    bwid = np.zeros(x.shape)
    next_id = 0
    for i in range(rows):
        widths = []
        total = 0.0
        while total < 1.0 - min_w:
            w = rng.uniform(min_w, max_w)
            if total + w > 1.0 - min_w:
                w = 1.0 - total
            widths.append(w)
            total += w
        if total < 1.0:
            widths[-1] += 1.0 - total
        bounds = np.concatenate([[0.0], np.cumsum(widths)]) * size
        shift = rng.uniform(0, size)
        m = r == i
        xs = (x[m] - shift) % size
        k = np.clip(np.searchsorted(bounds, xs, side="right") - 1, 0, len(widths) - 1)
        x0 = bounds[k]
        x1 = bounds[k + 1]
        yy = y[m]
        e = np.minimum(np.minimum(xs - x0, x1 - xs), np.minimum(yy - ys[i], ys[i + 1] - yy))
        ids[m] = next_id + k
        edge[m] = e
        u[m] = (xs - x0) / (x1 - x0)
        bwid[m] = x1 - x0
        next_id += len(widths)
    v = (y - ys[r]) / (ys[r + 1] - ys[r])
    return {"id": ids, "edge": edge, "u": u, "v": v, "row": r, "bw": bwid,
            "bh": (ys[r + 1] - ys[r])}


def herringbone(size, units, k=2):
    """Axis-aligned herringbone of k:1 bricks. `units` = brick widths per tile (multiple of 2k).

    Fundamental piece: one horizontal brick on cells (0..k-1, 0) and one vertical brick on
    cells (0, 1..k); lattice vectors (1, 1) and (-k, k). Returns id, edge, u (along the
    brick), v (across), horiz (bool).
    """
    if units % (2 * k):
        raise ValueError("units must be a multiple of 2k")
    x, y = coords(size)
    s = size / units
    ux = x / s
    uy = y / s
    i = np.floor(ux).astype(np.int64)
    j = np.floor(uy).astype(np.int64)
    cand = [(m, 0, True) for m in range(k)] + [(0, m, False) for m in range(1, k + 1)]
    a_out = np.zeros(x.shape, dtype=np.int64)
    b_out = np.zeros(x.shape, dtype=np.int64)
    horiz = np.zeros(x.shape, dtype=bool)
    found = np.zeros(x.shape, dtype=bool)
    for cx, cy, h in cand:
        tx = i - cx
        ty = j - cy
        ok = ((tx + ty) % 2 == 0) & ((ty - tx) % (2 * k) == 0) & ~found
        a = (tx + ty) // 2
        b = (ty - tx) // (2 * k)
        a_out = np.where(ok, a, a_out)
        b_out = np.where(ok, b, b_out)
        horiz = np.where(ok, h, horiz)
        found |= ok
    if not found.all():
        raise RuntimeError("herringbone layout left a gap")
    # brick origin in units
    ox = (a_out - k * b_out).astype(np.float64)
    oy = (a_out + k * b_out).astype(np.float64)
    oy = np.where(horiz, oy, oy + 1.0)
    lx = ux - ox
    ly = uy - oy
    w = np.where(horiz, k, 1.0)
    hgt = np.where(horiz, 1.0, k)
    edge = np.minimum(np.minimum(lx, w - lx), np.minimum(ly, hgt - ly)) * s
    u = np.where(horiz, lx / k, ly / k)
    v = np.where(horiz, ly, lx)
    # canonical lattice index so a brick cut by the tile edge keeps one id on both sides:
    # one tile step changes (a, b) by (N/2, -B) or (N/2, +B) with B = N / 2k
    big_b = units // (2 * k)
    t = np.floor_divide(b_out, big_b)
    bid = b_out - big_b * t
    aid = np.mod(a_out - (units // 2) * t, units)
    ids = (aid * big_b + bid) * 2 + horiz.astype(np.int64)
    return {"id": ids, "edge": edge, "u": u, "v": v, "horiz": horiz}


def grid_tiles(size, n, m=None):
    """Plain square/rectangular tile grid, n columns x m rows."""
    m = m or n
    x, y = coords(size)
    tw = size / n
    th = size / m
    c = np.floor(x / tw).astype(np.int64)
    r = np.floor(y / th).astype(np.int64)
    edge = _rect_edge(x, y, c * tw, r * th, (c + 1) * tw, (r + 1) * th)
    return {"id": r * n + c, "edge": edge, "u": x / tw - c, "v": y / th - r, "row": r, "col": c}


def kd_panels(size, rng, depth=5, min_frac=0.12):
    """Sci-fi panel layout: the tile is split again and again into rectangles.

    Splits happen inside the unit square, so the outer border is a seam on all four
    sides and the layout wraps. Returns id, edge, u, v, w, h (panel size in px).
    """
    rects = [(0.0, 0.0, 1.0, 1.0)]
    for _ in range(depth):
        out = []
        for (x0, y0, x1, y1) in rects:
            w = x1 - x0
            h = y1 - y0
            if max(w, h) < 2 * min_frac or rng.random() < 0.18:
                out.append((x0, y0, x1, y1))
                continue
            if (w > h and rng.random() < 0.8) or (w == h and rng.random() < 0.5):
                t = rng.uniform(0.3, 0.7)
                xm = round((x0 + w * t) * 64) / 64.0
                if xm - x0 < min_frac or x1 - xm < min_frac:
                    out.append((x0, y0, x1, y1))
                    continue
                out += [(x0, y0, xm, y1), (xm, y0, x1, y1)]
            else:
                t = rng.uniform(0.3, 0.7)
                ym = round((y0 + h * t) * 64) / 64.0
                if ym - y0 < min_frac or y1 - ym < min_frac:
                    out.append((x0, y0, x1, y1))
                    continue
                out += [(x0, y0, x1, ym), (x0, ym, x1, y1)]
        rects = out
    x, y = coords(size)
    ids = np.zeros(x.shape, dtype=np.int64)
    edge = np.zeros(x.shape)
    u = np.zeros(x.shape)
    v = np.zeros(x.shape)
    pw = np.zeros(x.shape)
    ph = np.zeros(x.shape)
    for k, (x0, y0, x1, y1) in enumerate(rects):
        a0, b0, a1, b1 = x0 * size, y0 * size, x1 * size, y1 * size
        m = (x >= a0) & (x < a1) & (y >= b0) & (y < b1)
        ids[m] = k
        edge[m] = _rect_edge(x[m], y[m], a0, b0, a1, b1)
        u[m] = (x[m] - a0) / (a1 - a0)
        v[m] = (y[m] - b0) / (b1 - b0)
        pw[m] = a1 - a0
        ph[m] = b1 - b0
    return {"id": ids, "edge": edge, "u": u, "v": v, "w": pw, "h": ph, "rects": rects}


def per_cell(ids, rng, n=None):
    """A random value 0..1 for every cell id (lookup table indexed by id)."""
    n = int(ids.max()) + 1 if n is None else n
    table = rng.random(n)
    return table[ids]
