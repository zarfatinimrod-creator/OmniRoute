"""Everything a book holds, decided from the seed: the puzzles and the page order.

Each part draws from its own random stream (seed + book + part), so changing one part
never reshuffles another. Coordinates are local to the safe area (see layout.py).
"""
import random

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from . import dots as dotsmod
from . import hidden, library, maze, words
from .layout import PIC, PIC_GAP, SAFE_W, SMALL_SIZE, content_box
from .layout import width as text_width
from .shapes import fit_transform, transform_geom

INCH = 72.0
MIN_CORRIDOR = {1: 1.0 * INCH, 2: 0.7 * INCH, 3: 0.5 * INCH}
GRIDS = {  # shape: {level: grid}
    "rect": {1: (5, 6), 2: (7, 9), 3: (10, 13)},
    "circle": {1: 6, 2: 8, 3: 11},
    "triangle": {1: (7, 6), 2: (9, 8), 3: (13, 11)},
    "party": {1: (7, 5), 2: (9, 6), 3: (13, 8)},
}
HIDDEN_LEVELS = [1, 1, 1, 2, 2, 2, 3, 3]
CLOSINGS = (0.0, 8.0, 13.0, 18.0, 24.0, 30.0, 36.0)  # pt


def stream(seed, slug, part):
    return random.Random("%s:%s:%s" % (seed, slug, part))


# ------------------------------------------------------------------ mazes


def mask_for(shape, level):
    g = GRIDS[shape][level]
    if shape == "rect":
        return maze.rect_mask(*g)
    if shape == "circle":
        return maze.circle_mask(g)
    if shape == "triangle":
        return maze.triangle_mask(*g)
    return maze.party_mask(*g)


def maze_geometry(m, level, instruction):
    """Cell size and the top-left corner of the maze, local coordinates."""
    cols = max(c for _, c in m["cells"]) + 1
    rows = max(r for r, _ in m["cells"]) + 1
    x0, y0, x1, y1 = content_box(instruction)
    sides = {m["start_side"], m["finish_side"]}
    room = PIC + PIC_GAP + 4
    avail_w = (x1 - x0) - (2 * room if sides & {"left", "right"} else 8)
    avail_h = (y1 - y0) - (2 * room if sides & {"top", "bottom"} else 30)
    cell = min(avail_w / cols, avail_h / rows, MIN_CORRIDOR[level] * 1.35)
    if cell < MIN_CORRIDOR[level] - 0.01:
        raise ValueError("maze %dx%d does not fit at level %d (cell %.1f pt)" % (cols, rows,
                                                                                  level, cell))
    left = x0 + ((x1 - x0) - cols * cell) / 2
    top = (y0 + y1) / 2 + rows * cell / 2
    return {"cell": round(cell, 3), "left": round(left, 3), "top": round(top, 3),
            "cols": cols, "rows": rows}


def make_mazes(book, rng):
    out = []
    for i, kind in enumerate(book["mazes"]):
        spec = book["maze_kinds"][kind]
        level = 1 + i * 3 // len(book["mazes"])
        cells = mask_for(spec["shape"], level)
        m = maze.make(cells, rng, spec["start_side"], spec["finish_side"])
        m.update({"number": i + 1, "kind": kind, "level": level, "shape": spec["shape"],
                  "start_pic": spec["start"], "finish_pic": spec["finish"],
                  "instruction": spec["instruction"], "strip": spec.get("strip")})
        m["geom"] = maze_geometry(m, level, spec["instruction"])
        out.append(m)
    return out


# ------------------------------------------------------------------ dot-to-dot


def outline_of(drawing):
    shapes = [p.geom for p in drawing if p.tag == "o" and not p.is_line]
    g = unary_union(shapes).buffer(0)
    if g.geom_type != "Polygon":
        g = g.buffer(1.0).buffer(-1.0)
    if g.geom_type != "Polygon":
        raise ValueError("outline is not one shape")
    return g


def page_outline(drawing, transform, close=0.0):
    """The outline a dot-to-dot traces, in page points: the drawing's outline closed by
    `close` pt (make_dot). Its holes are the drawing's own holes (a mask's eyes), less any
    too small to read as anything but a dot without a number (the gap between the
    scepter's orb and its tip). A hole the closing makes (between a crown's points, where
    it joins the balls on their tips) is empty picture, not a hole: it is filled, and the
    picture's lines inside it are pre-drawn like any other (dot_detail_parts)."""
    raw = transform_geom(outline_of(drawing), *transform)
    g = raw.buffer(close).buffer(-close) if close else raw
    own = unary_union([Polygon(r) for r in raw.interiors]) if raw.interiors else Polygon()
    return Polygon(g.exterior, [r for r in g.interiors
                                if dotsmod.across(r) >= dotsmod.DETAIL_MIN and
                                Polygon(r).intersection(own).area > 0.5 * Polygon(r).area])


def dot_frame(instruction, strip=True):
    x0, y0, x1, y1 = content_box(instruction, strip)
    return (x0 + 4, y0 + 4, x1 - 4, y1 - 4)


def is_outline(part, transform, outline_page):
    """True for a part that makes the dot-to-dot outline. A part tagged "o" that lies
    wholly inside the outline (a food on the seder plate) is a pre-drawn detail."""
    if part.tag != "o":
        return False
    g = transform_geom(part.geom, *transform)
    return not outline_page.buffer(-1.0).contains(g)


def answer_lines(drawing, transform):
    """Per part, in page points, the line the answer picture shows of it: its edge less
    every shape painted after it (shapes.paint fills each shape white, then outlines it)."""
    s, ox, oy = transform
    out = [None] * len(drawing)
    later = None
    for i in range(len(drawing) - 1, -1, -1):
        part = drawing[i]
        g = transform_geom(part.geom, s, ox, oy)
        edge = g if part.is_line else g.boundary
        out[i] = edge.difference(later) if later is not None else edge
        if not part.is_line:
            later = g if later is None else unary_union([later, g])
    return out


def outline_edges(drawing, transform, outline_page):
    """Where a line cut by the inset must run on to (dotsmod.reaches_outline): the outline
    the dots trace and the picture's own outline."""
    raw = transform_geom(outline_of(drawing), *transform)
    return unary_union([outline_page.boundary, raw.boundary])


def part_kind(part, transform, outline_page):
    if part.tag == "x":
        return "outside"
    return "outline" if is_outline(part, transform, outline_page) else "detail"


def _skipped(kind, g, outline_page):
    """True for a closed detail the page never draws: one with a ring under DETAIL_MIN
    across (a chocolate chip) or copying the outline (a seam round a pillow)."""
    return kind != "outline" and dotsmod.is_closed(g) and any(
        dotsmod.small_or_copy(r, outline_page) for r in dotsmod.rings_of(g))


def _candidates(i, answer, inside, outline_page, edges):
    """The pieces of part i's answer line a page may draw: a line inside the inset whole;
    a ring inside the inset unless it reads as a dot or copies the outline; and a line the
    inset cuts as the pieces inside it whose cut ends run on to the outline (a band across
    the picture). A piece cut at both ends under DETAIL_MIN long is marked "short": it is
    drawn only where another line drawn ends on it (dot_detail_parts)."""
    out = []
    rim = dotsmod.cut_rim(outline_page)
    for c in dotsmod.line_pieces(answer):
        if inside.buffer(0.01).contains(c):
            if c.is_ring and dotsmod.small_or_copy(c, outline_page):
                continue
            out.append({"i": i, "geom": c, "whole": True, "short": False,
                        "free": [] if c.is_ring else dotsmod.line_ends(c)})
            continue
        for q in dotsmod.line_pieces(c.intersection(inside)):
            if q.is_ring:
                continue
            ends = dotsmod.line_ends(q)
            cut = [e for e in ends if rim.distance(Point(e)) <= dotsmod.END_NEAR]
            if not all(dotsmod.reaches_outline(c, e, inside, edges) for e in cut):
                continue
            out.append({"i": i, "geom": q, "whole": False,
                        "free": [e for e in ends if e not in cut],
                        "short": bool(cut) and q.length < dotsmod.DETAIL_MIN})
    return out


def dot_detail_parts(drawing, transform, outline_page):
    """What a dot-to-dot pre-draws: exactly the answer picture's lines inside the inset
    (dotsmod.inset_area: the outline's exterior less DETAIL_INSET, less the outline's holes
    with no inset, since a hole has no dots and its line is drawn), so the joined dots show
    the answer picture. One entry
    per part, in painting order: the part, its kind (part_kind), its whole shape, its
    answer line (answer_lines) and the lines painted of it, in page points.
    - a part drawn outside the outline (tag "x", a balloon's string) is painted as the
      answer picture shows it;
    - a closed detail with a ring under dotsmod.DETAIL_MIN across or copying the outline
      is never painted (the dots draw the outline; a chip reads as a dot);
    - of every other part, outline parts included (a crown's band, the line of a lamb's
      head), the pieces of its answer line inside the inset (_candidates);
    - then, until nothing changes, a piece is dropped when an end inside the inset meets a
      line of the picture the page does not paint there (a fold line ending at a rim the
      page leaves out), or meets nothing while the piece is not its whole line (a stem cut
      by the inset), and a short piece (_candidates) is dropped when no line drawn ends
      on it.
    dotsmod.detail_problems checks the result."""
    s, ox, oy = transform
    inside = dotsmod.inset_area(outline_page)
    answers = answer_lines(drawing, transform)
    edges = outline_edges(drawing, transform, outline_page)
    parts = []
    pieces = []
    for i, part in enumerate(drawing):
        g = transform_geom(part.geom, s, ox, oy)
        kind = part_kind(part, transform, outline_page)
        parts.append({"part": part, "kind": kind, "whole": g, "answer": answers[i],
                      "outside": kind == "outside"})
        if _skipped(kind, g, outline_page):
            continue
        if kind == "outside":
            pieces += [{"i": i, "geom": q, "whole": True, "free": [], "short": False}
                       for q in dotsmod.line_pieces(answers[i])]
            continue
        pieces += _candidates(i, answers[i], inside, outline_page, edges)
    holes = [LineString(r.coords) for r in outline_page.interiors]
    changed = True
    while changed:
        changed = False
        for p in list(pieces):
            if p["short"] and not any(
                    p["geom"].distance(Point(e)) <= dotsmod.TOUCH
                    for q in pieces if q["i"] != p["i"] for e in q["free"]):
                pieces.remove(p)
                changed = True
                continue
            others = unary_union([q["geom"] for q in pieces if q["i"] != p["i"]] + holes)
            lines = unary_union([a for j, a in enumerate(answers) if j != p["i"]])
            for e in p["free"]:
                pt = Point(e)
                if not others.is_empty and others.distance(pt) <= dotsmod.TOUCH:
                    continue
                if (not lines.is_empty and lines.distance(pt) <= dotsmod.TOUCH) \
                        or not p["whole"]:
                    pieces.remove(p)
                    changed = True
                    break
    for k, d in enumerate(parts):
        mine = [p["geom"] for p in pieces if p["i"] == k]
        d["painted"] = unary_union(mine) if mine else LineString()
        d["rings"] = [Polygon(q.coords) for q in mine if q.is_ring]
    return parts


def drawn_details(kept):
    """dot_detail_parts in the form dotsmod.detail_problems reads."""
    return [(d["whole"], d["answer"], d["painted"], d["kind"]) for d in kept]


def page_lines(drawing, transform, outline_page):
    """What a dot-to-dot page draws besides its dots and numbers, as (line, weight) in page
    points, weight 1 being the thinnest line printed: the lines each part paints
    (dot_detail_parts) in the part's weight, then the holes of the outline in weight 1 (a
    hole has no dots, so its line is drawn)."""
    kept = dot_detail_parts(drawing, transform, outline_page)
    out = [(d["painted"], d["part"].lw) for d in kept if not d["painted"].is_empty]
    return out + [(LineString(r.coords), 1.0) for r in outline_page.interiors]


def answer_key(dp):
    """The picture the answer key shows for dot-to-dot `dp`, as (line, weight) in page
    points: exactly what the page gives when every dot is joined. That is the path the child
    draws, straight from each dot to the next and from the last back to the star, in the
    weight the page draws its holes, then every line the page draws (page_lines: the
    pre-drawn details and the holes of the outline, page_outline with the closing the puzzle
    used) in the page's weight. Not the smooth outline the dots were placed on: where it
    curves or turns between two dots (a scroll's ribbon tails, a scepter's star, a book's
    corner) the child draws a straight line, so the key does too. Lines only: the page fills
    nothing, so neither does the key."""
    drawing = library.get(dp["art"])
    outline = page_outline(drawing, dp["transform"], dp.get("close", 0.0))
    path = [tuple(p) for p in dp["dots"]]
    return [(LineString(path + path[:1]), 1.0)] + page_lines(drawing, dp["transform"], outline)


def dot_detail_geometry(kept, outline_page, lw=2.0):
    """What a number must not touch, besides the dots and lines: the pre-drawn lines
    (dot_detail_parts), the inside of a ring drawn whole, a shape drawn outside the outline
    and the holes of the outline."""
    geoms = []
    for d in kept:
        if d["painted"].is_empty:
            continue
        geoms.append(d["painted"].buffer(lw * d["part"].lw / 2 + 0.5))
        geoms += d["rings"]
        if d["outside"] and not d["part"].is_line:
            geoms.append(d["whole"])
    for ring in outline_page.interiors:
        geoms.append(Polygon(ring).buffer(lw / 2 + 0.5))
    return unary_union(geoms) if geoms else None


def make_dot(spec, instruction, measure):
    drawing = library.get(spec["art"])
    frame = dot_frame(instruction, bool(spec.get("strip")))
    inner = (frame[0] + 34, frame[1] + 30, frame[2] - frame[0] - 68, frame[3] - frame[1] - 60)
    transform = fit_transform(drawing, inner)
    lo, hi = dotsmod.LEVEL_DOTS[spec["level"]]
    last = None
    # closing (a buffer out and back in) fills notches narrower than two dot spacings,
    # so no two dots face each other across a narrow gap (between legs, at the bottom
    # of a crown's points); the smallest closing that works is kept
    for close in CLOSINGS:
        outline = page_outline(drawing, transform, close)
        kept = dot_detail_parts(drawing, transform, outline)
        details = dot_detail_geometry(kept, outline)
        for n in [spec["n"]] + [spec["n"] + d for k in range(1, 7) for d in (-k, k)]:
            if not lo <= n <= hi:
                continue
            try:
                puzzle = dotsmod.make(outline, details, n, frame, measure)
            except ValueError as error:
                last = error
                continue
            faults = dotsmod.problems(puzzle, details, frame, spec["level"],
                                      drawn_details(kept), outline,
                                      outline_edges(drawing, transform, outline))
            if faults:
                last = ValueError("; ".join(faults[:3]))
                continue
            puzzle.update({"art": spec["art"], "name": spec["name"], "level": spec["level"],
                           "strip": spec.get("strip"), "close": close,
                           "transform": [round(v, 5) for v in transform], "frame": list(frame)})
            return puzzle
    raise ValueError("dot-to-dot %s: %s" % (spec["art"], last))


def make_dots(book, measure):
    instruction = book["dots_text"]["instruction"]
    out = []
    for i, spec in enumerate(book["dots"]):
        p = make_dot(spec, instruction, measure)
        p["number"] = i + 1
        out.append(p)
    return out


# ------------------------------------------------------------------ hidden pictures


def hidden_frames(instruction):
    """(scene box, find panel box) of a hidden-picture page, local coordinates."""
    x0, y0, x1, y1 = content_box(instruction)
    panel = (x0, y0, x1, y0 + 78)
    scene = (x0 + 2, y0 + 88, x1 - 2, y1 - 2)
    return scene, panel


def _bg(name, fx, fy, size, scene, angle=0.0):
    x0, y0, x1, y1 = scene
    return {"name": name, "x": round(x0 + fx * (x1 - x0), 2), "y": round(y0 + fy * (y1 - y0), 2),
            "size": round(size * (x1 - x0), 2), "angle": angle}


def scene_background(kind, variant, scene, level):
    """Fixed scene furniture for page `variant` (0-7)."""
    flip = variant % 2 == 1
    f = (lambda x: 1 - x) if flip else (lambda x: x)
    items = []
    if kind == "room":
        items.append(_bg("window", f(0.2), 0.78, 0.26, scene))
        items.append(_bg("bookshelf", f(0.88), 0.55, 0.36, scene))
        items.append(_bg("table", 0.5, 0.17, 0.5, scene))
        if level >= 2:
            items.append(_bg("chair", f(0.17), 0.16, 0.2, scene))
            items.append(_bg("plant", f(0.62), 0.78, 0.16, scene))
        if level >= 3:
            items.append(_bg("vase_flowers", f(0.42), 0.45, 0.12, scene))
    else:
        items.append(_bg("garland", 0.5, 0.94, 0.98, scene))
        items.append(_bg("costume_rack", f(0.82), 0.55, 0.32, scene))
        items.append(_bg("table", 0.42, 0.16, 0.5, scene))
        if level >= 2:
            items.append(_bg("balloons_confetti", f(0.16), 0.66, 0.28, scene))
            items.append(_bg("gift_box", f(0.08), 0.12, 0.13, scene))
        if level >= 3:
            items.append(_bg("window", f(0.5), 0.72, 0.2, scene))
    return items


def foreground(kind, variant, scene, level):
    if level < 2:
        return []
    flip = variant % 2 == 1
    f = (lambda x: 1 - x) if flip else (lambda x: x)
    if kind == "room":
        pool = [("pillow", f(0.3), 0.3, 0.13), ("plant", f(0.72), 0.12, 0.13),
                ("pillow", f(0.62), 0.5, 0.11)]
    else:
        pool = [("gift_box", f(0.3), 0.32, 0.11), ("balloon_small", f(0.66), 0.42, 0.11),
                ("gift_box", f(0.7), 0.1, 0.1)]
    return [_bg(n, x, y, s, scene) for n, x, y, s in pool[:level - 1]]


HIDDEN_ATTEMPTS = 12     # a crowded page (five of each wide thing) is laid out afresh


def shows_target(name, targets, is_target=False):
    """True when a drawing would add one more of a page's targets: decor or a decoy that
    shows any target, or a target that shows another target (the matzah in the bag)."""
    shown = library.kinds(name) - ({name} if is_target else set())
    return bool(shown & set(targets))


def make_hidden(book, rng):
    spec = book["hidden"]
    scene, panel = hidden_frames(spec["instruction"])
    pages = []
    others = [n for n in spec["others"] if not shows_target(spec["main"], [n], True)
              and not shows_target(n, [spec["main"]], True)]
    rng.shuffle(others)
    at = 0
    for i, level in enumerate(HIDDEN_LEVELS):
        n_other = {1: 2, 2: 3, 3: 4}[level]
        chosen = []
        while len(chosen) < n_other:
            name = others[at % len(others)]
            at += 1
            if name not in chosen and not shows_target(name, chosen, True) \
                    and not any(shows_target(c, [name], True) for c in chosen):
                chosen.append(name)
        main_count = 1 if spec["main"] == "afikoman_bag" else 1 + level
        hi = {1: 3, 2: 4, 3: 5}[level]
        targets = [(spec["main"], main_count)] + [(n, rng.randint(2, hi)) for n in chosen]
        names = [t[0] for t in targets]
        pool = [spec["decoys"][(i + k) % len(spec["decoys"])] for k in range(len(spec["decoys"]))]
        decoys = [n for n in pool if not shows_target(n, names)][:{1: 0, 2: 2, 3: 4}[level]]
        sizes = {1: (62, 76), 2: (54, 66), 3: (48, 58)}[level]
        background = [it for it in scene_background(spec["scene"], i, scene, level)
                      if not shows_target(it["name"], names)]
        front = [it for it in foreground(spec["scene"], i, scene, level)
                 if not shows_target(it["name"], names)]
        for attempt in range(HIDDEN_ATTEMPTS):
            try:
                page = hidden.layout(library.get, background, targets, decoys, scene, rng,
                                     sizes=sizes, foreground=front,
                                     max_angle=0 if level == 1 else 12)
                break
            except RuntimeError:
                if attempt == HIDDEN_ATTEMPTS - 1:
                    raise
        page.update({"number": i + 1, "level": level, "targets": names,
                     "scene_box": list(scene), "panel": list(panel), "strip": spec.get("strip")})
        faults = hidden.problems(library.get, page, scene, library.kinds)
        if faults:
            raise ValueError("hidden page %d: %s" % (i + 1, faults))
        pages.append(page)
    return pages


# ------------------------------------------------------------------ the other activities


def shuffled(rng, items):
    """A shuffle that never leaves the list in its first order."""
    out = list(items)
    while out == list(items):
        rng.shuffle(out)
    return out


def deranged(rng, items):
    """A shuffle in which no item keeps its place, so no matching pair lies straight
    across on a draw-a-line page."""
    out = list(items)
    while any(a == b for a, b in zip(out, items)):
        rng.shuffle(out)
    return out


def fixed_points(left, right):
    """Rows whose two sides already match (a matching page must have none)."""
    return [i for i, (a, b) in enumerate(zip(left, right)) if a == b]


def count_layout(rng, name, count, box_, sizes, background=()):
    page = hidden.layout(library.get, list(background), [(name, count)], [], box_, rng,
                         sizes=sizes, max_angle=10)
    return page["items"]


def scatter(rng, n, box_, r, gap, tries=4000):
    """n circle centres of radius r inside box_, at least `gap` apart (edge to edge)."""
    x0, y0, x1, y1 = box_
    out = []
    for _ in range(tries):
        if len(out) == n:
            break
        x, y = rng.uniform(x0 + r, x1 - r), rng.uniform(y0 + r, y1 - r)
        if all((x - a) ** 2 + (y - b) ** 2 >= (2 * r + gap) ** 2 for a, b in out):
            out.append([round(x, 2), round(y, 2)])
    if len(out) != n:
        raise ValueError("could not scatter %d circles" % n)
    return out


HAIL_R = 13.0
# The things to count stay in this box; the page frames it and puts the "Count these:"
# picture below the frame, so the picture is never counted as one more (checks.puzzles).
COUNT_BOX = (10, 150, SAFE_W - 10, 560)


def make_specials(book, rng):
    h = book["hebrew"]
    out = {}
    if book["slug"] == "passover":
        cards = book["hebrew"]["seder_order_page_cards"]
        out["seder_order"] = {"cards": shuffled(rng, cards), "answer": list(cards)}
        frogs = rng.randint(8, 12)
        hail = rng.randint(9, 14)
        box_ = COUNT_BOX
        out["count_frogs"] = {"count": frogs, "items": count_layout(rng, "frog", frogs, box_,
                                                                    (52, 64))}
        out["count_hail"] = {"count": hail, "r": HAIL_R,
                             "stones": scatter(rng, hail, (30, 150, SAFE_W - 30, 450), HAIL_R, 14)}
        out["count_drops"] = {"count": 10}
        names = book["match_names"]
        out["match_names"] = {"left": names, "right": deranged(rng, names)}
        heb = [e["english"] for e in book["match_hebrew"]]
        out["match_hebrew"] = {"left": heb, "right": deranged(rng, heb)}
        out["plagues"] = [p["english"] for p in h["ten_plagues_in_order"]]
    else:
        story = h["purim_story_cards_in_order"]
        out["story_order"] = {"cards": shuffled(rng, list(range(6))), "answer": list(range(6)),
                              "text": story}
        ham = rng.randint(7, 10)
        grog = rng.randint(12, 18)
        box_ = COUNT_BOX
        out["count_hamantaschen"] = {"count": ham, "items": count_layout(
            rng, "hamantasch", ham, box_, (56, 70))}
        out["count_groggers"] = {"count": grog, "items": count_layout(
            rng, "grogger", grog, box_, (48, 58))}
        patterns = ["stripes", "dots", "stars", "zigzag"]
        out["match_baskets"] = {"left": patterns, "right": deranged(rng, patterns)}
        mitzvot = h["purim_mitzvot"]
        out["match_mitzvot"] = {"left": mitzvot, "right": deranged(rng, mitzvot)}
    return out


# ------------------------------------------------------------------ page order


def strip_for(book, preferred, k):
    """The glossary word a page shows: its own if it has one, else the next in the cycle."""
    if preferred:
        return preferred
    cycle = book["strip_cycle"]
    return cycle[k % len(cycle)]


def sequence(book, content):
    """The full page list. Coloring pictures always fall on a right-hand page with their
    empty back right after; activity types take turns; answers come last."""
    pages = [{"kind": "title"}, {"kind": "copyright"}, {"kind": "howto"}, {"kind": "glossary"}]
    queues = {
        "maze": [{"kind": "maze", "ref": i} for i in range(len(content["mazes"]))],
        "wordsearch": [{"kind": "wordsearch", "ref": i}
                       for i in range(len(content["wordsearches"]))],
        "hidden": [{"kind": "hidden", "ref": i} for i in range(len(content["hidden"]))],
        "dots": [{"kind": "dots", "ref": i} for i in range(len(content["dots"]))],
    }
    totals = {k: len(v) for k, v in queues.items()}
    units = {}
    for s in book["specials"]:
        units.setdefault(s["unit"], []).append({"kind": s["kind"]})
    units = [units[k] for k in sorted(units)]
    pairs = [[{"kind": "coloring", "ref": i}, {"kind": "coloring_back", "ref": i}]
             for i in range(len(book["coloring"]))]
    singles = sum(totals.values()) + sum(len(u) for u in units)
    if singles % 2:
        raise ValueError("odd number of single activity pages: %d" % singles)
    doubles = singles // 2
    runs = [0] * len(pairs)
    for k in range(doubles):                  # spread the doubles evenly over the blocks
        runs[(k * len(pairs)) // doubles] += 1
    runs = [2 * r for r in runs]
    unit_runs = {}
    for k, unit in enumerate(units):
        target = round((k + 1) * len(runs) / (len(units) + 1))
        for j in list(range(target, len(runs))) + list(range(target - 1, -1, -1)):
            if j not in unit_runs.values() and runs[j] >= len(unit):
                unit_runs[k] = j
                break
        else:
            raise ValueError("no room for special unit %d" % k)
    used = {k: 0 for k in queues}
    previous = None
    for j, run in enumerate(runs):
        pages.extend(pairs[j])
        slots = run
        for k, r in unit_runs.items():
            if r == j:
                pages.extend(units[k])
                slots -= len(units[k])
        for _ in range(slots):
            options = [k for k in queues if used[k] < totals[k] and k != previous] or \
                      [k for k in queues if used[k] < totals[k]]
            kind = min(options, key=lambda k: (used[k] / totals[k], list(queues).index(k)))
            pages.append(queues[kind][used[kind]])
            used[kind] += 1
            previous = kind
    if any(used[k] != totals[k] for k in queues):
        raise ValueError("activities left over: %s" % used)
    answers = answer_pages(content)
    pages.extend(answers)
    pages.append({"kind": "certificate"})
    for i, p in enumerate(pages):
        p["number"] = i + 1
    k = 0
    for p in pages:
        if p["kind"] == "dots":
            # a dot-to-dot shows the word for its own subject, or no strip: a word about
            # something else beside the picture would name the wrong thing
            p["strip"] = _own_strip(book, content, p)
            k += 1
        elif p["kind"] in ("maze", "wordsearch", "hidden") or p["kind"] in STRIP_SPECIALS:
            p["strip"] = strip_for(book, _own_strip(book, content, p), k)
            k += 1
    return pages


STRIP_SPECIALS = {"seder_order", "count_frogs", "count_hail", "count_drops", "match_names",
                  "draw_plate", "draw_table", "story_order", "count_hamantaschen",
                  "count_groggers", "match_baskets", "design_mask", "design_costume"}


def _own_strip(book, content, page):
    kind = page["kind"]
    if kind == "maze":
        return content["mazes"][page["ref"]].get("strip")
    if kind == "dots":
        return content["dots"][page["ref"]].get("strip")
    if kind == "hidden":
        return content["hidden"][page["ref"]].get("strip")
    if kind == "wordsearch":
        for w in content["wordsearches"][page["ref"]]["words"]:
            if w in book.get("word_strips", {}):
                return book["word_strips"][w]
    fixed = {"seder_order": "seder", "count_frogs": "frog", "count_drops": "cup",
             "match_names": "seder plate", "draw_plate": "seder plate", "draw_table": "seder",
             "story_order": "Megillah (scroll)", "count_hamantaschen": "hamantaschen",
             "count_groggers": "grogger", "match_baskets": "gifts of food to friends",
             "design_mask": "mask", "design_costume": "costume"}
    return fixed.get(kind)


def answer_pages(content):
    pages = []
    mazes = len(content["mazes"])
    for k in range(0, mazes, 4):
        pages.append({"kind": "answers_maze", "refs": list(range(k, min(k + 4, mazes)))})
    hid = len(content["hidden"])
    for k in range(0, hid, 2):
        pages.append({"kind": "answers_hidden", "refs": list(range(k, min(k + 2, hid)))})
    ws = len(content["wordsearches"])
    for k in range(0, ws, 4):
        pages.append({"kind": "answers_wordsearch", "refs": list(range(k, min(k + 4, ws)))})
    nd = len(content["dots"])
    for k in range(0, nd, 6):
        pages.append({"kind": "answers_dots", "refs": list(range(k, min(k + 6, nd)))})
    pages.append({"kind": "answers_misc"})
    return pages


def make(book, seed, measure=None):
    """(content, pages) for a book."""
    measure = measure or (lambda text, size=SMALL_SIZE: text_width(text, size))
    slug = book["slug"]
    content = {
        "mazes": make_mazes(book, stream(seed, slug, "mazes")),
        "wordsearches": words.build(book, stream(seed, slug, "words")),
        "dots": make_dots(book, measure),
        "hidden": make_hidden(book, stream(seed, slug, "hidden")),
        "specials": make_specials(book, stream(seed, slug, "specials")),
    }
    pages = sequence(book, content)
    return content, pages


def counts(book, content, pages):
    """The numbers printed on the cover and in the listing."""
    dots_n = [d["n"] for d in content["dots"]]
    return {
        "pages": len(pages),
        "mazes": len(content["mazes"]),
        "hidden": len(content["hidden"]),
        "wordsearch": len(content["wordsearches"]),
        "themes": sum(1 for w in content["wordsearches"] if w.get("kind") == "theme"),
        "dots": len(content["dots"]),
        "dots_min": min(dots_n),
        "dots_max": max(dots_n),
        "coloring": len(book["coloring"]),
    }

