"""Checks on what a puzzle file actually draws, not only on its ids.

digit_problems: every path whose id names a number (sudoku digits, magic square and
crossword numbers, nonogram clues) must draw that number. The drawn strokes are compared
with the stroke alphabet after both are centred and scaled to the same height; the named
number must lie within MAX_DIGIT_DIST of the drawing, and every number that differs from it in one
digit must lie farther away.

maze_image_problems: on a render of the maze walls alone, the open space is one region
(every cell reachable, the inside joined to the outside only through the openings), the
walls fall into exactly one piece per opening (a perfect maze has no loose wall and no
closed loop), and the drawn solution line touches no wall.
"""
import re

import numpy as np

from . import curves, glyphs

MAX_DIGIT_DIST = 0.08
DIGIT_ID = re.compile(
    r'<path id="((?:given|entry)-r\d+c\d+-(\d)|n-r\d+c\d+-(\d+)|num-r\d+c\d+-(\d+)|clue-(?:row|col)-\d+-\d+-(\d+))" d="([^"]+)"'
)


def _dense(lines, step):
    out = []
    for line in lines:
        pts = np.asarray(line, dtype=float)
        for a, b in zip(pts[:-1], pts[1:]):
            n = max(1, int(np.hypot(*(b - a)) / step))
            t = np.linspace(0.0, 1.0, n, endpoint=False)[:, None]
            out.append(a + t * (b - a))
        out.append(pts[-1:])
    return np.vstack(out)


def _normalised(lines):
    pts = np.vstack([np.asarray(l, dtype=float) for l in lines])
    lo, hi = pts.min(0), pts.max(0)
    h = hi[1] - lo[1]
    if h <= 0:
        return None
    c = (lo + hi) / 2
    return _dense([(np.asarray(l, dtype=float) - c) / h for l in lines], 0.02)


def _hausdorff(a, b):
    d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    return max(d.min(1).max(), d.min(0).max())


_SHAPES = {}


def _shape(text):
    if text not in _SHAPES:
        _SHAPES[text] = _normalised(glyphs.digit_lines(text, 0.0, 0.0, 1.0))
    return _SHAPES[text]


def digit_problems(svg_text):
    """(number of number paths checked, problems)."""
    problems = []
    checked = 0
    for m in DIGIT_ID.finditer(svg_text):
        pid = m.group(1)
        text = next(g for g in m.groups()[1:5] if g is not None)
        drawn = _normalised([s for s in curves.parse_d(m.group(6)) if len(s) >= 2])
        checked += 1
        if drawn is None:
            problems.append(pid + " draws nothing")
            continue
        dist = _hausdorff(drawn, _shape(text))
        if dist > MAX_DIGIT_DIST:
            problems.append("%s does not draw %s (off by %.2f of its height)" % (pid, text, dist))
            continue
        # every number that differs from the named one in a single digit must fit worse
        rivals = {text[:i] + d + text[i + 1:] for i in range(len(text)) for d in "0123456789"}
        for other in sorted(rivals - {text}):
            if len(other) > 1 and other[0] == "0":
                continue
            if _hausdorff(drawn, _shape(other)) < dist:
                problems.append("%s reads closer to %s than to %s" % (pid, other, text))
                break
    return checked, problems


def group_only_svg(svg_text, gid):
    """The same document with only the group `gid` left (no background)."""
    head = re.match(r"(?s)^(.*?<svg[^>]*>)", svg_text).group(1)
    g = re.search(r'(?s)<g id="%s">.*?</g>' % re.escape(gid), svg_text)
    return head + (g.group(0) if g else "") + "</svg>"


def components(mask, min_px=1):
    """Number of 4-connected regions of True pixels with at least min_px pixels (row runs
    joined with a union-find)."""
    parent, size = [], []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    prev = []
    for row in np.asarray(mask, dtype=bool):
        d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
        cur = []
        j = 0
        for a, b in zip(starts.tolist(), ends.tolist()):
            lab = len(parent)
            parent.append(lab)
            size.append(b - a)
            while j < len(prev) and prev[j][1] <= a:
                j += 1
            k = j
            while k < len(prev) and prev[k][0] < b:
                ra, rb = find(lab), find(prev[k][2])
                if ra != rb:
                    parent[ra] = rb
                k += 1
            cur.append((a, b, lab))
        prev = cur
    total = {}
    for i, n in enumerate(size):
        r = find(i)
        total[r] = total.get(r, 0) + n
    return sum(1 for n in total.values() if n >= min_px)


def maze_image_problems(walls_rgba, line_rgba, openings):
    """Problems seen on renders (RGBA arrays on a transparent ground) of the walls alone and
    of the solution line alone (None when the design draws no line)."""
    problems = []
    wall = walls_rgba[..., 3] > 96
    free = walls_rgba[..., 3] < 32
    n_free = components(free, min_px=40)
    if n_free != 1:
        problems.append("open space falls into %d regions (closed-off cells)" % n_free)
    n_walls = components(wall, min_px=40)
    if n_walls != openings:
        problems.append("walls fall into %d pieces, %d openings" % (n_walls, openings))
    if line_rgba is not None:
        hit = int(((line_rgba[..., 3] > 96) & wall).sum())
        if hit:
            problems.append("solution line covers %d wall pixels" % hit)
    return problems
