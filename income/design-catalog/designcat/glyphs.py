"""An in-code stroke alphabet, drawn for this project (no font file is used anywhere).

Digits are the only glyphs that appear in product files (sudoku, magic squares, nonogram
clues, crossword numbers). The lowercase letters, hyphen and dot exist only to label the
contact sheets. A glyph is a list of polylines in a unit box: x from 0 to its advance,
y from 0 (top) to 1 (baseline), descenders below 1. Coordinates are y-down like SVG.
"""
import math

DIGIT_ADVANCE = 0.62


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
        out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return out


def _digits():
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
    return {k: (DIGIT_ADVANCE, v) for k, v in g.items()}


def _letters():
    c = lambda cx=0.25, r=0.23: _arc(cx, 0.75, r, 0.25, 0, 360, 40)
    g = {
        "a": [c(), [(0.48, 0.5), (0.48, 1.0)]],
        "b": [[(0.02, 0.0), (0.02, 1.0)], _arc(0.25, 0.75, 0.23, 0.25, 0, 360, 40)],
        "c": [_arc(0.27, 0.75, 0.23, 0.25, -40, -320)],
        "d": [c(), [(0.48, 0.0), (0.48, 1.0)]],
        "e": [[(0.03, 0.75), (0.48, 0.75)] + _arc(0.255, 0.75, 0.225, 0.25, 0, -315)[1:]],
        "f": [_quad((0.42, 0.04), (0.18, -0.02), (0.18, 0.25)) + [(0.18, 1.0)], [(0.02, 0.5), (0.38, 0.5)]],
        "g": [c(), [(0.48, 0.5), (0.48, 1.12)] + _quad((0.48, 1.12), (0.46, 1.3), (0.06, 1.24))[1:]],
        "h": [[(0.02, 0.0), (0.02, 1.0)], [(0.02, 0.78)] + _arc(0.25, 0.75, 0.23, 0.25, 180, 360)[1:] + [(0.48, 1.0)]],
        "i": [[(0.12, 0.5), (0.12, 1.0)], [(0.12, 0.26), (0.12, 0.3)]],
        "j": [[(0.3, 0.5), (0.3, 1.12)] + _quad((0.3, 1.12), (0.28, 1.3), (0.02, 1.25))[1:], [(0.3, 0.26), (0.3, 0.3)]],
        "k": [[(0.02, 0.0), (0.02, 1.0)], [(0.44, 0.5), (0.02, 0.82)], [(0.18, 0.7), (0.47, 1.0)]],
        "l": [[(0.1, 0.0), (0.1, 1.0)]],
        "m": [[(0.02, 0.5), (0.02, 1.0)], [(0.02, 0.72)] + _arc(0.19, 0.72, 0.17, 0.2, 180, 360)[1:] + [(0.36, 1.0)],
              [(0.36, 0.72)] + _arc(0.53, 0.72, 0.17, 0.2, 180, 360)[1:] + [(0.7, 1.0)]],
        "n": [[(0.02, 0.5), (0.02, 1.0)], [(0.02, 0.76)] + _arc(0.25, 0.74, 0.23, 0.24, 180, 360)[1:] + [(0.48, 1.0)]],
        "o": [c()],
        "p": [[(0.02, 0.5), (0.02, 1.3)], _arc(0.25, 0.75, 0.23, 0.25, 0, 360, 40)],
        "q": [c(), [(0.48, 0.5), (0.48, 1.3)]],
        "r": [[(0.02, 0.5), (0.02, 1.0)], [(0.02, 0.78)] + _quad((0.02, 0.78), (0.06, 0.5), (0.38, 0.52))[1:]],
        "s": [[(0.44, 0.56), (0.26, 0.5), (0.08, 0.55), (0.06, 0.66), (0.2, 0.74), (0.38, 0.78), (0.46, 0.88),
               (0.4, 0.98), (0.22, 1.0), (0.03, 0.94)]],
        "t": [[(0.18, 0.12), (0.18, 0.88)] + _quad((0.18, 0.88), (0.2, 1.02), (0.4, 0.98))[1:], [(0.02, 0.5), (0.38, 0.5)]],
        "u": [[(0.02, 0.5), (0.02, 0.76)] + _arc(0.25, 0.76, 0.23, 0.24, 180, 0)[1:], [(0.48, 0.5), (0.48, 1.0)]],
        "v": [[(0.02, 0.5), (0.25, 1.0), (0.48, 0.5)]],
        "w": [[(0.02, 0.5), (0.17, 1.0), (0.35, 0.62), (0.53, 1.0), (0.68, 0.5)]],
        "x": [[(0.03, 0.5), (0.47, 1.0)], [(0.47, 0.5), (0.03, 1.0)]],
        "y": [[(0.03, 0.5), (0.26, 1.0)], [(0.48, 0.5), (0.16, 1.3)]],
        "z": [[(0.03, 0.5), (0.47, 0.5), (0.03, 1.0), (0.47, 1.0)]],
        "-": [[(0.05, 0.75), (0.35, 0.75)]],
        ".": [[(0.08, 0.97), (0.08, 1.0)]],
        " ": [],
    }
    widths = {"m": 0.72, "w": 0.7, "i": 0.24, "l": 0.2, "j": 0.34, "f": 0.42, "t": 0.42, "r": 0.4,
              "-": 0.4, ".": 0.16, " ": 0.3, "k": 0.5, "c": 0.48, "e": 0.5, "s": 0.48}
    return {k: (widths.get(k, 0.52), v) for k, v in g.items()}


GLYPHS = {}
GLYPHS.update(_letters())
GLYPHS.update(_digits())
DIGITS = "0123456789"


def text_lines(text, x, y, size, spacing=0.22, digit_only=False):
    """Polylines that write `text` with its top-left at (x, y); `size` is the height of a
    digit (and of a tall letter) in output units. Returns (lines, width)."""
    out = []
    cx = x
    for ch in text:
        if digit_only and ch not in DIGITS:
            raise ValueError("only digits may appear in product art: %r" % ch)
        if ch not in GLYPHS:
            raise ValueError("no glyph for %r" % ch)
        adv, lines = GLYPHS[ch]
        for line in lines:
            out.append([(cx + px * size, y + py * size) for px, py in line])
        cx += (adv + spacing) * size
    width = cx - x - spacing * size if text else 0.0
    return out, width


def text_width(text, size, spacing=0.22):
    return text_lines(text, 0, 0, size, spacing)[1]


def digit_lines(text, cx, cy, size, spacing=0.22):
    """Digits centred on (cx, cy)."""
    w = text_width(text, size, spacing)
    lines, _ = text_lines(text, cx - w / 2, cy - size / 2, size, spacing, digit_only=True)
    return lines
