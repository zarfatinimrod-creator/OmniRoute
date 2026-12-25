"""Digits, punctuation and the stroke-number labels.

Provenance: the digit polylines are copied from income/design-catalog/designcat/glyphs.py
`_digits()` in this repository, an in-code stroke alphabet whose docstring says "no font
file is used anywhere" (file SHA-256 e08c0073...7384 when copied, 2026-12-06). They are in
a y-down unit box; font units are x' = x*560, y' = 560*(1-y).

Q5 (spec section 7, owner to confirm): with variant q5="fixed", 0 starts at the top and runs
counter-clockwise, 4 is two strokes from its top, and 9 is one stroke: the loop starts at the
top right and runs counter-clockwise, then the pen goes back down the right side into the
tail. q5="as-drawn" keeps the copied strokes.
The punctuation strokes are the spec's own numbers (section 4.3).
"""
import math

SCALE = 560


def _arc(cx, cy, rx, ry, a0, a1, n=None):
    """Arc in degrees, y-down (0 = right, 90 = down, 270 = up)."""
    if n is None:
        n = max(6, int(abs(a1 - a0) / 7.5))
    out = []
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        out.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    return out


def _quad(p0, p1, p2, n=16):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return out


def unit_digits(fixed=True):
    """Digit polylines in the copied y-down unit box."""
    g = {}
    g["0"] = [_arc(0.31, 0.5, 0.27, 0.48, 0, 360, 64)]
    g["1"] = [[(0.1, 0.22), (0.36, 0.02), (0.36, 1.0)]]
    g["2"] = [_arc(0.31, 0.27, 0.25, 0.25, 195, 395) + [(0.04, 1.0), (0.6, 1.0)]]
    g["3"] = [_arc(0.3, 0.255, 0.23, 0.235, 205, 450) + _arc(0.3, 0.735, 0.27, 0.265, 270, 520)[1:]]
    g["4"] = [[(0.46, 1.0), (0.46, 0.0), (0.03, 0.68), (0.61, 0.68)]]
    g["5"] = [[(0.56, 0.02), (0.14, 0.02), (0.11, 0.46)] + _arc(0.31, 0.69, 0.29, 0.29, 232, 518)]
    g["6"] = [_quad((0.52, 0.02), (0.05, 0.16), (0.04, 0.7)) + _arc(0.31, 0.71, 0.27, 0.27, 180, 540)[1:]]
    g["7"] = [[(0.02, 0.02), (0.6, 0.02), (0.22, 1.0)]]
    g["8"] = [_arc(0.31, 0.255, 0.215, 0.235, 90, 450, 48), _arc(0.31, 0.74, 0.27, 0.25, 270, 630, 56)]
    g["9"] = [_arc(0.31, 0.29, 0.27, 0.27, 0, 360, 56), _quad((0.58, 0.29), (0.6, 0.9), (0.12, 0.98))]
    if fixed:
        # y-down: decreasing angle runs counter-clockwise on the page
        g["0"] = [_arc(0.31, 0.5, 0.27, 0.48, 270, -90, 64)]
        g["4"] = [[(0.46, 0.0), (0.03, 0.68), (0.61, 0.68)], [(0.46, 0.0), (0.46, 1.0)]]
        # one stroke: the loop from the top right, counter-clockwise, back down the right
        # side (retraced) into the tail
        g["9"] = [_arc(0.31, 0.29, 0.27, 0.27, 315, -45, 56)
                  + _arc(0.31, 0.29, 0.27, 0.27, -45, 0, 8)[1:] + g["9"][1][1:]]
    return g


def to_font_units(poly):
    return [(x * SCALE, SCALE * (1 - y)) for x, y in poly]


def digit_strokes(fixed=True):
    return {k: [to_font_units(p) for p in v] for k, v in unit_digits(fixed).items()}


def label_strokes(n, height):
    """Stroke-number label n (1-9) as polylines of the given height, centred on (0, 0)."""
    polys = [[(x * height, height * (1 - y)) for x, y in p] for p in unit_digits(False)[str(n)]]
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return [[(x - cx, y - cy) for x, y in p] for p in polys]


# Punctuation (spec 4.3), before the x shift. The full stop is a single point.
PUNCT = {
    "־": [[(480, 520), (280, 520)]],                       # maqaf
    "׳": [[(150, 585), (100, 440)]],                       # geresh
    "״": [[(230, 585), (180, 440)], [(130, 585), (80, 440)]],  # gershayim
    ".": [[(0, 0)]],
    ",": [[(110, 40), (70, -90)]],
}
