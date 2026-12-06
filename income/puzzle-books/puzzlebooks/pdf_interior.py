"""Interior PDFs: the sudoku ladder (paperback and printable edition) and the
habitat word-search book. Black ink only, vector only, no bleed: nothing is drawn
outside the safe area, and layout.Page proves it for every page.
"""
import datetime

from reportlab.lib.colors import CMYKColor

from . import art, books, grader, kdp, layout
from . import wordsearch as ws
from .layout import INCH, ascent, descent, text_width, wrap

BODY = 16
LEAD = 22
SERIF, BOLD, ITALIC, SANS, SANSB = "Serif", "Serif-Bold", "Serif-Italic", "Sans", "Sans-Bold"
BLACK = CMYKColor(0, 0, 0, 1)
MAX_BLANKS = 2


# ------------------------------------------------------------------ helpers


def lines_height(text, font, size, width, leading):
    return len(wrap(text, font, size, width)) * leading


def put_heading(page, y, text, size=30, font=BOLD, gap=12):
    y = page.paragraph(page.x0, y, page.width, text, font, size, size * 1.12)
    return y - gap


def put_par(page, y, text, font=SERIF, size=BODY, leading=LEAD, gap=10, gray=0.0):
    return page.paragraph(page.x0, y, page.width, text, font, size, leading, gray=gray) - gap


def put_kicker(page, y, text):
    base = y - ascent(SANSB, BODY)
    page.text(page.x0, base, text.upper(), SANSB, BODY, gray=0.25)
    return base - descent(SANSB, BODY) - 8


def this_year():
    return datetime.date.today().year


def fill(text, values):
    for key, value in values.items():
        text = text.replace("{%s}" % key, str(value))
    return text


def plan_pages(items, solutions_kind="solutions", bound=True):
    """Insert the few blanks a bound book needs: solutions start on a right-hand
    page and the page count is even."""
    if bound:
        first = next(i for i, (kind, _) in enumerate(items) if kind == solutions_kind)
        if first % 2:  # index is 0-based, so an odd index is an even (left) page
            items.insert(first, ("blank", None))
        if len(items) % 2:
            items.append(("blank", None))
    blanks = sum(1 for kind, _ in items if kind == "blank")
    if blanks > MAX_BLANKS:
        raise layout.LayoutError("%d blank pages; at most %d allowed" % (blanks, MAX_BLANKS))
    return items


def page_of(items, kind, match=None):
    for index, (k, payload) in enumerate(items):
        if k == kind and (match is None or match(payload)):
            return index + 1
    raise KeyError(kind)


def contents_line(page, y, label, number, size=BODY, font=SERIF, indent=0.0):
    base = y - ascent(font, size)
    w = page.text(page.x0 + indent, base, label, font, size)
    nw = page.text(page.x1, base, str(number), font, size, "right")
    start, end = page.x0 + indent + w + 8, page.x1 - nw - 8
    if end > start:
        page.line(start, base + 1, end, base + 1, 0.75, gray=0.4, dash=[1, 4])
    return base - descent(font, size)


# ------------------------------------------------------------------ sudoku drawing


def sudoku_frame(page, x, top, size, thin=0.75, thick=2.5):
    s = size / 9.0
    for k in range(1, 9):
        if k % 3:
            page.line(x + k * s, top, x + k * s, top - size, thin)
            page.line(x, top - k * s, x + size, top - k * s, thin)
    for k in (3, 6):
        page.line(x + k * s, top, x + k * s, top - size, thick)
        page.line(x, top - k * s, x + size, top - k * s, thick)
    page.rect(x, top - size, size, size, stroke=thick)


def sudoku_digits(page, x, top, size, digits, font, font_size, gray=0.0, only=None):
    s = size / 9.0
    drop = font_size * 0.35
    for i, d in enumerate(digits):
        if d and (only is None or only(i)):
            r, c = divmod(i, 9)
            page.text(x + (c + 0.5) * s, top - (r + 0.5) * s - drop, str(d), font, font_size,
                      "center", gray)


def rung_icon(page, x, y, level, rungs=5, width=18.0, height=34.0):
    """A small ladder; the rungs climbed so far are drawn heavy."""
    page.line(x, y, x, y + height, 1.2)
    page.line(x + width, y, x + width, y + height, 1.2)
    gap = height / (rungs + 1)
    for k in range(rungs):
        yy = y + gap * (k + 1)
        if k < level:
            page.line(x, yy, x + width, yy, 3.0)
        else:
            page.line(x, yy, x + width, yy, 0.9, gray=0.45)


def flipped_paragraph(page, y_bottom, text, font, size, leading, width):
    """Text printed upside down, centred, its block starting at y_bottom."""
    lines = wrap(text, font, size, width)
    middle = (page.x0 + page.x1) / 2.0
    for k, line in enumerate(lines):
        # after the half turn the first line is the lowest one on the page
        page.text(middle, y_bottom + ascent(font, size) + k * leading, line, font, size,
                  "center", flip=True, gray=0.15)
    return y_bottom + len(lines) * leading


def sudoku_puzzle_page(doc, puzzle):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 30)
    page.text(page.x0, base, "Puzzle %d" % puzzle["number"], BOLD, 30)
    rung_icon(page, page.x1 - 18, page.y1 - 34, puzzle["rung"])
    page.text(page.x1 - 28, base, "Rung %d" % puzzle["rung"], SANSB, 16, "right")
    y = base - descent(BOLD, 30) - 4
    y = page.paragraph(page.x0, y, page.width, "Solves with: " + puzzle["solves_with"] + ".",
                       SERIF, BODY, LEAD)
    size = 6.5 * INCH
    x = page.x0 + (page.width - size) / 2.0
    top = base - descent(BOLD, 30) - 4 - 2 * LEAD - 10  # room for two lines, always
    sudoku_frame(page, x, top, size)
    sudoku_digits(page, x, top, size, [int(ch) for ch in puzzle["givens"]], SANSB, 30)
    # date and time
    yy = top - size - 34
    page.text(x, yy, "Date", SERIF, BODY)
    page.line(x + 44, yy - 2, x + 200, yy - 2, 0.75)
    page.text(x + size - 200, yy, "Time", SERIF, BODY)
    page.line(x + size - 154, yy - 2, x + size, yy - 2, 0.75)
    # the hint, upside down, just above the page number
    flipped_paragraph(page, page.y0 + 36, puzzle["hint"], SERIF, BODY, LEAD, page.width - 30)
    return page


def sudoku_solution_page(doc, chunk, first_page):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 22)
    page.text(page.x0, base, "Solutions", BOLD, 22)
    page.text(page.x1, base, "Puzzles %d to %d" % (chunk[0]["number"], chunk[-1]["number"]),
              SERIF, BODY, "right")
    y = base - 16
    if first_page:
        y = page.paragraph(page.x0, y, page.width,
                           "Bold digits were given. Lighter digits are the ones to find.",
                           SERIF, BODY, LEAD) - 4
    size = min(3.45 * INCH, (page.width - 30) / 2.0)
    half = page.width / 2.0
    xs = [page.x0 + (half - size) / 2.0, page.x0 + half + (half - size) / 2.0]
    block = size + 30
    room = y - (page.y0 + 22)
    gap = (room - 2 * block) / 3.0
    for k, puzzle in enumerate(chunk):
        col, row = k % 2, k // 2
        x = xs[col]
        top_label = y - gap - row * (block + gap)
        page.text(x, top_label - ascent(SANSB, 14), "Puzzle %d" % puzzle["number"], SANSB, 14)
        top = top_label - 24
        sudoku_frame(page, x, top, size, 0.75, 1.8)
        givens = [int(ch) for ch in puzzle["givens"]]
        solution = [int(ch) for ch in puzzle["solution"]]
        sudoku_digits(page, x, top, size, solution, SANSB, 14, 0.0, only=lambda i: givens[i])
        sudoku_digits(page, x, top, size, solution, SANS, 14, 0.3, only=lambda i: not givens[i])
    return page


# ------------------------------------------------------------------ lesson diagrams


def cells_phrase(cells):
    rows = sorted({c // 9 + 1 for c in cells})
    cols = sorted({c % 9 + 1 for c in cells})
    if len(rows) == 1:
        return "row %d, column%s %s" % (rows[0], "s" if len(cols) > 1 else "", books.join_words(cols))
    if len(cols) == 1:
        return "column %d, row%s %s" % (cols[0], "s" if len(rows) > 1 else "", books.join_words(rows))
    return books.join_words([books.cell_name(c) for c in cells])


def unit_cells(kind, number):
    return next(cells for k, n, cells in grader.UNITS if k == kind and n == number)


def explain(example):
    """The caption of a worked example, written from the move itself."""
    step = example["step"]
    t = step["t"]
    vals, cand = example["vals"], example["cand"]
    if t == "naked_single":
        cell, digit = step["place"]
        seen = sorted({vals[p] for p in grader.PEERS[cell] if vals[p]})
        text = ("The shaded cell is in %s. Its row, its column and its box already hold %s. "
                "Only %d is missing, so the cell is %d." % (
                    books.cell_name(cell), books.join_words(seen), digit, digit))
    elif t == "hidden_single":
        cell, digit = step["place"]
        kind, number = step["unit"]
        text = ("Where can %d go in %s %d? Each of the other empty cells of the %s shares a "
                "row, column or box with a %d that is already placed (circled). Only the shaded "
                "cell is left, so %s is %d." % (
                    digit, kind, number, kind, digit, books.cell_name(cell), digit))
    elif t == "pointing":
        digit = step["digits"][0]
        line_kind, line_no = step["line"]
        text = ("In box %d, the marks for %d lie only in %s %d (shaded). So %d cannot go "
                "anywhere else in that %s. Remove it from %s." % (
                    step["unit"][1], digit, line_kind, line_no, digit, line_kind,
                    cells_phrase([c for c, _ in step["elim"]])))
    elif t == "claiming":
        digit = step["digits"][0]
        kind, number = step["unit"]
        text = ("In %s %d, the marks for %d lie only inside box %d (shaded). So %d cannot go "
                "anywhere else in that box. Remove it from %s." % (
                    kind, number, digit, step["box"], digit,
                    cells_phrase([c for c, _ in step["elim"]])))
    elif t in ("naked_pair", "naked_triple"):
        kind, number = step["unit"]
        count = "two" if t == "naked_pair" else "three"
        tail = "" if t == "naked_pair" else " between them"
        text = ("In %s %d, the %s shaded cells hold only %s%s. Remove those digits from the "
                "other cells of the %s: the crossed-out marks." % (
                    kind, number, count, books.join_words(step["digits"]), tail, kind))
    elif t in ("hidden_pair", "hidden_triple"):
        kind, number = step["unit"]
        count = "two" if t == "hidden_pair" else "three"
        text = ("In %s %d, the digits %s can go only in the %s shaded cells. Those cells belong "
                "to them. Remove the other marks from the shaded cells: the crossed-out marks."
                % (kind, number, books.join_words(step["digits"]), count))
    elif t == "x_wing":
        digit = step["digits"][0]
        base_name, b1, b2 = step["base"]
        cover_name, c1, c2 = step["cover"]
        text = ("Only the marks for %d are shown. In %ss %d and %d, the digit %d can go only "
                "in %ss %d and %d: the four shaded corners. Remove %d from the rest of %ss %d "
                "and %d: the crossed-out marks." % (
                    digit, base_name, b1, b2, digit, cover_name, c1, c2, digit, cover_name, c1, c2))
    elif t == "y_wing":
        pivot, w1, w2 = step["cells"]
        z = step["digits"][0]
        pa, pb = step["pivot_digits"]
        if not cand[w1] & (1 << (pa - 1)):
            w1, w2 = w2, w1
        text = ("The pivot, the darkest cell, is %s. It holds %d and %d. One wing, %s, holds %d "
                "and %d. The other wing, %s, holds %d and %d. One of the wings must be %d, so "
                "remove %d from every cell that shares a row, column or box with both wings: "
                "the crossed-out mark%s." % (
                    books.cell_name(pivot), pa, pb, books.cell_name(w1), pa, z,
                    books.cell_name(w2), pb, z, z, z, "s" if len(step["elim"]) > 1 else ""))
    else:
        raise ValueError(t)
    if books.fits_band(step):
        first = step["cells"][0] // 27 * 3 + 1
        text += (" The diagram shows rows %d to %d only, with pencil marks in the cells that "
                 "matter." % (first, first + 2))
    if example["index"] > 0:
        text += " Digits in lighter type have already been found."
    return text


def diagram_plan(example):
    """What the diagram shows: shaded cells, tinted cells, cells with pencil marks,
    marks in bold, marks crossed out, circled cells, and the digit to write."""
    step = example["step"]
    t = step["t"]
    vals, cand = example["vals"], example["cand"]
    plan = {"dark": set(), "shade": set(), "tint": set(), "marks": set(), "bold": set(),
            "struck": set(step.get("elim", ())), "circle": set(), "write": None, "only": None}
    if t == "naked_single":
        cell, digit = step["place"]
        plan["shade"] = {cell}
        plan["tint"] = set(grader.PEERS[cell])
        plan["write"] = (cell, digit)
    elif t == "hidden_single":
        cell, digit = step["place"]
        unit = unit_cells(*step["unit"])
        plan["shade"] = {cell}
        plan["tint"] = set(unit) - {cell}
        plan["write"] = (cell, digit)
        chosen = []
        for other in unit:
            if vals[other] or other == cell:
                continue
            blockers = [p for p in grader.PEERS[other] if vals[p] == digit]
            if not any(b in chosen for b in blockers):
                chosen.append(blockers[0])
        plan["circle"] = set(chosen)
    elif t == "pointing":
        digit = step["digits"][0]
        line = unit_cells(*step["line"])
        box = unit_cells("box", step["unit"][1])
        plan["shade"] = set(step["cells"])
        plan["tint"] = (set(box) | set(line)) - plan["shade"]
        plan["marks"] = {i for i in set(box) | set(line) if cand[i]}
        plan["bold"] = {(i, digit) for i in step["cells"]}
    elif t == "claiming":
        digit = step["digits"][0]
        line = unit_cells(*step["unit"])
        box = unit_cells("box", step["box"])
        plan["shade"] = set(step["cells"])
        plan["tint"] = (set(box) | set(line)) - plan["shade"]
        plan["marks"] = {i for i in set(box) | set(line) if cand[i]}
        plan["bold"] = {(i, digit) for i in step["cells"]}
    elif t in ("naked_pair", "naked_triple", "hidden_pair", "hidden_triple"):
        unit = unit_cells(*step["unit"])
        plan["shade"] = set(step["cells"])
        plan["tint"] = set(unit) - plan["shade"]
        plan["marks"] = {i for i in unit if cand[i]}
        plan["bold"] = {(i, d) for i in step["cells"] for d in step["digits"]
                        if cand[i] & (1 << (d - 1))}
    elif t == "x_wing":
        digit = step["digits"][0]
        base_name, b1, b2 = step["base"]
        cover_name, c1, c2 = step["cover"]
        lines = set()
        for kind, n in ((base_name, b1), (base_name, b2), (cover_name, c1), (cover_name, c2)):
            lines |= set(unit_cells(kind, n))
        plan["shade"] = set(step["cells"])
        plan["tint"] = lines - plan["shade"]
        plan["marks"] = {i for i in lines if cand[i] & (1 << (digit - 1))}
        plan["bold"] = {(i, digit) for i in step["cells"]}
        plan["only"] = digit
    elif t == "y_wing":
        pivot, w1, w2 = step["cells"]
        plan["dark"] = {pivot}
        plan["shade"] = {w1, w2}
        plan["tint"] = {c for c, _ in step["elim"]}
        plan["marks"] = {pivot, w1, w2} | plan["tint"]
        plan["bold"] = {(i, d) for i in (pivot, w1, w2) for d in grader.digits_of(cand[i])}
    return plan


def lesson_diagram(page, x, top, s, example, band=None):
    """The grid part-way through the puzzle, with the move marked. `s` is the cell
    size. With `band` (0, 3 or 6) only those three rows are drawn, enlarged."""
    plan = diagram_plan(example)
    vals, cand, givens = example["vals"], example["cand"], example["givens"]
    first, count = (band, 3) if band is not None else (0, 9)
    width, height = 9 * s, count * s

    def corner(i):
        r, c = divmod(i, 9)
        return x + c * s, top - (r - first + 1) * s

    shown = [i for i in range(81) if first <= i // 9 < first + count]
    for cells, tone in ((plan["tint"], 0.90), (plan["shade"], 0.74), (plan["dark"], 0.58)):
        for i in cells:
            if i in shown:
                cx, cy = corner(i)
                page.rect(cx, cy, s, s, stroke=0, fill_gray=tone)
    for k in range(1, 9):
        page.line(x + k * s, top, x + k * s, top - height, 2.0 if k % 3 == 0 else 0.75)
    for k in range(1, count):
        page.line(x, top - k * s, x + width, top - k * s, 2.0 if k % 3 == 0 else 0.75)
    page.rect(x, top - height, width, height, stroke=2.0)
    label = 11 if band is not None else 10
    for k in range(count):
        page.text(x - 10, top - (k + 0.5) * s - label * 0.35, str(first + k + 1), SANS, label,
                  "center", 0.3)
    for k in range(9):
        page.text(x + (k + 0.5) * s, top + 5, str(k + 1), SANS, label, "center", 0.3)
    big = s * 0.56
    small = s * (0.34 if plan["only"] else 0.27)
    write = plan["write"]
    for i in shown:
        cx, cy = corner(i)
        cx, cy = cx + s / 2.0, cy + s / 2.0
        if vals[i]:
            font, tone = (SANSB, 0.0) if givens[i] else (SANS, 0.3)
            page.text(cx, cy - big * 0.35, str(vals[i]), font, big, "center", tone)
            if i in plan["circle"]:
                page.circle(cx, cy, s * 0.40, stroke=1.3)
        elif write and write[0] == i:
            page.text(cx, cy - big * 0.35, str(write[1]), SANSB, big, "center", 0.0)
        elif i in plan["marks"]:
            for d in grader.digits_of(cand[i]):
                if plan["only"] and d != plan["only"]:
                    continue
                mx = cx + ((d - 1) % 3 - 1) * s * 0.30
                my = cy - ((d - 1) // 3 - 1) * s * 0.30
                strong = (i, d) in plan["bold"] or (i, d) in plan["struck"]
                page.text(mx, my - small * 0.35, str(d), SANSB if strong else SANS, small,
                          "center", 0.0 if strong else 0.25)
                if (i, d) in plan["struck"]:
                    k = small * 0.50
                    page.line(mx - k, my - k, mx + k, my + k, max(1.0, small * 0.09))
    return height


def put_rich(page, y, paragraph, gap=10):
    """A paragraph that is plain text or [bold lead-in, text]."""
    if isinstance(paragraph, str):
        return put_par(page, y, paragraph, gap=gap)
    lead, text = paragraph
    return page.rich(page.x0, y, page.width, [(lead, BOLD), (text, SERIF)], BODY, LEAD) - gap


def lesson_page(doc, rung, lesson, example, puzzle_range):
    page = doc.new_page()
    y = put_kicker(page, page.y1, "Rung %d  \u00b7  Puzzles %d to %d" % (
        rung["level"], puzzle_range[0], puzzle_range[1]))
    y = put_heading(page, y, lesson["title"], 30)
    for paragraph in lesson["paragraphs"]:
        y = put_rich(page, y, paragraph)
    label = "Worked example: puzzle %d" % example["puzzle"]
    caption = explain(example)
    caption_h = lines_height(caption, SERIF, BODY, page.width, LEAD)
    band = example["step"]["cells"][0] // 27 * 3 if books.fits_band(example["step"]) else None
    floor = page.y0 + 22
    room = y - floor - 8 - 26 - 18 - caption_h - 14
    if band is not None:
        s = min(56.0, (page.width - 30) / 9.0)
    else:
        s = min(5.4 * INCH, room) / 9.0
        if s * 9 < 3.6 * INCH:
            raise layout.LayoutError("lesson %r leaves %.0f pt for its diagram" % (
                lesson["title"], s * 9))
    y -= 8
    page.text(page.x0, y - ascent(SANSB, BODY), label, SANSB, BODY)
    y -= 26 + 18
    x = page.x0 + (page.width - 9 * s) / 2.0 + 7
    y -= lesson_diagram(page, x, y, s, example, band) + 14
    page.paragraph(page.x0, y, page.width, caption, SERIF, BODY, LEAD)
    return page


# ------------------------------------------------------------------ sudoku book pages


def title_page_sudoku(doc, book, author):
    page = doc.new_page()
    page.numbered = False
    mid = (page.x0 + page.x1) / 2.0
    y = page.y1 - 70
    size = art.fit_size(book["title"], BOLD, page.width, 50)
    page.text(mid, y - ascent(BOLD, size), book["title"], BOLD, size, "center")
    y -= size * 1.5
    y = page.paragraph(page.x0 + 40, y, page.width - 80, book["subtitle"], SERIF, 18, 25,
                       align="center")
    cell = 46.0
    rows = 5
    left = mid - 1.5 * cell
    foot = page.y0 + 120
    art.ladder(doc.c, left, foot, cell, rows, BLACK, CMYKColor(0, 0, 0, 0.22), BLACK, BLACK, SANSB)
    page.mark("ladder", left - 6, foot - cell * 0.6, left + 3 * cell + 6, foot + rows * cell + cell * 0.6)
    if author:
        page.text(mid, page.y0 + 30, author, SANSB, 16, "center")
    return page


def copyright_page(doc, book, author, values):
    page = doc.new_page()
    page.numbered = False
    lines = [fill(t, values) for t in book["copyright"]]
    if not author:
        lines = [t.replace("  ", " ").replace(" .", ".") for t in lines]
    heights = [lines_height(t, SERIF, 11, page.width, 15) + 9 for t in lines]
    y = page.y0 + sum(heights) + 10
    for text in lines:
        y = page.paragraph(page.x0, y, page.width, text, SERIF, 11, 15) - 9
    return page


def contents_page_sudoku(doc, book, items, ranges):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Contents", 30, gap=18)
    rows = [("How to play", page_of(items, "howto"), 0),
            ("How this book works", page_of(items, "works"), 0)]
    for rung in book["rungs"]:
        first, last = ranges[rung["level"]]
        rows.append(("Rung %d: %s" % (rung["level"], rung["name"]),
                     page_of(items, "lesson", lambda p, lv=rung["level"]: p[0]["level"] == lv), 0))
        rows.append(("Puzzles %d to %d" % (first, last),
                     page_of(items, "puzzle", lambda p, n=first: p["number"] == n), 28))
    rows.append(("Your ladder", page_of(items, "record"), 0))
    rows.append(("Solutions", page_of(items, "solutions"), 0))
    for label, number, indent in rows:
        y = contents_line(page, y, label, number, indent=indent) - (6 if indent == 0 else 14)
    return page


def howto_page_sudoku(doc, book):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How to play", 30)
    for paragraph in book["how_to_play"]:
        y = put_par(page, y, paragraph)
    size = min(3.4 * INCH, y - page.y0 - 60)
    x = page.x0 + (page.width - size) / 2.0 + 6
    top = y - 24
    s = size / 9.0
    sudoku_frame(page, x, top, size, 0.75, 2.0)
    for k in range(9):
        page.text(x - 10, top - (k + 0.5) * s - 4, str(k + 1), SANSB, 11, "center")
        page.text(x + (k + 0.5) * s, top + 6, str(k + 1), SANSB, 11, "center")
        bx, by = x + (k % 3 + 0.5) * 3 * s, top - (k // 3 + 0.5) * 3 * s
        page.text(bx, by - 13, str(k + 1), BOLD, 38, "center", 0.6)
    page.text(x - 26, top - size / 2.0, "rows", SERIF, BODY, "right")
    page.text(x + size / 2.0, top + 22, "columns", SERIF, BODY, "center")
    return page


def works_page_sudoku(doc, book, ranges, values):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How this book works", 30)
    for index, (lead, text) in enumerate(book["how_it_works"]):
        y = page.rich(page.x0, y, page.width, [(lead, BOLD), (fill(text, values), SERIF)],
                      BODY, LEAD) - 10
        if index == 0:
            y -= 4
            for rung in book["rungs"]:
                first, last = ranges[rung["level"]]
                base = y - ascent(SERIF, BODY)
                page.text(page.x0 + 18, base, "Rung %d" % rung["level"], SANSB, BODY)
                page.text(page.x0 + 100, base, "Puzzles %d to %d" % (first, last), SERIF, BODY)
                page.text(page.x0 + 262, base, rung["name"], SERIF, BODY)
                y -= LEAD + 2
            y -= 10
    return page


def record_page(doc, book, ranges, values):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Your ladder", 30)
    y = put_par(page, y, "Write down the day you start each rung, the day you finish it, and "
                         "your best time on that rung.")
    y -= 10
    cols = [0, 0.34, 0.56, 0.78, 1.0]
    heads = ["Rung", "Started", "Finished", "Best time"]
    row_h = 48
    left = page.x0
    table_top = y
    for k, head in enumerate(heads):
        page.text(left + cols[k] * page.width + 8, y - 30, head, SANSB, BODY)
    for row, rung in enumerate(book["rungs"], start=1):
        base = y - row * row_h - 30
        first, last = ranges[rung["level"]]
        page.text(left + 8, base, "Rung %d  (%d to %d)" % (rung["level"], first, last), SERIF, BODY)
    rows = len(book["rungs"]) + 1
    for row in range(rows + 1):
        page.line(left, table_top - row * row_h, page.x1, table_top - row * row_h,
                  1.5 if row in (0, 1, rows) else 0.75)
    for k in cols:
        page.line(left + k * page.width, table_top, left + k * page.width,
                  table_top - rows * row_h, 0.75)
    y = table_top - rows * row_h - 30
    put_par(page, y, fill("The solutions begin on page {solutions_page}. Try the hint at the "
                          "foot of the puzzle page before you look.", values))
    return page


def ladder_ranges(data):
    ranges = {}
    for p in data["puzzles"]:
        low, high = ranges.get(p["rung"], (p["number"], p["number"]))
        ranges[p["rung"]] = (min(low, p["number"]), max(high, p["number"]))
    return ranges


def sudoku_items(book, data, edition):
    items = []
    if edition == "printable":
        items += [("cover", None), ("readme", None)]
    else:
        items += [("title", None), ("copyright", None), ("contents", None)]
    items += [("howto", None), ("works", None)]
    for rung in book["rungs"]:
        for index, lesson in enumerate(rung["lessons"]):
            items.append(("lesson", (rung, lesson, index)))
        for p in data["puzzles"]:
            if p["rung"] == rung["level"]:
                items.append(("puzzle", p))
    items.append(("record", None))
    puzzles = data["puzzles"]
    for start in range(0, len(puzzles), 4):
        items.append(("solutions", puzzles[start:start + 4]))
    return plan_pages(items, bound=(edition == "paperback"))


def build_sudoku(book, data, author, path, page_size=None, edition="paperback", font_dir=None,
                 year=None):
    """Write the interior of a sudoku ladder book. Returns a summary dict."""
    width, height = page_size or (book["trim_in"][0] * INCH, book["trim_in"][1] * INCH)
    items = sudoku_items(book, data, edition)
    pages = len(items)
    if edition == "paperback":
        kdp.check_page_count(pages, *book["trim_in"])
        gutter = kdp.min_gutter(pages) + 0.25
        margins = layout.book_margins(pages, gutter)
    else:
        gutter = 0.5
        margins = layout.flat_margins(0.5)
    ranges = ladder_ranges(data)
    values = {
        "title": book["title"], "author": author, "year": year or this_year(),
        "solutions_page": page_of(items, "solutions"),
        "puzzles": len(data["puzzles"]), "pages": pages,
    }
    doc = layout.Document(path, width, height, margins, title=book["title"], author=author,
                          subject=book["subtitle"], font_dir=font_dir)
    first_solutions = True
    lesson_pages = 0
    for kind, payload in items:
        if kind == "blank":
            doc.new_page()
        elif kind == "title":
            title_page_sudoku(doc, book, author)
        elif kind == "copyright":
            copyright_page(doc, book, author, values)
        elif kind == "contents":
            contents_page_sudoku(doc, book, items, ranges)
        elif kind == "cover":
            from . import pdf_cover
            pdf_cover.printable_cover_page(doc, book, data, author)
        elif kind == "readme":
            readme_page(doc, book, items, ranges, author, values)
        elif kind == "howto":
            howto_page_sudoku(doc, book)
        elif kind == "works":
            works_page_sudoku(doc, book, ranges, values)
        elif kind == "lesson":
            rung, lesson, index = payload
            example = books.lesson_example(data, rung["level"], lesson["technique"])
            if example is None:
                raise layout.LayoutError("no worked example for %s" % lesson["technique"])
            lesson_page(doc, rung, lesson, example, ranges[rung["level"]])
            lesson_pages += 1
        elif kind == "puzzle":
            sudoku_puzzle_page(doc, payload)
        elif kind == "record":
            record_page(doc, book, ranges, values)
        elif kind == "solutions":
            sudoku_solution_page(doc, payload, first_solutions)
            first_solutions = False
    count = doc.save()
    return {
        "pages": count,
        "page_size_pt": [round(width, 2), round(height, 2)],
        "gutter_in": gutter,
        "blank_pages": doc.blank_pages,
        "lesson_pages": lesson_pages,
        "solutions_page": values["solutions_page"],
        "first_puzzle_page": page_of(items, "puzzle"),
        "first_lesson_page": page_of(items, "lesson"),
        "lesson_page_numbers": [n + 1 for n, (kind, _) in enumerate(items) if kind == "lesson"],
        "min_reader_text_pt": BODY,
    }


def readme_page(doc, book, items, ranges, author, values):
    """Printable edition: how to print, and where everything is."""
    page = doc.new_page()
    y = put_heading(page, page.y1, book["title"], 30, gap=4)
    y = put_par(page, y, "Printable edition", SERIF, 20, 26, gap=14)
    for lead, text in book["printable"]["read_me"]:
        y = page.rich(page.x0, y, page.width, [(lead, BOLD), (text, SERIF)], BODY, LEAD) - 10
    y -= 6
    rows = [("How to play", page_of(items, "howto"))]
    for rung in book["rungs"]:
        first, last = ranges[rung["level"]]
        lesson = page_of(items, "lesson", lambda p, lv=rung["level"]: p[0]["level"] == lv)
        start = page_of(items, "puzzle", lambda p, n=first: p["number"] == n)
        rows.append(("Rung %d: %s, puzzles %d to %d" % (rung["level"], rung["name"], first, last),
                     "%d-%d" % (lesson, start + last - first)))
    rows.append(("Your ladder", page_of(items, "record")))
    rows.append(("Solutions", "%d-%d" % (page_of(items, "solutions"), len(items))))
    page.text(page.x1, y - ascent(SANSB, 14), "PAGES", SANSB, 14, "right", 0.25)
    y -= 22
    for label, number in rows:
        y = contents_line(page, y, label, number) - 8
    note = "Copyright \u00a9 %d %s. " % (values["year"], author) if author else (
        "Copyright \u00a9 %d. " % values["year"])
    note += ("The puzzles were made and checked by a computer program written for this book. "
             "Each has exactly one solution.")
    page.paragraph(page.x0, page.y0 + 22 + lines_height(note, SERIF, 11, page.width, 15),
                   page.width, note, SERIF, 11, 15)
    return page


# ------------------------------------------------------------------ word-search drawing

ARROWS = {
    "right": (1, 0), "down": (0, -1), "down-right": (1, -1), "up-right": (1, 1),
    "left": (-1, 0), "up": (0, 1), "up-left": (-1, 1), "down-left": (-1, -1),
}


def compass(page, cx, cy, radius, directions):
    """Arrows for the directions in which names can run."""
    import math

    page.circle(cx, cy, 1.6, stroke=0, fill_gray=0.0)
    for name in directions:
        dx, dy = ARROWS[name]
        norm = math.hypot(dx, dy)
        ux, uy = dx / norm, dy / norm
        ex, ey = cx + ux * radius, cy + uy * radius
        page.line(cx, cy, ex - ux * 3, ey - uy * 3, 1.3)
        path = page.c.beginPath()
        px, py = -uy, ux
        path.moveTo(ex, ey)
        path.lineTo(ex - ux * 5.5 + px * 2.8, ey - uy * 5.5 + py * 2.8)
        path.lineTo(ex - ux * 5.5 - px * 2.8, ey - uy * 5.5 - py * 2.8)
        path.close()
        page.c.setFillGray(0)
        page.c.drawPath(path, stroke=0, fill=1)
    page.mark("compass", cx - radius, cy - radius, cx + radius, cy + radius)


def letters(page, x, top, cell, rows, font, size, gray=0.0, only=None):
    drop = size * 0.345
    for r, row in enumerate(rows):
        for k, ch in enumerate(row):
            if only is None or only(r, k):
                page.text(x + (k + 0.5) * cell, top - (r + 0.5) * cell - drop, ch, font, size,
                          "center", gray)


def loops(page, x, top, cell, placements, width=0.9, shade=None):
    for p in placements:
        cells = ws.word_cells(p)
        (r0, c0), (r1, c1) = cells[0], cells[-1]
        art.capsule(page.c, x + (c0 + 0.5) * cell, top - (r0 + 0.5) * cell,
                    x + (c1 + 0.5) * cell, top - (r1 + 0.5) * cell, cell * 0.40, BLACK, width,
                    fill=shade)


def name_list(page, y, names, size=BODY, leading=21, ticked=False):
    """Names in two columns with a tick box each. Returns the y below the list."""
    half = (len(names) + 1) // 2
    col_w = page.width / 2.0
    box = 9.0
    widest = max(text_width(n, SANS, size) for n in names)
    if widest > col_w - box - 10:
        size = 14
        if max(text_width(n, SANS, size) for n in names) > col_w - box - 10:
            raise layout.LayoutError("a name is too long for the list: %s" % max(names, key=len))
    page.doc.min_reader_text = min(getattr(page.doc, "min_reader_text", BODY), size)
    right = max(text_width(n, SANS, size) for n in names[half:]) if names[half:] else 0
    second = max(page.x0 + col_w, page.x1 - (box + 7 + right) - 4)
    for index, name in enumerate(names):
        col, row = divmod(index, half)
        x = second if col else page.x0
        base = y - ascent(SANS, size) - row * leading
        page.rect(x, base - 0.5, box, box, stroke=0.9)
        if ticked:
            page.line(x + 1.5, base + 4, x + 4, base + 1.2, 1.4)
            page.line(x + 4, base + 1.2, x + 9.5, base + 9.5, 1.4)
        page.text(x + box + 7, base, name, SANS, size)
    return y - half * leading


def wordsearch_puzzle_page(doc, puzzle, cell):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 20)
    page.text(page.x0, base, "Puzzle %d" % puzzle["number"], BOLD, 20)
    base2 = base - 20
    page.text(page.x0, base2, puzzle["habitat_title"], ITALIC, BODY)
    compass(page, page.x1 - 17, base - 9, 15, ws.BANDS[puzzle["band"]])
    size = cell * len(puzzle["grid"])
    x = page.x0 + (page.width - size) / 2.0
    top = base2 - descent(ITALIC, BODY) - 7
    page.rect(x, top - size, size, size, stroke=1.2, radius=5)
    letters(page, x, top, cell, puzzle["grid"], SANSB, 17)
    name_list(page, top - size - 12, puzzle["names"])
    return page


def wordsearch_solution_page(doc, chunk):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 18)
    page.text(page.x0, base, "Solutions", BOLD, 18)
    page.text(page.x1, base, "%d to %d" % (chunk[0]["number"], chunk[-1]["number"]), SERIF, BODY,
              "right")
    count = len(chunk[0]["grid"])
    size = min(2.34 * INCH, (page.width - 14) / 2.0)
    cell = size / count
    xs = [page.x0, page.x1 - size]
    block = size + 18
    room = base - 12 - (page.y0 + 22)
    gap = (room - 2 * block) / 3.0
    for k, puzzle in enumerate(chunk):
        col, row = k % 2, k // 2
        x = xs[col]
        top_label = base - 12 - gap - row * (block + gap)
        page.text(x, top_label - ascent(SANSB, 11), "Puzzle %d" % puzzle["number"], SANSB, 11)
        top = top_label - 18
        used = {c for p in puzzle["placements"] for c in ws.word_cells(p)}
        page.rect(x, top - size, size, size, stroke=0.75)
        loops(page, x, top, cell, puzzle["placements"], 0.75, shade=CMYKColor(0, 0, 0, 0.14))
        letters(page, x, top, cell, puzzle["grid"], SANS, 9, 0.45, only=lambda r, c: (r, c) not in used)
        letters(page, x, top, cell, puzzle["grid"], SANSB, 9, 0.0, only=lambda r, c: (r, c) in used)
    return page


def title_page_birds(doc, book, author):
    page = doc.new_page()
    page.numbered = False
    mid = (page.x0 + page.x1) / 2.0
    y = page.y1 - 50
    for word in ("Birdwatcher's", "Word Search"):
        size = art.fit_size(word, BOLD, page.width, 44)
        page.text(mid, y - ascent(BOLD, size), word, BOLD, size, "center")
        y -= size * 1.15
    y -= 14
    y = page.paragraph(page.x0 + 10, y, page.width - 20, book["subtitle"], SERIF, 16, 22,
                       align="center")
    birds = [(mid - 70, page.y0 + 190, 26, 28), (mid + 10, page.y0 + 235, 34, 22),
             (mid + 86, page.y0 + 170, 22, 34), (mid - 20, page.y0 + 130, 18, 18)]
    art.flock(doc.c, birds, CMYKColor(0, 0, 0, 0.85))
    page.mark("flock", mid - 110, page.y0 + 100, mid + 130, page.y0 + 285)
    if author:
        page.text(mid, page.y0 + 24, author, SANSB, 14, "center")
    return page


def contents_page_birds(doc, data, items, ranges):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Contents", 26, gap=12)
    y = contents_line(page, y, "How to play", page_of(items, "howto")) - 7
    y = contents_line(page, y, "A solved puzzle", page_of(items, "sample")) - 7
    y = contents_line(page, y, "About the names", page_of(items, "about")) - 11
    for habitat in data["habitats"]:
        first, last = ranges[habitat["id"]]
        y = contents_line(page, y, habitat["title"],
                          page_of(items, "puzzle", lambda p, n=first: p["number"] == n), font=BOLD) - 1
        base = y - ascent(SERIF, BODY)
        page.text(page.x0 + 14, base, "Puzzles %d to %d" % (first, last), SERIF, BODY, gray=0.2)
        y = base - descent(SERIF, BODY) - 7
    y -= 4
    contents_line(page, y, "Solutions", page_of(items, "solutions"))
    return page


def howto_page_birds(doc, book, values):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How to play", 26, gap=10)
    for paragraph in book["how_to_play"]:
        y = put_par(page, y, paragraph, gap=8)
    y -= 4
    for band, note in enumerate(book["band_notes"], start=1):
        compass(page, page.x0 + 16, y - 16, 14, ws.BANDS[band])
        below = page.paragraph(page.x0 + 42, y - 4, page.width - 42, note, SERIF, BODY, LEAD)
        y = min(below, y - 34) - 8
    y -= 4
    put_par(page, y, fill("Solutions start on page {solutions_page}.", values))
    return page


def sample_page(doc, data):
    page = doc.new_page()
    demo = data["demo"]
    y = put_heading(page, page.y1, "A solved puzzle", 26, gap=8)
    y = put_par(page, y, "Each loop is one name from the list. Two names may share a letter.",
                gap=12)
    count = demo["size"]
    cell = min(0.34 * INCH, page.width / count)
    size = cell * count
    x = page.x0 + (page.width - size) / 2.0
    top = y
    page.rect(x, top - size, size, size, stroke=1.2, radius=5)
    loops(page, x, top, cell, demo["placements"], 1.1, shade=CMYKColor(0, 0, 0, 0.12))
    letters(page, x, top, cell, demo["grid"], SANSB, 17)
    y = name_list(page, top - size - 16, demo["names"], ticked=True)
    return page


def about_page(doc, book, values):
    page = doc.new_page()
    y = put_heading(page, page.y1, "About the names", 26, gap=10)
    for paragraph in book["about_names"]:
        y = put_par(page, y, fill(paragraph, values), gap=10)
    return page


def notes_page(doc):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Notes", 26, gap=4)
    y = put_par(page, y, "Birds seen, places, dates.", gap=18, gray=0.2)
    while y - 28 > page.y0 + 30:
        y -= 28
        page.line(page.x0, y, page.x1, y, 0.75, gray=0.35)
    return page


def habitat_ranges(data):
    ranges = {}
    for p in data["puzzles"]:
        low, high = ranges.get(p["habitat"], (p["number"], p["number"]))
        ranges[p["habitat"]] = (min(low, p["number"]), max(high, p["number"]))
    return ranges


def wordsearch_items(data):
    items = [("title", None), ("copyright", None), ("contents", None), ("howto", None),
             ("sample", None), ("about", None)]
    items += [("puzzle", p) for p in data["puzzles"]]
    puzzles = data["puzzles"]
    for start in range(0, len(puzzles), 4):
        items.append(("solutions", puzzles[start:start + 4]))
    items.append(("notes", None))
    return plan_pages(items)


def build_wordsearch(book, data, author, path, font_dir=None, year=None):
    """Write the interior of a word-search book. Returns a summary dict."""
    width, height = book["trim_in"][0] * INCH, book["trim_in"][1] * INCH
    items = wordsearch_items(data)
    pages = len(items)
    kdp.check_page_count(pages, *book["trim_in"])
    gutter = kdp.min_gutter(pages) + 0.25
    margins = layout.book_margins(pages, gutter)
    values = {
        "title": book["title"], "author": author, "year": year or this_year(),
        "solutions_page": page_of(items, "solutions"),
        "puzzles": data["totals"]["puzzles"],
        "names": "{:,}".format(data["totals"]["names_to_find"]),
        "birds": data["totals"]["different_birds"], "pages": pages,
    }
    doc = layout.Document(path, width, height, margins, title=book["title"], author=author,
                          subject=book["subtitle"], font_dir=font_dir, number_size=11)
    ranges = habitat_ranges(data)
    cell = min(0.32 * INCH, (width - (gutter + 0.5) * INCH) / book["grid_size"])
    for kind, payload in items:
        if kind == "blank":
            doc.new_page()
        elif kind == "title":
            title_page_birds(doc, book, author)
        elif kind == "copyright":
            copyright_page(doc, book, author, values)
        elif kind == "contents":
            contents_page_birds(doc, data, items, ranges)
        elif kind == "howto":
            howto_page_birds(doc, book, values)
        elif kind == "sample":
            sample_page(doc, data)
        elif kind == "about":
            about_page(doc, book, values)
        elif kind == "puzzle":
            wordsearch_puzzle_page(doc, payload, cell)
        elif kind == "solutions":
            wordsearch_solution_page(doc, payload)
        elif kind == "notes":
            notes_page(doc)
    count = doc.save()
    return {
        "pages": count,
        "page_size_pt": [round(width, 2), round(height, 2)],
        "gutter_in": gutter,
        "blank_pages": doc.blank_pages,
        "solutions_page": values["solutions_page"],
        "first_puzzle_page": page_of(items, "puzzle"),
        "cell_in": round(cell / INCH, 3),
        "min_reader_text_pt": getattr(doc, "min_reader_text", BODY),
    }
