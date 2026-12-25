"""D13: drawer divider generator (egg-crate strips) and three presets.

Strips are 2.0 thick and printed flat. Strips along the drawer's length get slots from the top
down to half height; strips across get slots from the bottom up, so they cross. A strip longer
than 178 mm is cut into pieces halfway between two crossings, and a U-shaped sleeve slid on
from the top joins the pieces.
"""
from dataclasses import dataclass

from shapely.geometry import box
from shapely.ops import unary_union

from .. import solid
from . import Part

THICK = 2.0
SLOT_W = 2.4
MAX_LEN = 178.0
SLEEVE_LEN = 30.0
SLEEVE_WALL = 1.6
SLEEVE_GAP = THICK + 0.3
END_CLEAR = 1.0  # strips are 1 mm shorter than the drawer inside


@dataclass(frozen=True)
class Preset:
    name: str
    width: float  # drawer inside, across
    length: float  # drawer inside, front to back
    depth: float
    cols: int
    rows: int

    @property
    def height(self):
        return min(50.0, self.depth - 5.0)


PRESETS = [Preset("300x400x60", 300, 400, 60, 3, 4), Preset("250x350x50", 250, 350, 50, 3, 4),
           Preset("200x300x80", 200, 300, 80, 2, 3)]


def _cuts(total, slots):
    """Fewest cut points so every piece <= MAX_LEN; each cut sits halfway between two
    neighbouring crossings (or a crossing and an end), as near to an even split as allowed."""
    import math
    marks = [0.0] + list(slots) + [total]
    mids = [(a + b) / 2 for a, b in zip(marks, marks[1:])
            if min((b - a) / 2, (b - a) / 2) >= SLEEVE_LEN / 2 + 2]
    n = max(1, math.ceil(total / MAX_LEN))
    while n <= len(mids) + 1:
        cuts = []
        for k in range(1, n):
            target = total * k / n
            options = [m for m in mids if m not in cuts and (not cuts or m > cuts[-1])]
            if not options:
                break
            cuts.append(min(options, key=lambda m: abs(m - target)))
        edges = [0.0] + cuts + [total]
        if len(cuts) == n - 1 and all(b - a <= MAX_LEN for a, b in zip(edges, edges[1:])):
            return cuts
        n += 1
    raise ValueError("cannot split a %g mm strip" % total)


def plan(p):
    """Strip pieces of a preset: list of dicts (kind, length, slot positions, qty)."""
    h = p.height
    long_len = p.length - END_CLEAR
    cross_len = p.width - END_CLEAR
    # crossings: long strips sit at x = width*k/cols, cross strips at y = length*k/rows
    long_slots = [p.length * k / p.rows - END_CLEAR / 2 for k in range(1, p.rows)]
    cross_slots = [p.width * k / p.cols - END_CLEAR / 2 for k in range(1, p.cols)]
    pieces = []
    for kind, total, slots, qty in (("long", long_len, long_slots, p.cols - 1),
                                    ("cross", cross_len, cross_slots, p.rows - 1)):
        cuts = _cuts(total, slots)
        edges = [0.0] + cuts + [total]
        for i, (a, b) in enumerate(zip(edges, edges[1:])):
            local = [s - a for s in slots if a < s < b]
            pieces.append(dict(kind=kind, index=i, length=b - a, slots=local, qty=qty, height=h,
                               joints=len(cuts)))
    sleeves = sum(len(_cuts(t, s)) * q for t, s, q in ((long_len, long_slots, p.cols - 1),
                                                         (cross_len, cross_slots, p.rows - 1)))
    return pieces, sleeves


def strip_profile(piece):
    h = piece["height"]
    g = box(0.0, 0.0, piece["length"], h)
    cuts = []
    for s in piece["slots"]:
        if piece["kind"] == "long":
            cuts.append(box(s - SLOT_W / 2, h / 2, s + SLOT_W / 2, h + 1))
        else:
            cuts.append(box(s - SLOT_W / 2, -1, s + SLOT_W / 2, h / 2))
    return g.difference(unary_union(cuts)) if cuts else g


def sleeve(height):
    leg = height / 2
    outer = box(-SLEEVE_GAP / 2 - SLEEVE_WALL, 0.0, SLEEVE_GAP / 2 + SLEEVE_WALL, leg + SLEEVE_WALL)
    prof = outer.difference(box(-SLEEVE_GAP / 2, -1.0, SLEEVE_GAP / 2, leg))
    return solid.extrude(prof, 0.0, SLEEVE_LEN)


def make_preset(p):
    pieces, n_sleeves = plan(p)
    parts = []
    for pc in pieces:
        letter = "abcdefgh"[pc["index"]]
        stem = "drawer-divider-%s-%s-%s" % (p.name, pc["kind"], letter)
        man = solid.extrude(strip_profile(pc), 0.0, THICK)
        parts.append(Part(stem=stem, design="D13",
                          title="Drawer divider %s, %s strip piece %s (%.0f mm)" % (
                              p.name, pc["kind"], letter, pc["length"]),
                          man=man, qty=pc["qty"], display=solid.mat_rot("x", 90.0),
                          meta=dict(preset=p.name, **{k: v for k, v in pc.items() if k != "slots"},
                                    slots=[round(s, 2) for s in pc["slots"]])))
    if n_sleeves:
        parts.append(Part(stem="drawer-divider-%s-sleeve" % p.name, design="D13",
                          title="Drawer divider %s, joining sleeve" % p.name,
                          man=sleeve(p.height), qty=n_sleeves, meta=dict(preset=p.name)))
    return parts


def make_all():
    out = []
    for p in PRESETS:
        out += make_preset(p)
    return out
