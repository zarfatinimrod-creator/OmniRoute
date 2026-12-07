"""Interior PDFs: the sudoku ladder (paperback and printable edition) and the
habitat word-search book. Black ink only, vector only, no bleed: nothing is drawn
outside the safe area, and layout.Page proves it for every page.
"""
import datetime

from reportlab.lib.colors import CMYKColor

from . import art, books, grader, kdp, layout, nonogram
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
    heavy = min(3.0, gap * 0.55)
    for k in range(rungs):
        yy = y + gap * (k + 1)
        if k < level:
            page.line(x, yy, x + width, yy, heavy)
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


def sudoku_puzzle_page(doc, puzzle, rungs=5):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 30)
    page.text(page.x0, base, "Puzzle %d" % puzzle["number"], BOLD, 30)
    rung_icon(page, page.x1 - 18, page.y1 - 34, puzzle["rung"], rungs)
    page.text(page.x1 - 28, base, "Rung %d" % puzzle["rung"], SANSB, 16, "right")
    y = base - descent(BOLD, 30) - 4
    # the line stops short of the rung icon, which reaches below the header (both books;
    # Book 1 ran its full width before it was published and three lines met the icon)
    width = page.width - 30
    line = "Solves with: " + puzzle["solves_with"] + "."
    if len(wrap(line, SERIF, BODY, width)) > 2:
        raise layout.LayoutError("puzzle %d: the Solves with line needs more than two lines"
                                 % puzzle["number"])
    y = page.paragraph(page.x0, y, width, line, SERIF, BODY, LEAD)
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
    elif t in BOOK2_CAPTIONS:
        text = BOOK2_CAPTIONS[t](step, vals, cand)
    else:
        raise ValueError(t)
    if books.fits_band(step):
        first = step["cells"][0] // 27 * 3 + 1
        text += (" The diagram shows rows %d to %d only, with pencil marks in the cells that "
                 "matter." % (first, first + 2))
    if example["index"] > 0:
        text += " Digits in lighter type have already been found."
    return text


def _cells(cells):
    return books.join_words([books.cell_name(c) for c in cells])


def _marks(cand, cell):
    return books.join_words(grader.digits_of(cand[cell]))


def _removed(step):
    cells = sorted({c for c, _ in step["elim"]})
    return "%s: the crossed-out mark%s" % (_cells(cells), "s" if len(step["elim"]) > 1 else "")


def _caption_skyscraper(step, vals, cand):
    d = step["digits"][0]
    kind, n1, n2 = step["base"]
    other = "column" if kind == "row" else "row"
    base1, top1, base2, top2 = step["cells"]
    return ("Only the marks for %d are shown. In %ss %d and %d the digit %d has exactly two places "
            "(shaded). The marks in %s and %s stand in the same %s, so they cannot both be %d. "
            "So %s or %s is %d. Remove %d from %s." % (
                d, kind, n1, n2, d, books.cell_name(base1), books.cell_name(base2), other, d,
                books.cell_name(top1), books.cell_name(top2), d, d, _removed(step)))


def _caption_kite(step, vals, cand):
    d = step["digits"][0]
    near_r, far_r, near_c, far_c = step["cells"]
    return ("Only the marks for %d are shown. Row %d has two places for %d, and so has column %d "
            "(shaded). %s and %s share box %d, so at most one of them is %d. Then %s or %s is %d. "
            "Remove %d from %s." % (
                d, step["row"], d, step["column"], books.cell_name(near_r).capitalize(),
                books.cell_name(near_c), step["box"], d, books.cell_name(far_r),
                books.cell_name(far_c), d, d, _removed(step)))


def _caption_swordfish(step, vals, cand):
    d = step["digits"][0]
    base, cover = step["base"], step["cover"]
    return ("Only the marks for %d are shown. In %ss %s the digit %d stands only in %ss %s "
            "(shaded). Each of the three %ss takes %d in a different one of these %ss. Remove %d "
            "from the rest of those %ss: %s." % (
                d, base[0], books.join_words(base[1:]), d, cover[0], books.join_words(cover[1:]),
                base[0], d, cover[0], d, cover[0], _removed(step)))


def _caption_xyz(step, vals, cand):
    pivot, w1, w2 = step["cells"]
    z = step["digits"][0]
    return ("The pivot, the darkest cell, is %s and holds %s. The pincers are %s, with %s, and %s, "
            "with %s. One of the three cells is %d, so remove %d from %s, which sees all three." % (
                books.cell_name(pivot), _marks(cand, pivot), books.cell_name(w1), _marks(cand, w1),
                books.cell_name(w2), _marks(cand, w2), z, z, _removed(step)))


def _caption_w_wing(step, vals, cand):
    p, q, e1, e2 = step["cells"]
    x, y = step["link_digit"], step["digits"][0]
    kind, number = step["unit"]
    return ("%s and %s (darker) both hold %d and %d and do not see each other. In %s %d, %d has "
            "only two places: %s, which sees %s, and %s, which sees %s. If %s is not %d it is %d, "
            "so %s is not %d, %s is, and %s is %d. Remove %d from %s." % (
                books.cell_name(p).capitalize(), books.cell_name(q), x, y, kind, number, x,
                books.cell_name(e1), books.cell_name(p), books.cell_name(e2), books.cell_name(q),
                books.cell_name(p), y, x, books.cell_name(e1), x, books.cell_name(e2),
                books.cell_name(q), y, y, _removed(step)))


def _caption_wrap(step, vals, cand):
    d = step["digits"][0]
    a, b = step["clash"]
    tone = "dark" if step["false_color"] == 0 else "light"
    other = "light" if tone == "dark" else "dark"
    return ("Only the marks for %d are shown. Solid lines join the only two places of %d in a row, "
            "column or box; the chain is colored dark and light in turn. Two %s cells, %s and %s, "
            "see each other (dashed line), so they cannot both be %d. Every %s cell loses %d (crossed "
            "out), and every %s cell is %d." % (
                d, d, tone, books.cell_name(a), books.cell_name(b), d, tone, d, other, d))


def _caption_trap(step, vals, cand):
    d = step["digits"][0]
    return ("Only the marks for %d are shown. Solid lines join the only two places of %d in a row, "
            "column or box; the chain is colored dark and light in turn, and one color holds %d. "
            "Remove %d from %s, %s a dark cell and a light cell." % (
                d, d, d, d, _removed(step),
                "each of which sees" if len(step["elim"]) > 1 else "which sees"))


def _caption_xy_chain(step, vals, cand):
    z = step["digits"][0]
    links = ["%s (%s)" % (books.cell_name(c), _marks(cand, c)) for c, _, _ in step["chain"]]
    first, last = step["chain"][0][0], step["chain"][-1][0]
    return ("The chain: %s. If %s is not %d, each cell forces the next, and %s is %d. One end is "
            "%d, so remove %d from %s." % (
                "; ".join(links), books.cell_name(first), z, books.cell_name(last), z, z, z,
                _removed(step)))


BOOK2_CAPTIONS = {
    "skyscraper": _caption_skyscraper,
    "two_string_kite": _caption_kite,
    "swordfish": _caption_swordfish,
    "xyz_wing": _caption_xyz,
    "w_wing": _caption_w_wing,
    "color_wrap": _caption_wrap,
    "color_trap": _caption_trap,
    "xy_chain": _caption_xy_chain,
}


def _digit_cells(cand, digit):
    return {i for i in range(81) if cand[i] & (1 << (digit - 1))}


def book2_plan(plan, step, vals, cand):
    """The diagram of a Book 2 move: which cells to shade, which marks to show and
    the chain lines, as (cell, digit, cell, digit, "strong" or "weak")."""
    t = step["t"]
    plan["mark_pt"] = 15.0
    links = []
    if t in ("skyscraper", "two_string_kite", "swordfish", "color_wrap", "color_trap"):
        digit = step["digits"][0]
        plan["only"] = digit
        plan["marks"] = _digit_cells(cand, digit)
        plan["bold"] = {(i, digit) for i in step["cells"]}
    if t == "skyscraper":
        kind, n1, n2 = step["base"]
        plan["shade"] = set(step["cells"])
        plan["tint"] = (set(unit_cells(kind, n1)) | set(unit_cells(kind, n2))) - plan["shade"]
        links = [(a, digit, b, digit, "strong") for a, b in step["strong"]]
        links += [(a, digit, b, digit, "weak") for a, b in step["weak"]]
    elif t == "two_string_kite":
        plan["shade"] = set(step["cells"])
        plan["tint"] = (set(unit_cells("row", step["row"])) | set(unit_cells("column", step["column"]))) \
            - plan["shade"]
        links = [(a, digit, b, digit, "strong") for a, b in step["strong"]]
        links += [(a, digit, b, digit, "weak") for a, b in step["weak"]]
    elif t == "swordfish":
        lines = set()
        for n in step["base"][1:]:
            lines |= set(unit_cells(step["base"][0], n))
        for n in step["cover"][1:]:
            lines |= set(unit_cells(step["cover"][0], n))
        plan["shade"] = set(step["cells"])
        plan["tint"] = lines - plan["shade"]
    elif t in ("color_wrap", "color_trap"):
        plan["dark"] = {c for c, k in step["colors"] if k == 0}
        plan["tint"] = {c for c, k in step["colors"] if k == 1}
        plan["bold"] = {(c, digit) for c, _ in step["colors"]}
        links = [(a, digit, b, digit, "strong") for a, b in step["links"]]
        if t == "color_wrap":
            a, b = step["clash"]
            links.append((a, digit, b, digit, "weak"))
    elif t == "xyz_wing":
        pivot, w1, w2 = step["cells"]
        plan["dark"] = {pivot}
        plan["shade"] = {w1, w2}
        plan["marks"] = {pivot, w1, w2} | {c for c, _ in step["elim"]}
        plan["bold"] = {(i, d) for i in (pivot, w1, w2) for d in grader.digits_of(cand[i])}
    elif t == "w_wing":
        p, q, e1, e2 = step["cells"]
        x = step["link_digit"]
        plan["dark"] = {p, q}
        plan["shade"] = {e1, e2}
        plan["tint"] = set(unit_cells(*step["unit"])) - {e1, e2}
        plan["marks"] = {p, q, e1, e2} | {c for c, _ in step["elim"]}
        plan["bold"] = {(i, d) for i in (p, q) for d in grader.digits_of(cand[i])} | {(e1, x), (e2, x)}
        links = [(e1, x, e2, x, "strong"), (p, x, e1, x, "weak"), (e2, x, q, x, "weak")]
    elif t == "xy_chain":
        chain = step["chain"]
        cells = [c for c, _, _ in chain]
        plan["dark"] = {cells[0], cells[-1]}
        plan["shade"] = set(cells[1:-1])
        plan["marks"] = set(cells) | {c for c, _ in step["elim"]}
        plan["bold"] = {(c, d) for c in cells for d in grader.digits_of(cand[c])}
        for k, (cell, was_not, now) in enumerate(chain):
            links.append((cell, was_not, cell, now, "strong"))
            if k + 1 < len(chain):
                links.append((cell, now, chain[k + 1][0], now, "weak"))
    plan["links"] = links
    return plan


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
    elif t in BOOK2_CAPTIONS:
        book2_plan(plan, step, vals, cand)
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
    if plan.get("mark_pt"):
        small = max(small, plan["mark_pt"])
    tone = {}
    for cells, value in ((plan["tint"], 0.90), (plan["shade"], 0.74), (plan["dark"], 0.58)):
        for i in cells:
            tone[i] = value

    def mark_at(i, d):
        cx, cy = corner(i)
        return (cx + s / 2.0 + ((d - 1) % 3 - 1) * s * 0.30,
                cy + s / 2.0 - ((d - 1) // 3 - 1) * s * 0.30)

    links = plan.get("links") or []
    for a, da, b, db, kind in links:
        (xa, ya), (xb, yb) = mark_at(a, da), mark_at(b, db)
        page.line(xa, ya, xb, yb, 1.6 if kind == "strong" else 1.3,
                  dash=None if kind == "strong" else [3.2, 2.4])
    write = plan["write"]
    for i in shown:
        cx, cy = corner(i)
        cx, cy = cx + s / 2.0, cy + s / 2.0
        if vals[i]:
            font, gray = (SANSB, 0.0) if givens[i] else (SANS, 0.3)
            if links:
                w = text_width(str(vals[i]), font, big)
                page.rect(cx - w / 2.0 - 1.5, cy - big * 0.42, w + 3.0, big * 0.84, stroke=0,
                          fill_gray=tone.get(i, 1.0))
            page.text(cx, cy - big * 0.35, str(vals[i]), font, big, "center", gray)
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
                if links:  # a patch of the cell's own tone keeps chain lines off the digit
                    w = text_width(str(d), SANSB, small)
                    page.rect(mx - w / 2.0 - 1.2, my - small * 0.42, w + 2.4, small * 0.84, stroke=0,
                              fill_gray=tone.get(i, 1.0))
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
    if book.get("ladder_rungs", 5) > 5:
        rows = book["ladder_rungs"]
        cell = min(46.0, (y - 40 - foot) / (rows + 1.2))
        left = mid - 1.5 * cell
        art.ladder(doc.c, left, foot, cell, rows, BLACK, CMYKColor(0, 0, 0, 0.22), BLACK, BLACK, SANSB,
                   faint=5, faint_colour=CMYKColor(0, 0, 0, 0.35))
    else:
        art.ladder(doc.c, left, foot, cell, rows, BLACK, CMYKColor(0, 0, 0, 0.22), BLACK, BLACK, SANSB)
    page.mark("ladder", left - 6, foot - cell * 0.6, left + 3 * cell + 6, foot + rows * cell + cell * 0.6)
    if author:
        page.text(mid, page.y0 + 30, author, SANSB, 16, "center")
    return page


def edition_trim(book, edition):
    """Trim of the bound edition, in inches: the hardcover has its own trim."""
    return tuple(book["hardcover"]["trim_in"]) if edition == "hardcover" else tuple(book["trim_in"])


def copyright_extra(book, edition, series):
    """Lines the hardcover adds under the title on the copyright page. A series name is
    printed only where a line asks for it with {series}: a printed book cannot be
    corrected after upload, so the line stays out until the series is decided."""
    if edition != "hardcover":
        return []
    lines = book["hardcover"]["copyright_extra"]
    if not series and any("{series}" in t for t in lines):
        raise layout.LayoutError("this hardcover's copyright page needs its series name")
    return [t.replace("{series}", series or "") for t in lines]


def copyright_page(doc, book, author, values, extra=()):
    page = doc.new_page()
    page.numbered = False
    lines = [fill(t, values) for t in book["copyright"]]
    lines[1:1] = list(extra)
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
    first = ("Before you climb on", page_of(items, "recap"), 0) if "recap" in book else (
        "How to play", page_of(items, "howto"), 0)
    rows = [first, ("How this book works", page_of(items, "works"), 0)]
    for rung in book["rungs"]:
        first, last = ranges[rung["level"]]
        rows.append(("Rung %d: %s" % (rung["level"], rung["name"]),
                     page_of(items, "lesson", lambda p, lv=rung["level"]: p[0]["level"] == lv), 0))
        rows.append(("Puzzles %d to %d" % (first, last),
                     page_of(items, "puzzle", lambda p, n=first: p["number"] == n), 28))
    rows.append(("Your ladder", page_of(items, "record"), 0))
    rows.append(("Solutions", page_of(items, "solutions"), 0))
    if "notes_prompt" in book:
        rows.append(("Notes", page_of(items, "notes"), 0))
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


def recap_page(doc, book):
    """Book 2: the ten moves of Book 1, two lines each."""
    page = doc.new_page()
    y = put_heading(page, page.y1, "Before you climb on", 30, gap=6)
    y = put_par(page, y, "The ten moves of Book 1, which you will need here as well:", gap=10)
    for lead, text in book["recap"]:
        y = page.rich(page.x0, y, page.width, [(lead, BOLD), (text, SERIF)], BODY, LEAD) - 9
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
    items += [("recap" if "recap" in book else "howto", None), ("works", None)]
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
    if "notes_prompt" in book:
        items.append(("notes", None))
    return plan_pages(items, bound=(edition in ("paperback", "hardcover")))


def build_sudoku(book, data, author, path, page_size=None, edition="paperback", font_dir=None,
                 year=None, series=None):
    """Write the interior of a sudoku ladder book. Returns a summary dict.
    edition: "paperback", "hardcover" (its own trim, a series line on the copyright
    page) or "printable" (flat margins, a cover page, any paper size)."""
    trim = edition_trim(book, edition)
    width, height = page_size or (trim[0] * INCH, trim[1] * INCH)
    extra = copyright_extra(book, edition, series)
    items = sudoku_items(book, data, edition)
    pages = len(items)
    if edition in ("paperback", "hardcover"):
        kdp.check_page_count(pages, trim[0], trim[1], binding=edition)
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
            copyright_page(doc, book, author, values, extra)
        elif kind == "contents":
            contents_page_sudoku(doc, book, items, ranges)
        elif kind == "cover":
            from . import pdf_cover
            pdf_cover.printable_cover_page(doc, book, data, author)
        elif kind == "readme":
            readme_page(doc, book, items, ranges, author, values)
        elif kind == "howto":
            howto_page_sudoku(doc, book)
        elif kind == "recap":
            recap_page(doc, book)
        elif kind == "notes":
            notes_page(doc, book["notes_prompt"])
        elif kind == "works":
            works_page_sudoku(doc, book, ranges, values)
        elif kind == "lesson":
            rung, lesson, index = payload
            example = books.lesson_example(data, rung["level"], lesson["technique"],
                                           lesson.get("nth", 0))
            if example is None:
                raise layout.LayoutError("no worked example for %s" % lesson["technique"])
            lesson_page(doc, rung, lesson, example, ranges[rung["level"]])
            lesson_pages += 1
        elif kind == "puzzle":
            sudoku_puzzle_page(doc, payload, book.get("ladder_rungs", 5))
        elif kind == "record":
            record_page(doc, book, ranges, values)
        elif kind == "solutions":
            sudoku_solution_page(doc, payload, first_solutions)
            first_solutions = False
    count = doc.save()
    summary = {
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
    if edition == "hardcover":
        summary.update(edition="hardcover", copyright_extra=extra)
    return summary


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


def notes_page(doc, prompt="Birds seen, places, dates."):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Notes", 26, gap=4)
    y = put_par(page, y, prompt, gap=18, gray=0.2)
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


def build_wordsearch(book, data, author, path, font_dir=None, year=None, edition="paperback",
                     series=None):
    """Write the interior of a word-search book. Returns a summary dict.
    edition: "paperback" or "hardcover" (its own trim, a series line on the copyright page)."""
    trim = edition_trim(book, edition)
    width, height = trim[0] * INCH, trim[1] * INCH
    extra = copyright_extra(book, edition, series)
    items = wordsearch_items(data)
    pages = len(items)
    kdp.check_page_count(pages, trim[0], trim[1], binding=edition)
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
            copyright_page(doc, book, author, values, extra)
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
    summary = {
        "pages": count,
        "page_size_pt": [round(width, 2), round(height, 2)],
        "gutter_in": gutter,
        "blank_pages": doc.blank_pages,
        "solutions_page": values["solutions_page"],
        "first_puzzle_page": page_of(items, "puzzle"),
        "cell_in": round(cell / INCH, 3),
        "min_reader_text_pt": getattr(doc, "min_reader_text", BODY),
    }
    if edition == "hardcover":
        summary.update(edition="hardcover", copyright_extra=extra)
    return summary


# ------------------------------------------------------------------ nonograms

NONO_CELL = {10: 0.50 * INCH, 15: 0.36 * INCH, 20: 0.27 * INCH}
CLUE_PT = 16
DIGIT_EM = 0.556          # every digit of Liberation Sans Bold is 0.556 em wide
CLUE_GAP = 0.4 * CLUE_PT  # between two numbers of a row clue
CLUE_PITCH = 17.5         # between two numbers of a column clue, baseline to baseline
CLUE_PAD = 6.0
NONO_TOP = 36.0           # header of a puzzle page
NONO_BOTTOM = 96.0        # date line, upside-down hint and page number
HINT_PT = 12
NARROW = 80               # percent: a column-clue number too wide for its cell is set narrower
CLUE_SPACE = 4.0          # the least room left beside a column-clue number inside its cell
SAFE_PAGE = (7.375 * INCH, 10.0 * INCH)  # 8.5 x 11 page, margins for 24-150 pages


def clue_width(clue, size=CLUE_PT):
    numbers = clue or [0]
    return sum(len(str(n)) for n in numbers) * DIGIT_EM * size + 0.4 * size * (len(numbers) - 1)


def clue_box(row_clues, col_clues, cell):
    """(width of the row-clue band, height of the column-clue band, grid side)."""
    band_w = max(clue_width(c) for c in row_clues) + 2 * CLUE_PAD
    band_h = max(len(c) or 1 for c in col_clues) * CLUE_PITCH + CLUE_PAD
    return band_w, band_h, cell * len(col_clues)


def nonogram_fits(row_clues, col_clues, area=SAFE_PAGE):
    """True if the clues fit beside the grid at 16 pt on one page."""
    band_w, band_h, grid = clue_box(row_clues, col_clues, NONO_CELL[len(col_clues)])
    return band_w + grid <= area[0] and band_h + grid <= area[1] - NONO_TOP - NONO_BOTTOM


def nono_grid_lines(page, x, top, cell, n, thin=0.75, thick=2.0, border=2.5, gray=0.0):
    side = cell * n
    for k in range(1, n):
        w = thick if k % 5 == 0 else thin
        page.line(x + k * cell, top, x + k * cell, top - side, w, gray=gray)
        page.line(x, top - k * cell, x + side, top - k * cell, w, gray=gray)
    page.rect(x, top - side, side, side, stroke=border, gray=gray)


def column_clue_scale(value, cell, size=CLUE_PT):
    """Horizontal scale (percent) for one column-clue number: two-digit numbers in the
    20 x 20 cells are set narrower, so next-door columns never read as one number."""
    return NARROW if text_width(str(value), SANSB, size) > cell - CLUE_SPACE else 100


def nono_clues(page, gx, gtop, cell, row_clues, col_clues, size=CLUE_PT, pitch=CLUE_PITCH,
               pad=CLUE_PAD, band=True):
    """Clue numbers above and to the left of a grid whose top-left corner is (gx, gtop)."""
    band_w, band_h, side = clue_box(row_clues, col_clues, cell) if size == CLUE_PT else (
        max(clue_width(c, size) for c in row_clues) + 2 * pad,
        max(len(c) or 1 for c in col_clues) * pitch + pad, cell * len(col_clues))
    if band:
        page.rect(gx, gtop, side, band_h, stroke=0, fill_gray=0.90)
        page.rect(gx - band_w, gtop - side, band_w, side, stroke=0, fill_gray=0.90)
        # every other line a shade darker, so two-digit clues in next-door columns never run together
        for k in range(1, len(col_clues), 2):
            page.rect(gx + k * cell, gtop, cell, band_h, stroke=0, fill_gray=0.80)
        for k in range(1, len(row_clues), 2):
            page.rect(gx - band_w, gtop - (k + 1) * cell, band_w, cell, stroke=0, fill_gray=0.80)
        # thin rules carry the grid lines through both bands, so each clue reads as its own line
        for k in range(1, len(col_clues)):
            page.line(gx + k * cell, gtop, gx + k * cell, gtop + band_h, 0.75, gray=0.6)
        for k in range(1, len(row_clues)):
            page.line(gx - band_w, gtop - k * cell, gx, gtop - k * cell, 0.75, gray=0.6)
    down = descent(SANSB, size)
    for c, clue in enumerate(col_clues):
        numbers = clue or [0]
        for k, value in enumerate(reversed(numbers)):
            page.text(gx + (c + 0.5) * cell, gtop + pad * 0.6 + down + k * pitch, str(value), SANSB,
                      size, "center", hscale=column_clue_scale(value, cell, size))
    for r, clue in enumerate(row_clues):
        x = gx - pad
        base = gtop - (r + 0.5) * cell - size * 0.35
        for value in reversed(clue or [0]):
            w = page.text(x, base, str(value), SANSB, size, "right")
            x -= w + 0.4 * size
    return band_w, band_h


def nonogram_puzzle_page(doc, puzzle):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 22)
    page.text(page.x0, base, "Puzzle %d" % puzzle["number"], BOLD, 22)
    n = puzzle["size"]
    page.text(page.x1, base, "Level %d  \u00b7  %d \u00d7 %d" % (puzzle["level"], n, n), SANSB, 16,
              "right")
    cell = NONO_CELL[n]
    band_w, band_h, side = clue_box(puzzle["row_clues"], puzzle["col_clues"], cell)
    if band_h + side > page.height - NONO_TOP - NONO_BOTTOM or band_w + side > page.width:
        raise layout.LayoutError("puzzle %d: clues do not fit at %d pt" % (puzzle["number"], CLUE_PT))
    left = page.x0 + (page.width - band_w - side) / 2.0
    gx, gtop = left + band_w, page.y1 - NONO_TOP - band_h
    nono_clues(page, gx, gtop, cell, puzzle["row_clues"], puzzle["col_clues"])
    nono_grid_lines(page, gx, gtop, cell, n)
    yy = gtop - side - 30
    page.text(gx, yy, "Date", SERIF, BODY)
    page.line(gx + 44, yy - 2, gx + 170, yy - 2, 0.75)
    page.text(gx + side - 170, yy, "Time", SERIF, BODY)
    page.line(gx + side - 124, yy - 2, gx + side, yy - 2, 0.75)
    flipped_paragraph(page, page.y0 + 30, puzzle["hint"], SERIF, HINT_PT, 15, page.width - 30)
    return page


def nono_picture(page, x, top, cell, rows, gray=0.0, line_gray=0.55, border=1.2):
    """A solved picture: shaded squares filled, thin grid lines."""
    n = len(rows)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "#":
                page.rect(x + c * cell, top - (r + 1) * cell, cell, cell, stroke=0, fill_gray=gray)
    nono_grid_lines(page, x, top, cell, n, 0.75, 0.75, border, gray=line_gray)


def nonogram_solution_page(doc, chunk):
    page = doc.new_page()
    base = page.y1 - ascent(BOLD, 22)
    page.text(page.x0, base, "Solutions", BOLD, 22)
    page.text(page.x1, base, "Puzzles %d to %d" % (chunk[0]["number"], chunk[-1]["number"]),
              SERIF, BODY, "right")
    top = base - 16
    slot_w = page.width / 2.0
    slot_h = (top - (page.y0 + 22)) / 3.0
    side = min(slot_w - 24, slot_h - 30)
    for k, puzzle in enumerate(chunk):
        col, row = k % 2, k // 2
        sx = page.x0 + col * slot_w + (slot_w - side) / 2.0
        sy = top - row * slot_h
        page.text(sx, sy - ascent(SANSB, 12) - 2, "%d.  %s" % (puzzle["number"], puzzle["name"]),
                  SANSB, 12)
        nono_picture(page, sx, sy - 20, side / puzzle["size"], puzzle["solution"])
    return page


def _squares(cells):
    """1-based square numbers as words: '3', '3 and 4', '3 to 7'."""
    nums = sorted(i + 1 for i in cells)
    runs, start = [], None
    for k, v in enumerate(nums):
        if start is None:
            start = v
        if k + 1 == len(nums) or nums[k + 1] != v + 1:
            runs.append(str(start) if start == v else ("%d and %d" % (start, v) if v == start + 1
                                                       else "%d to %d" % (start, v)))
            start = None
    return books.join_words(runs)


def _covers(clue, starts):
    return [(s, s + length - 1) for s, length in zip(starts, clue)]


def nonogram_caption(example):
    kind, number = example["line"]
    clue = example["clue"]
    left, right = example["left"], example["right"]
    shaded = [i for i in example["new"] if example["after"][i] == nonogram.FILLED]
    dotted = [i for i in example["new"] if example["after"][i] == nonogram.EMPTY]

    def where(starts):
        return books.join_words([str(a + 1) if a == b else "%d to %d" % (a + 1, b + 1)
                                 for a, b in _covers(clue, starts)])

    text = "Puzzle %d, %s %d, clue %s. " % (example["puzzle"], kind, number,
                                             " ".join(str(c) for c in clue))
    text += "Pushed left, the block%s cover%s %s; pushed right, %s. " % (
        "s" if len(clue) > 1 else "", "" if len(clue) > 1 else "s",
        ("squares " if any(a != b for a, b in _covers(clue, left)) or len(clue) > 1 else "square ")
        + where(left), where(right))
    if example["rule"] == "S":
        text += ("Both positions cover every shaded square already found (the dark squares) and "
                 "no dot. ")
    elif nonogram.EMPTY in example["before"]:
        text += "Both positions keep off the dots. "
    parts = []
    if shaded:
        parts.append("shade %s" % _squares(shaded))
    if dotted:
        parts.append("dot %s" % _squares(dotted))
    return text + "New: " + " and ".join(parts) + "."


def nono_line(page, x, y, cell, values, blocks=None, new=(), dots_light=False):
    """One line of squares with its top-left corner at (x, y). `values` holds
    UNKNOWN / EMPTY / FILLED; `blocks` (start, end) draws a pushed placement.

    A dot always means an empty square. On a pushed row a square already shaded is a
    dark square set inside the grey block, so the block still shows around it."""
    n = len(values)
    labels = []
    if blocks:
        for k, (a, b) in enumerate(blocks):
            page.rect(x + a * cell + 2, y - cell + 2, (b - a + 1) * cell - 4, cell - 4, stroke=0,
                      fill_gray=0.62, radius=3)
            # the number sits on the square nearest the middle that holds no shaded-square dot;
            # a block made only of such squares gets it between two of them, over a grey patch
            free = [i for i in range(a, b + 1) if values[i] != nonogram.FILLED]
            mid = (a + b) / 2.0
            spot = min(free, key=lambda i: (abs(i - mid), i)) + 0.5 if free else mid + 0.5
            labels.append((x + spot * cell, str(k + 1), not free))
    for i, v in enumerate(values):
        cx = x + (i + 0.5) * cell
        if v == nonogram.FILLED and not blocks:
            page.rect(x + i * cell, y - cell, cell, cell, stroke=0, fill_gray=0.0)
        elif v == nonogram.EMPTY:
            page.circle(cx, y - cell / 2.0, 2.2, stroke=0, fill_gray=0.55 if dots_light else 0.0)
        elif v == nonogram.FILLED and blocks:
            inset = 2 + max(1.5, cell * 0.12)  # inside the grey block (inset 2), a grey rim around
            page.rect(x + i * cell + inset, y - cell + inset, cell - 2 * inset, cell - 2 * inset,
                      stroke=0, fill_gray=0.0)
    for k in range(1, n):
        page.line(x + k * cell, y, x + k * cell, y - cell, 2.0 if k % 5 == 0 else 0.75)
    page.rect(x, y - cell, n * cell, cell, stroke=1.5)
    for lx, label, patch in labels:
        if patch:  # a block made only of shaded squares: the number sits on their dark fill
            page.rect(lx - 5, y - cell + 4, 10, cell - 8, stroke=0, fill_gray=0.0)
        page.text(lx, y - cell / 2.0 - 4, label, SANSB, 11, "center", gray=1.0)
    for i in new:
        cx = x + (i + 0.5) * cell
        path = page.c.beginPath()
        path.moveTo(cx, y - cell - 3)
        path.lineTo(cx - 4.5, y - cell - 10)
        path.lineTo(cx + 4.5, y - cell - 10)
        path.close()
        page.c.setFillGray(0)
        page.c.drawPath(path, stroke=0, fill=1)
        page.mark("arrow", cx - 4.5, y - cell - 10, cx + 4.5, y - cell - 3)


def nonogram_lesson_page(doc, level, example, puzzle_range):
    lesson = level["lesson"]
    page = doc.new_page()
    y = put_kicker(page, page.y1, "Level %d  \u00b7  Puzzles %d to %d" % (
        level["level"], puzzle_range[0], puzzle_range[1]))
    y = put_heading(page, y, lesson["title"], 30)
    for paragraph in lesson["paragraphs"]:
        y = put_par(page, y, paragraph)
    y -= 6
    kind, number = example["line"]
    page.text(page.x0, y - ascent(SANSB, BODY), "Worked example: puzzle %d, %s %d" % (
        example["puzzle"], kind, number), SANSB, BODY)
    y -= 34
    n = len(example["before"])
    label_w = 112
    cell = min(30.0, (page.width - label_w) / n)
    x = page.x0 + label_w
    clue = " ".join(str(c) for c in example["clue"])
    page.text(page.x0, y - ascent(SANS, BODY), "Clue", SANS, BODY, gray=0.3)
    page.text(x, y - ascent(SANSB, BODY), clue, SANSB, BODY)
    y -= 28
    for k in range(n):
        page.text(x + (k + 0.5) * cell, y - 11, str(k + 1), SANS, 9 if n > 15 else 10, "center", 0.35)
    y -= 15
    rows = [("Before", dict(values=example["before"])),
            ("Pushed left", dict(values=example["before"], blocks=_covers(example["clue"], example["left"]))),
            ("Pushed right", dict(values=example["before"], blocks=_covers(example["clue"], example["right"]))),
            ("After", dict(values=example["after"], new=example["new"]))]
    for label, kw in rows:
        page.text(page.x0, y - cell / 2.0 - 5, label, SANSB if label in ("Before", "After") else SANS,
                  BODY)
        nono_line(page, x, y, cell, **kw)
        y -= cell + (24 if label == "After" else 12)
    y -= 6
    page.paragraph(page.x0, y, page.width, nonogram_caption(example), SERIF, BODY, LEAD)
    return page


def nonogram_frames(howto):
    """The how-to example: the grid after each of the first steps, and solved."""
    _, steps, _ = nonogram.solve(howto["row_clues"], howto["col_clues"], record=True)
    n = len(howto["row_clues"])
    grid = [[nonogram.UNKNOWN] * n for _ in range(n)]
    frames = []
    for step in steps:
        kind, number = step["line"]
        for i, v in enumerate(step["after"]):
            if kind == "row":
                grid[number - 1][i] = v
            else:
                grid[i][number - 1] = v
        clue = howto["row_clues" if kind == "row" else "col_clues"][number - 1]
        frames.append(([list(r) for r in grid], "%s %d (%s)" % (
            kind.capitalize(), number, " ".join(str(c) for c in clue) or "0"), step))
    return frames


def howto_page_nonogram(doc, book, data):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How to play", 30)
    for paragraph in book["how_to_play"]:
        y = put_par(page, y, paragraph)
    y = put_par(page, y, book["how_to_example"], gap=12)
    howto = data["demo"]["howto"]
    frames = nonogram_frames(howto)
    shown = frames[:5] + [(frames[-1][0], "Solved", None)]
    n = len(howto["row_clues"])
    cell = 22.0
    size, pitch, pad = 14, 15.5, 4.0
    band_w = max(clue_width(c, size) for c in howto["row_clues"]) + 2 * pad
    band_h = max(len(c) or 1 for c in howto["col_clues"]) * pitch + pad
    slot_w = page.width / 3.0
    slot_h = band_h + n * cell + 34
    for k, (grid, caption, step) in enumerate(shown):
        col, row = k % 3, k // 3
        gx = page.x0 + col * slot_w + (slot_w - band_w - n * cell) / 2.0 + band_w
        gtop = y - row * slot_h - band_h
        nono_clues(page, gx, gtop, cell, howto["row_clues"], howto["col_clues"], size, pitch, pad)
        new = set(step["new"]) if step else set()
        for r in range(n):
            for c in range(n):
                v = grid[r][c]
                fresh = step and (r if step["line"][0] == "column" else c) in new and (
                    (step["line"][0] == "row" and r == step["line"][1] - 1)
                    or (step["line"][0] == "column" and c == step["line"][1] - 1))
                if v == nonogram.FILLED:
                    page.rect(gx + c * cell, gtop - (r + 1) * cell, cell, cell, stroke=0,
                              fill_gray=0.45 if fresh else 0.0)
                elif v == nonogram.EMPTY:
                    page.circle(gx + (c + 0.5) * cell, gtop - (r + 0.5) * cell, 2.0, stroke=0,
                                fill_gray=0.0)
        nono_grid_lines(page, gx, gtop, cell, n, 0.75, 0.75, 1.5)
        label = ("%d. " % (k + 1) if step else "") + caption
        page.text(gx + n * cell / 2.0, gtop - n * cell - 20, label, SANSB, BODY, "center")
    yy = y - 2 * slot_h - 4
    rest = howto_rest(frames[len(shown) - 1:])
    if rest:
        yy = put_par(page, yy, rest)
    put_par(page, yy, "Lighter squares are the ones the step has just shaded.", gap=0)
    return page


def howto_rest(frames):
    """The steps between the last frame shown and the solved grid, in words, read
    from the solver's own steps: 'Then column 2 (2 1) shades squares 3 and 5 ...'."""
    said = []
    for _, caption, step in frames:
        kind, number = step["line"]
        clue = caption[caption.index("("):]
        acts = []
        for value, verb in ((nonogram.FILLED, "shades"), (nonogram.EMPTY, "dots")):
            cells = [i for i in step["new"] if step["after"][i] == value]
            if cells:
                acts.append("%s square%s %s" % (verb, "s" if len(cells) > 1 else "", _squares(cells)))
        said.append("%s %d %s %s" % (kind, number, clue, " and ".join(acts)))
    if not said:
        return ""
    if len(said) > 1:
        said[-1] = "and " + said[-1]
    return "Then " + "; ".join(said) + ", and the grid is solved."


def title_page_nonogram(doc, book, data, author):
    page = doc.new_page()
    page.numbered = False
    mid = (page.x0 + page.x1) / 2.0
    y = page.y1 - 70
    size = art.fit_size(book["title"], BOLD, page.width, 52)
    page.text(mid, y - ascent(BOLD, size), book["title"], BOLD, size, "center")
    y -= size * 1.5
    y = page.paragraph(page.x0 + 30, y, page.width - 60, book["subtitle"], SERIF, 18, 25,
                       align="center")
    cover = data["demo"]["cover"]
    n = len(cover["solution"])
    cell = min(16.0, (y - page.y0 - 120) / n)
    nono_picture(page, mid - n * cell / 2.0, y - 40, cell, cover["solution"], gray=0.0,
                 line_gray=0.7)
    if author:
        page.text(mid, page.y0 + 30, author, SANSB, 16, "center")
    return page


def level_ranges(data):
    ranges = {}
    for p in data["puzzles"]:
        low, high = ranges.get(p["level"], (p["number"], p["number"]))
        ranges[p["level"]] = (min(low, p["number"]), max(high, p["number"]))
    return ranges


def contents_page_nonogram(doc, book, items, ranges):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Contents", 30, gap=18)
    rows = [("How to play", page_of(items, "howto"), 0)]
    for level in book["levels"]:
        first, last = ranges[level["level"]]
        rows.append(("Level %d: %s" % (level["level"], level["lesson"]["title"]),
                     page_of(items, "lesson", lambda p, lv=level["level"]: p["level"] == lv), 0))
        rows.append(("%s, puzzles %d to %d" % (level["name"].split(", ")[-1], first, last),
                     page_of(items, "puzzle", lambda p, n=first: p["number"] == n), 28))
    rows.append(("Your garden", page_of(items, "record"), 0))
    rows.append(("Solutions", page_of(items, "solutions"), 0))
    rows.append(("Notes", page_of(items, "notes"), 0))
    for label, number, indent in rows:
        y = contents_line(page, y, label, number, indent=indent) - (6 if indent == 0 else 14)
    return page


def record_page_nonogram(doc, book, data, ranges, values):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Your garden", 30)
    y = put_par(page, y, "Tick each puzzle when its picture is finished.", gap=14)
    box = 22.0
    per_row = 10
    step_x = page.width / per_row
    for level in book["levels"]:
        first, last = ranges[level["level"]]
        base = y - ascent(SANSB, BODY)
        page.text(page.x0, base, "Level %d  \u00b7  %s" % (level["level"], level["name"]), SANSB, BODY)
        y = base - descent(SANSB, BODY) - 7
        for k, number in enumerate(range(first, last + 1)):
            col, row = k % per_row, k // per_row
            bx = page.x0 + col * step_x + (step_x - box) / 2.0
            by = y - row * (box + 16) - box
            page.rect(bx, by, box, box, stroke=1.0)
            page.text(bx + box / 2.0, by - 11, str(number), SANS, 10, "center", 0.3)
        rows = (last - first + per_row) // per_row
        y -= rows * (box + 16) + 8
    put_par(page, y, fill("The solutions begin on page {solutions_page}. Try the hint at the foot "
                          "of the puzzle page before you look.", values))
    return page


def nonogram_items(data):
    items = [("title", None), ("copyright", None), ("contents", None), ("howto", None)]
    for level in data["levels"]:
        items.append(("lesson", level))
        items += [("puzzle", p) for p in data["puzzles"] if p["level"] == level["level"]]
    items.append(("record", None))
    puzzles = data["puzzles"]
    for start in range(0, len(puzzles), 6):
        items.append(("solutions", puzzles[start:start + 6]))
    items.append(("notes", None))
    return plan_pages(items)


def build_nonogram(book, data, author, path, font_dir=None, year=None):
    """Write the interior of a nonogram book. Returns a summary dict."""
    width, height = book["trim_in"][0] * INCH, book["trim_in"][1] * INCH
    items = nonogram_items(data)
    pages = len(items)
    kdp.check_page_count(pages, *book["trim_in"])
    gutter = kdp.min_gutter(pages) + 0.25
    margins = layout.book_margins(pages, gutter)
    values = {
        "title": book["title"], "author": author, "year": year or this_year(),
        "solutions_page": page_of(items, "solutions"),
        "puzzles": len(data["puzzles"]), "pages": pages,
    }
    doc = layout.Document(path, width, height, margins, title=book["title"], author=author,
                          subject=book["subtitle"], font_dir=font_dir)
    ranges = level_ranges(data)
    lessons = {level["level"]: level for level in book["levels"]}
    examples = []
    for kind, payload in items:
        if kind == "blank":
            doc.new_page()
        elif kind == "title":
            title_page_nonogram(doc, book, data, author)
        elif kind == "copyright":
            copyright_page(doc, book, author, values)
        elif kind == "contents":
            contents_page_nonogram(doc, book, items, ranges)
        elif kind == "howto":
            howto_page_nonogram(doc, book, data)
        elif kind == "lesson":
            level = lessons[payload["level"]]
            example = books.nonogram_lesson_example(data, level["level"], level["lesson"]["kind"])
            if example is None:
                raise layout.LayoutError("no worked example for level %d" % level["level"])
            examples.append(dict(example, page=doc.count + 1))
            nonogram_lesson_page(doc, level, example, ranges[level["level"]])
        elif kind == "puzzle":
            nonogram_puzzle_page(doc, payload)
        elif kind == "record":
            record_page_nonogram(doc, book, data, ranges, values)
        elif kind == "solutions":
            nonogram_solution_page(doc, payload)
        elif kind == "notes":
            notes_page(doc, book["notes_prompt"])
    count = doc.save()
    return {
        "pages": count,
        "page_size_pt": [round(width, 2), round(height, 2)],
        "gutter_in": gutter,
        "blank_pages": doc.blank_pages,
        "lesson_pages": len(examples),
        "lesson_examples": [{k: e[k] for k in ("page", "puzzle", "line", "clue", "rule")} for e in examples],
        "solutions_page": values["solutions_page"],
        "first_puzzle_page": page_of(items, "puzzle"),
        "first_lesson_page": page_of(items, "lesson"),
        "lesson_page_numbers": [n + 1 for n, (kind, _) in enumerate(items) if kind == "lesson"],
        "min_reader_text_pt": BODY,
        "clue_pt": CLUE_PT,
        "hint_pt": HINT_PT,
    }


def solutions_sheet(data, path, font_dir=None, per_row=10):
    """Every solution picture of a nonogram book on one page, with its number and
    without its name: the sheet for the naming check."""
    layout.register_fonts(font_dir)
    tile, gap, label = 90.0, 18.0, 14.0
    rows = (len(data["puzzles"]) + per_row - 1) // per_row
    width = per_row * (tile + gap) + gap
    height = rows * (tile + gap + label) + gap
    c = layout.new_canvas(path, width, height)
    c.setFillGray(1)
    c.rect(0, 0, width, height, stroke=0, fill=1)
    for k, p in enumerate(data["puzzles"]):
        col, row = k % per_row, k // per_row
        x = gap + col * (tile + gap)
        top = height - gap - row * (tile + gap + label) - label
        c.setFillGray(0)
        c.setFont(SANSB, 11)
        c.drawString(x, top + 3, str(p["number"]))
        cell = tile / p["size"]
        for r, line in enumerate(p["solution"]):
            for col_k, ch in enumerate(line):
                if ch == "#":
                    c.rect(x + col_k * cell, top - (r + 1) * cell, cell, cell, stroke=0, fill=1)
        c.setStrokeGray(0.6)
        c.setLineWidth(0.5)
        c.rect(x, top - tile, tile, tile, stroke=1, fill=0)
    c.showPage()
    c.save()
    return path
