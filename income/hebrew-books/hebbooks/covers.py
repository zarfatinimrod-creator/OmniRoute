"""Full-wrap paperback covers (back + spine + front, 0.125 in bleed) for both books.

Sizes come from the puzzle-books KDP module (spine = pages x 0.002252 in); the barcode zone
on the back, lower right next to the spine, stays empty. Covers are colour (RGB is allowed
on a KDP cover). Hebrew is drawn as shaped paths like the interiors; English uses the
embedded Liberation fonts. The spine text is drawn here (not with the puzzle-books helper,
which needs that project's own fonts) and keeps 0.0625 in clear of each spine edge.
"""
import math
import os
import subprocess
import tempfile

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as rl_canvas

from . import hebrew, pdfdoc, pictures, strokes
from .pb import kdp, pdf_cover

INCH = 72.0
TEXT_INSET_IN = 0.4          # every cover text keeps at least this far inside the trim
SPINE_WRAP_IN = 0.0625       # KDP's spine drift tolerance; coloured spines wrap this far


def geometry(trim, pages):
    g = pdf_cover.geometry({"trim_in": trim}, pages)
    g["barcode"] = g["barcode_zones"][1]      # back cover, lower right, next to the spine
    return g


def _text(c, x, y, s, size, key, colour, align="left"):
    width = pdfmetrics.stringWidth(s, pdfdoc.face(key), size)
    if align == "center":
        x -= width / 2
    elif align == "right":
        x -= width
    c.setFillColor(colour)
    c.setFont(pdfdoc.face(key), size)
    c.drawString(x, y, s)
    return width


def _wrap(c, x, y, width, s, size, key, colour, leading=None, align="left"):
    leading = leading or size * 1.32
    line = ""
    for word in s.split():
        trial = (line + " " + word).strip()
        if pdfmetrics.stringWidth(trial, pdfdoc.face(key), size) <= width or not line:
            line = trial
        else:
            _text(c, x + (width / 2 if align == "center" else 0), y, line, size, key, colour,
                  align)
            y -= leading
            line = word
    if line:
        _text(c, x + (width / 2 if align == "center" else 0), y, line, size, key, colour, align)
        y -= leading
    return y


def _heb(c, font, x, y, s, size, colour, align="left"):
    c.setFillColor(colour)
    font.draw(c, s, x, y, size, align)
    return font.width(s, size)


def _spine(c, g, pages, title, author, colour):
    """Title and author down the spine, top to bottom, if the spine is wide enough."""
    if not kdp.spine_text_allowed(pages):
        return None
    room = g["spine"] - 2 * kdp.SPINE_TEXT_CLEARANCE_IN * INCH
    size = min(11.0, math.floor(room * 4) / 4.0 - 0.5)
    if size < 6:
        return None
    face = pdfdoc.face("sans-bold")
    ascent = pdfmetrics.getFont(face).face.ascent / 1000.0 * size
    descent = -pdfmetrics.getFont(face).face.descent / 1000.0 * size
    cx = g["spine_x"] + g["spine"] / 2
    c.saveState()
    c.translate(cx, g["y"] + g["trim_h"] - 0.5 * INCH)
    c.rotate(-90)
    c.setFillColor(colour)
    c.setFont(face, size)
    shift = -(ascent - descent) / 2
    c.drawString(0, shift, title)
    aw = pdfmetrics.stringWidth(author, pdfdoc.face("sans"), size)
    c.setFont(pdfdoc.face("sans"), size)
    c.drawString(g["trim_h"] - 1.0 * INCH - aw, shift, author)
    c.restoreState()
    return {"size": size, "room": room, "ink_half_height": max(ascent, descent)}


def _new(path, g, title, author):
    pdfdoc.register_english()
    c = rl_canvas.Canvas(path, pagesize=(g["width"], g["height"]), pageCompression=1,
                         initialFontName=pdfdoc.face("sans"))
    c.setTitle(title + " cover")
    c.setAuthor(author)
    c.setCreator("hebbooks")
    return c


# ------------------------------------------------------------------ Book 1


def book1(path, book, puzzles, ctx, author, fonts, pages):
    """Book 1: navy wrap, the real grid of puzzle 1 with two words outlined, an accent word."""
    g = geometry(book.TRIM, pages)
    navy, cream, gold = HexColor("#1d2840"), HexColor("#f3ead6"), HexColor("#d9b45a")
    c = _new(path, g, book.TITLE, author)
    c.setFillColor(navy)
    c.rect(0, 0, g["width"], g["height"], stroke=0, fill=1)
    fx, y0, tw, th = g["front_x"], g["y"], g["trim_w"], g["trim_h"]
    inset = TEXT_INSET_IN * INCH
    mid = fx + tw / 2
    # title
    _text(c, mid, y0 + th - 1.05 * INCH, "Biblical Hebrew", 34, "serif-bold", cream, "center")
    _text(c, mid, y0 + th - 1.6 * INCH, "Word Search", 34, "serif-bold", cream, "center")
    _wrap(c, fx + inset + 6, y0 + th - 1.98 * INCH, tw - 2 * inset - 12,
          "44 large print puzzles of the most frequent words in the Hebrew Bible, with vowel "
          "points, transliteration and English meanings", 12.5, "sans", cream, align="center")
    # the grid of puzzle 1
    p = puzzles[0]
    rows, n = p["grid"], len(p["grid"])
    cell = 0.305 * INCH
    gw = n * cell
    gx, gtop = mid - gw / 2, y0 + th - 2.85 * INCH
    c.setFillColor(cream)
    c.roundRect(gx - 10, gtop - gw - 10, gw + 20, gw + 20, 10, stroke=0, fill=1)
    shown = sorted(p["placements"], key=lambda q: -len(q["word"]))[:2]
    c.saveState()
    c.setLineCap(1)
    c.setLineJoin(1)
    c.setStrokeColor(gold)
    c.setLineWidth(cell * 0.78)
    for q in shown:
        from .hebgrid import cells_of
        cs = cells_of(q["row"], q["col"], q["dir"], len(q["word"]))
        (r0, c0), (r1, c1) = cs[0], cs[-1]
        c.line(gx + (c0 + 0.5) * cell, gtop - (r0 + 0.5) * cell,
               gx + (c1 + 0.5) * cell, gtop - (r1 + 0.5) * cell)
    c.restoreState()
    grid_font = fonts["sans-500"]
    for r in range(n):
        for col in range(n):
            _heb(c, grid_font, gx + (col + 0.5) * cell, gtop - (r + 0.5) * cell - 5.5,
                 rows[r][col], 16, navy, "center")
    # accent word below the grid, with its transliteration and meaning
    accent = ctx.word(8451) if 8451 in ctx.all_ids else ctx.word(ctx.core[0])
    ay = gtop - gw - 0.78 * INCH
    _heb(c, fonts["serif-600"], mid, ay, accent["pointed"], 40, gold, "center")
    _text(c, mid, ay - 24, "%s, %s" % (accent["translit"], accent["gloss"]), 12, "sans-italic",
          cream, "center")
    _text(c, mid, y0 + 0.55 * INCH, author, 15, "sans", cream, "center")
    # back
    bx = g["back_x"]
    y = y0 + th - 1.0 * INCH
    y = _wrap(c, bx + inset + 8, y, tw - 2 * inset - 16, "Practice reading Biblical Hebrew one "
              "word at a time.", 16, "serif-bold", cream)
    y -= 6
    paras = [
        "The most frequent words of the Hebrew Bible are hidden in letter grids the way the "
        "text writes them: consonants without vowel points, final letter forms kept, read "
        "from right to left. Beside each grid, every word is printed with its vowel points, a "
        "simple transliteration and a short English meaning from Strong's public-domain "
        "Hebrew dictionary.",
        "Inside: 24 puzzles of the 300 most frequent words of three letters or more, in "
        "frequency order; 20 themed puzzles; two pages of the most frequent short words; "
        "the 300 core words with how many times each occurs; keys to the letters, final "
        "forms and transliteration; solutions to every puzzle.",
        "The names of God are not printed in this book. Word data: Open Scriptures Hebrew "
        "Bible Project, CC BY 4.0.",
    ]
    for para in paras:
        y = _wrap(c, bx + inset + 8, y, tw - 2 * inset - 16, para, 11.5, "sans", cream,
                  leading=16) - 10
    _sample_rows(c, fonts, puzzles[0]["words"][:3], bx + inset + 8, bx + tw - inset - 8, y - 6,
                 g["barcode"][3] + 14, cream, gold)
    spine = _spine(c, g, pages, book.TITLE, author, cream)
    c.showPage()
    c.save()
    return {"path": path, "geometry": g, "spine": spine, "accent": accent["id"],
            "outlined": [q["word"] for q in shown], "text_inset_in": TEXT_INSET_IN}


def _sample_rows(c, fonts, words, x0, x1, top, floor, ink, accent):
    """Rows of a word list as printed beside a grid (checkbox, transliteration, count, gloss,
    pointed form), under a caption; raises if the panel would reach the barcode zone."""
    _text(c, x0, top, "From the word list of puzzle 1:", 11, "sans-italic", ink)
    row_h, panel_top = 34, top - 10
    bottom = panel_top - row_h * len(words) - 8
    if bottom < floor:
        raise ValueError("back-cover sample rows reach the barcode zone")
    c.setStrokeColor(ink)
    c.setLineWidth(0.8)
    c.roundRect(x0, bottom, x1 - x0, panel_top - bottom, 6, stroke=1, fill=0)
    for i, w in enumerate(words):
        base = panel_top - 18 - i * row_h
        c.rect(x0 + 10, base, 7, 7, stroke=1, fill=0)
        _text(c, x0 + 24, base, w["translit"], 12, "sans-bold", ink)
        gap = pdfmetrics.stringWidth(w["translit"], pdfdoc.face("sans-bold"), 12) + 6
        _text(c, x0 + 24 + gap, base, "\u00d7{:,}".format(w["count"]), 10, "sans", ink)
        _text(c, x0 + 24, base - 13, w["gloss"], 11, "sans", ink)
        _heb(c, fonts["serif-600"], x1 - 12, base - 6, w["pointed"], 22, accent, "right")
    return bottom


# ------------------------------------------------------------------ Book 2


def _cover_letter(c, font, table, ch, cx, base, size, fill, ink):
    """A big letter with its numbered stroke arrows (the Book 2 convention)."""
    from . import book2
    left = cx - font.width(ch, size) / 2
    c.setFillColor(fill)
    font.draw(c, ch, left, base, size)
    s = size / font.upem
    polys = [[(left + x * s, base + y * s) for x, y in st["points"]]
             for st in table["letters"][ch]["strokes"]]
    c.saveState()
    c.setStrokeColor(ink)
    c.setFillColor(ink)
    c.setLineWidth(2.2)
    c.setDash(5, 4)
    for poly in polys:
        path = c.beginPath()
        path.moveTo(*poly[0])
        for q in poly[1:]:
            path.lineTo(*q)
        c.drawPath(path, stroke=1, fill=0)
    c.setDash()
    c.setLineWidth(2.6)
    for poly in polys:
        (x0, y0), (tx, ty), ang = book2._arrow(poly, size)
        c.line(x0, y0, tx, ty)
        pictures.arrowhead(c, tx + 7 * math.cos(ang), ty + 7 * math.sin(ang), ang, 14)
        c.circle(x0, y0, 4.2, stroke=0, fill=1)
    for n, (lx, ly) in enumerate(book2.label_spots(polys, size), 1):
        c.setFillColor(ink)
        c.setStrokeColor(HexColor("#ffffff"))
        c.setLineWidth(1.5)
        c.circle(lx, ly, 10.5, stroke=1, fill=1)
        _text(c, lx, ly - 5, str(n), 14, "sans-bold", HexColor("#ffffff"), "center")
    c.restoreState()


def _thumbs(interior, pages_wanted, dpi=110):
    """PNG renders of interior pages for the back cover (pdftoppm)."""
    out = []
    tmp = tempfile.mkdtemp(prefix="hebcover-")
    for page in pages_wanted:
        stem = os.path.join(tmp, "p%d" % page)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-f", str(page),
                        "-l", str(page), interior, stem], check=True)
        out.append(stem + ".png")
    return out


def book2(path, book, interior, author, fonts, pages, letters, table):
    g = geometry(book.TRIM, pages)
    paper, teal, deep = HexColor("#fff6dc"), HexColor("#1f6f78"), HexColor("#173c46")
    orange, soft = HexColor("#e9822f"), HexColor("#bfe0de")
    c = _new(path, g, book.TITLE, author)
    c.setFillColor(paper)
    c.rect(0, 0, g["width"], g["height"], stroke=0, fill=1)
    # the spine band wraps SPINE_WRAP_IN onto each panel, so a spine that drifts in the
    # binding never shows a strip of cream on the spine (or of teal past the band's edge)
    wrap = SPINE_WRAP_IN * INCH
    c.setFillColor(teal)
    c.rect(g["spine_x"] - wrap, 0, g["spine"] + 2 * wrap, g["height"], stroke=0, fill=1)
    fx, y0, tw, th = g["front_x"], g["y"], g["trim_w"], g["trim_h"]
    inset = TEXT_INSET_IN * INCH
    mid = fx + tw / 2
    _text(c, mid, y0 + th - 1.35 * INCH, "Alef-Bet", 64, "sans-bold", deep, "center")
    _text(c, mid, y0 + th - 2.05 * INCH, "Step by Step", 40, "sans-bold", teal, "center")
    _wrap(c, fx + inset + 20, y0 + th - 2.55 * INCH, tw - 2 * inset - 40,
          "A Hebrew letter tracing and activity workbook with stroke arrows, picture words, "
          "final letters and games", 16, "sans", deep, align="center")
    big = fonts["sans-700"]
    for i, ch in enumerate("אבג"):
        _cover_letter(c, big, table, ch, mid + (1 - i) * 2.45 * INCH, y0 + 3.6 * INCH,
                      190, soft, deep)
    tile = 1.45 * INCH
    names = ["watermelon", "house", "ice cream", "fish"]
    by_name = {x["english"]: x for x in letters}
    gap = (tw - 2 * inset - 4 * tile) / 3
    for i, name in enumerate(names):
        tx = fx + tw - inset - tile - i * (tile + gap)     # right to left
        ty = y0 + 1.05 * INCH
        c.setFillColor(HexColor("#ffffff"))
        c.setStrokeColor(teal)
        c.setLineWidth(2.5)
        c.roundRect(tx, ty, tile, tile, 14, stroke=1, fill=1)
        c.setStrokeColor(deep)
        c.setFillColor(deep)
        pictures.draw(c, name, tx + 0.12 * tile, ty + 0.12 * tile, tile * 0.76, line=2.6)
        _text(c, tx + tile / 2, ty - 16, "%s, %s" % (by_name[name]["translit"], name), 11.5,
              "sans", deep, "center")
    # ages badge
    bx_, by_ = fx + tw - inset - 0.62 * INCH, y0 + th - 3.55 * INCH
    c.setFillColor(orange)
    c.circle(bx_, by_, 0.6 * INCH, stroke=0, fill=1)
    _text(c, bx_, by_ + 4, "Ages", 15, "sans-bold", HexColor("#ffffff"), "center")
    _text(c, bx_, by_ - 18, "4-7", 22, "sans-bold", HexColor("#ffffff"), "center")
    _text(c, mid, y0 + 0.5 * INCH, author, 15, "sans", deep, "center")
    # back: blurb and two interior pages
    bx = g["back_x"]
    y = y0 + th - 0.95 * INCH
    y = _wrap(c, bx + inset + 10, y, tw - 2 * inset - 20, "Write the Hebrew letters, one "
              "step at a time.", 20, "sans-bold", deep) - 4
    blurb = [
        "Each of the 22 letters gets three pages and each of the 5 final letters gets two: a "
        "big letter with numbered arrows that show where each stroke starts and which way it "
        "goes, its name, its sound and a picture word to color; rows of outlined letters to "
        "trace; empty rows to write alone; a game that puts the letter beside the letters it "
        "is easy to mix up.",
        "Bet and vet, kaf and khaf, pe and fe, shin and sin are taught as pairs. Review pages, "
        "connect-the-dots in Alef-Bet order, small word searches and a certificate complete "
        "the book. Instructions are in English for the grown-up. Print letters only.",
    ]
    for para in blurb:
        y = _wrap(c, bx + inset + 10, y, tw - 2 * inset - 20, para, 13, "sans", deep,
                  leading=18) - 10
    thumbs = _thumbs(interior, [7, 8])
    w = 2.85 * INCH
    h = w * 11 / 8.5
    for i, png in enumerate(thumbs):
        x = bx + inset + 10 + i * (w + 0.35 * INCH)
        ty = g["barcode"][3] + 0.35 * INCH
        c.drawImage(png, x, ty, w, h)
        c.setStrokeColor(teal)
        c.setLineWidth(1.5)
        c.rect(x, ty, w, h, stroke=1, fill=0)
    spine = _spine(c, g, pages, book.TITLE, author, HexColor("#ffffff"))
    c.showPage()
    c.save()
    for png in thumbs:
        os.remove(png)
    return {"path": path, "geometry": g, "spine": spine, "thumbnails": [7, 8],
            "text_inset_in": TEXT_INSET_IN, "spine_wrap_in": SPINE_WRAP_IN}


def preview(cover_pdf, g, out_png, dpi=100):
    """PNG of the front cover only (trim box, no bleed)."""
    s = dpi / INCH
    x, y = g["front_x"] * s, g["bleed"] * s
    w, h = g["trim_w"] * s, g["trim_h"] * s
    stem = out_png[:-4]
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-x", str(int(x)), "-y",
                    str(int(y)), "-W", str(int(w)), "-H", str(int(h)), cover_pdf, stem],
                   check=True)
    return out_png
