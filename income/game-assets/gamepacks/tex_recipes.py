"""Material recipes. Each recipe is a function (size, rng) -> fields dict:

  height     float (S, S) 0..1      relief, 1 = highest
  albedo     float (S, S, 3) 0..1   sRGB base colour
  roughness  float (S, S) 0..1
  metallic   float (S, S) 0..1      0 for non-metals
  metal_mask bool  (S, S)           where bare metal is (metal recipes only)
  opacity    float (S, S) optional

Every recipe combines at least two techniques (cells or a layout, fractal noise, domain
warp, erosion, masks for wear/grime/rust). All operations wrap around, so every map tiles.
"""

import numpy as np

from . import noise as nz
from . import voronoi as vo


# ---------------------------------------------------------------- colour helpers

def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def ramp(t, stops):
    """Map t (0..1) through evenly spaced hex colour stops -> (..., 3)."""
    cols = np.array([hexc(s) for s in stops])
    t = np.clip(t, 0.0, 1.0) * (len(cols) - 1)
    i = np.clip(np.floor(t).astype(np.int64), 0, len(cols) - 2)
    f = (t - i)[..., None]
    return cols[i] * (1 - f) + cols[i + 1] * f


def mix(a, b, t):
    t = np.asarray(t)
    if t.ndim == 2 and np.ndim(a) == 3 or (t.ndim == 2 and np.ndim(b) == 3):
        t = t[..., None]
    return a * (1 - t) + b * t


def shade(col, f):
    """Multiply a colour field by a scalar field."""
    return col * np.asarray(f)[..., None]


def cell_colour(ids, rng, stops, spread=1.0):
    """One colour per cell picked along a palette ramp."""
    t = vo.per_cell(ids, rng)
    return ramp(0.5 + (t - 0.5) * spread, stops)


def dome(edge, radius, power=0.5):
    """Rounded profile: 0 at the border, 1 once `radius` px inside."""
    t = np.clip(edge / radius, 0.0, 1.0)
    return (1.0 - (1.0 - t) ** 2) ** power


def bevel(edge, width):
    return nz.smoothstep(0.0, width, edge)


def cavity(h, size, r=0.01):
    """Positive where a pixel sits below its neighbourhood (dirt collects there)."""
    c = np.clip(nz.blur(h, r * size) - h, 0, None)
    return c / (np.percentile(c, 99) + 1e-9)


def crest(h, size, r=0.006):
    """Positive on edges and bumps that stick out (wear shows there)."""
    c = np.clip(h - nz.blur(h, r * size), 0, None)
    return c / (np.percentile(c, 99) + 1e-9)


def finish(height, albedo, rough, metallic=None, metal_mask=None, opacity=None, **extra):
    s = height.shape[0]
    out = {
        "height": nz.normalize(height),
        "albedo": np.clip(albedo, 0.0, 1.0),
        "roughness": np.clip(rough, 0.02, 1.0),
        "metallic": np.zeros((s, s)) if metallic is None else np.clip(metallic, 0.0, 1.0),
        "metal_mask": np.zeros((s, s), dtype=bool) if metal_mask is None else metal_mask,
    }
    if opacity is not None:
        out["opacity"] = np.clip(opacity, 0.0, 1.0)
    out.update(extra)
    return out


def sp(S, rng, beta, fmin, fmax=None, stretch=(1, 1), angle=0.0):
    """Spectral noise with fmin/fmax given at 2048 px scale (cycles per tile)."""
    return nz.spectral(S, rng, beta=beta, fmin=fmin, fmax=fmax, stretch=stretch, angle=angle)


def px(S, v):
    """Pixels at 2048 scale -> pixels at this size."""
    return v * S / 2048.0


def stone_surface(S, rng, lay, radius, lump=0.35, grain=0.08, chip=0.25, tilt=0.15):
    """Generic stone relief over a cell layout: rounded edges, lumps, grain, chipped rims."""
    e = lay["edge"]
    prof = dome(e, px(S, radius))
    lumps = sp(S, rng, 2.6, 6, 160)
    grain_n = sp(S, rng, 1.2, 120)
    chips_n = sp(S, rng, 2.0, 24, 400)
    h = prof * (1.0 + tilt * (vo.per_cell(lay["id"], rng) - 0.5))
    h = h + lump * 0.12 * lumps * prof + grain * 0.05 * grain_n
    near = 1.0 - nz.smoothstep(0, px(S, radius * 2.2), e)
    h = h - chip * 0.25 * near * nz.smoothstep(0.2, 1.4, chips_n)
    return h, prof


# ---------------------------------------------------------------- pack A: stone, brick, ruins

def cobblestone(S, rng):
    off = 0.5 + (rng.random((12, 9, 2)) - 0.5) * np.array([0.35, 0.3])
    off[1::2, :, 0] += 0.5
    lay = vo.cells(S, 9, 12, off)
    wx = sp(S, rng, 2.5, 6, 80) * px(S, 8)
    wy = sp(S, rng, 2.5, 6, 80) * px(S, 8)
    e = nz.warp(lay["edge"], wx, wy)
    joint_w = px(S, 13)
    inner = np.clip(e - joint_w, 0, None)
    prof = dome(inner, px(S, 55), 0.55)
    lumps = sp(S, rng, 2.6, 8, 200)
    grain = sp(S, rng, 1.1, 150)
    tilt = vo.per_cell(lay["id"], rng)
    h = prof * (0.75 + 0.35 * tilt) + 0.06 * lumps * prof + 0.012 * grain
    joint = 1.0 - nz.smoothstep(0, px(S, 3), inner)
    sand = sp(S, rng, 1.0, 220)
    h = np.where(joint > 0.5, 0.05 + 0.025 * sand + 0.04 * nz.normalize(lumps), h)
    base = cell_colour(lay["id"], rng, ["4f4d4b", "5f5a54", "6d6862", "585c60", "7a7268", "66615a"])
    tone = sp(S, rng, 2.2, 10, 300)
    alb = shade(base, 1.0 + 0.10 * tone + 0.05 * grain)
    joint_col = ramp(nz.normalize(sand + lumps), ["2a2620", "3b342b", "4a4135"])
    alb = mix(alb, joint_col, joint)
    polish = np.clip(crest(h, S, 0.025), 0, 1) * prof
    alb = shade(alb, 1.0 + 0.18 * polish)
    alb = shade(alb, 1.0 - 0.4 * np.clip(cavity(h, S, 0.01), 0, 1))
    rough = 0.8 + 0.12 * joint - 0.25 * polish + 0.04 * tone
    return finish(h, alb, rough)


def flagstone_paving(S, rng):
    lay = vo.jittered(S, 5, rng, jitter=0.85)
    wx = sp(S, rng, 2.5, 3, 40) * px(S, 18)
    wy = sp(S, rng, 2.5, 3, 40) * px(S, 18)
    e = nz.warp(lay["edge"], wx, wy)
    ids = nz.warp_nearest(lay["id"], wx, wy)
    lay2 = {"edge": e, "id": ids}
    h, prof = stone_surface(S, rng, lay2, radius=40, lump=0.25, chip=0.3, tilt=0.08)
    strata = sp(S, rng, 1.8, 4, 200, stretch=(1.0, 6.0), angle=0.4)
    h = h + 0.02 * strata * prof
    gap = 1.0 - nz.smoothstep(px(S, 4), px(S, 14), e)
    soil = sp(S, rng, 1.2, 60)
    h = np.where(gap > 0.5, 0.05 + 0.03 * soil, h)
    base = cell_colour(ids, rng, ["8c8579", "9b9384", "a39a88", "857d71", "958b7a"], 0.8)
    alb = shade(base, 1.0 + 0.08 * strata + 0.08 * sp(S, rng, 2.0, 8))
    dirt = ramp(nz.normalize(soil), ["2f2a22", "3d362b", "4a4234"])
    moss = nz.smoothstep(0.4, 1.4, sp(S, rng, 2.2, 10)) * (1.0 - nz.smoothstep(0, px(S, 30), e))
    alb = mix(alb, dirt, gap)
    alb = mix(alb, ramp(nz.normalize(soil), ["3c4a22", "52602c"]), moss * 0.6)
    alb = shade(alb, 1.0 - 0.35 * np.clip(cavity(h, S), 0, 1))
    rough = 0.82 + 0.1 * gap + 0.05 * strata * 0.3
    return finish(h, alb, rough)


def _brick_relief(S, rng, lay, mortar_px, radius, chip=0.35):
    e = lay["edge"]
    wx = sp(S, rng, 2.0, 8, 200) * px(S, 2.5)
    e2 = e + wx
    body = dome(np.clip(e2 - px(S, mortar_px), 0, None), px(S, radius), 0.6)
    lumps = sp(S, rng, 2.4, 12, 300)
    pits = nz.smoothstep(1.2, 2.6, sp(S, rng, 1.0, 120))
    h = body * (0.85 + 0.15 * vo.per_cell(lay["id"], rng)) + 0.05 * lumps * body - 0.08 * pits * body
    chips_n = sp(S, rng, 2.0, 30, 500)
    near = 1.0 - nz.smoothstep(0, px(S, radius * 3), np.clip(e2 - px(S, mortar_px), 0, None))
    h = h - chip * 0.4 * near * nz.smoothstep(0.3, 1.5, chips_n) * body
    mortar = 1.0 - nz.smoothstep(px(S, mortar_px - 1.5), px(S, mortar_px + 1.5), e2)
    sand = sp(S, rng, 1.0, 250)
    h = np.where(mortar > 0.5, 0.18 + 0.03 * sand, np.maximum(h, 0.18 + 0.01 * sand))
    return h, body, mortar, sand


def red_brick_old(S, rng):
    lay = vo.bricks(S, 16, 4, rng, width_jitter=0.04)
    h, body, mortar, sand = _brick_relief(S, rng, lay, 7, 6)
    base = cell_colour(lay["id"], rng, ["6e2f22", "823a28", "934530", "7a3626", "a0553a", "5e2a20"])
    burn = vo.per_cell(lay["id"], rng)
    tone = sp(S, rng, 1.6, 20, 600)
    alb = shade(base, 1.0 + 0.10 * tone)
    alb = mix(alb, hexc("3b2420"), 0.35 * nz.smoothstep(0.75, 1.0, burn) * (0.6 + 0.4 * lay["u"]))
    soot = nz.smoothstep(0.3, 1.6, sp(S, rng, 2.4, 3, 30))
    alb = shade(alb, 1.0 - 0.25 * soot)
    mor = ramp(nz.normalize(sand), ["7a756a", "8d887b", "9c9686"])
    alb = mix(alb, mor, mortar)
    alb = shade(alb, 1.0 - 0.35 * np.clip(cavity(h, S), 0, 1))
    eff = nz.smoothstep(0.8, 2.0, sp(S, rng, 2.0, 6, 120)) * body
    alb = mix(alb, hexc("b8b2a4"), 0.35 * eff)
    rough = 0.80 + 0.12 * mortar + 0.04 * tone
    return finish(h, alb, rough)


def brick_mossy(S, rng):
    lay = vo.bricks(S, 14, 4, rng, width_jitter=0.05)
    h, body, mortar, sand = _brick_relief(S, rng, lay, 9, 8, chip=0.55)
    base = cell_colour(lay["id"], rng, ["5d4136", "6b4a3b", "57443c", "735446", "4d3a32"])
    alb = shade(base, 1.0 + 0.1 * sp(S, rng, 1.6, 20, 600))
    alb = mix(alb, ramp(nz.normalize(sand), ["555046", "68625a"]), mortar)
    cav = np.clip(cavity(h, S, 0.015), 0, 1)
    damp = nz.normalize(sp(S, rng, 2.4, 3, 60))
    clump = nz.normalize(sp(S, rng, 2.0, 20, 400))
    lower_edge = (lay["v"] > 0.7) * body
    moss_m = nz.smoothstep(0.5, 0.74, damp + 0.35 * mortar + 0.25 * cav + 0.15 * lower_edge
                           + 0.25 * (clump - 0.5))
    fuzz = sp(S, rng, 0.8, 250)
    moss_col = ramp(nz.normalize(fuzz + 1.2 * clump), ["27301a", "374421", "4a5a2a", "5c6c33", "6e7c3e"])
    h = h + 0.12 * moss_m * (0.6 + 0.4 * clump) + 0.02 * fuzz * moss_m
    alb = mix(alb, moss_col, moss_m)
    alb = shade(alb, 1.0 - 0.3 * cav)
    rough = 0.82 + 0.12 * moss_m + 0.06 * mortar
    return finish(h, alb, rough)


def castle_ashlar(S, rng):
    heights = rng.choice([1.0, 1.0, 1.35], size=7)
    lay = vo.courses(S, 7, rng, min_w=0.16, max_w=0.42, row_heights=heights)
    wx = sp(S, rng, 2.4, 6, 100) * px(S, 4)
    e = np.clip(lay["edge"] + wx, 0, None)
    lay2 = {"edge": e, "id": lay["id"]}
    h, prof = stone_surface(S, rng, lay2, radius=30, lump=0.6, chip=0.7, tilt=0.12)
    tool = sp(S, rng, 1.5, 60, 600, stretch=(1, 3), angle=rng.uniform(0, 3))
    h = h + 0.006 * tool * prof
    joint = 1.0 - nz.smoothstep(px(S, 4), px(S, 9), e)
    h = np.where(joint > 0.5, 0.08 + 0.02 * sp(S, rng, 1.0, 200), h)
    base = cell_colour(lay["id"], rng, ["6f6a62", "857f74", "958e82", "7a746a", "a39b8a", "8c8070"], 1.0)
    stain = nz.smoothstep(0.0, 1.6, sp(S, rng, 2.3, 4, 60))
    streak = nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), px(S, 2), px(S, 60)))
    alb = shade(base, 1.0 + 0.08 * sp(S, rng, 2.0, 10) - 0.15 * stain - 0.025 * streak)
    lichen = nz.smoothstep(1.0, 2.0, sp(S, rng, 2.0, 30, 400)) * prof
    alb = mix(alb, hexc("a8a27a"), 0.35 * lichen)
    alb = mix(alb, hexc("3e3a34"), joint)
    alb = shade(alb, 1.0 - 0.4 * np.clip(cavity(h, S), 0, 1))
    alb = shade(alb, 1.0 + 0.1 * np.clip(crest(h, S, 0.01), 0, 1))
    rough = 0.84 + 0.06 * joint - 0.04 * lichen
    return finish(h, alb, rough)


def rubble_wall(S, rng):
    lay = vo.jittered(S, 8, rng, jitter=0.95, ny=10)
    wx = sp(S, rng, 2.5, 4, 60) * px(S, 14)
    wy = sp(S, rng, 2.5, 4, 60) * px(S, 14)
    e = nz.warp(lay["edge"], wx, wy)
    ids = nz.warp_nearest(lay["id"], wx, wy)
    lay2 = {"edge": np.clip(e - px(S, 10), 0, None), "id": ids}
    h, prof = stone_surface(S, rng, lay2, radius=80, lump=0.8, chip=0.3, tilt=0.5)
    facets = nz.ridged(sp(S, rng, 2.0, 6, 80))
    h = h + 0.08 * facets * prof
    mortar = 1.0 - nz.smoothstep(0, px(S, 6), lay2["edge"])
    h = np.where(mortar > 0.5, 0.06 + 0.04 * sp(S, rng, 1.3, 120), h)
    base = cell_colour(ids, rng, ["6b6457", "7b7365", "5f594f", "8a8170", "75695a", "585249"])
    alb = shade(base, 1.0 + 0.10 * sp(S, rng, 2.0, 10) + 0.06 * facets)
    alb = mix(alb, ramp(nz.normalize(sp(S, rng, 1.0, 200)), ["5a5447", "726b5c"]), mortar)
    alb = shade(alb, 1.0 - 0.5 * np.clip(cavity(h, S, 0.02), 0, 1))
    rough = 0.86 + 0.08 * mortar
    return finish(h, alb, rough)


def sandstone_layered(S, rng):
    x, y = nz.coords(S)
    n_layers = 14
    thick = rng.uniform(0.5, 1.6, n_layers)
    bounds = np.concatenate([[0.0], np.cumsum(thick)])
    bounds = bounds / bounds[-1] * S
    hard = rng.random(n_layers)
    col_pick = rng.random(n_layers)
    warp = sp(S, rng, 2.8, 1, 30) * px(S, 60) + sp(S, rng, 2.2, 4, 100) * px(S, 8)
    yy = (y + warp) % S
    li = np.clip(np.searchsorted(bounds, yy, side="right") - 1, 0, n_layers - 1)
    t_in = (yy - bounds[li]) / (bounds[li + 1] - bounds[li])
    hd = hard[li]
    # hard layers stand out, soft layers are scooped back; rounded layer edges
    rim = np.sin(np.pi * np.clip(t_in, 0, 1)) ** 0.35
    h = 0.35 + 0.45 * hd * rim + 0.15 * rim
    cross = 0.5 + 0.5 * np.sin(yy / px(S, 9) + 2 * sp(S, rng, 2.0, 3, 60))
    h = h + 0.03 * cross
    pock = nz.smoothstep(0.9, 2.2, sp(S, rng, 1.6, 30, 600)) * (1.0 - hd)
    h = h - 0.12 * pock
    h = nz.erode(h, iterations=4, strength=0.5, sigma=px(S, 2.5))
    joints = vo.jittered(S, 5, rng, jitter=0.7, ny=2)
    jd = nz.warp(joints["edge"], sp(S, rng, 2.4, 6, 100) * px(S, 10), sp(S, rng, 2.4, 6, 100) * px(S, 4))
    jcr = 1.0 - nz.smoothstep(0, px(S, 5), jd)
    jcr *= nz.smoothstep(-0.2, 0.5, sp(S, rng, 2.0, 3, 30))
    h = h - 0.25 * jcr
    grain = sp(S, rng, 1.0, 200)
    h = h + 0.02 * grain
    col = ramp(col_pick[li], ["9a6340", "b07448", "c48a58", "d3a676", "b98758", "a46c46"])
    band_fine = 0.5 + 0.5 * np.sin(yy / px(S, 5) + 3 * sp(S, rng, 2.2, 3, 100))
    alb = shade(col, 0.9 + 0.12 * band_fine + 0.05 * grain + 0.08 * sp(S, rng, 2.4, 3, 80))
    alb = shade(alb, 1.0 - 0.35 * np.clip(cavity(h, S, 0.01), 0, 1) - 0.35 * jcr)
    desert = nz.smoothstep(0.4, 1.6, sp(S, rng, 2.4, 2, 50))
    alb = mix(alb, hexc("5a3a26"), 0.25 * desert)
    rough = 0.88 + 0.06 * pock - 0.04 * hd
    return finish(h, alb, rough)


def concrete_cracked(S, rng):
    base_n = sp(S, rng, 2.2, 3, 400)
    fine = sp(S, rng, 1.0, 150)
    pores = nz.smoothstep(2.0, 2.9, sp(S, rng, 0.6, 200))
    aggregate = nz.smoothstep(1.1, 2.0, sp(S, rng, 1.2, 40, 400))
    h = 0.6 + 0.04 * base_n + 0.01 * fine - 0.1 * pores + 0.03 * aggregate
    lay = vo.jittered(S, 4, rng, jitter=0.9)
    wx = sp(S, rng, 2.2, 4, 200) * px(S, 40)
    wy = sp(S, rng, 2.2, 4, 200) * px(S, 40)
    d = nz.warp(lay["edge"], wx, wy) + np.abs(sp(S, rng, 1.4, 60, 700)) * px(S, 2.0)
    width = px(S, 5.0) * (0.3 + nz.normalize(sp(S, rng, 2.0, 3, 40)))
    crack = 1.0 - nz.smoothstep(0, width, d)
    keep = nz.smoothstep(-0.5, 0.3, sp(S, rng, 2.0, 2, 20))
    crack *= keep
    small = vo.jittered(S, 9, rng, jitter=0.9)
    d2 = nz.warp(small["edge"], wy, wx) + np.abs(sp(S, rng, 1.4, 60, 700)) * px(S, 1.5)
    branch = (1.0 - nz.smoothstep(0, px(S, 2.2), d2)) * nz.smoothstep(0.8, 1.6, sp(S, rng, 2.0, 3, 40))
    branch *= 1.0 - nz.smoothstep(px(S, 10), px(S, 120), d)
    crack = np.maximum(crack, branch)
    halo = (1.0 - nz.smoothstep(0, px(S, 20), d)) * keep
    h = h - 0.45 * crack - 0.03 * halo
    stain = sp(S, rng, 2.4, 2, 80)
    alb = ramp(nz.normalize(base_n * 0.6 + 0.1 * fine + 0.4 * stain), ["7a7873", "8a8782", "98958f", "a5a29b"])
    alb = shade(alb, 1.0 - 0.12 * nz.smoothstep(0.5, 2.0, stain) - 0.2 * pores + 0.05 * aggregate)
    alb = shade(alb, 1.0 - 0.75 * crack - 0.12 * halo)
    water = nz.blur_aniso(rng.standard_normal((S, S)), px(S, 3), px(S, 90))
    alb = shade(alb, 1.0 - 0.1 * nz.smoothstep(0.5, 2.5, nz.standardize(water)))
    rough = 0.86 + 0.06 * pores - 0.05 * nz.smoothstep(0.5, 2.0, stain) + 0.05 * crack
    return finish(h, alb, rough)


def brick_herringbone_floor(S, rng):
    lay = vo.herringbone(S, 16, k=2)
    h, body, mortar, sand = _brick_relief(S, rng, lay, 5, 5, chip=0.25)
    worn = nz.normalize(sp(S, rng, 2.4, 2, 30))
    h = h - 0.05 * worn * body
    base = cell_colour(lay["id"], rng, ["7a4632", "8a5038", "6d3e2e", "955c40", "80493a"], 0.9)
    alb = shade(base, 1.0 + 0.08 * sp(S, rng, 1.5, 30, 700) + 0.12 * (worn - 0.5))
    alb = mix(alb, ramp(nz.normalize(sand), ["5f5a50", "6f695e"]), mortar)
    alb = shade(alb, 1.0 - 0.35 * np.clip(cavity(h, S), 0, 1))
    polish = crest(h, S, 0.02)
    rough = 0.74 + 0.14 * mortar - 0.12 * worn * body - 0.06 * np.clip(polish, 0, 1)
    return finish(h, alb, rough)


def hex_stone_tiles(S, rng):
    lay = vo.hexagons(S, 7, 8)
    h, prof = stone_surface(S, rng, lay, radius=16, lump=0.15, chip=0.35, tilt=0.06)
    grout = 1.0 - nz.smoothstep(px(S, 5), px(S, 8), lay["edge"])
    h = np.where(grout > 0.5, 0.08 + 0.02 * sp(S, rng, 1.0, 200), h)
    base = cell_colour(lay["id"], rng, ["6a6e70", "76797a", "84837d", "8e8b83", "9a968c", "a29d92",
                                        "5f6466"])
    speck = nz.smoothstep(1.3, 2.4, sp(S, rng, 0.5, 300))
    alb = shade(base, 1.0 + 0.06 * sp(S, rng, 2.0, 12) + 0.15 * speck)
    alb = mix(alb, hexc("3d3a35"), grout)
    alb = shade(alb, 1.0 - 0.3 * np.clip(cavity(h, S), 0, 1))
    rough = 0.7 + 0.2 * grout - 0.05 * speck
    return finish(h, alb, rough)


def marble_tiles(S, rng):
    lay = vo.grid_tiles(S, 4)
    x, y = nz.coords(S)
    meander = sp(S, rng, 2.8, 1, 10)
    folds = nz.ridged(sp(S, rng, 2.2, 2, 24))
    jag = sp(S, rng, 1.6, 20, 160)
    phase = 2 * np.pi * (1 * x + 2 * y) / S + 2.4 * meander + 0.9 * folds + 0.12 * jag
    main = np.sin(phase)
    width = px(S, 2.0) + px(S, 7.0) * nz.normalize(sp(S, rng, 2.2, 2, 16)) ** 2
    d_main = np.abs(main) / (nz.gradient_mag(main) + 1e-6)
    v_main = np.exp(-(d_main / width) ** 2) * (0.35 + 0.65 * nz.smoothstep(-0.8, 0.8, sp(S, rng, 2.0, 2, 20)))
    v_halo = np.exp(-(d_main / px(S, 40.0)) ** 2)
    phase2 = 2 * np.pi * (3 * x - 1 * y) / S + 1.6 * sp(S, rng, 2.6, 1, 14) + 0.08 * jag
    v_fine = contour_lines(np.sin(phase2), px(S, 1.3)) * nz.smoothstep(0.3, 1.4, sp(S, rng, 2.0, 2, 30))
    pick = vo.per_cell(lay["id"], rng)
    flip = pick > 0.5
    v_main = np.where(flip, v_main, v_main.T)
    v_halo = np.where(flip, v_halo, v_halo.T)
    v_fine = np.where(flip, v_fine, v_fine.T)
    cloud = nz.normalize(sp(S, rng, 2.5, 2, 200))
    white = ramp(cloud, ["d4d0c8", "e0dcd4", "eae7e0", "f2efe9"])
    alb = mix(white, hexc("bcb5a9"), 0.45 * v_halo)
    alb = mix(alb, hexc("6a645b"), 0.8 * v_main)
    alb = mix(alb, hexc("9a948a"), 0.45 * v_fine)
    alb = shade(alb, 0.97 + 0.05 * (pick - 0.5))
    grout = 1.0 - nz.smoothstep(px(S, 2.5), px(S, 5), lay["edge"])
    edge_h = dome(np.clip(lay["edge"] - px(S, 3), 0, None), px(S, 4))
    h = 0.1 + 0.9 * edge_h - 0.01 * v_main
    alb = mix(alb, hexc("8e8a82"), grout)
    alb = shade(alb, 1.0 - 0.25 * np.clip(cavity(h, S, 0.005), 0, 1))
    scratch = nz.smoothstep(2.0, 3.0, nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), 0.6, px(S, 40))))
    rough = 0.1 + 0.6 * grout + 0.06 * cloud + 0.12 * scratch + 0.05 * v_main
    return finish(h, alb, rough)


def dungeon_slate_floor(S, rng):
    lay = vo.courses(S, 5, rng, min_w=0.18, max_w=0.45, row_heights=rng.uniform(0.7, 1.3, 5))
    wx = sp(S, rng, 2.5, 6, 80) * px(S, 6)
    e = lay["edge"] + wx
    lay2 = {"edge": np.clip(e, 0, None), "id": lay["id"]}
    h, prof = stone_surface(S, rng, lay2, radius=18, lump=0.2, chip=0.6, tilt=0.12)
    flakes = nz.sample(sp(S, rng, 1.6, 4, 300, stretch=(1, 8), angle=0.1), *nz.coords(S))
    terr = np.floor(nz.normalize(flakes) * 5.0) / 5.0
    h = h + 0.05 * nz.blur(terr, px(S, 1.0)) * prof
    gap = 1.0 - nz.smoothstep(px(S, 3), px(S, 9), e)
    h = np.where(gap > 0.5, 0.04 + 0.02 * sp(S, rng, 1.0, 150), h)
    base = cell_colour(lay["id"], rng, ["2c2f33", "33373b", "3a3d40", "2a2c2e", "403f3d"])
    alb = shade(base, 1.0 + 0.12 * terr + 0.08 * sp(S, rng, 2.0, 8))
    wet = nz.smoothstep(0.6, 1.8, sp(S, rng, 2.4, 3, 40))
    alb = shade(alb, 1.0 - 0.25 * wet)
    alb = mix(alb, hexc("1c1b19"), gap)
    alb = shade(alb, 1.0 - 0.35 * np.clip(cavity(h, S), 0, 1))
    rough = 0.72 - 0.4 * wet * prof + 0.15 * gap
    return finish(h, alb, rough)


def gravel(S, rng):
    lay = vo.jittered(S, 48, rng, jitter=0.9)
    lay2 = vo.jittered(S, 30, rng, jitter=0.9)
    p1 = dome(lay["edge"], px(S, 16), 0.7) * (0.6 + 0.4 * vo.per_cell(lay["id"], rng))
    p2 = dome(lay2["edge"], px(S, 24), 0.7) * (0.7 + 0.3 * vo.per_cell(lay2["id"], rng))
    top = p2 > p1
    h = np.maximum(p1, p2) + 0.03 * sp(S, rng, 1.2, 200)
    c1 = cell_colour(lay["id"], rng, ["5e5a55", "77716a", "8f887e", "6a5f52", "9c968c", "4e4b48"])
    c2 = cell_colour(lay2["id"], rng, ["6a655d", "857e73", "a19a8f", "5a554f", "7b6c5c"])
    alb = np.where(top[..., None], c2, c1)
    alb = shade(alb, 1.0 + 0.06 * sp(S, rng, 1.0, 300))
    alb = shade(alb, 1.0 - 0.55 * np.clip(cavity(h, S, 0.008), 0, 1))
    rough = 0.75 + 0.15 * (1.0 - np.maximum(p1, p2))
    return finish(h, alb, rough)


def dry_cracked_earth(S, rng):
    big = vo.jittered(S, 6, rng, jitter=0.85)
    wx = sp(S, rng, 2.2, 8, 150) * px(S, 12)
    wy = sp(S, rng, 2.2, 8, 150) * px(S, 12)
    e = nz.warp(big["edge"], wx, wy)
    small = vo.jittered(S, 14, rng, jitter=0.9)
    e2 = nz.warp(small["edge"], wy, wx)
    keep_small = nz.smoothstep(-0.2, 0.6, sp(S, rng, 2.0, 4, 40))
    crack_w = px(S, 14) * (0.6 + 0.6 * nz.normalize(sp(S, rng, 2.0, 3, 30)))
    c1 = 1.0 - nz.smoothstep(0, crack_w, e)
    c2 = (1.0 - nz.smoothstep(0, px(S, 5), e2)) * keep_small
    curl = 1.0 - nz.smoothstep(px(S, 10), px(S, 90), e)
    plate = 0.65 + 0.18 * curl + 0.04 * sp(S, rng, 2.0, 10, 300) + 0.015 * sp(S, rng, 1.0, 200)
    h = plate * (1.0 - 0.95 * c1) * (1.0 - 0.45 * c2)
    alb = ramp(nz.normalize(sp(S, rng, 2.2, 3, 200)), ["8a6f50", "9d8264", "ad9474", "947a5a"])
    alb = shade(alb, 1.0 + 0.10 * curl - 0.15 * c2)
    alb = mix(alb, hexc("3a2c1f"), c1)
    dust = nz.smoothstep(0.5, 2.0, sp(S, rng, 1.5, 40))
    alb = mix(alb, hexc("c4b195"), 0.25 * dust * (1 - c1))
    rough = 0.93 - 0.04 * curl
    return finish(h, alb, rough)


def plaster_ruined_brick(S, rng):
    lay = vo.bricks(S, 16, 4, rng)
    hb, body, mortar, sand = _brick_relief(S, rng, lay, 7, 6, chip=0.4)
    brick_col = cell_colour(lay["id"], rng, ["7a3a2a", "8c4632", "6b3426", "985238"])
    brick_col = shade(brick_col, 1.0 + 0.08 * sp(S, rng, 1.6, 20, 600))
    brick_col = mix(brick_col, ramp(nz.normalize(sand), ["77726a", "8a857a"]), mortar)
    big = sp(S, rng, 2.4, 3, 60)
    rough_edge = sp(S, rng, 1.8, 20, 600)
    loss = big + 0.2 * rough_edge
    thr = np.percentile(loss, 30)
    plaster = nz.smoothstep(thr - 0.02, thr + 0.02, loss)
    edge_band = (nz.smoothstep(thr - 0.02, thr + 0.02, loss) - nz.smoothstep(thr + 0.05, thr + 0.25, loss))
    ph = 0.8 + 0.025 * sp(S, rng, 2.0, 8, 300) + 0.015 * sp(S, rng, 1.0, 300)
    h = np.where(plaster > 0.5, ph - 0.04 * np.clip(edge_band, 0, 1), hb * 0.55)
    pcol = ramp(nz.normalize(sp(S, rng, 2.4, 3, 200)), ["b2a796", "c4baa9", "d2c9b9", "bdb19c"])
    grime = nz.blur_aniso(rng.standard_normal((S, S)), px(S, 10), px(S, 120))
    pcol = shade(pcol, 1.0 - 0.10 * nz.smoothstep(0.3, 2.0, nz.standardize(grime))
                 - 0.12 * nz.smoothstep(0.3, 1.6, sp(S, rng, 2.4, 2, 40)))
    alb = mix(brick_col, pcol, plaster)
    alb = mix(alb, hexc("8f8676"), 0.5 * np.clip(edge_band, 0, 1) * plaster)
    alb = shade(alb, 1.0 - 0.4 * np.clip(cavity(h, S, 0.01), 0, 1))
    rough = np.where(plaster > 0.5, 0.88, 0.8) + 0.05 * mortar
    return finish(h, alb, rough)


# ---------------------------------------------------------------- pack B: wood, metal, panels

def oak_planks(S, rng):
    lay = vo.courses(S, 8, rng, min_w=0.3, max_w=0.7)
    late, fib = _plank_grain(S, rng, lay, 22, figure=1.0)
    off = vo.per_cell(lay["id"], rng)
    gap = 1.0 - nz.smoothstep(px(S, 1.5), px(S, 4), lay["edge"])
    bev = dome(lay["edge"], px(S, 6))
    h = 0.75 * bev - 0.04 * late * bev + 0.015 * fib
    h = h * (0.93 + 0.07 * off)
    base = cell_colour(lay["id"], rng, ["8a5d38", "9a6a40", "a6764a", "7e5534", "b08050"], 0.9)
    alb = mix(base, shade(base, 0.58), 0.75 * late)
    alb = shade(alb, 1.0 + 0.07 * fib + 0.05 * sp(S, rng, 2.2, 3, 60))
    knots = vo.jittered(S, 5, rng, jitter=0.9)
    kd = knots["f1"] / px(S, 1.0)
    has = vo.per_cell(knots["id"], rng) > 0.55
    knot = (1.0 - nz.smoothstep(px(S, 10), px(S, 18), knots["f1"])) * has
    ring_k = (0.5 + 0.5 * np.cos(kd / 3.0)) * (1.0 - nz.smoothstep(px(S, 18), px(S, 40), knots["f1"])) * has
    alb = mix(alb, hexc("3d2514"), 0.8 * knot)
    alb = mix(alb, shade(base, 0.6), 0.4 * ring_k)
    h = h - 0.03 * knot
    alb = mix(alb, hexc("24180f"), gap)
    rough = 0.5 + 0.14 * late + 0.3 * gap + 0.04 * fib
    return finish(h, alb, rough)


def barn_planks_weathered(S, rng):
    lay = vo.courses(S, 6, rng, min_w=0.45, max_w=1.0)
    lay = {k: (v.T if isinstance(v, np.ndarray) and v.shape == (S, S) else v) for k, v in lay.items()}
    late, fib = _plank_grain(S, rng, lay, 34, along_x=False, warp_px=50, figure=0.6)
    cracks = nz.smoothstep(1.7, 2.6, sp(S, rng, 1.2, 20, 1024, stretch=(1.0, 30.0)))
    gap = 1.0 - nz.smoothstep(px(S, 3), px(S, 8), lay["edge"])
    bev = dome(lay["edge"], px(S, 12), 0.7)
    h = 0.7 * bev - 0.12 * late * bev - 0.18 * cracks * bev + 0.03 * fib
    base = cell_colour(lay["id"], rng, ["7f7a70", "8c867a", "726d64", "978f80", "7d7367"])
    alb = shade(base, 1.08 - 0.32 * late + 0.06 * fib)
    alb = mix(alb, hexc("5b4634"), 0.3 * nz.smoothstep(0.0, 1.5, sp(S, rng, 2.3, 3, 60)))
    alb = shade(alb, 1.0 - 0.6 * cracks)
    alb = mix(alb, hexc("1f1b17"), gap)
    rough = 0.86 + 0.1 * gap + 0.04 * late
    return finish(h, alb, rough)


def planks_chipped_paint(S, rng):
    lay = vo.courses(S, 7, rng, min_w=0.35, max_w=0.8)
    late, fib = _plank_grain(S, rng, lay, 20)
    gap = 1.0 - nz.smoothstep(px(S, 2), px(S, 5), lay["edge"])
    bev = dome(lay["edge"], px(S, 8))
    wood_h = 0.6 * bev - 0.04 * late * bev + 0.02 * fib
    wood = cell_colour(lay["id"], rng, ["7a634c", "86705a", "6e5844"])
    wood = shade(wood, 1.05 - 0.35 * late + 0.05 * fib)
    chip_n = sp(S, rng, 2.4, 3, 300) + 0.3 * sp(S, rng, 1.4, 40, 800) + 0.6 * late
    near_edge = 1.0 - nz.smoothstep(0, px(S, 40), lay["edge"])
    chip_n = chip_n - 1.2 * near_edge
    thr = np.percentile(chip_n, 35)
    paint_m = nz.smoothstep(thr - 0.03, thr + 0.03, chip_n)
    rim = nz.smoothstep(thr - 0.03, thr + 0.03, chip_n) - nz.smoothstep(thr + 0.03, thr + 0.18, chip_n)
    paint_h = wood_h + 0.07 + 0.004 * sp(S, rng, 1.0, 200)
    h = np.where(paint_m > 0.5, paint_h, wood_h)
    hue = vo.per_cell(lay["id"], rng)
    pcol = mix(np.broadcast_to(hexc("2e5961"), (S, S, 3)), np.broadcast_to(hexc("3b6a72"), (S, S, 3)), hue)
    fade = nz.smoothstep(-0.5, 1.5, sp(S, rng, 2.3, 3, 60))
    pcol = mix(pcol, hexc("9fb3ad"), 0.3 * fade)
    pcol = shade(pcol, 1.0 + 0.04 * fib)
    alb = mix(wood, pcol, paint_m)
    alb = mix(alb, hexc("d8d4c8"), 0.3 * np.clip(rim, 0, 1))
    alb = mix(alb, hexc("1f1912"), gap)
    alb = shade(alb, 1.0 - 0.25 * np.clip(cavity(h, S, 0.005), 0, 1))
    rough = np.where(paint_m > 0.5, 0.5 + 0.2 * fade, 0.82) + 0.1 * gap
    return finish(h, alb, rough)


def wood_parquet_herringbone(S, rng):
    lay = vo.herringbone(S, 24, k=4)
    x, y = nz.coords(S)
    fib_x = sp(S, rng, 1.2, 30, 1024, stretch=(1.0, 12.0))
    fib_y = sp(S, rng, 1.2, 30, 1024, stretch=(12.0, 1.0))
    ring_x = 0.5 + 0.5 * np.sin(y / S * 2 * np.pi * 70 + 3 * sp(S, rng, 2.0, 2, 200, stretch=(1, 6)))
    ring_y = 0.5 + 0.5 * np.sin(x / S * 2 * np.pi * 70 + 3 * sp(S, rng, 2.0, 2, 200, stretch=(6, 1)))
    hz = lay["horiz"]
    ring = np.where(hz, ring_x, ring_y) ** 2
    fib = np.where(hz, fib_x, fib_y)
    gap = 1.0 - nz.smoothstep(px(S, 1.0), px(S, 2.5), lay["edge"])
    bev = dome(lay["edge"], px(S, 3))
    h = 0.8 * bev + 0.03 * ring + 0.015 * fib
    base = cell_colour(lay["id"], rng, ["d29e60", "dcaa6a", "c6945a", "d6a466", "e2b474"], 0.9)
    alb = mix(base, shade(base, 0.7), 0.5 * ring)
    alb = shade(alb, 1.0 + 0.05 * fib)
    alb = mix(alb, hexc("2b1c12"), gap)
    wear = nz.normalize(sp(S, rng, 2.4, 2, 40))
    rough = 0.32 + 0.12 * ring + 0.12 * wear + 0.4 * gap
    return finish(h, alb, rough)


def wood_end_grain(S, rng):
    lay = vo.bricks(S, 8, 6, rng, width_jitter=0.0)
    u, v = lay["u"], lay["v"]
    bw, bh = lay["bw"], lay["bh"]
    cx = vo.per_cell(lay["id"], rng) * 2.4 - 0.7
    cy = vo.per_cell(lay["id"], rng) * 2.4 - 0.7
    dx = (u - cx) * bw
    dy = (v - cy) * bh
    wob = sp(S, rng, 2.2, 8, 200) * px(S, 6)
    r = np.hypot(dx, dy) + wob
    spacing = px(S, 20.0) * (0.75 + 0.5 * vo.per_cell(lay["id"], rng))
    frac = (r / spacing) % 1.0
    late = nz.smoothstep(0.55, 0.85, frac) * (1.0 - nz.smoothstep(0.88, 1.0, frac))
    ang = np.arctan2(dy, dx)
    crack_ang = vo.per_cell(lay["id"], rng) * 2 * np.pi
    da = np.abs(np.angle(np.exp(1j * (ang - crack_ang)))) * r
    check = (1.0 - nz.smoothstep(0.0, px(S, 3.0), da)) * nz.smoothstep(px(S, 20), px(S, 60), r)
    check *= vo.per_cell(lay["id"], rng) > 0.5
    pores = nz.smoothstep(1.5, 2.5, sp(S, rng, 0.5, 300))
    gap = 1.0 - nz.smoothstep(px(S, 2), px(S, 5), lay["edge"])
    bev = dome(lay["edge"], px(S, 5))
    h = 0.8 * bev - 0.05 * late - 0.3 * check * bev - 0.02 * pores
    base = cell_colour(lay["id"], rng, ["74432c", "7e4a30", "6a3c27", "885236", "703f2a"])
    alb = mix(base, shade(base, 0.6), 0.85 * late)
    alb = shade(alb, 1.0 - 0.6 * check - 0.12 * pores + 0.05 * sp(S, rng, 2.0, 6))
    alb = mix(alb, hexc("2a1c12"), gap)
    rough = 0.72 + 0.08 * late + 0.2 * gap
    return finish(h, alb, rough)


def plywood(S, rng):
    x, y = nz.coords(S)
    sheets = vo.grid_tiles(S, 1, 2)
    warp = sp(S, rng, 2.8, 1, 20, stretch=(3.0, 1.0)) * px(S, 220)
    long_n = sp(S, rng, 1.8, 2, 600, stretch=(10.0, 1.0))
    coord = (y + warp) / px(S, 26) + 0.8 * long_n
    frac = coord - np.floor(coord)
    late = nz.smoothstep(0.5, 0.95, frac) * (1.0 - nz.smoothstep(0.95, 1.0, frac))
    fib = sp(S, rng, 1.0, 50, 1024, stretch=(14.0, 1.0))
    patches = vo.jittered(S, 4, rng, jitter=0.8)
    pr = np.maximum(np.abs(patches["cx"] - x) / px(S, 40), np.abs(patches["cy"] - y) / px(S, 14))
    patch = (1.0 - nz.smoothstep(0.9, 1.0, pr)) * (vo.per_cell(patches["id"], rng) > 0.6)
    h = 0.6 + 0.02 * late + 0.012 * fib + 0.005 * long_n
    alb = ramp(nz.normalize(0.6 * (1 - late) + 0.25 * long_n + 0.12 * fib), ["a8814f", "bf9864", "d0ac78", "dcbc8a"])
    alb = mix(alb, hexc("c9a370"), 0.85 * patch)
    seam = 1.0 - nz.smoothstep(px(S, 1.5), px(S, 3.5), sheets["edge"])
    h = h - 0.25 * seam
    alb = mix(alb, hexc("4a3a28"), 0.85 * seam)
    rough = 0.72 + 0.08 * late + 0.1 * seam
    return finish(h, alb, rough)


def steel_brushed(S, rng):
    streaks = nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), px(S, 0.6), px(S, 120)))
    streaks2 = nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), px(S, 1.5), px(S, 400)))
    blotch = sp(S, rng, 2.4, 2, 60)
    scratches = nz.smoothstep(2.6, 3.4, nz.standardize(
        nz.blur_aniso(rng.standard_normal((S, S)), px(S, 0.5), px(S, 30))))
    h = 0.5 + 0.01 * streaks + 0.01 * streaks2 - 0.04 * scratches
    v = 0.66 + 0.04 * streaks + 0.03 * streaks2 + 0.03 * blotch
    alb = np.stack([v * 0.97, v * 0.98, v], axis=-1)
    rough = 0.32 + 0.05 * streaks + 0.06 * nz.normalize(blotch) + 0.1 * scratches
    metal = np.ones((S, S))
    return finish(h, alb, rough, metal, metal > 0.5)


def steel_rusted_plate(S, rng):
    lay = vo.grid_tiles(S, 2, 2)
    seam = 1.0 - nz.smoothstep(px(S, 2), px(S, 5), lay["edge"])
    rivet_lay = vo.grid_tiles(S, 16, 16)
    near_seam = (lay["edge"] < px(S, 40)) & (lay["edge"] > px(S, 10))
    rd = np.hypot((rivet_lay["u"] - 0.5) * S / 16, (rivet_lay["v"] - 0.5) * S / 16)
    rivet = dome(px(S, 14) - rd, px(S, 8)) * near_seam
    rust_n = nz.normalize(sp(S, rng, 2.0, 5, 300) + 0.5 * sp(S, rng, 1.5, 30, 800))
    rust = nz.smoothstep(0.47, 0.62, rust_n + 0.15 * seam + 0.1 * rivet)
    heavy = nz.smoothstep(0.64, 0.82, rust_n)
    flake = sp(S, rng, 1.2, 100)
    h = 0.5 + 0.3 * rivet - 0.25 * seam + 0.05 * rust * (0.5 + 0.5 * flake) + 0.06 * heavy * flake
    h = h - 0.06 * nz.smoothstep(0.75, 0.9, rust_n)
    steel = shade(np.broadcast_to(hexc("8a8c8e"), (S, S, 3)), 1.0 + 0.07 * sp(S, rng, 2.0, 6))
    rust_col = ramp(nz.normalize(flake + 0.5 * rust_n), ["4a2312", "6b3218", "8a4520", "a35a28", "7a3a1a"])
    alb = mix(steel, rust_col, rust)
    alb = mix(alb, hexc("2b1a12"), 0.5 * heavy)
    alb = shade(alb, 1.0 - 0.3 * np.clip(cavity(h, S), 0, 1))
    metal_mask = rust < 0.5
    metallic = 1.0 - rust
    rough = mix(0.4 + 0.08 * sp(S, rng, 2.0, 30), 0.92, rust)
    return finish(h, alb, rough, metallic, metal_mask)


def steel_diamond_plate(S, rng):
    n = 16
    lay = vo.grid_tiles(S, n, n)
    u, v = lay["u"] - 0.5, lay["v"] - 0.5
    flip = (lay["row"] + lay["col"]) % 2 == 0
    a = np.where(flip, 1.0, -1.0)
    uu = (u + a * v) / np.sqrt(2)
    vv = (u - a * v) / np.sqrt(2)
    d = np.sqrt((uu / 0.40) ** 2 + (vv / 0.075) ** 2)
    tread = dome(np.clip(1.0 - d, 0, None) * S / n, px(S, 10), 0.8)
    wear = nz.normalize(sp(S, rng, 2.4, 3, 60))
    h = 0.4 + 0.5 * tread + 0.01 * sp(S, rng, 1.0, 300)
    bright = crest(h, S, 0.01)
    v_ = 0.55 + 0.05 * sp(S, rng, 2.0, 10) + 0.12 * np.clip(bright, 0, 1) * wear
    alb = np.stack([v_, v_ * 1.01, v_ * 1.03], axis=-1)
    dirt = np.clip(cavity(h, S, 0.01), 0, 1)
    alb = mix(alb, hexc("3a3632"), 0.5 * dirt * (0.5 + 0.5 * wear))
    rough = 0.45 - 0.2 * np.clip(bright, 0, 1) * wear + 0.25 * dirt
    metallic = 1.0 - 0.6 * dirt
    return finish(h, alb, rough, metallic, dirt < 0.3)


def corrugated_metal_paint(S, rng):
    x, y = nz.coords(S)
    waves = 12
    corr = 0.5 + 0.5 * np.sin(x / S * 2 * np.pi * waves)
    lap = np.abs(y - S / 2) < px(S, 3)
    rust_n = sp(S, rng, 2.2, 3, 400) + 0.5 * sp(S, rng, 1.4, 40, 800)
    drip = nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), px(S, 5), px(S, 200)))
    trough = 1.0 - corr
    rust_n = rust_n + 0.6 * drip + 0.6 * trough + 1.2 * nz.smoothstep(px(S, 120), 0, np.abs(y - S / 2))
    thr = np.percentile(rust_n, 78)
    rust = nz.smoothstep(thr - 0.1, thr + 0.1, rust_n)
    peel = nz.smoothstep(thr - 0.45, thr - 0.3, rust_n) - rust
    peel = np.clip(peel, 0, 1)
    h = 0.15 + 0.7 * corr + 0.02 * rust * sp(S, rng, 1.0, 200) - 0.12 * lap
    paint = ramp(nz.normalize(sp(S, rng, 2.4, 2, 80)), ["7a2a22", "8c3227", "9a3b2c", "84302a"])
    paint = shade(paint, 1.0 + 0.06 * drip)
    paint = mix(paint, hexc("b56a58"), 0.2 * nz.smoothstep(0.6, 1.0, corr))
    bare = np.broadcast_to(hexc("8d8f8f"), (S, S, 3))
    rust_col = ramp(nz.normalize(sp(S, rng, 1.0, 100) + rust_n * 0.3), ["4a2414", "6e351a", "915026"])
    alb = mix(paint, bare, peel)
    alb = mix(alb, rust_col, rust)
    alb = shade(alb, 1.0 - 0.3 * lap)
    metallic = peel
    rough = 0.6 - 0.25 * peel + 0.32 * rust
    return finish(h, alb, rough, metallic, peel > 0.5)


def iron_riveted_panels(S, rng):
    lay = vo.courses(S, 3, rng, min_w=0.3, max_w=0.55)
    seam = 1.0 - nz.smoothstep(px(S, 2), px(S, 6), lay["edge"])
    lip = dome(lay["edge"], px(S, 14), 0.8)
    inset, pitch, rad = px(S, 28), px(S, 58), px(S, 11)
    ux, vy = lay["u"] * lay["bw"], lay["v"] * lay["bh"]
    near_y = np.minimum(vy, lay["bh"] - vy) - inset
    along_x = ((ux - inset) % pitch) - pitch / 2
    row_ok = (ux > inset - rad) & (ux < lay["bw"] - inset + rad)
    near_x = np.minimum(ux, lay["bw"] - ux) - inset
    along_y = ((vy - inset) % pitch) - pitch / 2
    col_ok = (vy > inset - rad) & (vy < lay["bh"] - inset + rad)
    r1 = dome(rad - np.hypot(near_y, along_x), px(S, 7), 0.7) * row_ok
    r2 = dome(rad - np.hypot(near_x, along_y), px(S, 7), 0.7) * col_ok
    rivet = np.maximum(r1, r2)
    dent = sp(S, rng, 2.6, 3, 40)
    h = 0.4 + 0.25 * lip + 0.4 * rivet + 0.02 * dent - 0.2 * seam
    base = cell_colour(lay["id"], rng, ["55585b", "5f6265", "6a6d70", "4f5254"])
    mill = nz.smoothstep(0.3, 1.4, sp(S, rng, 2.0, 5, 200))
    alb = shade(base, 1.0 + 0.10 * sp(S, rng, 1.5, 30) + 0.12 * mill)
    streak = nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), px(S, 6), px(S, 160)))
    rust = nz.smoothstep(1.0, 2.6, streak + 1.5 * np.clip(cavity(h, S, 0.01), 0, 1) + 0.8 * seam)
    alb = mix(alb, hexc("5e3a24"), 0.5 * rust)
    edge_wear = np.clip(crest(h, S, 0.008), 0, 1)
    alb = mix(alb, hexc("9a9c9e"), 0.6 * edge_wear)
    metallic = np.clip(1.0 - rust * 1.2, 0, 1)
    rough = 0.5 + 0.1 * mill + 0.3 * rust - 0.2 * edge_wear
    return finish(h, alb, rough, metallic, rust < 0.3)


def copper_patina(S, rng):
    hammer = vo.jittered(S, 34, rng, jitter=0.9)
    dimple = dome(hammer["edge"], px(S, 26), 1.0)
    base_h = 0.5 + 0.06 * dimple + 0.02 * sp(S, rng, 2.0, 6, 200)
    pat_n = sp(S, rng, 2.4, 2, 300) + 0.35 * sp(S, rng, 1.2, 60, 1024)
    cav = np.clip(cavity(base_h, S, 0.01), 0, 1)
    drip = nz.standardize(nz.blur_aniso(rng.standard_normal((S, S)), px(S, 4), px(S, 120)))
    pat_n = pat_n + 0.8 * cav + 0.3 * drip
    thr = np.percentile(pat_n, 70)
    patina = nz.smoothstep(thr - 0.15, thr + 0.15, pat_n)
    crust = sp(S, rng, 1.0, 150)
    h = base_h + 0.05 * patina * (0.6 + 0.4 * crust)
    copper = ramp(nz.normalize(dimple + 0.5 * sp(S, rng, 2.0, 10)), ["8a4a2a", "a85d36", "c27447", "d08a5a"])
    tarnish = nz.smoothstep(thr - 0.6, thr, pat_n)
    dark = mix(copper, hexc("5a3020"), 0.55 * tarnish)
    green = ramp(nz.normalize(crust + 0.5 * pat_n), ["35604f", "467a66", "5a9480", "7aae98"])
    alb = mix(dark, green, patina)
    metallic = 1.0 - patina
    rough = mix(0.3 + 0.12 * (1 - dimple) + 0.15 * tarnish, 0.85, patina)
    return finish(h, alb, rough, metallic, patina < 0.5)


def scifi_hull_panels(S, rng):
    lay = vo.kd_panels(S, rng, depth=6, min_frac=0.09)
    pick = vo.per_cell(lay["id"], rng)
    seam = 1.0 - nz.smoothstep(px(S, 1.5), px(S, 4), lay["edge"])
    bev = nz.smoothstep(px(S, 3), px(S, 10), lay["edge"])
    inset = (pick > 0.7) & (lay["w"] > px(S, 260)) & (lay["h"] > px(S, 260))
    inner = nz.smoothstep(px(S, 34), px(S, 40), lay["edge"])
    h = 0.55 + 0.25 * bev - 0.15 * seam
    h = np.where(inset, h - 0.18 * inner, h)
    vents = (pick < 0.15) & (lay["w"] > px(S, 160))
    slats = 0.5 + 0.5 * np.sin(lay["v"] * lay["h"] / px(S, 14) * 2 * np.pi)
    vent_area = vents & (lay["edge"] > px(S, 20))
    h = np.where(vent_area, 0.45 + 0.2 * slats, h)
    x, y = nz.coords(S)
    corner_bolt = ((lay["u"] * lay["w"] < px(S, 24)) | (lay["u"] * lay["w"] > lay["w"] - px(S, 24))) & \
                  ((lay["v"] * lay["h"] < px(S, 24)) | (lay["v"] * lay["h"] > lay["h"] - px(S, 24)))
    cu = np.where(lay["u"] < 0.5, lay["u"] * lay["w"] - px(S, 14), lay["w"] - lay["u"] * lay["w"] - px(S, 14))
    cv = np.where(lay["v"] < 0.5, lay["v"] * lay["h"] - px(S, 14), lay["h"] - lay["v"] * lay["h"] - px(S, 14))
    bolt = dome(px(S, 5) - np.hypot(cu, cv), px(S, 3), 0.7) * corner_bolt
    h = h + 0.08 * bolt
    tone = np.where(pick > 0.85, 0.5, np.where(pick > 0.4, 0.62, 0.7))
    wear_n = sp(S, rng, 2.0, 6, 300)
    v = tone + 0.03 * sp(S, rng, 2.0, 8) + 0.02 * wear_n
    alb = np.stack([v * 0.96, v * 0.98, v * 1.02], axis=-1)
    accent = (pick > 0.9) & ~inset
    stripe = accent & (((lay["u"] + lay["v"]) * 8 % 1.0) < 0.5)
    alb = np.where(stripe[..., None], hexc("c9a227") * 0.9, alb)
    alb = mix(alb, hexc("1e2023"), seam)
    edge_wear = np.clip(crest(h, S, 0.004), 0, 1) * nz.smoothstep(0.2, 1.2, wear_n)
    grime = np.clip(cavity(h, S, 0.01), 0, 1)
    alb = mix(alb, hexc("d7d9dc"), 0.4 * edge_wear)
    alb = shade(alb, 1.0 - 0.35 * grime)
    painted = ~vent_area
    metallic = np.where(painted, 0.0 + 0.9 * edge_wear, 0.9)
    metallic = np.clip(metallic, 0, 1)
    rough = np.where(painted, 0.42 + 0.1 * nz.normalize(wear_n), 0.5) + 0.2 * grime
    h = h + 0.004 * nz.normalize(sp(S, rng, 2.0, 2, 24))  # faint panel undulation (smooth height steps)
    return finish(h, alb, rough, metallic, vent_area)


def metal_grate_floor(S, rng):
    n = 16
    x, y = nz.coords(S)
    pitch = S / n
    lx = (x % pitch) / pitch
    ly = (y % (pitch * 0.5)) / (pitch * 0.5)
    bar_w = 0.22
    bear = np.abs(lx - 0.5) * pitch
    cross = np.abs(ly - 0.5) * pitch * 0.5
    bar = nz.smoothstep(bar_w * pitch / 2 + px(S, 1.5), bar_w * pitch / 2 - px(S, 1.5), bear)
    crs = nz.smoothstep(px(S, 7), px(S, 4), cross)
    solid = np.maximum(bar, crs)
    serr = 0.5 + 0.5 * np.sin(y / px(S, 9) * 2 * np.pi)
    h = 0.2 + 0.6 * bar * dome(bar_w * pitch / 2 - bear, px(S, 6)) + 0.45 * crs + 0.05 * bar * serr
    h = h * solid
    wear = nz.normalize(sp(S, rng, 2.4, 3, 60))
    rust = nz.smoothstep(0.55, 0.8, nz.normalize(sp(S, rng, 2.0, 4, 300)) + 0.2 * crs)
    galv = 0.5 + 0.04 * sp(S, rng, 1.0, 200)
    alb = np.stack([galv, galv * 1.01, galv * 1.02], axis=-1)
    bright = np.clip(crest(h, S, 0.006), 0, 1) * wear
    alb = mix(alb, hexc("b8bcbf"), 0.4 * bright)
    alb = mix(alb, hexc("5a3a24"), 0.6 * rust)
    alb = shade(alb, 0.4 + 0.6 * solid)
    metallic = np.clip(solid * (1.0 - rust), 0, 1)
    rough = 0.5 - 0.2 * bright + 0.35 * rust
    opacity = nz.smoothstep(0.3, 0.7, solid)
    h = h + 0.004 * nz.normalize(sp(S, rng, 2.0, 2, 24)) * solid  # faint bar undulation
    return finish(h, alb, rough, metallic, (solid > 0.5) & (rust < 0.3), opacity=opacity)


def steel_galvanized(S, rng):
    flakes = vo.jittered(S, 12, rng, jitter=0.95)
    wx = sp(S, rng, 2.2, 8, 200) * px(S, 6)
    wy = sp(S, rng, 2.2, 8, 200) * px(S, 6)
    fid = nz.warp_nearest(flakes["id"], wx, wy)
    fe = nz.warp(flakes["edge"], wx, wy)
    xs, ys = nz.coords(S)
    v0 = vo.per_cell(fid, rng)
    ang = vo.per_cell(fid, rng) * np.pi
    fern_on = vo.per_cell(fid, rng) > 0.5
    fern = 0.5 + 0.5 * np.sin((xs * np.cos(ang) + ys * np.sin(ang)) / px(S, 5.0)
                              + 0.8 * sp(S, rng, 2.0, 10, 200))
    fern = fern * fern_on
    border = 1.0 - nz.smoothstep(0, px(S, 1.2), fe)
    h = 0.5 + 0.008 * v0 + 0.003 * fern - 0.008 * border + 0.006 * sp(S, rng, 2.4, 3, 100)
    v = 0.6 + 0.26 * (v0 - 0.5) + 0.015 * fern - 0.05 * border
    stain = nz.smoothstep(0.8, 2.2, sp(S, rng, 2.4, 2, 50))
    v = v - 0.03 * stain
    alb = np.stack([v * 0.98, v, v * 1.02], axis=-1)
    white_rust = nz.smoothstep(1.7, 2.6, sp(S, rng, 2.2, 4, 200))
    alb = mix(alb, hexc("c9cbc6"), 0.45 * white_rust)
    rough = 0.22 + 0.3 * (1.0 - v0) + 0.04 * fern + 0.3 * white_rust + 0.05 * stain
    metallic = 1.0 - 0.7 * white_rust
    return finish(h, alb, rough, metallic, white_rust < 0.3)


def _plank_grain(S, rng, lay, spacing_px, along_x=True, warp_px=30, figure=0.8):
    """Wood grain inside planks: wavy ring lines that run along the plank, with a
    different offset and wave per plank, plus fine fibres. Returns (late, fib) 0..1."""
    x, y = nz.coords(S)
    a, b = (x, y) if along_x else (y, x)
    stretch = (12.0, 1.0) if along_x else (1.0, 12.0)
    wave = sp(S, rng, 2.6, 1, 40, stretch=stretch) * px(S, warp_px)
    wave2 = sp(S, rng, 2.2, 2, 120, stretch=stretch) * px(S, warp_px * 0.25)
    off = vo.per_cell(lay["id"], rng) * 50.0
    tilt = (vo.per_cell(lay["id"], rng) - 0.5) * 0.06
    # figure: rings bulge as the board cuts through the log (cathedral look)
    bulge = figure * np.sin(2 * np.pi * (a / S) * 2 + off) * px(S, spacing_px * 2.0)
    coord = (b + wave + wave2 + tilt * a + bulge) / px(S, spacing_px) + off
    frac = coord - np.floor(coord)
    late = nz.smoothstep(0.55, 0.92, frac) * (1.0 - nz.smoothstep(0.92, 1.0, frac))
    fib = sp(S, rng, 1.0, 60, 1024, stretch=stretch)
    return late, fib


def contour_lines(n, width_px):
    """Thin lines along the zero contour of a smooth field, even width in pixels."""
    g = nz.gradient_mag(n)
    d = np.abs(n) / (g + 1e-6)
    return np.exp(-(d / width_px) ** 2)


# ---------------------------------------------------------------- registry

PACKS = {
    "sbr": {
        "title": "Stone, Brick & Ruins - 15 Seamless PBR Materials (1K + Retro 256)",
        "short": "Stone, Brick & Ruins",
        "materials": [
            ("cobblestone", cobblestone, 9.0, "Rounded street cobbles in loose rows with sandy joints and polished tops."),
            ("flagstone_paving", flagstone_paving, 6.0, "Large irregular flagstones with soil-filled gaps and a little moss."),
            ("red_brick_old", red_brick_old, 7.0, "Old running-bond red brick with chipped edges, soot and pale efflorescence."),
            ("brick_mossy", brick_mossy, 8.0, "Dark damp brick with moss growing in joints and hollows."),
            ("castle_ashlar", castle_ashlar, 7.0, "Dressed castle blocks in uneven courses with tool marks and rain streaks."),
            ("rubble_wall", rubble_wall, 12.0, "Irregular field-stone rubble wall with deep mortar."),
            ("sandstone_layered", sandstone_layered, 10.0, "Weathered layered sandstone cliff face with eroded strata and cracks."),
            ("concrete_cracked", concrete_cracked, 6.0, "Poured concrete with pores, water stains and branching cracks."),
            ("brick_herringbone_floor", brick_herringbone_floor, 6.0, "Brick floor laid in herringbone, worn smooth in the walking areas."),
            ("hex_stone_tiles", hex_stone_tiles, 6.0, "Hexagonal stone tiles in mixed grey tones with dark grout."),
            ("marble_tiles", marble_tiles, 3.0, "Polished white marble tiles with grey veins and fine scratches."),
            ("dungeon_slate_floor", dungeon_slate_floor, 8.0, "Dark layered slate slabs with damp patches for dungeon floors."),
            ("gravel", gravel, 10.0, "Dense mixed gravel of small rounded stones."),
            ("dry_cracked_earth", dry_cracked_earth, 10.0, "Sun-dried mud cracked into curled plates."),
            ("plaster_ruined_brick", plaster_ruined_brick, 7.0, "Old plaster wall falling away to show the brick underneath."),
        ],
    },
    "wmp": {
        "title": "Wood, Metal & Panels - 15 Seamless PBR Materials (1K + Retro 256)",
        "short": "Wood, Metal & Panels",
        "materials": [
            ("oak_planks", oak_planks, 5.0, "Oak floor planks of random lengths with ring grain and a few knots."),
            ("barn_planks_weathered", barn_planks_weathered, 9.0, "Grey sun-bleached barn boards with open grain and cracks."),
            ("planks_chipped_paint", planks_chipped_paint, 6.0, "Planks with old teal paint chipping away to bare wood."),
            ("wood_parquet_herringbone", wood_parquet_herringbone, 3.0, "Varnished herringbone parquet in light honey oak tones."),
            ("wood_end_grain", wood_end_grain, 6.0, "End-grain blocks of dark reddish wood with growth rings and radial checks."),
            ("plywood", plywood, 3.0, "Sanded plywood sheet with wide rotary-cut grain and filled patches."),
            ("steel_brushed", steel_brushed, 2.0, "Brushed stainless steel with fine directional streaks and scratches."),
            ("steel_rusted_plate", steel_rusted_plate, 8.0, "Riveted steel plates with spreading rust and flaking scale."),
            ("steel_diamond_plate", steel_diamond_plate, 8.0, "Diamond tread plate with worn bright crests and dirt in the low parts."),
            ("corrugated_metal_paint", corrugated_metal_paint, 12.0, "Red corrugated sheet metal with peeling paint and rust runs."),
            ("iron_riveted_panels", iron_riveted_panels, 9.0, "Dark iron hull panels with rivet rows, worn edges and rust streaks."),
            ("copper_patina", copper_patina, 5.0, "Hammered copper turning to green verdigris in the hollows."),
            ("scifi_hull_panels", scifi_hull_panels, 7.0, "Light grey sci-fi hull panels with seams, insets, vents and bolts."),
            ("metal_grate_floor", metal_grate_floor, 10.0, "Serrated bar-grating floor with see-through gaps (opacity map)."),
            ("steel_galvanized", steel_galvanized, 2.0, "Hot-dip galvanized steel with zinc spangle crystals and white rust."),
        ],
    },
}

METALS = {"steel_brushed", "steel_rusted_plate", "steel_diamond_plate", "corrugated_metal_paint",
          "iron_riveted_panels", "copper_patina", "scifi_hull_panels", "metal_grate_floor",
          "steel_galvanized"}


# Two or more distinct techniques per material (listed in materials.json).
TECHNIQUES = {
    "cobblestone": ["staggered Voronoi cells", "domain warping", "domed stone profile", "spectral noise wear"],
    "flagstone_paving": ["jittered Voronoi slabs", "domain warping", "chipped stone profile", "moss mask"],
    "red_brick_old": ["running-bond brick layout", "edge-chipping noise", "soot and efflorescence masks"],
    "brick_mossy": ["running-bond brick layout", "cavity-driven moss mask", "spectral noise"],
    "castle_ashlar": ["random-width ashlar courses", "domain warping", "anisotropic rain streaks", "lichen mask"],
    "rubble_wall": ["warped Voronoi stones", "ridged-noise facets", "deep mortar cavity"],
    "sandstone_layered": ["random-thickness strata", "domain warping", "erosion pass", "Voronoi cracks"],
    "concrete_cracked": ["Voronoi-edge crack network", "pore threshold noise", "water-stain masks"],
    "brick_herringbone_floor": ["herringbone lattice layout", "walking-wear mask", "edge chipping"],
    "hex_stone_tiles": ["hexagonal cell layout", "per-tile colour variation", "speckle noise"],
    "marble_tiles": ["phase-warped sine veins", "contour-line fine veins", "tile grid with grout"],
    "dungeon_slate_floor": ["random-width slab courses", "terraced flake noise", "damp mask"],
    "gravel": ["two layers of Voronoi pebbles", "domed pebble profiles", "per-stone colour"],
    "dry_cracked_earth": ["warped Voronoi crack network", "curled plate profile", "spectral noise"],
    "plaster_ruined_brick": ["brick layout under a plaster layer", "threshold loss mask", "anisotropic grime"],
    "oak_planks": ["random-length plank courses", "warped ring grain", "Voronoi knots"],
    "barn_planks_weathered": ["vertical plank courses", "warped grain", "anisotropic crack noise"],
    "planks_chipped_paint": ["plank courses", "warped grain", "threshold paint-loss mask"],
    "wood_parquet_herringbone": ["herringbone lattice (4:1 blocks)", "warped grain per block", "per-block tone"],
    "wood_end_grain": ["block layout", "distance-field growth rings", "radial checks"],
    "plywood": ["sheet grid", "stretched grain noise", "Voronoi filled patches"],
    "steel_brushed": ["anisotropic brushed noise", "scratch lines", "smudge masks"],
    "steel_rusted_plate": ["plate grid with rivets", "spectral rust mask", "flake noise"],
    "steel_diamond_plate": ["diamond tread lattice", "crest wear mask", "cavity dirt"],
    "corrugated_metal_paint": ["sine corrugation", "drip-streak noise", "rust and peel masks"],
    "iron_riveted_panels": ["random-width panel courses", "rivet rows", "rust streak noise", "edge wear"],
    "copper_patina": ["Voronoi hammer dimples", "cavity-driven patina mask", "drip noise"],
    "scifi_hull_panels": ["kd-tree panel split", "insets and vent slats", "bolts"],
    "metal_grate_floor": ["bar grid with opacity mask", "serrated bar tops", "rust noise"],
    "steel_galvanized": ["warped Voronoi spangle", "per-crystal tone", "white-rust mask"],
}


def recipe(pack, slug):
    for s, fn, strength, intent in PACKS[pack]["materials"]:
        if s == slug:
            return fn, strength, intent
    raise KeyError(slug)
