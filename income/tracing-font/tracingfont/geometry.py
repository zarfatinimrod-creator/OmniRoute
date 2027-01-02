"""Small plane-geometry helpers for the stroke construction and the dot layout.

Coordinates are font units, y up. Angles are degrees, counter-clockwise positive.
"""
import math

ARC_STEP = 10.0  # degrees between sampled arc points


def arc(cx, cy, rx, a0, a1, ry=None, step=ARC_STEP):
    """Points on a circular (or, with ry, elliptic) arc from angle a0 to a1."""
    ry = rx if ry is None else ry
    n = max(2, int(math.ceil(abs(a1 - a0) / step)))
    out = []
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        out.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    return out


def dist(p, q):
    return math.hypot(q[0] - p[0], q[1] - p[1])


def unit(p, q):
    d = dist(p, q)
    return ((q[0] - p[0]) / d, (q[1] - p[1]) / d)


def rounded(points, radii):
    """Polyline through `points` whose interior vertex i gets a circular fillet of radius
    radii[i-1] (0 keeps the corner sharp). The fillet is tangent to both legs."""
    if len(radii) != len(points) - 2:
        raise ValueError("one radius per interior vertex")
    out = [tuple(points[0])]
    used = [0.0] * (len(points) - 1)  # leg length consumed at each leg's start by a fillet
    for i in range(1, len(points) - 1):
        r = radii[i - 1]
        p0, p1, p2 = points[i - 1], points[i], points[i + 1]
        if r == 0:
            out.append(tuple(p1))
            continue
        d1, d2 = unit(p0, p1), unit(p1, p2)
        cross = d1[0] * d2[1] - d1[1] * d2[0]
        dot = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))
        turn = math.acos(dot)
        t = r * math.tan(turn / 2)
        if t > dist(p0, p1) - used[i - 1] + 1e-6 or t > dist(p1, p2) + 1e-6:
            raise ValueError("fillet radius %s too large at vertex %s" % (r, i))
        used[i] = t
        a = (p1[0] - d1[0] * t, p1[1] - d1[1] * t)
        side = 1.0 if cross > 0 else -1.0  # left turn: centre on the left of d1
        c = (a[0] - d1[1] * r * side, a[1] + d1[0] * r * side)
        th0 = math.degrees(math.atan2(a[1] - c[1], a[0] - c[0]))
        th1 = th0 + side * math.degrees(turn)
        pts = arc(c[0], c[1], r, th0, th1)
        if dist(out[-1], pts[0]) < 1e-6:
            pts = pts[1:]
        out.extend(pts)
    last = tuple(points[-1])
    if dist(out[-1], last) > 1e-6:
        out.append(last)
    return out


def length(poly):
    return sum(dist(poly[i], poly[i + 1]) for i in range(len(poly) - 1))


def point_at(poly, s):
    """Point at arc length s along a polyline (clamped)."""
    if s <= 0:
        return tuple(poly[0])
    acc = 0.0
    for i in range(len(poly) - 1):
        seg = dist(poly[i], poly[i + 1])
        if acc + seg >= s and seg > 0:
            f = (s - acc) / seg
            return (poly[i][0] + f * (poly[i + 1][0] - poly[i][0]),
                    poly[i][1] + f * (poly[i + 1][1] - poly[i][1]))
        acc += seg
    return tuple(poly[-1])


def split_at_corners(poly, max_turn=35.0):
    """Split a polyline into runs at vertices that turn more than max_turn degrees, so a
    sharp corner always gets a dot. Sampled arcs turn ARC_STEP per vertex and stay whole."""
    runs, cur = [], [poly[0]]
    for i in range(1, len(poly) - 1):
        cur.append(poly[i])
        d1, d2 = unit(poly[i - 1], poly[i]), unit(poly[i], poly[i + 1])
        dot = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))
        if math.degrees(math.acos(dot)) > max_turn:
            runs.append(cur)
            cur = [poly[i]]
    cur.append(poly[-1])
    runs.append(cur)
    return runs


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
