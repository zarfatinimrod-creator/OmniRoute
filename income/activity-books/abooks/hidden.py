"""Hidden-picture pages: a scene, the things to find, and the proof that each can be found.

Items are painted in order: the scene first, then the targets and look-alike decoys
(GAP apart from one another and from the frame, and FURNITURE_GAP from the scene's
furniture, all measured as paper between the inked strokes, solid_shape), then a few
foreground things that may hide part of a target. Every
target stays at least MIN_TALL tall and MIN_VISIBLE visible, measured exactly on the
shapes (target area not covered by anything painted after it).

`kinds(name)` names everything a drawing shows (library.kinds): the stated count of each
target is checked against every drawn thing of that kind, decor included.
"""
import math

from shapely.geometry import box
from shapely.ops import unary_union

from .shapes import footprint, place

INCH = 72.0
MIN_TALL = 0.6 * INCH
MIN_VISIBLE = 0.6
GAP = 5.0
FURNITURE_GAP = 3.0     # pt of paper between a target or decoy and the scene's furniture
LW = 2.0                # line weight of a part with weight 1, and the thinnest line printed


def _own(name):
    return {name}


def placed(lookup, item):
    return place(lookup(item["name"]), item["x"], item["y"], item["size"], item.get("angle", 0.0))


def item_shape(lookup, item):
    return footprint(placed(lookup, item))


def solid_shape(lookup, item):
    """The ink the item puts on paper, with half a point to spare: every part, filled
    shapes and lines alike (a garland's string, a table edge), grown by half its painted
    stroke (LW times its weight, never under LW, as interior.paint draws it) + 0.5. Gaps
    measured between these shapes are paper between two strokes; measured between centre
    lines, two 3 pt strokes 2.2 pt apart overlapped (a grogger on a garland pennant)."""
    d = placed(lookup, item)
    return unary_union([p.geom.buffer(max(LW * p.lw, LW) / 2 + 0.5) for p in d])


def _height(shape):
    x0, y0, x1, y1 = shape.bounds
    return y1 - y0


def layout(lookup, background, targets, decoys, frame, rng, sizes=(54, 70), foreground=(),
           max_angle=0.0, tries=300):
    """Lay out one page. `background` and `foreground` are lists of item dicts with
    fixed places; `targets` is [(name, count)], `decoys` a list of names; `frame` is
    (x0, y0, x1, y1). Returns {"items": [...], "counts": {name: count}}."""
    inner = box(*frame).buffer(-GAP)          # GAP from the frame line as well
    items = [dict(it, role="background") for it in background]
    free_shapes = []
    wanted = [name for name, count in targets for _ in range(count)] + list(decoys)
    roles = ["target"] * sum(c for _, c in targets) + ["decoy"] * len(decoys)
    order = list(range(len(wanted)))
    rng.shuffle(order)
    # the biggest things first (a wide mask grows to MIN_TALL): late big things find no room
    need = {}
    for name in set(wanted):
        s = item_shape(lookup, {"name": name, "x": 0, "y": 0, "size": sizes[0]})
        need[name] = s.area * max(1.0, MIN_TALL / _height(s)) ** 2
    order.sort(key=lambda k: (roles[k] != "target", -need[wanted[k]]))
    fg_shapes = [item_shape(lookup, it) for it in foreground]
    furniture = [solid_shape(lookup, it) for it in background]
    for k in order:
        name, role = wanted[k], roles[k]
        for _ in range(tries):
            size = rng.uniform(*sizes)
            angle = rng.uniform(-max_angle, max_angle) if max_angle else 0.0
            x = rng.uniform(frame[0] + size / 2, frame[2] - size / 2)
            y = rng.uniform(frame[1] + size / 2, frame[3] - size / 2)
            item = {"name": name, "x": round(x, 2), "y": round(y, 2), "size": round(size, 2),
                    "angle": round(angle, 1), "role": role}
            shape = item_shape(lookup, item)
            if role == "target" and _height(shape) < MIN_TALL:
                # a wide thing (a wrapped candy) grows until it is tall enough to find
                item["size"] = round(size * (MIN_TALL + 1.0) / _height(shape), 2)
                shape = item_shape(lookup, item)
            solid = solid_shape(lookup, item)     # lines included: a grogger's sound lines
            if not inner.contains(solid):
                continue
            if role == "target" and _height(shape) < MIN_TALL:
                continue
            if any(solid.distance(s) < GAP for s in free_shapes):
                continue
            if any(solid.distance(s) < FURNITURE_GAP for s in furniture):
                continue
            if role == "target":
                cover = [f for f in fg_shapes if f.intersects(shape)]
                if cover:
                    seen = shape.difference(unary_union(cover)).area / shape.area
                    if seen < MIN_VISIBLE:
                        continue
            items.append(item)
            free_shapes.append(solid)
            break
        else:
            raise RuntimeError("could not place %s" % name)
    items.extend(dict(it, role="foreground") for it in foreground)
    counts = {}
    for name, count in targets:
        counts[name] = count
    return {"items": items, "counts": counts}


def visibility(lookup, page, index):
    """Share of item `index` not covered by items painted after it."""
    items = page["items"]
    shape = item_shape(lookup, items[index])
    later = [item_shape(lookup, it) for it in items[index + 1:]]
    cover = [s for s in later if s.intersects(shape)]
    if not cover:
        return 1.0
    return shape.difference(unary_union(cover)).area / shape.area


def spacing_problems(lookup, items, frame, roles=("target", "decoy")):
    """Every target and decoy, its lines included (solid_shape), keeps GAP from the frame
    and from every other one. On the build before this rule a grogger's sound lines ran
    into the next grogger (counting page) and an egg touched the frame of its scene."""
    faults = []
    inner = box(*frame).buffer(-GAP + 0.01)
    loose = [(i, solid_shape(lookup, it)) for i, it in enumerate(items) if it["role"] in roles]
    for i, s in loose:
        if not inner.contains(s):
            faults.append("%s %d is closer than %g pt to the frame" % (items[i]["name"], i, GAP))
    for a in range(len(loose)):
        for b in range(a + 1, len(loose)):
            if loose[a][1].distance(loose[b][1]) < GAP - 0.01:
                i, j = loose[a][0], loose[b][0]
                faults.append("%s %d and %s %d are closer than %g pt" % (
                    items[i]["name"], i, items[j]["name"], j, GAP))
    return faults


def problems(lookup, page, frame, kinds=_own):
    """Faults of a stored hidden-picture page; empty when every rule holds."""
    faults = spacing_problems(lookup, page["items"], frame)
    items = page["items"]
    found = {}
    for i, it in enumerate(items):
        if it["role"] != "target":
            continue
        found[it["name"]] = found.get(it["name"], 0) + 1
        shape = item_shape(lookup, it)
        if _height(shape) < MIN_TALL - 0.01:
            faults.append("%s %d is only %.1f pt tall" % (it["name"], i, _height(shape)))
        v = visibility(lookup, page, i)
        if v < MIN_VISIBLE:
            faults.append("%s %d only %.0f%% visible" % (it["name"], i, 100 * v))
    if found != page["counts"]:
        faults.append("stated counts %s differ from placed %s" % (page["counts"], found))
    for name, stated in page["counts"].items():
        # every drawn thing of the kind, also inside decor, decoys and other targets
        drawn = sum(1 for it in items if name in kinds(it["name"]))
        if drawn != stated:
            faults.append("%d %s drawn on the page, %d stated" % (drawn, name, stated))
    loose = [(i, solid_shape(lookup, it)) for i, it in enumerate(items)
             if it["role"] in ("target", "decoy")]
    for i, it in enumerate(items):
        if it["role"] == "background":
            furniture = solid_shape(lookup, it)
            for j, s in loose:
                if s.distance(furniture) < FURNITURE_GAP - 0.01:
                    faults.append("%s %d crosses the %s" % (items[j]["name"], j, it["name"]))
        if it["role"] != "target":
            for j, s in loose:
                if items[j]["role"] == "target" and items[j]["name"] in kinds(it["name"]) \
                        and s.intersects(item_shape(lookup, it)):
                    faults.append("%s %d lies on a %s that shows one" % (
                        items[j]["name"], j, it["name"]))
    for name in page["counts"]:
        if not 1 <= page["counts"][name] <= 6:
            faults.append("%s: count %d outside 1-6" % (name, page["counts"][name]))
    return faults


def key_circles(lookup, page, pad=6.0):
    """(cx, cy, r) of a circle round each target, for the answer key."""
    out = []
    for it in page["items"]:
        if it["role"] == "target":
            x0, y0, x1, y1 = item_shape(lookup, it).bounds
            out.append(((x0 + x1) / 2, (y0 + y1) / 2, math.hypot(x1 - x0, y1 - y0) / 2 + pad))
    return out
