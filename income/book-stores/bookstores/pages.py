"""Pages made in code for the home-print files: the cover and the readme page of an
imposed book, and the first and last pages of the free sampler. Liberation fonts,
reader text at 16 pt or larger, flat 0.75 in margins, no images."""
from . import config

INCH = 72.0
MARGIN = 0.75 * INCH
BODY, LEAD = 16, 22
TAG = "PRINTABLE EDITION"
# where the tag goes on each front design. As on the generator's own printable edition
# (ladder_front), it sits above the author's name, which is drawn here (15 pt, as the
# generator does) at (author baseline in inches, tag size): 0.52 in on Book 2 as on its
# paperback, 0.42 in on Garden to clear its picture. The bird front has no room under its
# grid, so its tag goes at the top, centred between the frame and the title.
TAG_AT = {"ladder2": (0.52, 13), "garden": (0.42, 12), "birds": (None, 12)}
TAG_ABOVE_AUTHOR = 20  # pt from the author's baseline to the tag's


def boxes_touch(a, b):
    return a[1] < b[3] and a[3] > b[1] and a[2] < b[4] and a[4] > b[2]


def printable_cover(mods, book, data, sheet, path, author, subtitle_cut=None, font_dir=None):
    """Page 1 of an imposed home-print file: the paperback's front design drawn again
    by the generator's own code at the sheet size, the ground to every edge, with
    PRINTABLE EDITION on it and without a clause of the subtitle that is true only of
    the paperback (`subtitle_cut`, which must end the subtitle). The design is drawn
    at the paperback's height and scaled to the sheet's, so its type keeps its
    proportions; the panel takes the sheet's width."""
    cover, layout = mods["pdf_cover"], mods["layout"]
    layout.register_fonts(font_dir)
    book = dict(book)
    if subtitle_cut:
        if not book["subtitle"].endswith(subtitle_cut):
            raise SystemExit("%s: the subtitle no longer ends with %r; check the printable cover"
                             % (book["title"], subtitle_cut))
        book["subtitle"] = book["subtitle"][:-len(subtitle_cut)]
    kind = book["cover"]
    if kind not in TAG_AT:
        raise SystemExit("no printable cover for the %r design" % kind)
    pal = cover.PALETTES[kind]
    c = layout.new_canvas(path, sheet[0], sheet[1])
    c.setTitle(book["title"] + " (printable edition)")
    c.setAuthor(author)
    c.setCreator("book-stores")
    c.setFillColor(pal["ground"])
    c.rect(0, 0, sheet[0], sheet[1], stroke=0, fill=1)
    k = sheet[1] / (book["trim_in"][1] * INCH)
    w, h = sheet[0] / k, sheet[1] / k
    c.saveState()
    c.scale(k, k)
    panel = cover.Panel(c, 0, 0, w, h, "printable cover")
    author_in, size = TAG_AT[kind]
    if kind == "birds":
        cover.birds_front(panel, book, data, author, pal)
    elif kind == "ladder2":
        step = w / 9.0
        cover.lattice(c, 0, 0, w, h, step / 2.0, -step / 2.0, step, pal["ground2"])
        cover.ladder2_front(panel, book, None, pal)
    else:
        cover.garden_front(panel, book, data, None, pal)
    if author_in is None:
        drawn = list(panel.boxes)
        frame = h - 0.36 * INCH - 5          # the inner line of the bird front's frame
        title_top = drawn[0][4]              # the first box drawn is the title's first line
        cap = layout.ascent("Sans-Bold", size) * 0.72
        y = (frame + title_top) / 2.0 - cap / 2.0
    else:
        if author:
            panel.text(w / 2.0, author_in * INCH, author, "Sans-Bold", 15, pal["paper"], "center")
        drawn = list(panel.boxes)
        y = author_in * INCH + TAG_ABOVE_AUTHOR
    panel.text(w / 2.0, y, TAG, "Sans-Bold", size, pal["accent"], "center")
    tag = panel.boxes[-1]
    hit = [box[0] for box in drawn if boxes_touch(tag, box)]
    if hit:
        raise SystemExit("%s: PRINTABLE EDITION would touch %s" % (book["title"], hit))
    panel.check(cover.SAFE_IN * INCH)
    c.restoreState()
    c.showPage()
    c.save()
    return {"design_scale": round(k, 4), "panel_in": [round(w / INCH, 3), round(h / INCH, 3)],
            "subtitle": book["subtitle"], "tag": TAG}


class Writer:
    """A tiny flowing-text page writer on top of the generator's canvas helpers."""

    def __init__(self, mods, path, sheet, title, author, font_dir=None):
        self.layout = mods["layout"]
        self.layout.register_fonts(font_dir)
        self.c = self.layout.new_canvas(path, sheet[0], sheet[1])
        self.c.setTitle(title)
        self.c.setAuthor(author)
        self.c.setCreator("book-stores")
        self.sheet = sheet
        self.width = sheet[0] - 2 * MARGIN
        self.y = sheet[1] - MARGIN

    def heading(self, text, size=30, font="Serif-Bold", gap=10):
        for line in self.layout.wrap(text, font, size, self.width):
            self.y -= size
            self.c.setFont(font, size)
            self.c.drawString(MARGIN, self.y, self.layout.typeset(line))
            self.y -= size * 0.25
        self.y -= gap

    def paragraph(self, text, size=BODY, font="Serif", lead=LEAD, gap=12, measure=False):
        """Draw `text`; with `measure`, only return the height it would take."""
        lines = self.layout.wrap(text, font, size, self.width)
        if measure:
            return len(lines) * lead + gap
        for line in lines:
            self.y -= lead
            if self.y < MARGIN:
                raise ValueError("text runs off the page: %s" % text[:40])
            self.c.setFont(font, size)
            self.c.drawString(MARGIN, self.y, self.layout.typeset(line))
        self.y -= gap

    def items(self, rows, size=BODY, measure=False):
        if measure:
            return sum(self.paragraph("-  " + r, size=size, gap=2, measure=True) for r in rows) + 10
        for row in rows:
            self.paragraph("-  " + row, size=size, gap=2)
        self.y -= 10

    def next_page(self):
        self.c.showPage()
        self.y = self.sheet[1] - MARGIN

    def save(self):
        self.c.showPage()
        self.c.save()


def title_page_note(extra):
    """The readme's sentence for a book whose own title page (the first book page, after
    `extra` front pages) names the printed book's size."""
    return "Page %d is the paperback’s own title page; the size it names is that of the " \
           "printed book." % (extra + 1)


def readme_page(mods, path, sheet, paper, book_title, author, year, solutions_page, extra, font_dir=None,
                title_page_names_size=False):
    """Page 2 of an imposed home-print file: how to print, page numbers, the licence.
    With `title_page_names_size`, it says that the book's title page names the
    paperback's size, not the sheet's."""
    w = Writer(mods, path, sheet, book_title + " (printable edition)", author, font_dir)
    w.heading(book_title)
    w.heading("Printable edition", size=20, font="Sans-Bold", gap=16)
    w.paragraph("Printing. Print on %s paper at 100%% (“actual size”). Each page of the "
                "book fills one sheet, a little larger than in the printed book, so you can print "
                "a single puzzle, a few pages or the whole book. Page 1 is a cover in full colour: "
                "skip it to save ink." % paper)
    w.paragraph("Page numbers. The numbers printed on the pages are the book’s own. In a PDF "
                "viewer, the book’s page N is page N + %d of this file. The solutions start "
                "on the book’s page %d." % (extra, solutions_page)
                + (" " + title_page_note(extra) if title_page_names_size else ""))
    w.paragraph(config.LICENCE_LINE)
    w.paragraph("Copyright © %d %s. All rights reserved." % (year, author), size=BODY)
    w.save()


def sampler_title_page(w, author, paper, contents, cover_ratios=()):
    """The sampler's first page: title, the books' covers side by side (each in a box
    0.45 of the sheet wide, as tall as the text below leaves room for), then the text.
    Returns the rectangles (x, y, width, height) where the covers go."""
    w.heading("%s Sampler" % author)
    w.heading("Free printable puzzles", size=20, font="Sans-Bold", gap=16)
    body = [
        lambda m: w.paragraph("Pages from two puzzle books, to print and try. Print on %s paper "
                              "at 100%% (“actual size”). Every puzzle in this file has its solution "
                              "in it." % paper, measure=m),
        lambda m: w.paragraph("Inside:", font="Sans-Bold", gap=2, measure=m),
        lambda m: w.items(contents, measure=m),
        lambda m: w.paragraph("The pages are copied whole from the books, so the page numbers and "
                              "the references to other pages printed on them are the books’ own, "
                              "and a solutions page may also show the answer to a puzzle that is "
                              "not in this sampler.", measure=m),
        lambda m: w.paragraph(config.SAMPLER_LICENCE, measure=m),
    ]
    rects = []
    if cover_ratios:
        gap = 0.3 * INCH
        room = w.y - MARGIN - sum(block(True) for block in body) - gap
        box_w = 0.45 * w.sheet[0]
        height = min([room] + [box_w / r for r in cover_ratios])
        if height < 2.5 * INCH:
            raise ValueError("no room for the covers on the sampler's first page")
        widths = [height * r for r in cover_ratios]
        x = (w.sheet[0] - sum(widths) - gap * (len(widths) - 1)) / 2.0
        y = w.y - height
        for width in widths:
            rects.append((x, y, width, height))
            x += width + gap
        w.y = y - gap
    for block in body:
        block(False)
    return rects


def sampler_closing_page(w, printables, paperbacks, author):
    w.heading("The full books")
    w.paragraph("Printable editions:", font="Sans-Bold", gap=2)
    w.items(printables)
    w.paragraph("Printed paperbacks:", font="Sans-Bold", gap=2)
    w.items(paperbacks)
    w.paragraph("To find them, search for the title and “%s”." % author)
