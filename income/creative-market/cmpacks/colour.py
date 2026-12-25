"""Colour arithmetic and the recolour map from a generator's palette to a pack palette.

A recolour is a one-to-one hex remap: the design-catalog SVG writer emits flat #rrggbb fills
and strokes only, so replacing every hex is a complete recolour."""
import math
import re

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def rgb(hexcode):
    h = hexcode.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexcode):
    r, g, b = (_lin(c) for c in rgb(hexcode))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def lab(hexcode):
    r, g, b = (_lin(c) for c in rgb(hexcode))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a, b):
    """CIE76 distance in Lab."""
    return math.dist(lab(a), lab(b))


def lightness(hexcode):
    return lab(hexcode)[0]


def colours_in(svg_text):
    return sorted({m.group(0).lower() for m in HEX.finditer(svg_text)})


def recolour(svg_text, mapping):
    mapping = {k.lower(): v.lower() for k, v in mapping.items()}
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("colour map is not one to one")
    missing = sorted(set(colours_in(svg_text)) - set(mapping))
    if missing:
        raise ValueError("colours not in the map: %s" % ", ".join(missing))
    return HEX.sub(lambda m: mapping[m.group(0).lower()], svg_text)


def spread(n, k):
    """k indices out of range(n), evenly spread, always including the last (the strongest)."""
    if k > n:
        raise ValueError("need %d colours, have %d" % (k, n))
    if k == 1:
        return [n - 1]
    return sorted({math.floor(n - 1 - i * (n - 1) / (k - 1) + 0.5) for i in range(k)})


def assign(src_coverage, palette, ground, min_de=10.0, avoid=()):
    """The recolour map for one design.

    src_coverage: {source hex: share of the tile}. The most covered source colour is the
    source ground. palette: {name: hex}. ground: the palette name the new ground takes.
    The other source colours, ordered by how far their lightness is from the source ground
    (nearest first), take palette colours ordered the same way against the new ground, spread
    evenly so the strongest source ink takes the strongest new ink. Palette colours within
    min_de of the new ground and names in avoid are never used as inks.
    Returns {source hex: new hex}."""
    src = sorted(src_coverage, key=lambda c: -src_coverage[c])
    g0 = src[0]
    others = sorted(src[1:], key=lambda c: (abs(lightness(c) - lightness(g0)), c))
    G = palette[ground]
    cands = [
        palette[n]
        for n in palette
        if n != ground and n not in avoid and delta_e(palette[n], G) >= min_de
    ]
    cands.sort(key=lambda c: (abs(lightness(c) - lightness(G)), c))
    idx = spread(len(cands), len(others)) if others else []
    if len(idx) != len(others):
        raise ValueError("palette too small for %d inks" % len(others))
    mapping = {g0: G}
    for s, i in zip(others, idx):
        mapping[s] = cands[i]
    return mapping


def name_of(palette, hexcode):
    for k, v in palette.items():
        if v.lower() == hexcode.lower():
            return k
    return None
