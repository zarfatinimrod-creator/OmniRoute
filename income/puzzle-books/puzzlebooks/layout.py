"""Shared PDF plumbing on top of reportlab: fonts, pages with a checked safe area,
text measuring and wrapping. All lengths are PDF points (72 per inch), origin at
the bottom-left corner of the page.

Every text or shape drawn through a Page is recorded with its bounding box. When
the page is finished, anything outside the safe area raises LayoutError, so a
book with text in the margins cannot be produced by accident.
"""
import os
import re

from reportlab import rl_config
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

INCH = 72.0
FONT_FILES = {
    "Serif": "LiberationSerif-Regular.ttf",
    "Serif-Bold": "LiberationSerif-Bold.ttf",
    "Serif-Italic": "LiberationSerif-Italic.ttf",
    "Sans": "LiberationSans-Regular.ttf",
    "Sans-Bold": "LiberationSans-Bold.ttf",
}
DEFAULT_FONT_DIRS = ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]
_registered = {}


class LayoutError(Exception):
    pass


def find_fonts(font_dir=None):
    """Map our font names to files found under font_dir (searched recursively)."""
    roots = [font_dir] if font_dir else DEFAULT_FONT_DIRS
    found = {}
    wanted = {name: key for key, name in FONT_FILES.items()}
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for folder, _, files in os.walk(root):
            for name in files:
                if name in wanted and wanted[name] not in found:
                    found[wanted[name]] = os.path.join(folder, name)
    missing = sorted(set(FONT_FILES) - set(found))
    if missing:
        raise FileNotFoundError(
            "fonts not found: %s (install fonts-liberation or pass --font-dir)"
            % ", ".join(FONT_FILES[m] for m in missing)
        )
    return found


def fonts_available(font_dir=None):
    try:
        find_fonts(font_dir)
        return True
    except FileNotFoundError:
        return False


def register_fonts(font_dir=None):
    key = font_dir or ""
    if _registered.get(key):
        return
    for name, path in find_fonts(font_dir).items():
        pdfmetrics.registerFont(TTFont(name, path))
    _registered[key] = True


def typeset(text):
    """Printed text gets a real apostrophe; the data keeps the keyboard one."""
    return text.replace("'", "\u2019")


def text_width(text, font, size):
    return pdfmetrics.stringWidth(typeset(text), font, size)


def ascent(font, size):
    return pdfmetrics.getAscentDescent(font, size)[0]


def descent(font, size):
    return -pdfmetrics.getAscentDescent(font, size)[1]


def wrap(text, font, size, width):
    """Greedy word wrap. Returns the list of lines. Breaks only at plain spaces and
    tabs: a non-breaking space (U+00A0) keeps "6 x 9" on one line."""
    lines = []
    for block in text.split("\n"):
        words = [w for w in re.split(r"[ \t]+", block) if w]
        line = ""
        for word in words:
            trial = (line + " " + word) if line else word
            if text_width(trial, font, size) <= width or not line:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def new_canvas(path, width, height):
    """A reportlab canvas set up for print: fixed dates and ids (invariant=1), so
    the same input gives the same bytes, and one of our embedded fonts as the
    initial font. reportlab's default initial font is Helvetica, which it does not
    embed; a printer rejects a file that names a font it cannot find. Call
    register_fonts() first."""
    rl_config.useA85 = 0  # plain Flate streams: smaller files, nothing a printer misses
    return canvas.Canvas(path, pagesize=(width, height), invariant=1, pageCompression=1,
                         initialFontName="Serif")


class Page:
    """One page. `box` is the safe area (x0, y0, x1, y1)."""

    def __init__(self, doc, number, box):
        self.doc = doc
        self.c = doc.c
        self.number = number
        self.x0, self.y0, self.x1, self.y1 = box
        self.width = self.x1 - self.x0
        self.height = self.y1 - self.y0
        self.marks = []
        self.empty = True

    # ---- bookkeeping -------------------------------------------------
    def mark(self, what, x0, y0, x1, y1, free=False):
        self.empty = False
        if not free:
            self.marks.append((what, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def check(self, slack=0.6):
        for what, x0, y0, x1, y1 in self.marks:
            if (
                x0 < self.x0 - slack
                or x1 > self.x1 + slack
                or y0 < self.y0 - slack
                or y1 > self.y1 + slack
            ):
                raise LayoutError(
                    "page %d: %s at (%.1f, %.1f)-(%.1f, %.1f) leaves the safe area "
                    "(%.1f, %.1f)-(%.1f, %.1f)"
                    % (self.number, what, x0, y0, x1, y1, self.x0, self.y0, self.x1, self.y1)
                )

    # ---- text --------------------------------------------------------
    def text(self, x, y, text, font, size, align="left", gray=0.0, flip=False, free=False,
             color=None, hscale=100):
        """Draw one line with its baseline at y. flip=True prints it upside down
        (rotated half a turn round the point x, y). hscale below 100 narrows the
        letters (percent of their width) without changing the type size."""
        c = self.c
        text = typeset(text)
        width = text_width(text, font, size)
        if hscale != 100:
            return self._narrow_text(x, y, text, font, size, align, gray, free, color, hscale,
                                     width * hscale / 100.0)
        if align == "center":
            start = -width / 2.0
        elif align == "right":
            start = -width
        else:
            start = 0.0
        up, down = ascent(font, size), descent(font, size)
        if color is not None:
            c.setFillColor(color)
        else:
            c.setFillGray(gray)
        c.setFont(font, size)
        if flip:
            c.saveState()
            c.translate(x, y)
            c.rotate(180)
            c.drawString(start, 0, text)
            c.restoreState()
            self.mark("text %r" % text[:30], x - start - width, y - up, x - start, y + down, free)
        else:
            c.drawString(x + start, y, text)
            self.mark("text %r" % text[:30], x + start, y - down, x + start + width, y + up, free)
        return width

    def _narrow_text(self, x, y, text, font, size, align, gray, free, color, hscale, width):
        c = self.c
        start = {"center": -width / 2.0, "right": -width}.get(align, 0.0)
        c.saveState()  # the horizontal scale is part of the graphics state: keep it local
        if color is not None:
            c.setFillColor(color)
        else:
            c.setFillGray(gray)
        c.setFont(font, size)
        t = c.beginText(x + start, y)
        t.setHorizScale(hscale)
        t.textOut(text)
        c.drawText(t)
        c.restoreState()
        self.mark("text %r" % text[:30], x + start, y - descent(font, size), x + start + width,
                  y + ascent(font, size), free)
        return width

    def paragraph(self, x, y_top, width, text, font, size, leading=None, align="left",
                  gray=0.0, color=None, free=False):
        """Wrapped text whose first line's top is at y_top. Returns the y below it."""
        leading = leading or size * 1.35
        y = y_top - ascent(font, size)
        for line in wrap(text, font, size, width):
            if line:
                if align == "center":
                    self.text(x + width / 2.0, y, line, font, size, "center", gray, color=color,
                              free=free)
                elif align == "right":
                    self.text(x + width, y, line, font, size, "right", gray, color=color, free=free)
                else:
                    self.text(x, y, line, font, size, "left", gray, color=color, free=free)
            y -= leading
        return y + leading - descent(font, size)

    def rich(self, x, y_top, width, parts, size, leading=None, gray=0.0):
        """A paragraph made of (text, font) runs, for a bold lead-in. Returns y below."""
        leading = leading or size * 1.35
        words = []
        for text, font in parts:
            for word in text.split():
                words.append((word, font))
        y = y_top - max(ascent(font, size) for _, font in parts)
        line, used = [], 0.0
        space = {font: text_width(" ", font, size) for _, font in parts}

        def flush():
            cursor = x
            for word, font in line:
                self.text(cursor, y, word, font, size, gray=gray)
                cursor += text_width(word, font, size) + space[font]

        for word, font in words:
            w = text_width(word, font, size)
            if line and used + w > width:
                flush()
                y -= leading
                line, used = [], 0.0
            line.append((word, font))
            used += w + space[font]
        if line:
            flush()
        return y - max(descent(font, size) for _, font in parts)

    # ---- shapes ------------------------------------------------------
    def line(self, x0, y0, x1, y1, width=0.75, gray=0.0, dash=None, free=False, color=None):
        c = self.c
        if color is not None:
            c.setStrokeColor(color)
        else:
            c.setStrokeGray(gray)
        c.setLineWidth(width)
        c.setDash(dash or [])
        c.setLineCap(0)
        c.line(x0, y0, x1, y1)
        c.setDash([])
        self.mark("line", x0, y0, x1, y1, free)

    def rect(self, x, y, w, h, stroke=0.75, fill_gray=None, gray=0.0, radius=0, free=False,
             fill_color=None, color=None):
        c = self.c
        if color is not None:
            c.setStrokeColor(color)
        else:
            c.setStrokeGray(gray)
        if stroke:
            c.setLineWidth(stroke)
        if fill_color is not None:
            c.setFillColor(fill_color)
        elif fill_gray is not None:
            c.setFillGray(fill_gray)
        filled = 1 if (fill_gray is not None or fill_color is not None) else 0
        if radius:
            c.roundRect(x, y, w, h, radius, stroke=1 if stroke else 0, fill=filled)
        else:
            c.rect(x, y, w, h, stroke=1 if stroke else 0, fill=filled)
        self.mark("box", x, y, x + w, y + h, free)

    def circle(self, x, y, r, stroke=0.75, fill_gray=None, gray=0.0, free=False):
        c = self.c
        c.setStrokeGray(gray)
        if stroke:
            c.setLineWidth(stroke)
        if fill_gray is not None:
            c.setFillGray(fill_gray)
        c.circle(x, y, r, stroke=1 if stroke else 0, fill=1 if fill_gray is not None else 0)
        self.mark("circle", x - r, y - r, x + r, y + r, free)


class Document:
    """A PDF whose pages all have the same size.

    margins(page_number) returns (left, right, top, bottom) in points; a book
    passes a function that puts the wide margin on the binding side.
    """

    def __init__(self, path, width, height, margins, title="", author="", subject="",
                 font_dir=None, number_font="Serif", number_size=11):
        register_fonts(font_dir)
        self.path = path
        self.width = width
        self.height = height
        self.margins = margins
        # invariant=1: fixed dates and ids, so the same input gives the same bytes
        self.c = new_canvas(path, width, height)
        self.c.setTitle(title)
        self.c.setAuthor(author)
        self.c.setSubject(subject)
        self.c.setCreator("puzzlebooks")
        self.count = 0
        self.blank_pages = []
        self.number_font = number_font
        self.number_size = number_size
        self.page = None

    def box_for(self, number):
        left, right, top, bottom = self.margins(number)
        return (left, bottom, self.width - right, self.height - top)

    def new_page(self):
        self.finish_page()
        self.count += 1
        self.page = Page(self, self.count, self.box_for(self.count))
        self.page.numbered = True
        return self.page

    def finish_page(self):
        page = self.page
        if page is None:
            return
        if page.empty:
            self.blank_pages.append(page.number)
        elif getattr(page, "numbered", True):
            # the page number sits on the bottom line of the safe area
            page.text(
                (page.x0 + page.x1) / 2.0,
                page.y0 + descent(self.number_font, self.number_size),
                str(page.number),
                self.number_font,
                self.number_size,
                "center",
            )
        page.check()
        self.c.showPage()
        self.page = None

    def save(self):
        self.finish_page()
        self.c.save()
        return self.count


def book_margins(pages, gutter_in, outside_in=0.5, top_in=0.5, bottom_in=0.5):
    """Margins for a bound book: odd pages are right-hand pages, so their binding
    edge is on the left."""

    def margins(number):
        inside, outside = gutter_in * INCH, outside_in * INCH
        if number % 2:
            return (inside, outside, top_in * INCH, bottom_in * INCH)
        return (outside, inside, top_in * INCH, bottom_in * INCH)

    return margins


def flat_margins(margin_in=0.5):
    def margins(number):
        m = margin_in * INCH
        return (m, m, m, m)

    return margins
