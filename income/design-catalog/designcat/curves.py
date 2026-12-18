"""Smooth outlines as cubic Bezier segments.

The geometry code works with dense polylines (shapely needs them). Written as they are,
a circle of radius 1000 costs 720 anchors and a file costs a hundred thousand. Before a
path is written, every run of short segments between corners is replaced by the fewest
cubic Bezier segments that pass within `tol` of every vertex (least-squares fit with
Newton reparametrisation, split at the worst point when the fit is not close enough).
Corners (a turn sharper than `corner_deg`) and long straight segments stay as they are,
so cut edges, polygon corners and grid lines keep their exact shape.

With `bounds` (the artboard), a vertex on the artboard edge always ends a run, and a fitted
segment is kept only when its four control points lie inside the artboard (a Bezier stays
inside the convex hull of its control points); otherwise it is split, down to straight
segments between the original vertices. Geometry cut at the artboard edge then never bulges
past it.
"""
import math

import numpy as np

TOL = 0.3
CORNER_DEG = 35.0
LONG_SEG = 40.0


def _bez(c, t):
    mt = 1.0 - t
    return ((mt ** 3)[:, None] * c[0] + (3 * mt * mt * t)[:, None] * c[1]
            + (3 * mt * t * t)[:, None] * c[2] + (t ** 3)[:, None] * c[3])


def _bez1(c, t):
    mt = 1.0 - t
    return ((3 * mt * mt)[:, None] * (c[1] - c[0]) + (6 * mt * t)[:, None] * (c[2] - c[1])
            + (3 * t * t)[:, None] * (c[3] - c[2]))


def _bez2(c, t):
    return (6 * (1.0 - t))[:, None] * (c[2] - 2 * c[1] + c[0]) + (6 * t)[:, None] * (c[3] - 2 * c[2] + c[1])


def _unit(v):
    n = math.hypot(v[0], v[1])
    if n < 1e-12:
        return np.array([1.0, 0.0])
    return np.array([v[0] / n, v[1] / n])


def _chord_u(p):
    d = np.hypot(*np.diff(p, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(d)])
    return u / u[-1] if u[-1] > 0 else np.linspace(0, 1, len(p))


def _generate(p, u, t1, t2):
    p0, p3 = p[0], p[-1]
    mt = 1.0 - u
    b0, b1, b2, b3 = mt ** 3, 3 * mt * mt * u, 3 * mt * u * u, u ** 3
    a1 = b1[:, None] * t1
    a2 = b2[:, None] * t2
    c00, c01, c11 = (a1 * a1).sum(), (a1 * a2).sum(), (a2 * a2).sum()
    rest = p - ((b0 + b1)[:, None] * p0 + (b2 + b3)[:, None] * p3)
    x0, x1 = (a1 * rest).sum(), (a2 * rest).sum()
    det = c00 * c11 - c01 * c01
    seg = math.hypot(*(p3 - p0))
    al1 = al2 = 0.0
    if abs(det) > 1e-12:
        al1 = (x0 * c11 - x1 * c01) / det
        al2 = (c00 * x1 - c01 * x0) / det
    if al1 < 1e-6 * seg or al2 < 1e-6 * seg or al1 > 2 * seg or al2 > 2 * seg:
        al1 = al2 = seg / 3.0
    return np.array([p0, p0 + t1 * al1, p3 + t2 * al2, p3])


def _error(p, c, u):
    d = np.hypot(*(_bez(c, u) - p).T)
    i = int(np.argmax(d))
    return d[i], i


def _reparam(p, c, u):
    q = _bez(c, u) - p
    d1, d2 = _bez1(c, u), _bez2(c, u)
    num = (q * d1).sum(1)
    den = (d1 * d1).sum(1) + (q * d2).sum(1)
    safe = np.where(np.abs(den) > 1e-12, den, 1.0)
    nu = np.where(np.abs(den) > 1e-12, u - num / safe, u)
    return np.clip(nu, 0.0, 1.0)


def _inside(c, bounds):
    if bounds is None:
        return True
    x0, y0, x1, y1 = bounds
    e = 1e-7
    return bool((c[:, 0] >= x0 - e).all() and (c[:, 0] <= x1 + e).all()
                and (c[:, 1] >= y0 - e).all() and (c[:, 1] <= y1 + e).all())


def _fit(p, t1, t2, tol, out, bounds=None):
    """Appends ("C", controls) or ("L", end point) items to out."""
    n = len(p)
    if n == 2:
        d = math.hypot(*(p[1] - p[0])) / 3.0
        c = np.array([p[0], p[0] + t1 * d, p[1] + t2 * d, p[1]])
        out.append(("C", c) if _inside(c, bounds) else ("L", p[1]))
        return
    u = _chord_u(p)
    c = _generate(p, u, t1, t2)
    err, split = _error(p, c, u)
    if err <= tol and _inside(c, bounds):
        out.append(("C", c))
        return
    if err <= 4 * tol:
        for _ in range(4):
            u2 = _reparam(p, c, u)
            c2 = _generate(p, u2, t1, t2)
            e2, s2 = _error(p, c2, u2)
            if e2 <= tol and _inside(c2, bounds):
                out.append(("C", c2))
                return
            if e2 < err:
                c, u, err, split = c2, u2, e2, s2
    split = min(max(split, 1), n - 2)
    tc = _unit(p[split - 1] - p[split + 1])
    _fit(p[: split + 1], t1, tc, tol, out, bounds)
    _fit(p[split:], -tc, t2, tol, out, bounds)


def _segs(out):
    return [("C", tuple(c[1]), tuple(c[2]), tuple(c[3])) if k == "C" else ("L", tuple(c)) for k, c in out]


def _dedupe(points, closed):
    pts = [(float(x), float(y)) for x, y in points]
    out = []
    for q in pts:
        if not out or abs(q[0] - out[-1][0]) > 0.004 or abs(q[1] - out[-1][1]) > 0.004:
            out.append(q)
    if closed and len(out) > 1 and abs(out[0][0] - out[-1][0]) <= 0.004 and abs(out[0][1] - out[-1][1]) <= 0.004:
        out.pop()
    return out


def _turn(a, b, c):
    """Turning angle in degrees at b."""
    v1 = (b[0] - a[0], b[1] - a[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 < 1e-12 or n2 < 1e-12:
        return 0.0
    cosv = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return math.degrees(math.acos(cosv))


def fit(points, closed=False, tol=TOL, corner_deg=CORNER_DEG, long_seg=LONG_SEG, bounds=None):
    """The start point and a list of segments ("L", p) or ("C", c1, c2, p) that draw the
    polyline (closed: back to the start, the closing segment included). bounds: optional
    (x0, y0, x1, y1) the drawing must not leave."""
    pts = _dedupe(points, closed)
    n = len(pts)
    if n < 2:
        return (pts[0] if pts else (0.0, 0.0)), []
    if closed and n < 3:
        closed = False
    nseg = n if closed else n - 1
    seg_len = [math.dist(pts[i], pts[(i + 1) % n]) for i in range(nseg)]
    long_ = [L > long_seg for L in seg_len]
    # a vertex breaks the smooth runs when it is a corner or touches a long segment
    brk = [False] * n
    corner = [False] * n
    for i in range(n):
        if not closed and i in (0, n - 1):
            brk[i] = corner[i] = True
            continue
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        if _turn(a, b, c) > corner_deg:
            corner[i] = brk[i] = True
        if long_[(i - 1) % nseg] or long_[i % nseg]:
            brk[i] = True
    if bounds is not None:
        x0, y0, x1, y1 = bounds
        for i, (x, y) in enumerate(pts):
            if min(abs(x - x0), abs(x - x1), abs(y - y0), abs(y - y1)) <= 0.005:
                brk[i] = True
    arr = np.asarray(pts, dtype=float)
    segs = []
    if closed and not any(brk):
        ring = np.vstack([arr, arr[:1]])
        t1 = _unit(arr[1] - arr[-1])
        out = []
        _fit(ring, t1, -t1, tol, out, bounds)
        return pts[0], _segs(out)
    start = 0
    if closed:
        start = next(i for i in range(n) if brk[i])
    order = [(start + k) % n for k in range(n)] + ([start] if closed else [])
    k = 0
    last = len(order) - 1
    while k < last:
        i = order[k]
        si = i if closed else k
        if long_[si % nseg]:
            segs.append(("L", pts[order[k + 1]]))
            k += 1
            continue
        # a run of short segments up to the next break vertex
        j = k + 1
        while j < last and not brk[order[j]]:
            j += 1
        idx = order[k : j + 1]
        run = arr[idx]
        if len(run) == 2:
            segs.append(("L", pts[idx[-1]]))
            k = j
            continue
        a, b = idx[0], idx[-1]
        if not corner[a] and long_[(a - 1) % nseg] and (closed or a > 0):
            t1 = _unit(arr[a] - arr[(a - 1) % n])
        else:
            t1 = _unit(run[1] - run[0])
        if not corner[b] and long_[b % nseg] and (closed or b < n - 1):
            t2 = _unit(arr[b] - arr[(b + 1) % n])
        else:
            t2 = _unit(run[-2] - run[-1])
        out = []
        _fit(run, t1, t2, tol, out, bounds)
        segs += _segs(out)
        k = j
    return pts[start], segs


def anchors(d):
    """Number of anchor points in SVG path data (M, L, C and A commands, with repeats)."""
    import re

    count = 0
    for cmd, args in re.findall(r"([MLCAHVQSTmlcahvqst])([^MLCAHVQSTZmlcahvqstz]*)", d):
        nums = len(re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", args))
        per = {"M": 2, "L": 2, "C": 6, "A": 7, "H": 1, "V": 1, "Q": 4, "S": 4, "T": 2}[cmd.upper()]
        count += max(1, nums // per)
    return count


def parse_d(d):
    """Subpaths of absolute M/L/C/Z path data as dense point lists (curves sampled)."""
    import re

    toks = re.findall(r"[MLCZ]|-?\d*\.?\d+(?:e-?\d+)?", d)
    subs, cur, i, cmd = [], None, 0, None
    while i < len(toks):
        t = toks[i]
        if t in "MLCZ":
            cmd = t
            i += 1
            if cmd == "Z":
                if cur:
                    cur.append(cur[0])
                continue
            continue
        if cmd == "M":
            cur = [(float(toks[i]), float(toks[i + 1]))]
            subs.append(cur)
            i += 2
            cmd = "L"
        elif cmd == "L":
            cur.append((float(toks[i]), float(toks[i + 1])))
            i += 2
        elif cmd == "C":
            p0 = np.array(cur[-1])
            c1 = np.array([float(toks[i]), float(toks[i + 1])])
            c2 = np.array([float(toks[i + 2]), float(toks[i + 3])])
            p3 = np.array([float(toks[i + 4]), float(toks[i + 5])])
            t = np.linspace(0, 1, 9)[1:]
            cur += [tuple(q) for q in _bez(np.array([p0, c1, c2, p3]), t)]
            i += 6
        else:
            raise ValueError("unsupported path command %r" % cmd)
    return subs
