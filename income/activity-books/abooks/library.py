"""Every drawing by name, plus the composite pictures made from several drawings.

`get(name)` returns a fresh Drawing; `NAMES` lists what exists. Nothing here draws a
person: tests/test_art.py checks the subject names against a list of forbidden ones.
"""
import inspect
import math

from . import art, art_purim
from .art import OUT, flower, note, ring, wavy
from .shapes import Drawing, circle, ellipse, line, place, poly, rect, rrect, star, union


def seder_table():
    d = Drawing()
    d.extend_from(art.table(100, 50, True, "w"))
    d.extend_from(place(art.plate(), 30, 56, 30))
    d.extend_from(place(art.goblet(60, 44, "gold", band=False), 62, 64, 26))
    d.extend_from(place(art.matzah(), 84, 58, 16))
    return d


def basket_simple():
    d = Drawing()
    handle = ring(50, 50, 30, 38).intersection(rect(0, 50, 100, 100))
    d.o(handle, "brown", OUT)
    body = poly([(8, 54), (92, 54), (80, 8), (20, 8)])
    d.o(body, "brown", OUT)
    d.o(rrect(4, 50, 96, 60, 3), "brown", OUT)
    inner = body.buffer(-3)
    for y in (20, 32, 44):
        d.l(wavy(0, 100, y, 1.6, 8).intersection(inner), 0.9)
    return d


def music_note():
    return note(40, 30, 2.2)


def flower_small():
    d = Drawing()
    d.l(line([(50, 4), (50, 50)]), 1.4)
    d.p(art.leaf(50, 20, 22, 9, 35), "green", 1.0)
    d.extend_from(flower(50, 66, 30, 6, "pink"))
    return d


def seder_plate_big():
    """The seder plate as a coloring picture: no ring round each food, so the foods can
    be drawn big enough to color."""
    d = Drawing()
    d.extend_from(art.table(140, 30, True, "lightblue"), dx=-20, dy=-24)
    plate = art.seder_plate(foods=False)
    foods = [art.egg(), art.bone(), art.maror_root(), art.charoset(), art.parsley(), art.lettuce()]
    for k, item in enumerate(foods):
        a = math.radians(90 + 60 * k)
        plate.extend_from(place(item, 50 + 25 * math.cos(a), 50 + 25 * math.sin(a), 24))
    d.extend_from(place(plate, 50, 50, 100))
    return d


def border(width, height, motif="flower"):
    """A frame of small motifs round a picture, for the sparser coloring pages."""
    d = Drawing()
    d.l(rrect(0, 0, width, height, 8).exterior, 1.2)
    step = 22
    for k in range(int(width // step) + 1):
        x = min(k * step, width)
        for y in (0, height):
            _motif(d, x, y, motif)
    for k in range(1, int(height // step)):
        y = k * step
        for x in (0, width):
            _motif(d, x, y, motif)
    return d


def _motif(d, x, y, motif):
    """One motif of a border, painted over the frame line; each space in it is at least
    0.15 sq in at the scale of a coloring page."""
    if motif == "flower":
        d.extend_from(flower(x, y, 9.5, 8, "pink", center=False))   # petal tips on the frame
    elif motif == "star":
        d.p(star(x, y, 9.5, 4.6), "gold", 1.0)
    else:
        d.p(circle(x, y, 5.5), "gold", 1.0)


def framed(core, motif="flower", w=120, h=130, size=90, cy=None):
    d = Drawing()
    d.extend_from(border(w, h, motif))
    d.extend_from(place(core, w / 2, cy if cy is not None else h / 2, size))
    return d


def colour_kiddush():
    core = Drawing()
    core.extend_from(art.table(110, 34, True, "lightblue"), dx=-5, dy=-16)
    core.extend_from(place(art.kiddush_cup(), 50, 57, 78))
    return framed(core, "flower", 120, 132, 104)


def colour_pillow():
    core = Drawing()
    core.extend_from(place(art.chair(), 50, 50, 100))
    core.extend_from(place(art.pillow(), 55, 72, 46, 14))
    return framed(core, "star", 120, 136, 104)


def colour_wash():
    core = Drawing()
    core.extend_from(place(art.bowl(True), 50, 22, 70))
    core.extend_from(place(art.wash_cup(), 50, 66, 52, -24))
    return framed(core, "flower", 120, 130, 100)


def plate_small():
    return art.plate("lightblue")


def mask_plain():
    return art_purim.mask("dots", "purple", stick=False)


def tiara():
    d = Drawing()
    band = rrect(4, 10, 96, 26, 7)
    peaks = union(poly(art.spline_points([(8, 20), (22, 42), (34, 30), (50, 70), (66, 30), (78, 42),
                                          (92, 20)], False, 6) + [(92, 14), (8, 14)]),
                  circle(50, 74, 7), circle(22, 46, 5.5), circle(78, 46, 5.5))
    d.o(peaks, "gold", OUT)
    d.o(band, "gold", OUT)
    d.p(art_purim.heart(50, 42, 8), "pink", 1.0)
    for x in (24, 50, 76):
        d.p(circle(x, 18, 3.4), "blue", 0.8)
    return d


def balloon_small():
    return art_purim.balloon("red", 24)


def cookie_plate():
    d = Drawing()
    d.o(ellipse(50, 30, 46, 18), "w", OUT)
    d.p(ellipse(50, 30, 32, 11), "w", 1.0)
    for x, y in ((30, 46), (50, 54), (70, 46)):
        cookie = place(art_purim.cookie(), x, y, 30)
        for part in cookie:
            part.tag = "o" if part.tag == "o" else ""
        d.extend_from(cookie)
    return d


def colour_grogger():
    core = Drawing()
    core.extend_from(place(art_purim.grogger(), 50, 50, 90))
    for x, y in ((12, 16), (92, 46)):
        core.p(star(x, y, 9, 4), "gold", 1.0)
    for x, y in ((2, 84), (86, 6)):
        core.extend_from(note(x, y, 1.2, "w"))
    return framed(core, "star", 120, 130, 104)


def colour_crown():
    core = Drawing()
    core.p(rrect(4, 4, 96, 22, 8), "red", 1.2)                           # cushion
    core.extend_from(place(art_purim.crown(plain=True), 50, 52, 76))
    for x, y in ((10, 88), (90, 88)):
        core.p(star(x, y, 9, 4), "gold", 1.0)
    return framed(core, "star", 120, 130, 100)


def colour_tzedakah():
    core = Drawing()
    core.extend_from(place(art_purim.tzedakah_box(), 50, 50, 84))
    for x, y in ((14, 20), (88, 24), (12, 80)):
        core.p(circle(x, y, 9), "gold", 1.2)
    return framed(core, "dot", 120, 130, 100)


def colour_scepter():
    core = Drawing()
    core.extend_from(place(art_purim.scepter(plain=True), 50, 50, 92))
    for x, y in ((16, 80), (86, 24), (84, 84)):
        core.p(star(x, y, 9, 4), "gold", 1.0)
    return framed(core, "star", 120, 130, 100)


def colour_party_hat():
    core = Drawing()
    core.extend_from(place(art_purim.party_hat(plain=True), 50, 50, 84))
    for k, (x, y) in enumerate(((10, 20), (90, 30), (12, 72), (90, 78))):
        if k % 2:
            core.p(rect(x - 7, y - 4.5, x + 7, y + 4.5), "pink", 0.9)
        else:
            core.p(star(x, y, 9, 4), "gold", 0.9)
    return framed(core, "dot", 120, 130, 100)


def colour_gift_basket():
    return art_purim.gift_basket(band=True)


def plain_mask():
    """A large empty mask for the design page."""
    outer, holes = art_purim.mask_shape()
    d = Drawing()
    d.o(outer.difference(holes), "w", OUT)
    return d


def plain_hat():
    d = Drawing()
    d.o(poly([(14, 10), (86, 10), (50, 88)]), "w", OUT)
    d.p(rrect(8, 4, 92, 16, 6), "w", OUT)
    d.p(circle(50, 92, 7), "w", OUT)
    return d


def plain_cape():
    d = Drawing()
    d.o(poly(art.spline_points([(36, 86), (64, 86), (76, 50), (88, 8), (50, 4), (12, 8),
                                (24, 50)], True, 8)), "w", OUT)
    d.p(poly([(30, 92), (70, 92), (64, 80), (50, 86), (36, 80)]), "w", 1.2)    # collar
    d.p(circle(50, 82, 4), "w", 1.0)                                            # clasp
    return d


def plain_crown():
    d = Drawing()
    d.o(poly([(10, 14), (90, 14), (94, 74), (72, 48), (50, 82), (28, 48), (6, 74)]), "w", OUT)
    d.p(rect(10, 14, 90, 30), "w", 1.2)
    for x, y in ((6, 78), (50, 86), (94, 78)):
        d.p(circle(x, y, 5), "w", 1.0)
    return d


# What a drawing shows besides itself, by the drawing name a child would match it to.
# A hidden-picture or counting page never draws any of these next to a target of that
# name, and hidden.problems counts them (a crown on a costume rack is one more crown).
# ponytail: declared by hand, not found in the geometry; a new composite that shows
# another drawing must be added here (tests/test_hidden.py checks the scene drawings).
CONTAINS = {
    "afikoman_bag": {"matzah"},              # the piece of matzah peeking out
    "vase_flowers": {"flower_small"},
    "balloons_confetti": {"balloon_small"},
    "seder_table": {"plate_small", "matzah", "kiddush_cup"},
    "cookie_plate": {"cookie"},
    "bookshelf": {"book_closed"},           # rows of books beside a find-the-books page
}


def kinds(name):
    """Every drawing name a picture called `name` shows, itself first."""
    return {name} | CONTAINS.get(name, set())


LOCAL = {name: fn for name, fn in globals().items()
         if callable(fn) and getattr(fn, "__module__", "") == __name__
         and name not in ("get", "border", "framed", "_motif", "kinds")}

NOT_DRAWINGS = {"mask_shape"}


def _no_arguments(fn):
    return all(p.default is not inspect.Parameter.empty
               for p in inspect.signature(fn).parameters.values())


def _collect():
    reg = {}
    for module in (art, art_purim):
        for name in dir(module):
            fn = getattr(module, name)
            if callable(fn) and getattr(fn, "__module__", "") == module.__name__ \
                    and not name.startswith("_") and _no_arguments(fn) \
                    and name not in NOT_DRAWINGS:
                reg[name] = fn
    reg.update(LOCAL)
    return reg


REGISTRY = _collect()
NAMES = sorted(REGISTRY)


def get(name):
    if name not in REGISTRY:
        raise KeyError("no drawing called %r" % name)
    d = REGISTRY[name]()
    if not isinstance(d, Drawing):
        raise TypeError("%s is not a drawing" % name)
    return d
