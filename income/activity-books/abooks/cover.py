"""The full-colour wraparound cover: back | spine | front, sized by KDP's formula.

Everything is vector. Text boxes are recorded as they are drawn and checked at the
end: at least 0.25 in inside every trim line, at least 0.0625 in from the spine
edges, never in the barcode box. The four pictures on the back are drawn by the
interior's own functions (maze walls, word grid, hidden scene, coloring picture).
"""
from reportlab.pdfbase.pdfmetrics import getAscent, getDescent
from reportlab.pdfgen import canvas as rl_canvas

from . import fonts, hidden, interior, library, reuse
from .layout import BOLD, REGULAR, width, wrap
from .shapes import paint, place

INCH = 72.0
SAFE = 0.25 * INCH
SPINE_CLEAR = 0.0625 * INCH
BARCODE = (2.0 * INCH, 1.2 * INCH)
BARCODE_OFFSET = 0.25 * INCH
SPINE_SIZE = 8.0
SPINE_MIN = 7.0           # smaller than this the spine stays blank


class CoverError(Exception):
    pass


def geometry(book, pages):
    kdp = reuse.kdp()
    tw, th = book["trim_in"]
    w_in, h_in = kdp.cover_size(tw, th, pages)
    bleed = kdp.BLEED_IN * INCH
    spine = kdp.spine_width(pages) * INCH
    g = {"width": w_in * INCH, "height": h_in * INCH, "bleed": bleed, "spine": spine,
         "trim_w": tw * INCH, "trim_h": th * INCH, "back_x": bleed,
         "spine_x": bleed + tw * INCH, "front_x": bleed + tw * INCH + spine, "y": bleed}
    bx1 = g["spine_x"] - BARCODE_OFFSET
    by0 = g["y"] + BARCODE_OFFSET
    g["barcode"] = (bx1 - BARCODE[0], by0, bx1, by0 + BARCODE[1])
    return g


class Cover:
    def __init__(self, c, g, palette):
        self.c, self.g, self.pal = c, g, palette
        self.boxes = []                 # (what, x0, y0, x1, y1, zone)

    def rgb(self, name):
        return self.pal[name]

    def text(self, s, x, y, size, font=REGULAR, colour="w", align="left", zone="front"):
        w = width(s, size, font)
        x0 = x - (w / 2 if align == "center" else w if align == "right" else 0)
        self.c.setFillColorRGB(*self.rgb(colour))
        self.c.setFont(font, size)
        self.c.drawString(x0, y, s)
        self.boxes.append((s, x0, y + getDescent(font, size), x0 + w,
                           y + getAscent(font, size), zone))
        return w

    def para(self, s, x, y_top, max_w, size, font=REGULAR, colour="w", align="left",
             leading=None, zone="front"):
        leading = leading or size * 1.3
        y = y_top - size
        for ln in wrap(s, size, max_w, font):
            xx = x + max_w / 2 if align == "center" else x
            self.text(ln, xx, y, size, font, colour, align, zone)
            y -= leading
        return y + leading - size * 0.3

    def rect(self, x0, y0, x1, y1, fill, r=0, stroke=None, lw=2.0):
        c = self.c
        c.setFillColorRGB(*self.rgb(fill))
        if stroke:
            c.setStrokeColorRGB(*self.rgb(stroke))
            c.setLineWidth(lw)
        if r:
            c.roundRect(x0, y0, x1 - x0, y1 - y0, r, stroke=1 if stroke else 0, fill=1)
        else:
            c.rect(x0, y0, x1 - x0, y1 - y0, stroke=1 if stroke else 0, fill=1)

    def art(self, drawing, frame, lw=2.4):
        paint(self.c, drawing, frame, lw=lw, palette=self.pal, ink="k", min_lw=1.2)

    def check(self):
        g = self.g
        y0, y1 = g["y"] + SAFE, g["y"] + g["trim_h"] - SAFE
        zones = {"back": (g["back_x"] + SAFE, g["spine_x"] - SAFE),
                 "front": (g["front_x"] + SAFE, g["front_x"] + g["trim_w"] - SAFE),
                 "spine": (g["spine_x"] + SPINE_CLEAR, g["front_x"] - SPINE_CLEAR)}
        faults = []
        bx0, by0, bx1, by1 = g["barcode"]
        for what, x0, by, x1, ty, zone in self.boxes:
            lo, hi = zones[zone]
            if zone == "spine":
                # spine text runs down the spine: its x extent is the line height
                if x0 < lo - 0.01 or x1 > hi + 0.01:
                    faults.append("spine text %r is closer than 0.0625 in to the spine edge" % what)
                if by < y0 or ty > y1:
                    faults.append("spine text %r is too near the top or bottom" % what)
                continue
            if x0 < lo - 0.01 or x1 > hi + 0.01 or by < y0 - 0.01 or ty > y1 + 0.01:
                faults.append("%s text %r is closer than 0.25 in to a trim line" % (zone, what))
            if x0 < bx1 and x1 > bx0 and by < by1 and ty > by0:
                faults.append("%r is in the barcode box" % what)
        return faults


def counts_line(counts):
    return ("Inside: %(mazes)d mazes, %(hidden)d hidden-picture pages, %(wordsearch)d word "
            "searches, %(dots)d dot-to-dot pictures, %(coloring)d coloring pages and the answers "
            "to every puzzle." % counts)


def front(cv, book, author, counts):
    g, c = cv.g, cv.c
    x0, x1 = g["front_x"], g["front_x"] + g["trim_w"]
    top = g["y"] + g["trim_h"]
    cx = (x0 + x1) / 2
    inner_w = g["trim_w"] - 2 * SAFE - 24
    y = top - SAFE - 14
    for ln in wrap(book["title"], 54, inner_w, BOLD):
        y -= 54
        cv.text(ln, cx, y, 54, BOLD, "w", "center")
    short = book["subtitle"].split(":")[0]
    y = cv.para(short, x0 + SAFE + 12, y - 20, inner_w, 24, REGULAR, "accent", "center")
    # from the bottom up: author, the Hebrew line, the list of activities
    yb = g["y"] + SAFE + 12
    cv.text(author, cx, yb, 20, REGULAR, "w", "center")
    yb += 40
    cv.text("and first Hebrew words", cx, yb, 18, REGULAR, "accent", "center")
    acts = ["Mazes \u00b7 Hidden Pictures \u00b7 Word Searches", "Dot-to-Dot \u00b7 Coloring Pages"]
    for ln in reversed(acts):
        yb += 26
        cv.text(ln, cx, yb, 20, BOLD, "w", "center")
    panel_top, panel_bottom = y - 14, yb + 30
    cv.rect(x0 + 0.45 * INCH, panel_bottom, x1 - 0.45 * INCH, panel_top, "panel", 24)
    pw = x1 - x0 - 0.9 * INCH
    ph = panel_top - panel_bottom
    main, *others = book["cover_art"]
    cv.art(library.get(main), (cx - pw * 0.34, panel_bottom + ph * 0.13, pw * 0.68, ph * 0.76))
    spots = [(0.16, 0.16), (0.84, 0.16), (0.84, 0.85)]
    for name, (fx, fy) in zip(others, spots):
        s = min(pw, ph) * 0.27
        cv.art(library.get(name), (x0 + 0.45 * INCH + pw * fx - s / 2,
                                   panel_bottom + ph * fy - s / 2, s, s), lw=2.0)
    # the ages badge, top left of the picture panel
    bx, by, r = x0 + 0.45 * INCH + 58, panel_top - 54, 46
    c.setFillColorRGB(*cv.rgb("accent"))
    c.setStrokeColorRGB(*cv.rgb("k"))
    c.setLineWidth(2.5)
    c.circle(bx, by, r, stroke=1, fill=1)
    cv.text("Ages", bx, by + 4, 20, BOLD, "k", "center")
    cv.text("4-8", bx, by - 20, 24, BOLD, "k", "center")


def thumb_card(cv, x0, y0, w, h, label):
    cv.rect(x0, y0, x0 + w, y0 + h, "w", 10, "k", 2.0)
    cv.text(label, x0 + w / 2, y0 + 10, 13, BOLD, "k", "center", zone="back")


def thumbnails(cv, book, content, ctx, x0, y0, w, h):
    """Four little pictures of the inside, drawn by the interior's own functions."""
    c = cv.c
    gap = 14
    tw, th = (w - gap) / 2, (h - gap) / 2
    labels = ["a maze", "a word search", "a hidden picture", "a coloring page"]
    for k, label in enumerate(labels):
        bx = x0 + (k % 2) * (tw + gap)
        by = y0 + (1 - k // 2) * (th + gap)
        thumb_card(cv, bx, by, tw, th, label)
        ix0, iy0, iw, ih = bx + 12, by + 30, tw - 24, th - 42
        c.saveState()
        if k == 0:
            m = content["mazes"][len(content["mazes"]) // 2]
            cols, rows = m["geom"]["cols"], m["geom"]["rows"]
            s = min(iw / cols, ih / rows)
            gm = {"cell": s, "left": ix0 + (iw - cols * s) / 2, "top": iy0 + (ih + rows * s) / 2}
            interior.maze_walls(c, m, gm, 1.4)
        elif k == 1:
            ws = content["wordsearches"][0]
            n = ws["size"]
            cell = min(iw / n, ih / n) * 0.92
            interior.ws_grid(c, ws, ix0 + (iw - n * cell) / 2, iy0 + (ih + n * cell) / 2 - 2,
                             cell, max(8.0, cell * 0.62), found=False)
        elif k == 2:
            hp = content["hidden"][5]
            sx0, sy0, sx1, sy1 = hp["scene_box"]
            s = min(iw / (sx1 - sx0), ih / (sy1 - sy0))
            ox = ix0 + iw / 2 - (sx0 + sx1) / 2 * s
            oy = iy0 + ih / 2 - (sy0 + sy1) / 2 * s
            for it in hp["items"]:
                paint(c, hidden.placed(library.get, it), lw=1.0, min_lw=0.8,
                      transform=(s, ox, oy))
        else:
            art = book["coloring"][4]["art"]
            paint(c, library.get(art), (ix0, iy0, iw, ih), lw=1.0, min_lw=0.8)
        c.restoreState()


def back(cv, book, content, counts, ctx):
    g = cv.g
    x0, x1 = g["back_x"], g["spine_x"]
    top = g["y"] + g["trim_h"]
    inner_w = g["trim_w"] - 2 * SAFE - 30
    lx = x0 + SAFE + 15
    y = cv.para(book["back_blurb"], lx, top - SAFE - 24, inner_w, 18, REGULAR, "w",
                leading=26, zone="back")
    th = 4.9 * INCH
    thumbnails(cv, book, content, ctx, lx, y - 30 - th, inner_w, th)
    y = y - 30 - th - 26
    y = cv.para(counts_line(counts), lx, y, inner_w, 16, BOLD, "accent", leading=22, zone="back")
    cv.para("%d pages · 8.5 x 11 in · %s" % (counts["pages"], book["ages"]), lx, y - 10,
            inner_w, 15, REGULAR, "w", zone="back")
    bx0, by0, bx1, by1 = g["barcode"]
    cv.rect(bx0, by0, bx1, by1, "w")           # left empty: KDP prints the barcode here


def spine_band(title, author, size):
    """Lowest and highest ink of the spine line (title bold, author regular)."""
    a, b = fonts.ink_band(BOLD, title, size)
    c, d = fonts.ink_band(REGULAR, author, size)
    return min(a, c), max(b, d)


def spine(cv, book, author):
    """Title and author down the spine at SPINE_SIZE, shrunk to SPINE_MIN at the least,
    sized by the real ink of the letters; the spine stays blank when even that does not
    fit 0.0625 in inside both spine edges. Returns the size used (0 for blank)."""
    g, c = cv.g, cv.c
    cx = g["spine_x"] + g["spine"] / 2
    room = g["spine"] - 2 * SPINE_CLEAR
    size = SPINE_SIZE
    while size >= SPINE_MIN:
        lo, hi = spine_band(book["title"], author, size)
        if hi - lo <= room:
            break
        size -= 0.25
    else:
        return 0.0
    gap = 24.0
    title_w = width(book["title"], size, BOLD)
    author_w = width(author, size, REGULAR)
    top = g["y"] + g["trim_h"] - SAFE - 30
    v0 = -(lo + hi) / 2                       # baseline that centres the ink on the spine
    base = cx + v0                            # the baseline, in page x after the rotation
    c.saveState()
    c.translate(cx, top)
    c.rotate(-90)                             # reads from top to bottom, as US books do
    c.setFillColorRGB(*cv.rgb("w"))
    c.setFont(BOLD, size)
    c.drawString(0, v0, book["title"])
    c.setFillColorRGB(*cv.rgb("accent"))
    c.setFont(REGULAR, size)
    c.drawString(title_w + gap, v0, author)
    c.restoreState()
    cv.boxes.append((book["title"], base + lo, top - title_w - gap - author_w,
                     base + hi, top, "spine"))
    return size


def build(path, book, content, counts, author, ctx):
    """Write cover.pdf. Returns (geometry, list of faults)."""
    g = geometry(book, counts["pages"])
    c = rl_canvas.Canvas(path, pagesize=(g["width"], g["height"]), invariant=1,
                         pageCompression=1, initialFontName=REGULAR)
    c.setTitle(book["title"] + " (cover)")
    c.setAuthor(author)
    c.setCreator("activity-books")
    pal = {k: tuple(v) for k, v in book["palette"].items()}
    cv = Cover(c, g, pal)
    # one background colour runs across back, spine and front, so a spine that lands a
    # little off its fold (KDP allows 0.0625 in either way) shows no stripe of colour
    cv.rect(0, 0, g["width"], g["height"], "background")
    ctx.c = c
    front(cv, book, author, counts)
    back(cv, book, content, counts, ctx)
    size = spine(cv, book, author)
    c.showPage()
    c.save()
    faults = cv.check()
    if counts["pages"] >= 100 and size < SPINE_MIN:
        faults.append("the spine has no title at %d pages" % counts["pages"])
    return g, faults
