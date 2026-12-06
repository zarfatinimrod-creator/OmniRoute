"""Dot-to-dot puzzles from an outline: where the dots go and where each number sits.

All work is in page points. The outline's exterior becomes one closed path of N dots,
numbered clockwise from the top; dot 1 carries a star and the last line returns to it.
Each number is placed outside its dot where there is room, never touching a dot, the
lines of the finished picture, the pre-drawn details or another number.
"""
import math

from shapely.geometry import LinearRing, LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, unary_union

INCH = 72.0
DOT_D = 6.5            # dot diameter, pt
NUM_SIZE = 14.0        # number size, pt
STAR_D = 13.0          # dot 1 is a star this wide, pt
MIN_GAP = 0.35 * INCH  # consecutive dots at least this far apart
CLEAR = 2.0            # clearance around dots, lines and numbers, pt
LABEL_W = 0.56 * NUM_SIZE * 2   # a two-digit number, pt
# any two dots that are not neighbours: room for both dots with their clearance and a
# two-digit number between them, so no number sits where it could belong to either
MIN_ANY = 2 * (DOT_D + CLEAR) + LABEL_W
LEVEL_DOTS = {1: (12, 20), 2: (21, 35), 3: (36, 50)}
# a number lies at least this much nearer its own dot than any other (box to dot centre),
# so a child cannot take it for the number of the dot next to it
OWN_MARGIN = 4.0
# What a page pre-draws inside the dots (detail_problems):
DETAIL_MIN = 3 * DOT_D   # a closed detail or hole narrower than this reads as a dot without a number
COPY_AREA = 0.5          # a ring round more than half of what the dots enclose copies the outline,
COPY_NEAR = 0.2 * INCH   # as does a ring that stays this close to the dots all the way round
# Pre-drawn lines stop this far inside the outline the dots sit on, so no dot (with its
# clearance) lands on a line: the radius of the biggest dot (the start star) + clearance +
# half a line + a margin.
DETAIL_INSET = max(DOT_D, STAR_D) / 2 + CLEAR + 2.0
END_NEAR = 0.5           # an end this close to the inset line is where the inset cut the line
TOUCH = 1.0              # an end this close to another line meets it
DRAW_SHARE = 0.5         # a page draws at least this share of the picture's lines inside the inset


def default_measure(text, size=NUM_SIZE):
    return 0.56 * size * len(text)


def dot_r(i):
    """Radius of dot i (0-based): dot 1 is the star."""
    return STAR_D / 2 if i == 0 else DOT_D / 2


def _ring(outline):
    if isinstance(outline, Polygon):
        ring = LinearRing(outline.exterior.coords)
    else:
        ring = LinearRing(outline)
    if ring.is_ccw:                       # clockwise, as a child draws round a picture
        ring = LinearRing(list(ring.coords)[::-1])
    return ring


def _turn(ring, d, step):
    """Turning angle (degrees) of the outline at distance d along it."""
    length = ring.length
    a = ring.interpolate((d - step) % length)
    b = ring.interpolate(d % length)
    c = ring.interpolate((d + step) % length)
    h1 = math.atan2(b.y - a.y, b.x - a.x)
    h2 = math.atan2(c.y - b.y, c.x - b.x)
    t = abs(math.degrees(h2 - h1)) % 360
    return min(t, 360 - t)


def _share(anchors, n, length, gap):
    """Distances of n dots: the anchors plus the rest shared out over the stretches
    between them so the widest step is as small as it can be. None when a stretch
    would get steps shorter than `gap`."""
    spans = [((anchors[(i + 1) % len(anchors)] - a) % length) or length
             for i, a in enumerate(anchors)]
    extra = [0] * len(anchors)
    for _ in range(n - len(anchors)):
        i = max(range(len(spans)), key=lambda k: (spans[k] / (extra[k] + 1), -k))
        extra[i] += 1
    out = []
    for a, span, k in zip(anchors, spans, extra):
        if span / (k + 1) < gap - 1e-6:
            return None
        out.extend((a + span * j / (k + 1)) % length for j in range(k + 1))
    return sorted(out)


def _too_close(ring, dists, min_gap, min_any):
    pts = [ring.interpolate(d) for d in dists]
    n = len(pts)
    for i in range(n):
        if pts[i].distance(pts[(i + 1) % n]) < min_gap:
            return True
        for j in range(i + 2, n):
            if (i, j) != (0, n - 1) and pts[i].distance(pts[j]) < min_any:
                return True
    return False


def choose(outline, n, min_gap=MIN_GAP, min_any=MIN_ANY):
    """N positions along the outline (distances along the ring): the sharpest corners
    first, then the other dots shared out over the stretches between corners, evenly
    spaced on each stretch. When the corners crowd the outline the weakest are dropped
    until the dots fit. Returns (ring, sorted distances)."""
    ring = _ring(outline)
    length = ring.length
    gap = min_gap * 1.04                  # a chord across a bend is shorter than the arc
    if n * gap > length:
        raise ValueError("outline too short for %d dots" % n)
    simple = LinearRing(ring.coords).simplify(length * 0.006)
    corners = []
    for x, y in list(simple.coords)[:-1]:
        d = ring.project(Point(x, y))
        corners.append((_turn(ring, d, min_gap * 0.5), d))
    corners.sort(reverse=True)
    anchors = []
    for turn, d in corners:
        if turn < 18 or len(anchors) >= n:
            continue
        if all(min(abs(d - e), length - abs(d - e)) >= gap for e in anchors):
            anchors.append(d)
    if not anchors:
        top = max(ring.coords, key=lambda p: (p[1], -p[0]))
        anchors = [ring.project(Point(top))]
    for m in range(len(anchors), 0, -1):
        dists = _share(sorted(anchors[:m]), n, length, gap)
        if dists is not None and not _too_close(ring, dists, min_gap, min_any):
            return ring, dists
    raise ValueError("no room for %d dots" % n)


def order_from_top(points):
    """Rotate the clockwise list so dot 1 is the topmost (leftmost on a tie)."""
    top = max(range(len(points)), key=lambda i: (round(points[i][1], 1), -points[i][0]))
    return points[top:] + points[:top]


def _label_box(cx, cy, w, h):
    return box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def place_labels(dots, obstacles, bounds, measure=default_measure, size=NUM_SIZE):
    """A box (x0, y0, x1, y1) for each number. `obstacles` is a shapely geometry the
    numbers must not touch (lines of the picture, details); dots are added here."""
    n = len(dots)
    height = size * 0.72                       # digits: cap height of the font
    dot_area = unary_union([Point(x, y).buffer(dot_r(i) + CLEAR)
                            for i, (x, y) in enumerate(dots)])
    blocked = unary_union([obstacles.buffer(CLEAR), dot_area])
    frame = box(*bounds)
    centre = Polygon(dots).centroid if n >= 3 else Point(dots[0])
    poly = Polygon(dots)
    points = [Point(d) for d in dots]
    placed = []
    taken = []
    for i, (x, y) in enumerate(dots):
        w = measure(str(i + 1), size)
        px, py = dots[i - 1]
        nx, ny = dots[(i + 1) % n]
        # outward direction: perpendicular to the neighbours, away from the inside
        tx, ty = nx - px, ny - py
        norm = math.hypot(tx, ty) or 1.0
        ox, oy = ty / norm, -tx / norm
        if poly.is_valid and poly.contains(Point(x + ox * 4, y + oy * 4)):
            ox, oy = -ox, -oy
        if not poly.is_valid:
            vx, vy = x - centre.x, y - centre.y
            vn = math.hypot(vx, vy) or 1.0
            ox, oy = vx / vn, vy / vn
        base = math.degrees(math.atan2(oy, ox))
        found = None
        for extra in (0.0, 3.0, 6.0, 10.0, 15.0, 21.0):
            for turn in (0, 20, -20, 40, -40, 60, -60, 85, -85, 110, -110, 140, -140, 180):
                a = math.radians(base + turn)
                # distance so the box clears the dot: half the box along that direction
                reach = (abs(math.cos(a)) * w / 2 + abs(math.sin(a)) * height / 2)
                d = dot_r(i) + CLEAR + 1.5 + reach + extra
                cx, cy = x + d * math.cos(a), y + d * math.sin(a)
                b = _label_box(cx, cy, w, height)
                if not frame.contains(b) or b.intersects(blocked):
                    continue
                if any(b.distance(t) < CLEAR for t in taken):
                    continue
                if nearest_other(b, points, i)[0] < b.distance(points[i]) + OWN_MARGIN:
                    continue
                found = b
                break
            if found is not None:
                break
        if found is None:
            raise ValueError("no room for number %d" % (i + 1))
        taken.append(found)
        placed.append(list(found.bounds))
    return placed


def nearest_other(b, points, i):
    """(distance, index) of the dot nearest to box b other than dot i."""
    return min((b.distance(p), j) for j, p in enumerate(points) if j != i)


def path_lines(dots):
    return LineString(list(dots) + [dots[0]])


def make(outline, details, n, bounds, measure=default_measure, size=NUM_SIZE):
    """A dot-to-dot puzzle with n dots on `outline` (page points). `details` is a
    shapely geometry of the pre-drawn lines inside. Returns a dict."""
    ring, dists = choose(outline, n)
    pts = [ring.interpolate(d) for d in dists]
    dots = order_from_top([(round(p.x, 2), round(p.y, 2)) for p in pts])
    obstacles = unary_union([path_lines(dots).buffer(1.0), details]) if details is not None \
        else path_lines(dots).buffer(1.0)
    labels = place_labels(dots, obstacles, bounds, measure, size)
    return {"n": n, "dots": [list(d) for d in dots], "labels": labels}


def _pieces(g):
    if g.is_empty:
        return []
    return list(g.geoms) if hasattr(g, "geoms") else [g]


def line_pieces(g):
    """The connected lines of a line geometry, joined where they meet end to end (a ring
    split at its first point comes back whole)."""
    flat = []
    for p in _pieces(g):
        if p.geom_type in ("LineString", "LinearRing"):
            flat.append(LineString(p.coords))
        elif hasattr(p, "geoms"):
            flat += line_pieces(p)
    if len(flat) > 1:
        flat = [LineString(q.coords) for q in _pieces(linemerge(MultiLineString(flat)))]
    return [q for q in flat if q.length > 0]


def rings_of(g):
    """The closed rings of a shape: a polygon's outlines, a line's closed pieces."""
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return [r for p in _pieces(g) for r in [p.exterior, *p.interiors]]
    return [p for p in _pieces(g) if p.geom_type in ("LineString", "LinearRing")
            and p.is_closed and len(p.coords) > 3]


def is_closed(g):
    """True for a polygon, or a line made only of closed rings (a seam round a pillow)."""
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return True
    pieces = _pieces(g)
    return bool(pieces) and len(rings_of(g)) == len(pieces)


def line_ends(g):
    """The free ends of a line's open pieces."""
    return [c for p in _pieces(g) if p.geom_type == "LineString" and not p.is_closed
            for c in (p.coords[0], p.coords[-1])]


def across(ring):
    """Width of a ring at its narrowest: the short side of its smallest rotated box."""
    r = Polygon(ring.coords).minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return 0.0
    a, b, c = list(r.exterior.coords)[:3]
    return min(math.dist(a, b), math.dist(b, c))


def copies_outline(ring, outline):
    """True for a ring that repeats the outline the dots trace: it encloses more than
    COPY_AREA of it, or stays within COPY_NEAR of the dots all the way round (measured
    every 2 pt along the ring, so a rectangle with its corners near the dots and its long
    sides far from them is not a copy)."""
    path = Polygon(outline.exterior)
    if Polygon(ring.coords).area > COPY_AREA * path.area:
        return True
    dense = LineString(ring.coords).segmentize(2.0)
    return max(path.exterior.distance(Point(p)) for p in dense.coords) < COPY_NEAR


def small_or_copy(ring, outline):
    """The reason a closed ring is never pre-drawn, or None."""
    if across(ring) < DETAIL_MIN - 0.01:
        return "is only %.1f pt across: it reads as a dot" % across(ring)
    if copies_outline(ring, outline):
        return "copies the outline the dots draw"
    return None


def inset_area(outline):
    """Where a page may pre-draw lines: the outline's exterior less DETAIL_INSET (the dots sit
    on the exterior), less each hole of the outline as it is. A hole has no dots and is drawn
    as a line, so a line of the picture runs on to it (a basket rim under its handle)."""
    g = Polygon(outline.exterior).buffer(-DETAIL_INSET)
    for ring in outline.interiors:
        g = g.difference(Polygon(ring))
    return g


def cut_rim(outline):
    """The line where the inset cuts a line of the picture: the exterior's inset line only (an
    end on a hole of the outline meets the hole's line, it is not cut)."""
    return Polygon(outline.exterior).buffer(-DETAIL_INSET).boundary


def hole_gaps(ends, outline):
    """(end, gap) for each line end that stops short of a hole of the outline: further than
    TOUCH from the hole's line and within DETAIL_INSET + 0.5 of it, the gap the old inset
    round the holes left (a basket rim breaking into two dashes beside its handle)."""
    holes = [LineString(r.coords) for r in outline.interiors]
    out = []
    for e in ends:
        for h in holes:
            gap = h.distance(Point(e))
            if TOUCH < gap <= DETAIL_INSET + 0.5:
                out.append((e, gap))
    return out


def reaches_outline(line, end, inside, edges):
    """True when `line`, past the inset at `end`, runs on to `edges` (the outline the dots
    trace, and the picture's own outline) or ends in the dots' clearance without coming
    back: the inset cut only a line's run to the outline, such as a band across the
    picture. A small ring near the dots (a jewel) cut by the inset comes back inside, and
    its piece would read as a stray arc."""
    rim = inside.boundary
    for q in line_pieces(line.difference(inside)):
        if q.distance(Point(end)) > END_NEAR + 0.01:
            continue
        if q.distance(edges) <= TOUCH:
            return True
        back = [e for e in line_ends(q) if rim.distance(Point(e)) <= END_NEAR + 0.01]
        if q.is_ring or len(back) > 1:
            return False
        return True
    return False


def rim_free(end, rim):
    """True for an end that the inset did not cut (it lies off the inset line)."""
    return rim.distance(Point(end)) > END_NEAR + 0.01


def detail_problems(drawn, outline, edges=None):
    """Faults of what a dot-to-dot pre-draws. `drawn` lists every part of the picture in
    painting order as (whole, answer, painted, kind): its whole shape in page points, the
    line the answer picture shows of it (its edge less every shape painted after it), the
    lines the page paints of it, and its kind ("outline", "detail", or "outside" for a part
    drawn outside the outline, such as a balloon's string). `edges` is the outline the
    dots trace with the picture's own outline (default: the outline's boundary).

    The page pre-draws exactly the answer picture's lines that lie inside the inset
    (inset_area: the outline's exterior less DETAIL_INSET, less the holes as they are), so
    the joined dots show the answer picture:
    - every painted line lies on the answer picture and inside the inset;
    - no painted line stops short of a hole of the outline (hole_gaps): a hole has no dots,
      so its lines run on to it;
    - a painted ring is at least DETAIL_MIN across and does not copy the outline, and no
      piece of a closed detail with such a ring is painted (a chocolate chip, a seam);
    - a piece cut by the inset runs on to the outline past the cut, and a piece cut at
      both ends is at least DETAIL_MIN long unless another painted line ends on it;
    - an end inside the inset that meets another line of the picture meets a painted line
      (no line ends at a part the page leaves out), and an end that meets nothing belongs
      to a line painted whole (no loose piece of a line);
    - the page paints at least DRAW_SHARE of the picture's lines inside the inset;
    - an outside part is painted whole, less what the picture hides of it;
    - every hole of the outline is at least DETAIL_MIN across.
    On the build before this rule it found the empty bowl (0% of its lines), the lamb
    without the line of its head (8%), the crown without its band (41%), and the gift
    basket's fold lines ending at the rim the page leaves out."""
    faults = []
    inside = inset_area(outline)
    rim = cut_rim(outline)
    edges = outline.boundary if edges is None else edges
    painted_all = [line_pieces(p) for _, _, p, _ in drawn]
    ends_all = [[e for q in ps for e in line_ends(q) if rim_free(e, rim)] for ps in painted_all]
    free_ends_of_others = [[e for j, es in enumerate(ends_all) if j != k for e in es]
                           for k in range(len(drawn))]
    total = shown = 0.0
    for k, (whole, answer, painted, kind) in enumerate(drawn):
        tag = "detail %d" % (k + 1)
        mine = painted_all[k]
        if kind != "outline" and is_closed(whole):
            reasons = {r for r in (small_or_copy(g, outline) for g in rings_of(whole)) if r}
            if reasons:
                if mine:
                    faults += ["%s %s" % (tag, r) for r in sorted(reasons)]
                continue
        if kind == "outside":
            if painted.symmetric_difference(answer).length > 0.5:
                faults.append("%s is painted in part" % tag)
            continue
        for c in line_pieces(answer):
            if c.is_ring and inside.buffer(0.01).contains(c) and small_or_copy(c, outline):
                continue
            total += c.intersection(inside).length
        if not mine:
            continue
        shown += painted.length
        if painted.difference(answer.buffer(0.5)).length > 0.5:
            faults.append("%s draws a line the picture does not have" % tag)
        if painted.difference(inside.buffer(0.5)).length > 0.5:
            faults.append("%s reaches into the dots' clearance" % tag)
        others = unary_union([q for j, ps in enumerate(painted_all) if j != k for q in ps]
                             + [LineString(r.coords) for r in outline.interiors])
        lines_of_others = unary_union([a for j, (_, a, _, _) in enumerate(drawn) if j != k])
        comps = line_pieces(answer)
        for piece in mine:
            if piece.is_ring:
                why = small_or_copy(piece, outline)
                if why:
                    faults.append("%s %s" % (tag, why))
                continue
            own = min(comps, key=lambda c: c.distance(piece.interpolate(0.5, normalized=True)))
            cut = [e for e in line_ends(piece) if rim.distance(Point(e)) <= END_NEAR + 0.01]
            free = [e for e in line_ends(piece) if e not in cut]
            for e in cut:
                if not reaches_outline(own, e, inside, edges):
                    faults.append("%s is a piece of a line cut by the dots' clearance" % tag)
            for e, gap in hole_gaps(line_ends(piece), outline):
                faults.append("%s stops %.1f pt short of a hole of the outline at (%.0f, %.0f)" % (
                    tag, gap, e[0], e[1]))
            if cut and piece.length < DETAIL_MIN - 0.01 and not any(
                    piece.distance(Point(e)) <= TOUCH for e in free_ends_of_others[k]):
                faults.append("%s is a %s only %.1f pt long" % (
                    tag, "stripe" if len(cut) == 2 else "stub", piece.length))
            for e in free:
                pt = Point(e)
                if not others.is_empty and others.distance(pt) <= TOUCH:
                    continue
                if not lines_of_others.is_empty and lines_of_others.distance(pt) <= TOUCH:
                    faults.append("%s ends at a part the page does not draw" % tag)
                elif abs(own.length - piece.length) > 0.5:
                    faults.append("%s is a loose piece of a line" % tag)
    if total > 0 and shown < DRAW_SHARE * total - 0.5:
        faults.append("the page draws only %.0f%% of the picture's lines inside the dots" % (
            100 * shown / total))
    for i, ring in enumerate(outline.interiors):
        if across(ring) < DETAIL_MIN - 0.01:
            faults.append("hole %d of the outline is only %.1f pt across: it reads as a dot" % (
                i + 1, across(ring)))
    return faults


def problems(puzzle, details=None, bounds=None, level=None, drawn=None, outline=None,
             edges=None):
    """Faults of a stored dot-to-dot; empty when every rule holds. With `drawn` and
    `outline` it also checks what the page pre-draws (detail_problems)."""
    faults = []
    if drawn is not None:
        faults += detail_problems(drawn, outline, edges)
    dots = [tuple(d) for d in puzzle["dots"]]
    labels = puzzle["labels"]
    n = len(dots)
    if n != puzzle["n"] or len(labels) != n:
        faults.append("dot or number count differs")
    if level is not None:
        lo, hi = LEVEL_DOTS[level]
        if not lo <= n <= hi:
            faults.append("%d dots outside level %d range %d-%d" % (n, level, lo, hi))
    for i in range(n):
        a, b = dots[i], dots[(i + 1) % n]
        if math.dist(a, b) < MIN_GAP - 0.01:
            faults.append("dots %d and %d only %.1f pt apart" % (i + 1, (i + 1) % n + 1,
                                                                   math.dist(a, b)))
    for i in range(n):
        for j in range(i + 2, n):
            if (i, j) == (0, n - 1):
                continue
            if math.dist(dots[i], dots[j]) < MIN_ANY - 0.01:
                faults.append("dots %d and %d too close" % (i + 1, j + 1))
    lines = path_lines(dots)
    boxes = [box(*b) for b in labels]
    # each dot with its clearance (the star of dot 1 is wider than a dot)
    dot_shapes = [Point(d).buffer(dot_r(i) + CLEAR - 0.05) for i, d in enumerate(dots)]
    if details is not None:
        for i, ds in enumerate(dot_shapes):
            if ds.intersects(details):
                faults.append("dot %d sits on the drawing" % (i + 1))
    points = [Point(d) for d in dots]
    for i, b in enumerate(boxes):
        if b.intersects(lines):
            faults.append("number %d touches a line" % (i + 1))
        if n > 1:
            near, j = nearest_other(b, points, i)
            if near < b.distance(points[i]) + OWN_MARGIN - 0.01:
                faults.append("number %d is nearly as close to dot %d" % (i + 1, j + 1))
        for j, ds in enumerate(dot_shapes):
            if b.intersects(ds):
                faults.append("number %d touches dot %d" % (i + 1, j + 1))
        for j in range(i + 1, len(boxes)):
            if b.intersects(boxes[j]):
                faults.append("numbers %d and %d overlap" % (i + 1, j + 1))
        if details is not None and b.intersects(details):
            faults.append("number %d touches the drawing" % (i + 1))
        if bounds is not None and not box(*bounds).contains(b):
            faults.append("number %d outside the frame" % (i + 1))
    return faults
