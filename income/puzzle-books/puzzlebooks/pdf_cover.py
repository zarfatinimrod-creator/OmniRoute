"""Full-wrap paperback covers (back + spine + front on one page), drawn in code.

Sizes come from kdp.cover_size for the real page count. Everything is vector and
CMYK. The module also checks its own work: every text stays at least 0.25 in
inside the trim and the folds, nothing is drawn in the two barcode zones at the
foot of the back cover, and spine text keeps KDP's clearance. On the word-search
cover the birds never cover a letter or the loop of a circled sample word.
"""
from reportlab.lib.colors import CMYKColor

from . import art, kdp, layout
from . import wordsearch as ws
from .layout import INCH, ascent, descent, text_width, typeset, wrap

SERIF, BOLD, SANS, SANSB = "Serif", "Serif-Bold", "Sans", "Sans-Bold"

PALETTES = {
    "ladder": {
        "ground": CMYKColor(1.00, 0.80, 0.30, 0.40),   # deep navy
        "ground2": CMYKColor(0.96, 0.74, 0.26, 0.26),  # a shade lighter, for texture
        "paper": CMYKColor(0.03, 0.04, 0.16, 0.00),    # cream
        "accent": CMYKColor(0.00, 0.28, 0.85, 0.02),   # warm gold
    },
    "ladder2": {
        "ground": CMYKColor(0.30, 1.00, 0.70, 0.45),   # deep wine
        "ground2": CMYKColor(0.26, 0.92, 0.64, 0.32),  # a shade lighter, for texture
        "paper": CMYKColor(0.03, 0.04, 0.16, 0.00),    # cream
        "accent": CMYKColor(0.00, 0.28, 0.85, 0.02),   # warm gold
        "faint": CMYKColor(0.18, 0.62, 0.46, 0.20),    # the rungs of Book 1, held back
    },
    "garden": {
        "ground": CMYKColor(0.10, 0.70, 0.85, 0.20),   # terracotta
        "paper": CMYKColor(0.03, 0.04, 0.16, 0.00),    # cream
        "ink": CMYKColor(0.35, 0.65, 0.85, 0.60),      # dark brown
        "shade": CMYKColor(0.75, 0.30, 0.90, 0.35),    # leaf green, for the shaded squares
        "accent": CMYKColor(0.28, 0.00, 0.45, 0.02),   # pale sage
    },
    "birds": {
        "ground": CMYKColor(0.80, 0.30, 0.90, 0.40),   # forest green
        "ground2": CMYKColor(0.52, 0.12, 0.62, 0.10),  # sage, for the letters nobody found
        "paper": CMYKColor(0.03, 0.04, 0.16, 0.00),
        "accent": CMYKColor(0.00, 0.28, 0.85, 0.02),
    },
}
SAFE_IN = 0.25           # our rule for text; KDP asks for 0.125
BARCODE_ZONE_IN = (2.5, 1.6)
BARCODE_OFFSET_IN = 0.25
SPINE_EXTRA_IN = 0.01    # on top of KDP's 0.0625 in on each side of the spine text


class CoverError(Exception):
    pass


class Panel:
    """A rectangle of the cover with a record of what was drawn in it."""

    def __init__(self, c, x, y, w, h, name):
        self.c, self.x, self.y, self.w, self.h, self.name = c, x, y, w, h, name
        self.boxes = []

    def text(self, x, y, text, font, size, colour, align="left"):
        text = typeset(text)
        width = text_width(text, font, size)
        start = x - (width / 2.0 if align == "center" else width if align == "right" else 0)
        self.c.setFillColor(colour)
        self.c.setFont(font, size)
        self.c.drawString(start, y, text)
        self.boxes.append((text[:24], start, y - descent(font, size) * 0.9, start + width,
                           y + ascent(font, size) * 0.8))
        return width

    def paragraph(self, x, y_top, width, text, font, size, leading, colour, align="left"):
        y = y_top - ascent(font, size)
        for line in wrap(text, font, size, width):
            if align == "center":
                self.text(x + width / 2.0, y, line, font, size, colour, "center")
            else:
                self.text(x, y, line, font, size, colour)
            y -= leading
        return y + leading - descent(font, size)

    def note(self, what, x0, y0, x1, y1):
        self.boxes.append((what, x0, y0, x1, y1))

    def check_rect(self, rect, zones=()):
        """Every recorded box lies inside `rect` (x0, y0, x1, y1) and outside the zones."""
        for what, x0, y0, x1, y1 in self.boxes:
            if x0 < rect[0] or y0 < rect[1] or x1 > rect[2] or y1 > rect[3]:
                raise CoverError("%s: %r leaves the safe area (%.1f, %.1f)-(%.1f, %.1f)" % (
                    self.name, what, rect[0], rect[1], rect[2], rect[3]))
            for zx0, zy0, zx1, zy1 in zones:
                if x0 < zx1 and x1 > zx0 and y0 < zy1 and y1 > zy0:
                    raise CoverError("%s: %r is inside a barcode zone" % (self.name, what))

    def check(self, inset, zones=()):
        for what, x0, y0, x1, y1 in self.boxes:
            if (x0 < self.x + inset - 0.5 or x1 > self.x + self.w - inset + 0.5
                    or y0 < self.y + inset - 0.5 or y1 > self.y + self.h - inset + 0.5):
                raise CoverError("%s: %r is closer than %.3f in to the edge of the panel" % (
                    self.name, what, inset / INCH))
            for zx0, zy0, zx1, zy1 in zones:
                if x0 < zx1 and x1 > zx0 and y0 < zy1 and y1 > zy0:
                    raise CoverError("%s: %r is inside a barcode zone" % (self.name, what))


def geometry(book, pages):
    tw, th = book["trim_in"]
    width_in, height_in = kdp.cover_size(tw, th, pages)
    bleed = kdp.BLEED_IN * INCH
    spine = kdp.spine_width(pages) * INCH
    g = {
        "width": width_in * INCH, "height": height_in * INCH, "bleed": bleed, "spine": spine,
        "trim_w": tw * INCH, "trim_h": th * INCH,
        "back_x": bleed, "spine_x": bleed + tw * INCH, "front_x": bleed + tw * INCH + spine,
        "y": bleed,
    }
    zw, zh = BARCODE_ZONE_IN[0] * INCH, BARCODE_ZONE_IN[1] * INCH
    off = BARCODE_OFFSET_IN * INCH
    g["barcode_zones"] = [
        (g["back_x"] + off, g["y"] + off, g["back_x"] + off + zw, g["y"] + off + zh),
        (g["spine_x"] - off - zw, g["y"] + off, g["spine_x"] - off, g["y"] + off + zh),
    ]
    return g


def spine_text(c, g, pages, title, author, colour, accent, max_size=12.0, extra=None):
    """Title and author down the spine, reading from top to bottom. `extra` (Book 2
    of a series) follows the title in the accent colour."""
    if not kdp.spine_text_allowed(pages):
        return None
    room = g["spine"] - 2 * (kdp.SPINE_TEXT_CLEARANCE_IN + SPINE_EXTRA_IN) * INCH
    # the whole em square of the font must fit in the room: a careful measure,
    # letters are shorter than their em square
    size = min(max_size, int(room * 4) / 4.0)
    if size < 6:
        return None
    extent = size
    cx = g["spine_x"] + g["spine"] / 2.0
    top = g["y"] + g["trim_h"] - 0.6 * INCH
    foot = g["y"] + 0.6 * INCH
    c.saveState()
    c.translate(cx, 0)
    c.rotate(-90)
    # after the turn: x runs down the spine, y runs across it
    shift = -(ascent(BOLD, size) - descent(BOLD, size)) / 2.0
    c.setFillColor(colour)
    c.setFont(BOLD, size)
    c.drawString(-top, shift, typeset(title))
    if extra:
        c.setFillColor(accent)
        c.setFont(SANSB, size)
        c.drawString(-top + text_width(title, BOLD, size) + 0.3 * INCH, shift + size * 0.06, extra)
    if author:
        c.setFillColor(accent)
        c.setFont(SANSB, size * 0.78)
        c.drawRightString(-foot, shift + size * 0.06, author)
    c.restoreState()
    used = text_width(title, BOLD, size) + (text_width(author, SANSB, size * 0.78) if author else 0)
    if extra:
        used += 0.3 * INCH + text_width(extra, SANSB, size)
    if used + 0.5 * INCH > top - foot:
        raise CoverError("spine text is longer than the spine")
    clearance = (g["spine"] - extent) / 2.0
    if clearance < kdp.SPINE_TEXT_CLEARANCE_IN * INCH - 0.01:
        raise CoverError("spine text clearance %.4f in is below KDP's 0.0625 in" % (clearance / INCH))
    return {"font_size": size, "clearance_in": round(clearance / INCH, 4)}


# ------------------------------------------------------------------ the sudoku ladder


def lattice(c, x0, y0, x1, y1, origin_x, origin_y, step, colour, k=1.0):
    """Faint sudoku lattice filling the rectangle; every third line is heavier."""
    c.saveState()
    clip = c.beginPath()
    clip.rect(x0, y0, x1 - x0, y1 - y0)
    c.clipPath(clip, stroke=0, fill=0)
    c.setStrokeColor(colour)
    n = 0
    while origin_x + n * step <= x1:
        c.setLineWidth((2.2 if n % 3 == 0 else 0.8) * k)
        c.line(origin_x + n * step, y0, origin_x + n * step, y1)
        n += 1
    n = 0
    while origin_y + n * step <= y1:
        c.setLineWidth((2.2 if n % 3 == 0 else 0.8) * k)
        c.line(x0, origin_y + n * step, x1, origin_y + n * step)
        n += 1
    c.restoreState()


def ladder_front(panel, book, author, pal, tag=None):
    """Front of The Sudoku Ladder inside `panel`. Sizes follow the panel height."""
    c = panel.c
    k = panel.h / (11 * INCH)
    mid = panel.x + panel.w / 2.0
    top = panel.y + panel.h
    words = book["title"].split()
    first, last = " ".join(words[:-1]), words[-1]
    size1 = art.fit_size(first, BOLD, panel.w * 0.78, 60 * k)
    size2 = art.fit_size(last, BOLD, panel.w * 0.78, 112 * k)
    y = top - 0.78 * INCH * k - size1 * 0.70
    panel.text(mid, y, first, BOLD, size1, pal["paper"], "center")
    y -= size2 * 0.86
    panel.text(mid, y, last, BOLD, size2, pal["accent"], "center")
    y -= 26 * k
    c.setStrokeColor(pal["paper"])
    c.setLineWidth(1.4 * k)
    c.line(mid - 1.6 * INCH * k, y, mid + 1.6 * INCH * k, y)
    y -= 15 * k
    y = panel.paragraph(panel.x + panel.w * 0.11, y, panel.w * 0.78, book["subtitle"], SANS,
                        15.5 * k, 21 * k, pal["paper"], "center")
    # the ladder, leaning a little
    foot = panel.y + 1.12 * INCH * k
    cell = min((y - 0.30 * INCH * k - foot) / 6.1, panel.w * 0.135)
    left = mid - 1.5 * cell - 0.10 * INCH * k
    art.ladder(c, left, foot + cell * 0.55, cell, 5, pal["paper"], pal["accent"], pal["ground"],
               pal["paper"], SANSB, tilt=-6.0)
    panel.note("ladder", *art.ladder_box(left, foot + cell * 0.55, cell, 5, tilt=-6.0))
    if tag:
        panel.text(mid, panel.y + 0.52 * INCH * k + 22 * k, tag, SANSB, 13 * k, pal["accent"],
                   "center")
    if author:
        panel.text(mid, panel.y + 0.52 * INCH * k, author, SANSB, 15 * k, pal["paper"], "center")


def sample_grid(c, x, top, size, givens, pal):
    """A small real puzzle on a cream tile."""
    pad = size * 0.045
    c.setFillColor(pal["paper"])
    c.roundRect(x - pad, top - size - pad, size + 2 * pad, size + 2 * pad, pad, stroke=0, fill=1)
    s = size / 9.0
    c.setStrokeColor(pal["ground"])
    for n in range(10):
        c.setLineWidth(1.6 if n % 3 == 0 else 0.75)
        c.line(x + n * s, top, x + n * s, top - size)
        c.line(x, top - n * s, x + size, top - n * s)
    c.setFillColor(pal["ground"])
    font_size = s * 0.60
    c.setFont(SANSB, font_size)
    for i, ch in enumerate(givens):
        if ch != "0":
            r, col = divmod(i, 9)
            c.drawCentredString(x + (col + 0.5) * s, top - (r + 0.5) * s - font_size * 0.35, ch)


def ladder_back(panel, book, data, pal, values, s=1.0):
    """Back of The Sudoku Ladder. `s` scales type, gaps and the sample grid (the
    hardcover's back board leaves less room above its barcode zones)."""
    c = panel.c
    left = panel.x + 0.85 * INCH
    width = panel.w - 1.7 * INCH
    y = panel.y + panel.h - 1.05 * INCH
    y = panel.paragraph(left, y, width, book["back_cover"]["headline"], BOLD, 34 * s, 38 * s,
                        pal["accent"])
    y -= 18 * s
    for paragraph in book["back_cover"]["paragraphs"]:
        text = paragraph
        for key, value in values.items():
            text = text.replace("{%s}" % key, str(value))
        y = panel.paragraph(left, y, width, text, SANS, 15.5 * s, 22.5 * s, pal["paper"]) - 15 * s
    size = 3.0 * INCH * s
    x = panel.x + (panel.w - size) / 2.0
    top = y - 22 * s
    sample_grid(c, x, top, size, data["puzzles"][0]["givens"], pal)
    panel.note("sample grid", x - 10, top - size - 10, x + size + 10, top + 10)
    panel.text(panel.x + panel.w / 2.0, top - size - 34 * s, "Puzzle 1. Rung 1. Only %d to go." % (
        values["puzzles"] - 1), SANSB, 12.5 * s, pal["accent"], "center")


# ------------------------------------------------------------------ the bird book

# the flock on the front, as wishes: (x, y) as fractions of the letter grid from its
# bottom-left corner, size in inches, heading in degrees. Where each bird really
# lands depends on the sample words: see flock_on_grid.
FLOCK = [
    (0.07, 0.19, 0.15, 20), (0.25, 0.35, 0.21, 25), (0.46, 0.52, 0.28, 22),
    (0.60, 0.26, 0.13, 17), (0.70, 0.71, 0.24, 28), (0.88, 0.90, 0.31, 24),
]
LOOP_RADIUS = 0.40       # of a cell: the loop round a found word
LOOP_WIDTH = 1.3
BIRD_HALO = 3.0          # rim in the ground colour round each bird on the grid
LETTER_HALF = (0.28, 0.24)  # of a cell: half the width and height a grid letter may fill
BIRD_REACH = 4.0         # cells a bird may move from its wish before it is drawn smaller


def word_boxes(placements, gx, gtop, cell):
    """Every rectangle a bird must keep off so that the circled sample words stay
    readable: the cells of each word, and for a word on a diagonal the corners
    its loop cuts off the neighbouring cells."""
    boxes = []
    # a loop on a diagonal reaches this far along the cell edges from a shared corner
    corner = cell * LOOP_RADIUS * 2 ** 0.5 + LOOP_WIDTH / 2.0
    for placement in placements:
        cells = ws.word_cells(placement)
        for r, k in cells:
            boxes.append((gx + k * cell, gtop - (r + 1) * cell, gx + (k + 1) * cell, gtop - r * cell))
        if placement["direction"] in ws.DIAGONAL:
            for (r0, k0), (r1, k1) in zip(cells, cells[1:]):
                x, y = gx + max(k0, k1) * cell, gtop - max(r0, r1) * cell
                boxes.append((x - corner, y - corner, x + corner, y + corner))
    return boxes


def flock_on_grid(placements, gx, gtop, cell, count, limits):
    """The birds of FLOCK, moved (or drawn smaller) so that none covers a letter or
    the loop of a circled word; only filler letters may lie under a bird."""
    size = cell * count
    wishes = [(gx + fx * size, gtop - size + fy * size, inches * INCH, heading)
              for fx, fy, inches, heading in FLOCK]
    return art.place_flock(wishes, limits, word_boxes(placements, gx, gtop, cell),
                           margin=BIRD_HALO + 1.0, reach=BIRD_REACH * cell, step=cell / 10.0)


def birds_front(panel, book, data, author, pal):
    c = panel.c
    mid = panel.x + panel.w / 2.0
    top = panel.y + panel.h
    inset = 0.36 * INCH
    c.setStrokeColor(pal["paper"])
    c.setLineWidth(1.5)
    c.rect(panel.x + inset, panel.y + inset, panel.w - 2 * inset, panel.h - 2 * inset, stroke=1, fill=0)
    c.setLineWidth(0.75)
    c.rect(panel.x + inset + 5, panel.y + inset + 5, panel.w - 2 * inset - 10,
           panel.h - 2 * inset - 10, stroke=1, fill=0)
    words = book["title"].split()
    lines = [words[0], " ".join(words[1:])]
    y = top - 1.42 * INCH
    for line, colour in zip(lines, (pal["paper"], pal["accent"])):
        size = art.fit_size(line, BOLD, panel.w - 2 * inset - 44, 50)
        panel.text(mid, y, line, BOLD, size, colour, "center")
        y -= size * 1.06
    y += 12
    c.setStrokeColor(pal["paper"])
    c.setLineWidth(1.0)
    c.line(mid - 1.0 * INCH, y, mid + 1.0 * INCH, y)
    y -= 12
    y = panel.paragraph(panel.x + inset + 30, y, panel.w - 2 * inset - 60, book["subtitle"], SANS,
                        11.5, 16, pal["paper"], "center")
    # a letter grid with the birds flying out of it: they take the place of filler
    # letters and never touch a circled word
    demo = data["demo"]
    count = demo["size"]
    foot = panel.y + inset + 0.62 * INCH
    room = y - 0.22 * INCH - foot
    cell = min(room / count, (panel.w - 2 * inset - 50) / count)
    size = cell * count
    gx = mid - size / 2.0
    gtop = foot + size
    found = set()
    for p in demo["placements"]:
        cells = ws.word_cells(p)
        found |= set(cells)
        (r0, c0), (r1, c1) = cells[0], cells[-1]
        art.capsule(c, gx + (c0 + 0.5) * cell, gtop - (r0 + 0.5) * cell, gx + (c1 + 0.5) * cell,
                    gtop - (r1 + 0.5) * cell, cell * LOOP_RADIUS, pal["accent"], LOOP_WIDTH)
    # the birds stay inside the frame, under the subtitle and above the author's name
    edge = inset + 5 + 6
    floor = panel.y + (inset + 0.24 * INCH + ascent(SANSB, 12) + 4 if author else edge)
    limits = (panel.x + edge, floor, panel.x + panel.w - edge, y - 3)
    flock = flock_on_grid(demo["placements"], gx, gtop, cell, count, limits)
    boxes = [art.bird_box(bx, by, half, heading, BIRD_HALO) for bx, by, half, heading in flock]

    def under_a_bird(r, k):
        """A filler letter a bird would cut in two is not drawn at all."""
        cx, cy = gx + (k + 0.5) * cell, gtop - (r + 0.5) * cell
        letter = (cx - LETTER_HALF[0] * cell, cy - LETTER_HALF[1] * cell,
                  cx + LETTER_HALF[0] * cell, cy + LETTER_HALF[1] * cell)
        return any(art.boxes_touch(letter, box) for box in boxes)

    hidden = {(r, k) for r in range(count) for k in range(count)
              if (r, k) not in found and under_a_bird(r, k)}
    art.letter_grid(c, gx, gtop, cell, demo["grid"], SANSB, cell * 0.60, pal["ground2"],
                    only=lambda r, k: (r, k) not in found and (r, k) not in hidden)
    art.letter_grid(c, gx, gtop, cell, demo["grid"], SANSB, cell * 0.60, pal["paper"],
                    only=lambda r, k: (r, k) in found)
    panel.note("letter grid", gx, foot, gx + size, gtop)
    for (bx, by, half, heading), box in zip(flock, boxes):
        art.bird(c, bx, by, half, heading, pal["paper"], halo=pal["ground"], halo_width=BIRD_HALO)
        panel.note("bird", *box)
    if author:
        panel.text(mid, panel.y + inset + 0.24 * INCH, author, SANSB, 12, pal["paper"], "center")
    return {"front_grid_pt": [round(v, 2) for v in (gx, foot, gx + size, gtop)],
            "front_birds_pt": [[round(v, 1) for v in box] for box in boxes],
            "front_letters_not_drawn": [list(cell_at) for cell_at in sorted(hidden)]}


def birds_back(panel, book, data, pal, values, s=1.0):
    """Back of the bird book. `s` scales type and gaps, as in ladder_back."""
    c = panel.c
    left = panel.x + 0.62 * INCH
    width = panel.w - 1.24 * INCH
    y = panel.y + panel.h - 0.78 * INCH
    y = panel.paragraph(left, y, width, book["back_cover"]["headline"], BOLD, 23 * s, 27 * s,
                        pal["accent"])
    y -= 14 * s
    for paragraph in book["back_cover"]["paragraphs"]:
        text = paragraph
        for key, value in values.items():
            text = text.replace("{%s}" % key, str(value))
        y = panel.paragraph(left, y, width, text, SANS, 12.5 * s, 18 * s, pal["paper"]) - 11 * s
    y -= 8 * s
    c.setStrokeColor(pal["accent"])
    c.setLineWidth(0.9)
    c.line(left, y, left + width, y)
    y -= 14 * s
    top_of_list = y
    for habitat in data["habitats"]:
        y -= 17 * s
        panel.text(left, y, habitat["title"].upper(), SANSB, 10 * s, pal["accent"])
    middle = (top_of_list + y) / 2.0
    for dx, dy, inches, heading in ((0.70, 0.02, 0.30, 24), (0.85, 0.50, 0.21, 30),
                                    (0.88, -0.52, 0.15, 18)):
        bx, by = panel.x + dx * panel.w, middle + dy * inches * 4 * INCH
        art.bird(c, bx, by, inches * INCH, heading, pal["paper"])
        r = inches * INCH * 1.35
        panel.note("bird", bx - r, by - r, bx + r, by + r)


# ------------------------------------------------------------------ batch 2: Book 2 of the ladder


def badge(panel, cx, cy, text, size, fill, ink):
    """A rounded label, centred on (cx, cy)."""
    c = panel.c
    w = text_width(text, SANSB, size) + size * 1.1
    h = size * 1.75
    c.setFillColor(fill)
    c.roundRect(cx - w / 2.0, cy - h / 2.0, w, h, h * 0.28, stroke=0, fill=1)
    panel.text(cx, cy - size * 0.36, text, SANSB, size, ink, "center")
    panel.note("badge", cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def ladder2_front(panel, book, author, pal):
    """Front of Book 2: the ladder of Book 1, ten rungs, the five climbed in Book 1
    held back, and a BOOK 2 badge."""
    c = panel.c
    mid = panel.x + panel.w / 2.0
    top = panel.y + panel.h
    words = book["cover_title"].split()
    first, last = " ".join(words[:-1]), words[-1]
    size1 = art.fit_size(first, BOLD, panel.w * 0.78, 60)
    size2 = art.fit_size(last, BOLD, panel.w * 0.78, 112)
    y = top - 0.78 * INCH - size1 * 0.70
    panel.text(mid, y, first, BOLD, size1, pal["paper"], "center")
    y -= size2 * 0.86
    panel.text(mid, y, last, BOLD, size2, pal["accent"], "center")
    y -= 26
    c.setStrokeColor(pal["paper"])
    c.setLineWidth(1.4)
    c.line(mid - 1.6 * INCH, y, mid + 1.6 * INCH, y)
    y -= 15
    y = panel.paragraph(panel.x + panel.w * 0.11, y, panel.w * 0.78, book["subtitle"], SANS, 15.5, 21,
                        pal["paper"], "center")
    rows = book["ladder_rungs"]
    foot = panel.y + 1.12 * INCH
    cell = min((y - 0.30 * INCH - foot) / (rows + 1.1), panel.w * 0.135)
    left = mid - 1.5 * cell - 0.55 * INCH
    base = foot + cell * 0.55
    art.ladder(c, left, base, cell, rows, pal["paper"], pal["accent"], pal["ground"], pal["paper"], SANSB,
               tilt=-6.0, faint=5, faint_colour=pal["faint"])
    panel.note("ladder", *art.ladder_box(left, base, cell, rows, tilt=-6.0))
    badge(panel, mid + 1.75 * INCH, base + cell * 7.3, book["badge"], 26, pal["accent"], pal["ground"])
    if author:
        panel.text(mid, panel.y + 0.52 * INCH, author, SANSB, 15, pal["paper"], "center")
    return {"ladder_cell_in": round(cell / INCH, 3)}


def ladder2_back(panel, book, data, pal, values):
    c = panel.c
    left = panel.x + 0.85 * INCH
    width = panel.w - 1.7 * INCH
    y = panel.y + panel.h - 1.05 * INCH
    y = panel.paragraph(left, y, width, book["back_cover"]["headline"], BOLD, 34, 38, pal["accent"])
    y -= 18
    for paragraph in book["back_cover"]["paragraphs"]:
        y = panel.paragraph(left, y, width, metadata_fill(paragraph, values), SANS, 15.5, 22.5,
                            pal["paper"]) - 15
    sample = data["cover_sample"]
    size = 2.8 * INCH
    x = panel.x + (panel.w - size) / 2.0
    top = y - 18
    sample_grid(c, x, top, size, sample["givens"], pal)
    panel.note("sample grid", x - 10, top - size - 10, x + size + 10, top + 10)
    caption = metadata_fill(book["back_cover"]["sample_caption"], dict(values, rung=sample["rung"]))
    panel.text(panel.x + panel.w / 2.0, top - size - 32, caption, SANSB, 12.5, pal["accent"], "center")


def ladder2_cover(c, g, front, back, book, data, author, pal, values):
    step = g["trim_w"] / 9.0
    lattice(c, g["front_x"], 0, g["width"], g["height"], g["front_x"] + step / 2.0,
            g["y"] - step / 2.0, step, pal["ground2"])
    art_info = ladder2_front(front, book, author, pal)
    ladder2_back(back, book, data, pal, values)
    return art_info


def metadata_fill(text, values):
    for key, value in values.items():
        text = text.replace("{%s}" % key, str(value))
    return text


# ------------------------------------------------------------------ batch 2: Garden Nonograms

COVER_HALF = 8  # rows of the front picture already solved


def garden_front(panel, book, data, author, pal):
    c = panel.c
    mid = panel.x + panel.w / 2.0
    top = panel.y + panel.h
    first, last = book["title"].split()
    size1 = art.fit_size(first, BOLD, panel.w * 0.70, 74)
    size2 = art.fit_size(last, BOLD, panel.w * 0.78, 74)
    y = top - 0.72 * INCH - size1 * 0.72
    panel.text(mid, y, first, BOLD, size1, pal["paper"], "center")
    y -= size2 * 0.92
    panel.text(mid, y, last, BOLD, size2, pal["accent"], "center")
    y -= 24
    c.setStrokeColor(pal["paper"])
    c.setLineWidth(1.4)
    c.line(mid - 1.6 * INCH, y, mid + 1.6 * INCH, y)
    y -= 14
    y = panel.paragraph(panel.x + panel.w * 0.13, y, panel.w * 0.74, book["subtitle"], SANS, 14, 19,
                        pal["paper"], "center")
    cover = data["demo"]["cover"]
    n = len(cover["solution"])
    size = 13.0
    deepest = max(len(cl) or 1 for cl in cover["col_clues"])
    widest = max(art.clue_text_width(cl, SANSB, size) for cl in cover["row_clues"])
    pad = 0.22 * INCH
    floor = panel.y + 0.95 * INCH
    room_h = y - 0.30 * INCH - floor - 2 * pad - (deepest * size * 1.12 + size * 0.5)
    room_w = panel.w - 2 * 0.62 * INCH - 2 * pad - widest - size * 0.5
    cell = min(room_h / n, room_w / n, 0.34 * INCH)
    block_w = widest + size * 0.45 + n * cell
    block_h = deepest * size * 1.12 + size * 0.3 + n * cell
    x0 = mid - block_w / 2.0
    gx = x0 + widest + size * 0.45
    gtop = floor + pad + n * cell + (room_h - n * cell) * 0.5
    c.setFillColor(pal["paper"])
    c.roundRect(x0 - pad, gtop - n * cell - pad, block_w + 2 * pad, block_h + 2 * pad, pad * 0.6,
                stroke=0, fill=1)
    box = art.nonogram(c, gx, gtop, cell, cover["row_clues"], cover["col_clues"], SANSB, size,
                       pal["ink"], shade=pal["shade"], rows=cover["solution"],
                       solved_rows=range(COVER_HALF), dot=pal["ink"])
    panel.note("nonogram", x0 - pad, gtop - n * cell - pad, x0 + block_w + pad, gtop - n * cell + block_h + pad)
    if author:
        panel.text(mid, panel.y + 0.52 * INCH, author, SANSB, 15, pal["paper"], "center")
    return {"front_picture": cover["name"], "front_cell_in": round(cell / INCH, 3),
            "front_rows_solved": COVER_HALF, "front_clue_pt": size,
            "front_nonogram_pt": [round(v, 1) for v in box]}


def garden_back(panel, book, data, pal, values):
    c = panel.c
    left = panel.x + 0.85 * INCH
    width = panel.w - 1.7 * INCH
    y = panel.y + panel.h - 1.0 * INCH
    y = panel.paragraph(left, y, width, book["back_cover"]["headline"], BOLD, 30, 34, pal["accent"])
    y -= 16
    for paragraph in book["back_cover"]["paragraphs"]:
        y = panel.paragraph(left, y, width, metadata_fill(paragraph, values), SANS, 15, 21.5,
                            pal["paper"]) - 13
    sample = data["demo"]["back"]
    n = len(sample["solution"])
    size = 12.0
    cell = 0.21 * INCH
    deepest = max(len(cl) or 1 for cl in sample["col_clues"])
    widest = max(art.clue_text_width(cl, SANSB, size) for cl in sample["row_clues"])
    pad = 0.18 * INCH
    block_w = widest + size * 0.45 + n * cell
    block_h = deepest * size * 1.12 + size * 0.3 + n * cell
    x0 = panel.x + (panel.w - block_w) / 2.0
    gx = x0 + widest + size * 0.45
    gtop = y - 18 - pad - (block_h - n * cell)
    c.setFillColor(pal["paper"])
    c.roundRect(x0 - pad, gtop - n * cell - pad, block_w + 2 * pad, block_h + 2 * pad, pad * 0.6,
                stroke=0, fill=1)
    art.nonogram(c, gx, gtop, cell, sample["row_clues"], sample["col_clues"], SANSB, size, pal["ink"])
    panel.note("sample", x0 - pad, gtop - n * cell - pad, x0 + block_w + pad, gtop - n * cell + block_h + pad)
    caption = metadata_fill(book["back_cover"]["sample_caption"], values)
    panel.text(panel.x + panel.w / 2.0, gtop - n * cell - pad - 24, caption, SANSB, 12.5, pal["paper"],
               "center")


def garden_cover(c, g, front, back, book, data, author, pal, values):
    art_info = garden_front(front, book, data, author, pal)
    garden_back(back, book, data, pal, values)
    return art_info


BOOK2_COVERS = {"ladder2": ladder2_cover, "garden": garden_cover}


# ------------------------------------------------------------------ assembly


def build(book, data, author, pages, path, font_dir=None):
    """Write the cover PDF. Returns its geometry and the checks it passed."""
    layout.register_fonts(font_dir)
    g = geometry(book, pages)
    pal = PALETTES[book["cover"]]
    c = layout.new_canvas(path, g["width"], g["height"])
    c.setTitle(book["title"] + " (cover)")
    c.setAuthor(author)
    c.setCreator("puzzlebooks")
    c.setFillColor(pal["ground"])
    c.rect(0, 0, g["width"], g["height"], stroke=0, fill=1)
    back = Panel(c, g["back_x"], g["y"], g["trim_w"], g["trim_h"], "back cover")
    front = Panel(c, g["front_x"], g["y"], g["trim_w"], g["trim_h"], "front cover")
    front_art = {}
    values = {"puzzles": len(data["puzzles"]), "pages": pages}
    totals = data.get("totals", {})
    values.update({"names": "{:,}".format(totals.get("names_to_find", 0)),
                   "birds": totals.get("different_birds", "")})
    if book["cover"] == "ladder":
        # the lattice runs into the bleed on the three outer sides of the front
        step = g["trim_w"] / 9.0  # half a step off, so no line falls on a trim edge or the fold
        lattice(c, g["front_x"], 0, g["width"], g["height"], g["front_x"] + step / 2.0,
                g["y"] - step / 2.0, step, pal["ground2"])
        ladder_front(front, book, author, pal)
        ladder_back(back, book, data, pal, values)
    elif book["cover"] in BOOK2_COVERS:
        front_art = BOOK2_COVERS[book["cover"]](c, g, front, back, book, data, author, pal, values)
    else:
        front_art = birds_front(front, book, data, author, pal)
        birds_back(back, book, data, pal, values)
    if book["cover"] in BOOK2_COVERS:
        spine = spine_text(c, g, pages, book.get("cover_title", book["title"]), author, pal["paper"],
                           pal["accent"], max_size=book.get("spine_max_pt", 12.0),
                           extra=book.get("badge"))
    else:
        spine = spine_text(c, g, pages, book["title"], author, pal["paper"], pal["accent"])
    safe = SAFE_IN * INCH
    front.check(safe)
    back.check(safe, g["barcode_zones"])
    c.showPage()
    c.save()
    return dict(front_art, **{
        "width_in": round(g["width"] / INCH, 4),
        "height_in": round(g["height"] / INCH, 4),
        "width_pt": round(g["width"], 2),
        "height_pt": round(g["height"], 2),
        "spine_in": round(g["spine"] / INCH, 4),
        "spine_text": spine,
        "barcode_zones_pt": [[round(v, 1) for v in zone] for zone in g["barcode_zones"]],
        "text_inset_in": SAFE_IN,
    })


def printable_cover_page(doc, book, data, author):
    """First page of the printable edition: the front cover design on a full page."""
    page = doc.new_page()
    page.numbered = False
    page.empty = False
    c = doc.c
    pal = PALETTES[book["cover"]]
    c.setFillColor(pal["ground"])
    c.rect(0, 0, doc.width, doc.height, stroke=0, fill=1)
    panel = Panel(c, 0, 0, doc.width, doc.height, "printable cover")
    step = doc.width / 9.0
    lattice(c, 0, 0, doc.width, doc.height, step / 2.0, -step / 2.0, step, pal["ground2"],
            doc.height / (11 * INCH))
    ladder_front(panel, book, author, pal, tag="PRINTABLE EDITION")
    panel.check(SAFE_IN * INCH)
    return page


# ------------------------------------------------------------------ hardcover


def hc_geometry(book, pages):
    """The hardcover cover of `book` in points: kdp.hc_cover_geometry, converted."""
    tw, th = book["hardcover"]["trim_in"]
    g = kdp.hc_cover_geometry(tw, th, pages, book.get("paper", "white"))
    out = dict(g)
    for key, value in g.items():
        if isinstance(value, float) and key not in ("pages",):
            out[key] = value * INCH
        elif key.endswith(("_safe", "_box")):
            out[key] = tuple(v * INCH for v in value)
    out["barcode_zones"] = [tuple(v * INCH for v in zone) for zone in g["barcode_zones"]]
    out["inches"] = g
    return out


def design_panel(c, safe, name):
    """The rectangle the paperback layouts are drawn into: the board's safe area grown
    by SAFE_IN, so that a layout keeping SAFE_IN from its panel edges keeps the full
    hardcover distances from the board edges and the spine folds."""
    pad = SAFE_IN * INCH
    x0, y0, x1, y1 = safe
    return Panel(c, x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, name)


BACK_SCALES = [round(1.0 - 0.02 * k, 2) for k in range(16)]  # 1.00 down to 0.70


def hardcover_view(book):
    """The book as its hardcover shows it: the back-cover text gets the same edits as
    the hardcover description (where they apply), then the cover's own edits (each must
    match exactly once), such as non-breaking spaces that keep "6 x 9" on one line."""
    view = dict(book, back_cover=dict(book["back_cover"]))
    paragraphs = list(book["back_cover"]["paragraphs"])
    for old, new in book["hardcover"].get("description_replace", []):
        paragraphs = [p.replace(old, new) for p in paragraphs]
    for old, new in book["hardcover"].get("cover_replace", []):
        hits = sum(p.count(old) for p in paragraphs)
        if hits != 1:
            raise CoverError("%r occurs %d times on the back cover" % (old, hits))
        paragraphs = [p.replace(old, new) for p in paragraphs]
    view["back_cover"]["paragraphs"] = paragraphs
    return view


def back_scale(draw_back, g, book, data, pal, values):
    """The largest scale at which the back layout stays inside the back board's safe
    area and off both barcode zones, found by drawing it on a scratch canvas."""
    import io

    for scale in BACK_SCALES:
        scratch = layout.new_canvas(io.BytesIO(), g["width"], g["height"])
        panel = design_panel(scratch, g["back_safe"], "back board")
        draw_back(panel, book, data, pal, values, s=scale)
        try:
            panel.check_rect(g["back_safe"], g["barcode_zones"])
            return scale
        except CoverError:
            continue
    raise CoverError("the back cover does not fit above the barcode zones even at %.2f" % scale)


def build_hardcover(book, data, author, pages, path, font_dir=None):
    """Write the case-laminate cover PDF of `book`: back board, spine and front board
    with the wrap round them, the paperback's design re-laid on the hardcover sizes.
    Returns its geometry and the checks it passed."""
    layout.register_fonts(font_dir)
    g = hc_geometry(book, pages)
    pal = PALETTES[book["cover"]]
    c = layout.new_canvas(path, g["width"], g["height"])
    c.setTitle(book["title"] + " (hardcover cover)")
    c.setAuthor(author)
    c.setCreator("puzzlebooks")
    c.setFillColor(pal["ground"])
    c.rect(0, 0, g["width"], g["height"], stroke=0, fill=1)  # runs to the edge of the file
    back = design_panel(c, g["back_safe"], "back board")
    front = design_panel(c, g["front_safe"], "front board")
    values = {"puzzles": len(data["puzzles"]), "pages": pages}
    totals = data.get("totals", {})
    values.update({"names": "{:,}".format(totals.get("names_to_find", 0)),
                   "birds": totals.get("different_birds", "")})
    front_art = {}
    book = hardcover_view(book)
    draw_back = ladder_back if book["cover"] == "ladder" else birds_back
    scale = back_scale(draw_back, g, book, data, pal, values)
    if book["cover"] == "ladder":
        # the faint lattice is background: it runs over the front board and its wrap
        step = g["board_w"] / 9.0  # half a step off, so no line falls on a board edge
        lattice(c, g["front_x0"], 0, g["width"], g["height"], g["front_x0"] + step / 2.0,
                g["board_y0"] - step / 2.0, step, pal["ground2"])
        ladder_front(front, book, author, pal)
    else:
        front_art = birds_front(front, book, data, author, pal)
    draw_back(back, book, data, pal, values, s=scale)
    on_spine = {"spine_x": g["spine_x0"], "spine": g["spine"], "y": g["board_y0"],
                "trim_h": g["board_h"]}
    spine = spine_text(c, on_spine, pages, book["title"], author, pal["paper"], pal["accent"])
    if spine and spine["clearance_in"] < kdp.HC_SPINE_MARGIN_IN + SPINE_EXTRA_IN - 0.001:
        raise CoverError("spine text is closer than %.3f in to a spine fold" % (
            kdp.HC_SPINE_MARGIN_IN + SPINE_EXTRA_IN))
    front.check(SAFE_IN * INCH)
    back.check(SAFE_IN * INCH, g["barcode_zones"])
    front.check_rect(g["front_safe"])
    back.check_rect(g["back_safe"], g["barcode_zones"])
    c.showPage()
    c.save()
    inches = g["inches"]
    return dict(front_art, **{
        "binding": "hardcover",
        "back_scale": scale,
        "width_in": round(inches["width"], 4),
        "height_in": round(inches["height"], 4),
        "width_pt": round(g["width"], 2),
        "height_pt": round(g["height"], 2),
        "spine_in": round(inches["spine"], 4),
        "board_in": [round(inches["board_w"], 4), round(inches["board_h"], 4)],
        "wrap_in": round(inches["wrap"], 4),
        "hinge_in": round(inches["hinge"], 4),
        "spine_text": spine,
        "front_safe_pt": [round(v, 1) for v in g["front_safe"]],
        "back_safe_pt": [round(v, 1) for v in g["back_safe"]],
        "barcode_zones_pt": [[round(v, 1) for v in zone] for zone in g["barcode_zones"]],
        "text_inset_from_board_edge_in": kdp.HC_TEXT_INSET_IN,
        "text_clearance_from_spine_fold_in": kdp.HC_FOLD_CLEAR_IN,
    })
