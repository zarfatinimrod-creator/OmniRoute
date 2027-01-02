"""Ornaments drawn in code (SVG and CSS shapes); no image files, no stock art.

layers(template id, geometry, view) -> {"bg": html, "deco": html, "over": html}
    bg   covers the whole page including bleed (page coordinates)
    deco sits on the trim box (trim coordinates), under the text
divider(template id) -> inline SVG placed in the text column, or "".
"""

import base64
import functools
import math
import random
import struct
import zlib


# ---------------------------------------------------------------- helpers
def f(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def svg(x, y, w, h, body, cls="", extra="", vb=None):
    vb = vb or (0, 0, w, h)
    return (
        f'<svg class="{cls}" style="left:{f(x)}px;top:{f(y)}px;width:{f(w)}px;height:{f(h)}px" '
        f'viewBox="{f(vb[0])} {f(vb[1])} {f(vb[2])} {f(vb[3])}" {extra} xmlns="http://www.w3.org/2000/svg">{body}</svg>'
    )


def div(x, y, w, h, cls="", style="", extra=""):
    return f'<div class="{cls}" style="left:{f(x)}px;top:{f(y)}px;width:{f(w)}px;height:{f(h)}px;{style}" {extra}></div>'


def path(d, cls="draw", stroke="currentColor", sw=1.0, fill="none", extra=""):
    return (
        f'<path d="{d}" pathLength="1" class="{cls}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{f(sw)}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'
    )


@functools.lru_cache(maxsize=None)
def noise_uri(size=192, seed=11, alpha=26):
    """Grey-alpha noise tile as a data URI (paper grain), written with zlib only."""
    rnd = random.Random(seed)
    raw = bytearray()
    for _ in range(size):
        raw.append(0)
        for _ in range(size):
            raw += bytes((rnd.randint(0, 255), rnd.randint(0, alpha)))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 4, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(png).decode()


def grain(g, opacity=0.55, blend="multiply"):
    return (
        f'<div class="grain" style="inset:0;background-image:url({noise_uri()});'
        f'background-size:{f(192 * g["u"] * 1.4)}px;opacity:{opacity};mix-blend-mode:{blend}"></div>'
    )


def leaf(cx, cy, length, width, angle):
    """Almond leaf from its base point (cx, cy) pointing at angle (radians)."""
    ca, sa = math.cos(angle), math.sin(angle)

    def pt(a, b):
        return f"{f(cx + a * ca - b * sa)},{f(cy + a * sa + b * ca)}"

    L, W = length, width
    return f"M{pt(0, 0)} Q{pt(L * 0.45, W)} {pt(L, 0)} Q{pt(L * 0.45, -W)} {pt(0, 0)}Z"


def branch(x0, y0, x1, y1, bend, leaves, leaf_len, sw, color, seed=1, olives=0, dd=0.4):
    """A curved stem from (x0,y0) to (x1,y1) with leaves along it (line art)."""
    rnd = random.Random(seed)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy) or 1
    nx, ny = -dy / ln, dx / ln
    cx, cy = mx + nx * bend, my + ny * bend
    out = [path(f"M{f(x0)},{f(y0)} Q{f(cx)},{f(cy)} {f(x1)},{f(y1)}", stroke=color, sw=sw, extra=f'style="--dd:{dd}s"')]
    for i in range(leaves):
        t = 0.12 + 0.84 * (i / max(leaves - 1, 1))
        px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1
        py = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1
        tx = 2 * (1 - t) * (cx - x0) + 2 * t * (x1 - cx)
        ty = 2 * (1 - t) * (cy - y0) + 2 * t * (y1 - cy)
        ang = math.atan2(ty, tx)
        side = 1 if i % 2 == 0 else -1
        a = ang + side * (0.55 + rnd.uniform(-0.12, 0.12))
        L = leaf_len * (0.75 + 0.35 * (1 - abs(t - 0.5)))
        out.append(
            path(leaf(px, py, L, L * 0.26, a), stroke=color, sw=sw * 0.9, extra=f'style="--dd:{dd + 0.25 + t * 1.2:.2f}s"')
        )
    for j in range(olives):
        t = 0.3 + 0.5 * (j / max(olives - 1, 1))
        px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1
        py = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1
        r = leaf_len * 0.16
        out.append(
            f'<ellipse class="fade" cx="{f(px + nx * r * 2.2)}" cy="{f(py + ny * r * 2.2)}" rx="{f(r)}" ry="{f(r * 0.78)}" '
            f'fill="{color}" opacity=".85"/>'
        )
    return "".join(out)


def sparkle(cx, cy, r):
    k = r * 0.22
    return (
        f"M{f(cx)},{f(cy - r)} Q{f(cx + k)},{f(cy - k)} {f(cx + r)},{f(cy)} Q{f(cx + k)},{f(cy + k)} {f(cx)},{f(cy + r)} "
        f"Q{f(cx - k)},{f(cy + k)} {f(cx - r)},{f(cy)} Q{f(cx - k)},{f(cy - k)} {f(cx)},{f(cy - r)}Z"
    )


def flower(cx, cy, r, petals=5, rot=0.0):
    parts = []
    for i in range(petals):
        a = rot + i * 2 * math.pi / petals
        parts.append(leaf(cx, cy, r, r * 0.42, a))
    return " ".join(parts)


def mandala(cx, cy, R, color, sw, rings=5, seed=3):
    """Concentric petal rings, dots and circles (henna-inspired, drawn from scratch)."""
    out = []
    radii = [R * (i + 1) / rings for i in range(rings)]
    prev = R * 0.12
    out.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(prev)}" fill="none" stroke="{color}" stroke-width="{f(sw)}"/>')
    for i, r in enumerate(radii):
        n = 8 + 4 * i
        for k in range(n):
            a = (k + (0.5 if i % 2 else 0)) * 2 * math.pi / n
            d = leaf(cx + prev * math.cos(a), cy + prev * math.sin(a), r - prev, (r - prev) * (0.42 if i % 2 else 0.3), a)
            out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{f(sw)}"/>')
        out.append(
            f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="none" stroke="{color}" stroke-width="{f(sw * 0.7)}" opacity=".8"/>'
        )
        if i % 2 == 0:
            m = n * 2
            for k in range(m):
                a = k * 2 * math.pi / m
                out.append(
                    f'<circle cx="{f(cx + (r + sw * 4) * math.cos(a))}" cy="{f(cy + (r + sw * 4) * math.sin(a))}" '
                    f'r="{f(sw * 1.3)}" fill="{color}"/>'
                )
        prev = r
    return "".join(out)


def corner_flourish(s, color, sw):
    """Scroll flourish for the top-right corner of a box of size s (mirrored for the others)."""
    p = lambda x, y: f"{f(s - x * s / 100)},{f(y * s / 100)}"  # noqa: E731 - local mirror helper
    d = [
        f"M{p(0, 62)} C{p(0, 26)} {p(26, 0)} {p(62, 0)}",
        f"M{p(9, 74)} C{p(9, 34)} {p(34, 9)} {p(74, 9)}",
        f"M{p(62, 0)} C{p(78, 0)} {p(86, 8)} {p(83, 17)} C{p(80, 25)} {p(69, 23)} {p(71, 15)}",
        f"M{p(0, 62)} C{p(0, 78)} {p(8, 86)} {p(17, 83)} C{p(25, 80)} {p(23, 69)} {p(15, 71)}",
        f"M{p(20, 20)} C{p(30, 12)} {p(42, 16)} {p(46, 25)} C{p(36, 29)} {p(26, 28)} {p(20, 20)}Z",
        f"M{p(20, 20)} C{p(12, 30)} {p(16, 42)} {p(25, 46)} C{p(29, 36)} {p(28, 26)} {p(20, 20)}Z",
    ]
    out = "".join(path(x, stroke=color, sw=sw, extra=f'style="--dd:{0.3 + i * 0.25:.2f}s"') for i, x in enumerate(d))
    out += f'<circle class="fade" cx="{p(31, 31).split(",")[0]}" cy="{p(31, 31).split(",")[1]}" r="{f(sw * 1.6)}" fill="{color}"/>'
    return out


def corners(g, inset, size, color, sw, keepout=True):
    out = []
    tw, th = g["tw"], g["th"]
    body = corner_flourish(size, color, sw)
    spots = {
        "tr": (tw - inset - size, inset, ""),
        "tl": (inset, inset, "transform:scaleX(-1);"),
        "br": (tw - inset - size, th - inset - size, "transform:scaleY(-1);"),
        "bl": (inset, th - inset - size, "transform:scale(-1,-1);"),
    }
    for key, (x, y, tf) in spots.items():
        ko = f'data-keepout="corner-{key}"' if keepout else ""
        out.append(svg(x, y, size, size, body, cls=f"corner c-{key}", extra=ko).replace('style="', f'style="{tf}', 1))
    return "".join(out)


def frame(g, inset, color, sw, radius=0, cls="frame", dd=0.2):
    tw, th = g["tw"], g["th"]
    x0, y0, x1, y1 = inset, inset, tw - inset, th - inset
    r = radius
    if r:
        d = (
            f"M{f(x0 + r)},{f(y0)} H{f(x1 - r)} A{f(r)},{f(r)} 0 0 1 {f(x1)},{f(y0 + r)} V{f(y1 - r)} "
            f"A{f(r)},{f(r)} 0 0 1 {f(x1 - r)},{f(y1)} H{f(x0 + r)} A{f(r)},{f(r)} 0 0 1 {f(x0)},{f(y1 - r)} "
            f"V{f(y0 + r)} A{f(r)},{f(r)} 0 0 1 {f(x0 + r)},{f(y0)}Z"
        )
    else:
        d = f"M{f(x0)},{f(y0)} H{f(x1)} V{f(y1)} H{f(x0)}Z"
    return path(d, cls="draw " + cls, stroke=color, sw=sw, extra=f'style="--dd:{dd}s"')


def full(g, body, cls=""):
    return svg(0, 0, g["tw"], g["th"], body, cls=cls)


def scatter(g, n, seed, avoid, margin=0):
    """n random points on the trim, outside the 'avoid' box (x0,y0,x1,y1 as fractions)."""
    rnd = random.Random(seed)
    tw, th = g["tw"], g["th"]
    pts = []
    tries = 0
    while len(pts) < n and tries < n * 200:
        tries += 1
        x, y = rnd.uniform(margin, tw - margin), rnd.uniform(margin, th - margin)
        ax0, ay0, ax1, ay1 = avoid
        if ax0 * tw < x < ax1 * tw and ay0 * th < y < ay1 * th:
            continue
        if any(math.hypot(x - a, y - b) < 70 * g["u"] for a, b, _ in pts):
            continue
        pts.append((x, y, rnd.random()))
    return pts


# ---------------------------------------------------------------- dividers
GOLD = "#a9864e"


def divider(tid):
    w, h = 300, 30
    mid = w / 2
    if tid in ("classic-gold", "noir-gold"):
        c = GOLD if tid == "classic-gold" else "#cfae6b"
        body = (
            path(f"M20,15 H{f(mid - 22)}", stroke=c, sw=1.2)
            + path(f"M{f(mid + 22)},15 H{f(w - 20)}", stroke=c, sw=1.2)
            + f'<path d="M{f(mid)},5 L{f(mid + 10)},15 L{f(mid)},25 L{f(mid - 10)},15Z" fill="none" stroke="{c}" stroke-width="1.3"/>'
            + f'<circle cx="{f(mid)}" cy="15" r="2.6" fill="{c}"/>'
            + f'<circle cx="14" cy="15" r="2" fill="{c}"/><circle cx="{f(w - 14)}" cy="15" r="2" fill="{c}"/>'
        )
        return svg(0, 0, w, h, body).replace("left:0px;top:0px;", "")
    if tid in ("midnight-botanical", "sky-olive"):
        c = "#cfb27a" if tid == "midnight-botanical" else "#6f8f63"
        body = (
            branch(mid - 8, 15, 30, 13, -4, 5, 16, 1.1, c, seed=4)
            + branch(mid + 8, 15, w - 30, 13, 4, 5, 16, 1.1, c, seed=5)
            + f'<circle cx="{f(mid)}" cy="15" r="3" fill="{c}"/>'
        )
        return svg(0, 0, w, h, body).replace("left:0px;top:0px;", "")
    if tid in ("henna-royal", "henna-sand"):
        c = "#d8b46a" if tid == "henna-royal" else "#b5562f"
        dots = "".join(
            f'<path d="M{f(mid + k * 26)},7 L{f(mid + k * 26 + 7)},15 L{f(mid + k * 26)},23 L{f(mid + k * 26 - 7)},15Z" '
            f'fill="{c if k == 0 else "none"}" stroke="{c}" stroke-width="1.2"/>'
            for k in (-2, -1, 0, 1, 2)
        )
        body = dots + path(f"M10,15 H{f(mid - 62)}", stroke=c, sw=1) + path(f"M{f(mid + 62)},15 H{f(w - 10)}", stroke=c, sw=1)
        return svg(0, 0, w, h, body).replace("left:0px;top:0px;", "")
    if tid in ("tallit", "pressed-flowers", "blush-arch"):
        c = {"tallit": "#b38b45", "pressed-flowers": "#8e7aa8", "blush-arch": "#b2685a"}[tid]
        body = (
            path(f"M30,15 H{f(mid - 18)}", stroke=c, sw=1)
            + path(f"M{f(mid + 18)},15 H{f(w - 30)}", stroke=c, sw=1)
            + f'<path d="{flower(mid, 15, 10, 5, -math.pi / 2)}" fill="none" stroke="{c}" stroke-width="1.1"/>'
            + f'<circle cx="{f(mid)}" cy="15" r="2" fill="{c}"/>'
        )
        return svg(0, 0, w, h, body).replace("left:0px;top:0px;", "")
    return ""


# ---------------------------------------------------------------- per template
def _classic_gold(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    deco = full(g, frame(g, 34 * u, GOLD, 2.4 * u) + frame(g, 48 * u, GOLD, 1.0 * u, dd=0.5), cls="gold")
    deco += corners(g, 48 * u, 128 * u, GOLD, 1.5 * u)
    top = svg(tw / 2 - 40 * u, 66 * u, 80 * u, 30 * u,
              f'<path d="{sparkle(40 * u, 15 * u, 13 * u)}" fill="{GOLD}" class="fade"/>', cls="topgem")
    bg = grain(g, 0.6) + '<div class="vignette" style="inset:0"></div>'
    return {"bg": bg, "deco": deco + top}


def _midnight(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    c = "#cfb27a"
    body = frame(g, 40 * u, c, 1.2 * u, radius=0)
    cx = tw / 2
    top_y = 120 * u
    body += branch(cx - 6 * u, top_y + 70 * u, cx - 330 * u, top_y + 4 * u, 46 * u, 9, 44 * u, 1.5 * u, c, seed=7, olives=3)
    body += branch(cx + 6 * u, top_y + 70 * u, cx + 330 * u, top_y + 4 * u, -46 * u, 9, 44 * u, 1.5 * u, c, seed=8, olives=3)
    by = th - 120 * u
    body += branch(cx - 6 * u, by - 50 * u, cx - 220 * u, by + 4 * u, -30 * u, 6, 36 * u, 1.3 * u, c, seed=9)
    body += branch(cx + 6 * u, by - 50 * u, cx + 220 * u, by + 4 * u, 30 * u, 6, 36 * u, 1.3 * u, c, seed=10)
    body += f'<circle cx="{f(cx)}" cy="{f(top_y + 74 * u)}" r="{f(5 * u)}" fill="{c}" class="fade"/>'
    stars = ""
    for i, (x, y, r) in enumerate(scatter(g, 26, 21, (0.12, 0.1, 0.88, 0.9), margin=60 * u)):
        stars += (
            f'<path class="twinkle" style="--tw-d:{2.6 + r * 2:.2f}s;--tw-o:{-r * 3:.2f}s" '
            f'd="{sparkle(x, y, (5 + 7 * r) * u)}" fill="{c}" opacity="{0.35 + 0.5 * r:.2f}"/>'
        )
    bg = '<div class="glow" style="inset:0"></div>' + grain(g, 0.35, "screen")
    return {"bg": bg, "deco": full(g, body + stars)}


def _blush_arch(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    x0, x1 = 80 * u, tw - 80 * u
    top, bot = 80 * u, th - 80 * u
    rx = (x1 - x0) / 2
    ry = min(rx * 0.78, (bot - top) * 0.35)
    d = (
        f"M{f(x0)},{f(bot)} V{f(top + ry)} A{f(rx)},{f(ry)} 0 0 1 {f(x1)},{f(top + ry)} V{f(bot)}Z"
    )
    i = 16 * u
    d2 = (
        f"M{f(x0 + i)},{f(bot - i)} V{f(top + ry)} A{f(rx - i)},{f(ry - i * 0.8)} 0 0 1 {f(x1 - i)},{f(top + ry)} V{f(bot - i)}Z"
    )
    body = f'<path d="{d}" fill="#fbf3ee" class="fade"/>' + path(d2, stroke="#c08a7d", sw=1.4 * u)
    for sx, sgn in ((x0 + i, 1), (x1 - i, -1)):
        by = bot - i
        body += branch(sx, by, sx + sgn * 150 * u, by - 120 * u, sgn * 26 * u, 6, 30 * u, 1.3 * u, "#b2685a", seed=12 + sgn)
        body += f'<path class="fade" d="{flower(sx + sgn * 150 * u, by - 124 * u, 15 * u, 5, 0.3)}" fill="none" stroke="#b2685a" stroke-width="{f(1.3 * u)}"/>'
    return {"bg": grain(g, 0.5), "deco": full(g, body)}


def _henna_royal(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    c = "#d8b46a"
    body = frame(g, 30 * u, c, 1.6 * u) + frame(g, 42 * u, c, 0.8 * u, dd=0.5)
    # in the video the medallions turn slowly about their centres (class "spin", css/base.css)
    for mx, my, mr, rings, turn in ((tw / 2, 0, 215, 5, "120s"), (42 * u, th - 42 * u, 150, 4, "90s"),
                                    (tw - 42 * u, th - 42 * u, 150, 4, "-90s")):
        rev = ";animation-direction:reverse" if turn.startswith("-") else ""
        body += (f'<g class="fade spin" style="transform-origin:{f(mx)}px {f(my)}px;--sp-d:{turn.lstrip("-")}{rev}">'
                 f'{mandala(mx, my, mr * u, c, (1.1 if rings == 5 else 1.0) * u, rings=rings)}</g>')
    dots = ""
    n = int((th - 120 * u) / (34 * u))
    for k in range(n):
        y = 60 * u + k * 34 * u
        for x in (36 * u, tw - 36 * u):
            dots += f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(2 * u)}" fill="{c}" opacity=".8"/>'
    sp = ""
    for x, y, r in scatter(g, 14, 31, (0.1, 0.2, 0.9, 0.85), margin=70 * u):
        sp += f'<path class="twinkle" style="--tw-d:{3 + r * 2:.2f}s;--tw-o:{-r * 4:.2f}s" d="{sparkle(x, y, (4 + 6 * r) * u)}" fill="{c}"/>'
    bg = '<div class="glow" style="inset:0"></div>' + grain(g, 0.3, "screen")
    return {"bg": bg, "deco": full(g, body + dots + sp)}


def _tallit(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    b = g["bleed"]
    W = g["W"]
    navy, gold = "#1f3260", "#b38b45"
    stripes = [(gold, 3), (None, 8), (navy, 6), (None, 8), (navy, 22), (None, 8), (navy, 6), (None, 8), (gold, 3)]

    def band(y0):
        out, y = "", y0
        for col, hgt in stripes:
            if col:
                out += f'<rect x="0" y="{f(y)}" width="{f(W)}" height="{f(hgt * u)}" fill="{col}" class="fade"/>'
            y += hgt * u
        return out

    total = sum(h for _, h in stripes) * u
    body = band(b + 118 * u) + band(b + th - 118 * u - total)
    bg = grain(g, 0.55) + svg(0, 0, W, g["H"], body)
    deco = ""
    fr = ""
    for x in range(int(tw / (26 * u)) + 1):  # fringe of short threads under the lower band
        xx = x * 26 * u + 13 * u
        fr += f'<line x1="{f(xx)}" y1="{f(th - 118 * u)}" x2="{f(xx)}" y2="{f(th - 96 * u)}" stroke="{navy}" stroke-width="{f(1.1 * u)}" opacity=".55"/>'
    deco += full(g, fr)
    return {"bg": bg, "deco": deco}


def _pressed_flowers(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    lil, sage, rose = "#8e7aa8", "#87977a", "#b98a93"

    def sprig(ox, oy, sx, sy, seed):
        rnd = random.Random(seed)
        out = ""
        for k in range(4):
            ang = math.radians(10 + k * 22 + rnd.uniform(-6, 6))
            L = (230 - k * 30) * u
            x1, y1 = ox + sx * L * math.cos(ang), oy + sy * L * math.sin(ang)
            out += branch(ox, oy, x1, y1, sx * sy * 18 * u, 5, 26 * u, 1.3 * u, sage if k % 2 else lil, seed=seed + k)
            col = rose if k % 2 else lil
            out += f'<path class="fade" d="{flower(x1, y1, 16 * u, 5, rnd.random())}" fill="{col}" fill-opacity=".25" stroke="{col}" stroke-width="{f(1.3 * u)}"/>'
            out += f'<circle cx="{f(x1)}" cy="{f(y1)}" r="{f(3 * u)}" fill="{col}"/>'
        return out

    body = sprig(40 * u, 40 * u, 1, 1, 41) + sprig(tw - 40 * u, th - 40 * u, -1, -1, 51)
    ko1 = div(30 * u, 30 * u, 250 * u, 200 * u, extra='data-keepout="sprig-top"')
    ko2 = div(tw - 280 * u, th - 230 * u, 250 * u, 200 * u, extra='data-keepout="sprig-bottom"')
    return {"bg": grain(g, 0.5), "deco": full(g, body) + ko1 + ko2}


def _sky_olive(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    navy, olive = "#2b4a6f", "#6f8f63"
    body = frame(g, 38 * u, navy, 1.1 * u, radius=26 * u)
    cx, by = tw / 2, th - 70 * u
    body += branch(cx - 4 * u, by, cx - 230 * u, by - 70 * u, -34 * u, 8, 34 * u, 1.4 * u, olive, seed=61, olives=2)
    body += branch(cx + 4 * u, by, cx + 230 * u, by - 70 * u, 34 * u, 8, 34 * u, 1.4 * u, olive, seed=62, olives=2)
    ty = 70 * u
    body += branch(cx - 4 * u, ty, cx - 170 * u, ty + 46 * u, 24 * u, 6, 28 * u, 1.3 * u, olive, seed=63)
    body += branch(cx + 4 * u, ty, cx + 170 * u, ty + 46 * u, -24 * u, 6, 28 * u, 1.3 * u, olive, seed=64)
    body += f'<circle cx="{f(cx)}" cy="{f(ty)}" r="{f(4 * u)}" fill="{olive}" class="fade"/>'
    sun = f'<div class="sun" style="left:{f(tw / 2 - 380 * u)}px;top:{f(-260 * u)}px;width:{f(760 * u)}px;height:{f(760 * u)}px"></div>'
    return {"bg": grain(g, 0.3), "deco": sun + full(g, body)}


def _noir_gold(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    c = "#cfae6b"
    i1, i2, s = 40 * u, 54 * u, 46 * u

    def stepped(i, st):
        x0, y0, x1, y1 = i, i, tw - i, th - i
        return (
            f"M{f(x0 + st)},{f(y0)} H{f(x1 - st)} V{f(y0 + st * 0.5)} H{f(x1 - st * 0.5)} V{f(y0 + st)} H{f(x1)} "
            f"V{f(y1 - st)} H{f(x1 - st * 0.5)} V{f(y1 - st * 0.5)} H{f(x1 - st)} V{f(y1)} H{f(x0 + st)} "
            f"V{f(y1 - st * 0.5)} H{f(x0 + st * 0.5)} V{f(y1 - st)} H{f(x0)} V{f(y0 + st)} H{f(x0 + st * 0.5)} "
            f"V{f(y0 + st * 0.5)} H{f(x0 + st)}Z"
        )

    body = path(stepped(i1, s), stroke=c, sw=1.8 * u) + path(stepped(i2, s * 0.8), stroke=c, sw=0.8 * u, extra='style="--dd:.6s"')
    cx = tw / 2
    rays = ""
    for k in range(13):
        a = math.pi * (k / 12)
        r0, r1 = 26 * u, (78 if k % 2 else 104) * u
        rays += path(
            f"M{f(cx - r0 * math.cos(a))},{f(i2 + r0 * math.sin(a))} L{f(cx - r1 * math.cos(a))},{f(i2 + r1 * math.sin(a))}",
            stroke=c, sw=1.1 * u, extra=f'style="--dd:{0.6 + k * 0.05:.2f}s"',
        )
    rays += f'<path d="M{f(cx - 20 * u)},{f(i2)} A{f(20 * u)},{f(20 * u)} 0 0 0 {f(cx + 20 * u)},{f(i2)}Z" fill="{c}" class="fade"/>'
    bg = '<div class="glow" style="inset:0"></div>' + grain(g, 0.25, "screen")
    return {"bg": bg, "deco": full(g, body + rays)}


def _minimal_ink(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    rule = div(tw - 62 * u, 110 * u, 1.6 * u, th - 220 * u, cls="rule")
    dot = div(tw - 70 * u, 96 * u, 18 * u, 18 * u, cls="dot")
    return {"bg": grain(g, 0.18), "deco": rule + dot}


def _henna_sand(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    terr, green = "#b5562f", "#1f3d36"
    sc = 0.78 if g["fmt"] == "chat" else 1.0
    w = 470 * u * sc
    x0 = tw / 2 - w / 2
    top, base = 66 * u, (70 + 330 * sc) * u
    r = w / 2
    # pointed (Moorish) arch: two arcs meeting at the apex
    apex = top
    spring = top + r * 0.95
    d = (
        f"M{f(x0)},{f(base)} V{f(spring)} A{f(r * 1.12)},{f(r * 1.12)} 0 0 1 {f(tw / 2)},{f(apex)} "
        f"A{f(r * 1.12)},{f(r * 1.12)} 0 0 1 {f(x0 + w)},{f(spring)} V{f(base)}Z"
    )
    pat = ""
    step = 46 * u
    ny = int((base - top) / step) + 2
    nx = int(w / step) + 2
    for j in range(ny):
        for i in range(nx):
            cx, cy = x0 + i * step + (step / 2 if j % 2 else 0), top + j * step
            rr = step * 0.36
            pts = []
            for k in range(16):
                a = k * math.pi / 8
                rad = rr if k % 2 == 0 else rr * 0.62
                pts.append(f"{f(cx + rad * math.cos(a))},{f(cy + rad * math.sin(a))}")
            pat += f'<polygon points="{" ".join(pts)}" fill="none" stroke="#f3d9b8" stroke-width="{f(1.1 * u)}" opacity=".55"/>'
    clip = f'<clipPath id="archclip"><path d="{d}"/></clipPath>'
    body = f"<defs>{clip}</defs>" + f'<path d="{d}" fill="{terr}" class="fade"/>'
    body += f'<g clip-path="url(#archclip)" class="fade">{pat}</g>'
    body += path(d, stroke=green, sw=2.2 * u)
    i = 14 * u
    body += path(
        f"M{f(x0 - i)},{f(base + i)} V{f(spring)} A{f(r * 1.12 + i)},{f(r * 1.12 + i)} 0 0 1 {f(tw / 2)},{f(apex - i)} "
        f"A{f(r * 1.12 + i)},{f(r * 1.12 + i)} 0 0 1 {f(x0 + w + i)},{f(spring)} V{f(base + i)}",
        stroke=terr, sw=1.1 * u, extra='style="--dd:.8s"',
    )
    body += f'<path d="M{f(80 * u)},{f(base + i)} H{f(tw - 80 * u)}" stroke="{terr}" stroke-width="{f(1.1 * u)}" class="fade"/>'
    body += frame(g, 36 * u, terr, 1.0 * u)
    ko = div(x0 - 20 * u, top - 10 * u, w + 40 * u, base - top + 30 * u, extra='data-keepout="arch"')
    return {"bg": grain(g, 0.5), "deco": full(g, body) + ko}


def _navy_thirteen(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    num = v.get("big_number") or ""
    big = (
        f'<div class="bignum" style="left:0;top:{f(th * 0.5 - 420 * u)}px;width:{f(tw)}px;height:{f(840 * u)}px">'
        f'<span>{num}</span></div>'
        if num
        else ""
    )
    c = "#d4b06a"
    body = (
        path(f"M{f(tw / 2 - 90 * u)},{f(88 * u)} H{f(tw / 2 + 90 * u)}", stroke=c, sw=1.6 * u)
        + path(f"M{f(tw / 2 - 90 * u)},{f(th - 88 * u)} H{f(tw / 2 + 90 * u)}", stroke=c, sw=1.6 * u)
        + f'<path class="fade" d="{sparkle(tw / 2, 88 * u, 14 * u)}" fill="{c}"/>'
        + f'<path class="fade" d="{sparkle(tw / 2, th - 88 * u, 14 * u)}" fill="{c}"/>'
    )
    for x, y, r in scatter(g, 22, 71, (0.08, 0.06, 0.92, 0.94), margin=50 * u):
        body += f'<circle class="twinkle" style="--tw-d:{2.5 + r * 2:.2f}s;--tw-o:{-r * 3:.2f}s" cx="{f(x)}" cy="{f(y)}" r="{f((1.5 + 2.5 * r) * u)}" fill="#e9d9b0"/>'
    return {"bg": '<div class="glow" style="inset:0"></div>' + grain(g, 0.2, "screen"), "deco": big + full(g, body)}


def _sage_minimal(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    card = div(64 * u, 64 * u, tw - 128 * u, th - 128 * u, cls="card")
    cx, cy = tw / 2, 150 * u
    arcs = ""
    for k, col in enumerate(("#c9774f", "#5f7a63", "#a9b89b")):
        r = (34 + k * 18) * u
        arcs += path(f"M{f(cx - r)},{f(cy)} A{f(r)},{f(r)} 0 0 1 {f(cx + r)},{f(cy)}", stroke=col, sw=3 * u, extra=f'style="--dd:{0.4 + k * 0.3:.1f}s"')
    arcs += path(f"M{f(cx - 120 * u)},{f(cy)} H{f(cx + 120 * u)}", stroke="#5f7a63", sw=1.4 * u)
    return {"bg": grain(g, 0.25), "deco": card + full(g, arcs)}


def _retro_poster(g, v):
    u = g["u"]
    dots = ""
    for x, y, r in scatter(g, 18, 81, (0.0, 0.0, 1.0, 1.0), margin=30 * u):
        dots += f'<circle cx="{f(x)}" cy="{f(y)}" r="{f((3 + 3 * r) * u)}" fill="#e4572e" opacity=".22"/>'
    return {"bg": grain(g, 0.35), "deco": full(g, dots)}


def _home_line(g, v):
    u, tw = g["u"], g["tw"]
    c = "#c0623b"
    ox, oy = tw / 2 - 210 * u, 80 * u
    s = u
    d_house = (
        f"M{f(ox)},{f(oy + 270 * s)} H{f(ox + 420 * s)} "
        f"M{f(ox + 90 * s)},{f(oy + 270 * s)} V{f(oy + 140 * s)} L{f(ox + 210 * s)},{f(oy + 50 * s)} "
        f"L{f(ox + 330 * s)},{f(oy + 140 * s)} V{f(oy + 270 * s)} "
        f"M{f(ox + 70 * s)},{f(oy + 155 * s)} L{f(ox + 210 * s)},{f(oy + 48 * s)} L{f(ox + 350 * s)},{f(oy + 155 * s)} "
        f"M{f(ox + 185 * s)},{f(oy + 270 * s)} V{f(oy + 195 * s)} H{f(ox + 235 * s)} V{f(oy + 270 * s)} "
        f"M{f(ox + 260 * s)},{f(oy + 165 * s)} H{f(ox + 300 * s)} V{f(oy + 205 * s)} H{f(ox + 260 * s)}Z "
        f"M{f(ox + 280 * s)},{f(oy + 165 * s)} V{f(oy + 205 * s)} "
        f"M{f(ox + 280 * s)},{f(oy + 95 * s)} V{f(oy + 65 * s)} H{f(ox + 302 * s)} V{f(oy + 112 * s)}"
    )
    d_tree = (
        f"M{f(ox + 30 * s)},{f(oy + 270 * s)} V{f(oy + 200 * s)} "
        f"M{f(ox + 30 * s)},{f(oy + 215 * s)} C{f(ox - 10 * s)},{f(oy + 215 * s)} {f(ox - 14 * s)},{f(oy + 150 * s)} {f(ox + 30 * s)},{f(oy + 130 * s)} "
        f"C{f(ox + 74 * s)},{f(oy + 150 * s)} {f(ox + 70 * s)},{f(oy + 215 * s)} {f(ox + 30 * s)},{f(oy + 215 * s)}"
    )
    body = path(d_house, stroke=c, sw=3 * u) + path(d_tree, stroke="#6d8a5f", sw=3 * u, extra='style="--dd:1.6s"')
    body += (
        f'<circle cx="{f(ox + 400 * s)}" cy="{f(oy + 60 * s)}" r="{f(26 * s)}" pathLength="1" class="draw" fill="none" '
        f'stroke="#e0a43a" stroke-width="{f(3 * u)}" style="--dd:2.2s"/>'
    )
    ko = div(ox - 30 * u, oy + 20 * u, 480 * u, 270 * u, extra='data-keepout="house"')
    return {"bg": grain(g, 0.4), "deco": full(g, body) + ko}


def _grad_night(g, v):
    u, tw = g["u"], g["tw"]
    c = "#e2c27a"
    cx, cy = tw / 2, 170 * u
    cap = (
        f"M{f(cx)},{f(cy - 70 * u)} L{f(cx + 170 * u)},{f(cy)} L{f(cx)},{f(cy + 70 * u)} L{f(cx - 170 * u)},{f(cy)}Z "
        f"M{f(cx - 100 * u)},{f(cy + 30 * u)} V{f(cy + 105 * u)} C{f(cx - 60 * u)},{f(cy + 135 * u)} {f(cx + 60 * u)},{f(cy + 135 * u)} {f(cx + 100 * u)},{f(cy + 105 * u)} V{f(cy + 30 * u)}"
    )
    tassel = f"M{f(cx)},{f(cy)} L{f(cx + 140 * u)},{f(cy + 22 * u)} V{f(cy + 110 * u)}"
    body = path(cap, stroke=c, sw=3 * u) + path(tassel, stroke=c, sw=2.4 * u, extra='style="--dd:1.4s"')
    body += f'<circle class="fade" cx="{f(cx + 140 * u)}" cy="{f(cy + 118 * u)}" r="{f(9 * u)}" fill="{c}"/>'
    rnd = random.Random(91)
    for x, y, r in scatter(g, 30, 92, (0.1, 0.0, 0.9, 1.0), margin=40 * u):
        col = rnd.choice(["#e2c27a", "#f4efe2", "#8fb9a8"])
        if r > 0.5:
            body += f'<path class="twinkle" style="--tw-d:{2.4 + r * 2:.2f}s;--tw-o:{-r * 3:.2f}s" d="{sparkle(x, y, (6 + 8 * r) * u)}" fill="{col}"/>'
        else:
            body += (f'<g class="float" style="--fl-d:{5 + r * 4:.2f}s;--fl-o:{-r * 5:.2f}s"><rect x="{f(x)}" y="{f(y)}" '
                     f'width="{f(16 * u)}" height="{f(7 * u)}" rx="{f(2 * u)}" fill="{col}" '
                     f'transform="rotate({int(r * 180)} {f(x)} {f(y)})" opacity=".8"/></g>')
    ko = div(cx - 190 * u, cy - 80 * u, 380 * u, 230 * u, extra='data-keepout="cap"')
    return {"bg": '<div class="glow" style="inset:0"></div>' + grain(g, 0.2, "screen"), "deco": full(g, body) + ko}


CONFETTI = ["#ff6b5b", "#ffc145", "#2ec4b6", "#7b61ff", "#ff8fab"]


def _confetti(g, v):
    u = g["u"]
    rnd = random.Random(101)
    body = ""
    for i, (x, y, r) in enumerate(scatter(g, 70, 102, (0.13, 0.1, 0.87, 0.9), margin=10 * u)):
        col = CONFETTI[i % len(CONFETTI)]
        kind = rnd.randint(0, 4)
        rot = rnd.randint(0, 180)
        s = (14 + 16 * r) * u
        anim = f'class="drift" style="--fl-d:{4 + r * 4:.2f}s;--fl-o:{-r * 6:.2f}s"'
        if kind == 0:
            shape = f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(s * 0.45)}" fill="{col}"/>'
        elif kind == 1:
            shape = f'<rect x="{f(x - s * 0.5)}" y="{f(y - s * 0.2)}" width="{f(s)}" height="{f(s * 0.4)}" rx="{f(s * 0.15)}" fill="{col}" transform="rotate({rot} {f(x)} {f(y)})"/>'
        elif kind == 2:
            shape = f'<path d="M{f(x)},{f(y - s * 0.5)} L{f(x + s * 0.5)},{f(y + s * 0.4)} L{f(x - s * 0.5)},{f(y + s * 0.4)}Z" fill="{col}" transform="rotate({rot} {f(x)} {f(y)})"/>'
        elif kind == 3:
            shape = (
                f'<path d="M{f(x - s)},{f(y)} q{f(s * 0.25)},{f(-s * 0.5)} {f(s * 0.5)},0 t{f(s * 0.5)},0 t{f(s * 0.5)},0 t{f(s * 0.5)},0" '
                f'fill="none" stroke="{col}" stroke-width="{f(s * 0.22)}" stroke-linecap="round" transform="rotate({rot} {f(x)} {f(y)})"/>'
            )
        else:
            shape = f'<path d="{sparkle(x, y, s * 0.6)}" fill="{col}"/>'
        body += f"<g {anim}>{shape}</g>"
    return {"bg": grain(g, 0.15), "deco": full(g, body)}


def _balloons(g, v):
    u, tw, th = g["u"], g["tw"], g["th"]
    cols = ["#ff6b5b", "#ffc145", "#2ec4b6", "#7b61ff", "#ff8fab"]
    sc = 0.74 if g["fmt"] == "chat" else 1.0
    specs = [(-170, 150, 92, 0), (-40, 105, 104, 1), (95, 140, 96, 2), (215, 195, 84, 3), (-275, 225, 78, 4)]
    # print: the bunch moves down so the top balloon sits 3 mm inside the trim, not on the cut line
    oy = 30 if g["fmt"] == "print" else 0
    specs = [(dx * sc, oy + 20 + (cy - 20) * sc, r * sc, ci) for dx, cy, r, ci in specs]
    knot_x, knot_y = tw / 2, (oy + 20 + 350 * sc) * u
    body = ""
    for i, (dx, cy, r, ci) in enumerate(specs):
        cx = tw / 2 + dx * u
        cyy = cy * u
        rr = r * u
        col = cols[ci]
        b = (
            f'<path d="M{f(cx)},{f(cyy + rr * 1.18)} Q{f((cx + knot_x) / 2 + 20 * u)},{f((cyy + rr * 1.2 + knot_y) / 2)} {f(knot_x)},{f(knot_y)}" '
            f'fill="none" stroke="#7a8796" stroke-width="{f(1.4 * u)}"/>'
            f'<ellipse cx="{f(cx)}" cy="{f(cyy)}" rx="{f(rr * 0.86)}" ry="{f(rr)}" fill="{col}"/>'
            f'<path d="M{f(cx - 9 * u)},{f(cyy + rr + 12 * u)} L{f(cx)},{f(cyy + rr - 1 * u)} L{f(cx + 9 * u)},{f(cyy + rr + 12 * u)}Z" fill="{col}"/>'
            f'<ellipse cx="{f(cx - rr * 0.32)}" cy="{f(cyy - rr * 0.42)}" rx="{f(rr * 0.17)}" ry="{f(rr * 0.3)}" fill="#fff" opacity=".45" transform="rotate(-25 {f(cx - rr * 0.32)} {f(cyy - rr * 0.42)})"/>'
        )
        # in the video each balloon sways on its string about the knot (class "sway")
        body += (f'<g class="sway" style="transform-origin:{f(knot_x)}px {f(knot_y)}px;--sw-a:{2.2 + 0.5 * (i % 3):.1f};'
                 f'--fl-d:{5 + i * 0.7:.1f}s;--fl-o:{-i * 1.3:.1f}s">{b}</g>')
    body += f'<path d="M{f(knot_x - 14 * u)},{f(knot_y + 4 * u)} q{f(14 * u)},{f(-10 * u)} {f(28 * u)},0" fill="none" stroke="#ff6b5b" stroke-width="{f(3 * u)}" stroke-linecap="round"/>'
    clouds = ""
    for cx, cy, s in ((0.18, 0.93, 1.0), (0.82, 0.96, 1.3), (0.55, 1.0, 0.9)):
        x, y, r = cx * tw, cy * th, 70 * u * s
        clouds += (
            f'<g fill="#fff" opacity=".9"><circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}"/><circle cx="{f(x - r * 1.1)}" cy="{f(y + r * 0.3)}" r="{f(r * 0.7)}"/>'
            f'<circle cx="{f(x + r * 1.1)}" cy="{f(y + r * 0.25)}" r="{f(r * 0.8)}"/></g>'
        )
    ko = div(tw / 2 - 360 * sc * u, (oy + 40) * u, 720 * sc * u, (330 * sc + 15) * u, extra='data-keepout="balloons"')
    return {"bg": full(g, clouds), "deco": full(g, body) + ko}


BUILDERS = {
    "classic-gold": _classic_gold,
    "midnight-botanical": _midnight,
    "blush-arch": _blush_arch,
    "henna-royal": _henna_royal,
    "tallit": _tallit,
    "pressed-flowers": _pressed_flowers,
    "sky-olive": _sky_olive,
    "noir-gold": _noir_gold,
    "minimal-ink": _minimal_ink,
    "henna-sand": _henna_sand,
    "navy-thirteen": _navy_thirteen,
    "sage-minimal": _sage_minimal,
    "retro-poster": _retro_poster,
    "home-line": _home_line,
    "grad-night": _grad_night,
    "confetti": _confetti,
    "balloons": _balloons,
}


def layers(tid, g, view):
    out = {"bg": "", "deco": "", "over": ""}
    out.update(BUILDERS[tid](g, view))
    return out
