"""The interior PDF of a general puzzle book: title, copyright and contents pages,
how-to pages, the puzzles, the solutions and notes pages, laid out on a KDP trim.

Drawing is done with puzzlebooks.layout (every page proves nothing leaves its safe
area) and the grid, clue, letter and picture helpers of puzzlebooks.pdf_interior;
this module only composes them into a book for any mix of sudoku, word searches
and nonograms. Black ink, vector only, no bleed.
"""
import math

from reportlab.lib.colors import CMYKColor

import common  # noqa: F401  (in the repository it puts puzzlebooks on the path)
from puzzlebooks import grader, kdp, layout, nonogram, pdf_interior
from puzzlebooks import wordsearch as ws
from puzzlebooks.layout import INCH, ascent, descent, text_width

SERIF, BOLD, ITALIC, SANS, SANSB = "Serif", "Serif-Bold", "Serif-Italic", "Sans", "Sans-Bold"
OUTSIDE_IN, TOP_IN, BOTTOM_IN = 0.5, 0.5, 0.5
# layout's safe-area check measures a line by its geometry, not its ink: a 2.5 pt frame
# spills 1.25 pt past it (plus the check's 0.6 pt slack). The inside margin is KDP's
# minimum plus this pad, so no ink reaches KDP's line.
STROKE_PAD_IN = 2.0 / 72
HEADER = 40.0          # puzzle number line and the gap below it
FOOTER = 26.0          # room kept for the page number
MIN_CELL = {10: 14.0, 15: 12.0, 20: 11.0}  # smallest nonogram square we print, in points
MIN_CLUE_PT = 7.5
SOLUTIONS_PER_PAGE = {"sudoku": 4, "word-search": 4, "nonogram": 6}
TALL_TRIM_IN = 10.5    # 8.5 x 11 and 8.25 x 11: word search answers in 3 rows, not 2
TYPE_NAMES = {"sudoku": "Sudoku", "word-search": "Word searches", "nonogram": "Nonograms"}
DIRECTION_WORDS = {
    1: "across from left to right or down from top to bottom",
    2: "across, down, or diagonally (always reading left to right)",
    3: "in any of the eight directions: across, down, diagonally, and backwards",
}
# the 5 x 5 example of the nonogram how-to page: a small house, solvable line by line
DEMO_PICTURE = ["..#..", ".###.", "#####", ".#.#.", ".###."]


def safe_area(trim, pages):
    """(width, height) in points of the text area of every page of a book of `pages`."""
    gutter = kdp.min_gutter(pages) + STROKE_PAD_IN
    return ((trim[0] - gutter - OUTSIDE_IN) * INCH, (trim[1] - TOP_IN - BOTTOM_IN) * INCH)


# ------------------------------------------------------------------ fitting


def fit_size(text, font, size, width, smallest):
    while size > smallest and text_width(text, font, size) > width:
        size -= 0.5
    return size


def nonogram_fit(row_clues, col_clues, area):
    """(cell, clue size, pitch, pad) of the largest nonogram that fits a page of `area`
    (width, height in points) below the header, or None when even the smallest
    readable size does not fit."""
    n = len(col_clues)
    width, height = area[0], area[1] - HEADER - FOOTER
    cell = min(0.5 * INCH, width / n)
    pad = pdf_interior.CLUE_PAD
    while cell >= MIN_CELL[n]:
        size = min(15.0, cell * 0.64)
        if size >= MIN_CLUE_PT:
            pitch = size * pdf_interior.CLUE_PITCH / pdf_interior.CLUE_PT
            band_w = max(pdf_interior.clue_width(c, size) for c in row_clues) + 2 * pad
            band_h = max(len(c) or 1 for c in col_clues) * pitch + pad
            if band_w + n * cell <= width and band_h + n * cell <= height:
                return cell, size, pitch, pad
        cell -= 0.25
    return None


def name_fits(number, name, width):
    return text_width("%d.  %s" % (number, name), SANSB, 12) <= width


def short_name(number, name, width):
    """The picture's name as the solution page prints it: cut with an ellipsis when it
    is wider than its slot."""
    if name_fits(number, name, width):
        return name
    while name and not name_fits(number, name + "…", width):
        name = name[:-1]
    return name.rstrip() + "…"


# ------------------------------------------------------------------ page plan


def chunks(items, size):
    """`items` in pages of at most `size`; a last page of one is avoided by moving one
    item over from the page before (a lone answer under a "Puzzles 9 to 9" heading)."""
    out = [items[k:k + size] for k in range(0, len(items), size)]
    if len(out) > 1 and len(out[-1]) == 1 and size > 2:
        out[-2], out[-1] = out[-2][:-1], out[-2][-1:] + out[-1]
    return out


def answer_rows(trim):
    return 3 if trim[1] >= TALL_TRIM_IN else 2


def per_page(kind, trim):
    return 2 * answer_rows(trim) if kind == "word-search" else SOLUTIONS_PER_PAGE[kind]


def plan(spec, puzzles):
    """The pages of the book in order, as (kind, payload). Every puzzle and every
    solution page has a fixed place, so the page count is known before drawing."""
    items = [("title", None), ("copyright", None), ("contents", None)]
    kinds = [k for k in ("sudoku", "word-search", "nonogram")
             if any(p["type"] == k for p in puzzles)]
    if spec["includeHowTo"]:
        items += [("howto", k) for k in kinds]
    items += [("puzzle", p) for p in puzzles]
    if len(items) % 2:  # solutions start on a right-hand (odd) page
        items.append(("notes", None))
    for kind in kinds:
        group = [p for p in puzzles if p["type"] == kind]
        for k, chunk in enumerate(chunks(group, per_page(kind, spec["trim"]))):
            items.append(("solutions", (kind, chunk, k == 0)))
    low = kdp.HC_MIN_PAGES if spec["binding"] == kdp.HARDCOVER else kdp.MIN_PAGES
    while len(items) < low or len(items) % 2:
        items.append(("notes", None))
    return items


def page_numbers(items):
    """Puzzle number -> (page, solution page)."""
    where = {}
    for index, (kind, payload) in enumerate(items):
        if kind == "puzzle":
            where[payload["number"]] = [index + 1, None]
        elif kind == "solutions":
            for p in payload[1]:
                where[p["number"]][1] = index + 1
    return {n: tuple(v) for n, v in where.items()}


# ------------------------------------------------------------------ pages


def put_heading(page, y, text, size=26):
    return pdf_interior.put_heading(page, y, text, size)


def put_par(page, y, text, size=13, leading=18, gap=8, font=SERIF):
    return page.paragraph(page.x0, y, page.width, text, font, size, leading) - gap


def title_page(doc, spec, puzzles):
    page = doc.new_page()
    page.numbered = False
    size = fit_size(max(spec["title"].split(), key=len), BOLD, 34, page.width, 18)
    y = page.y1 - page.height * 0.22
    y = page.paragraph(page.x0, y, page.width, spec["title"], BOLD, size, size * 1.15,
                       align="center") - 14
    if spec["subtitle"]:
        y = page.paragraph(page.x0, y, page.width, spec["subtitle"], ITALIC, 17, 22,
                           align="center") - 10
    counts = contents_counts(puzzles)
    if counts:
        page.paragraph(page.x0, y - 10, page.width, counts, SANS, 12, 16, align="center")
    page.paragraph(page.x0, page.y0 + page.height * 0.18, page.width, spec["author"], SERIF, 16,
                   20, align="center")
    return page


def contents_counts(puzzles):
    parts = []
    for kind, one, many in (("sudoku", "sudoku", "sudoku"), ("word-search", "word search",
                                                              "word searches"),
                            ("nonogram", "nonogram", "nonograms")):
        n = sum(1 for p in puzzles if p["type"] == kind)
        if n:
            parts.append("%d %s" % (n, one if n == 1 else many))
    return "  ·  ".join(parts)


def copyright_page(doc, spec, solutions_page):
    page = doc.new_page()
    page.numbered = False
    lines = ["Copyright © %d %s. All rights reserved." % (spec["year"], spec["author"]),
             "Every puzzle in this book has exactly one solution and can be solved by logic, "
             "without guessing. The solutions start on page %d." % solutions_page]
    heights = [pdf_interior.lines_height(t, SERIF, 11, page.width, 15) + 9 for t in lines]
    y = page.y0 + sum(heights) + 10
    for text in lines:
        y = page.paragraph(page.x0, y, page.width, text, SERIF, 11, 15) - 9
    return page


def contents_page(doc, items, puzzles):
    page = doc.new_page()
    y = put_heading(page, page.y1, "Contents", 26) - 6
    rows = []
    for index, (kind, payload) in enumerate(items):
        if kind == "howto" and not any(r[0] == "How to play" for r in rows):
            rows.append(("How to play", index + 1))
    for kind in ("sudoku", "word-search", "nonogram"):
        group = [p for p in puzzles if p["type"] == kind]
        if group:
            first = next(i for i, (k, p) in enumerate(items) if k == "puzzle" and p is group[0])
            label = "%s (puzzles %d to %d)" % (TYPE_NAMES[kind], group[0]["number"],
                                              group[-1]["number"])
            if len(group) == 1:
                label = "%s (puzzle %d)" % (TYPE_NAMES[kind], group[0]["number"])
            rows.append((label, first + 1))
    first_solution = next(i for i, (k, _) in enumerate(items) if k == "solutions")
    rows.append(("Solutions", first_solution + 1))
    notes = [i for i, (k, _) in enumerate(items) if k == "notes" and i > first_solution]
    if notes:
        rows.append(("Notes", notes[0] + 1))
    for label, number in rows:
        size = fit_size(label, SERIF, 14, page.width - 40, 10)
        y = pdf_interior.contents_line(page, y, label, number, size=size) - 12
    return page


def howto_sudoku(doc, puzzles):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How to play sudoku", 24)
    y = put_par(page, y, "Fill every empty square with a digit from 1 to 9 so that each row, "
                "each column and each of the nine 3 x 3 boxes holds every digit once. The "
                "printed digits are fixed.")
    y = put_par(page, y, "Each puzzle has one solution and can be finished by logic alone. Its "
                "level is the hardest solving technique it needs:", gap=6)
    levels = sorted({p["level"] for p in puzzles if p["type"] == "sudoku"})
    for level in levels:
        names = [grader.NAMES[t] for t in grader.ORDER if grader.LEVEL[t] == level]
        y = page.paragraph(page.x0 + 12, y, page.width - 12, "Level %d: %s" % (
            level, pdf_interior.books.join_words(names)), SERIF, 12, 16) - 3
    return page


def howto_wordsearch(doc, puzzles, band):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How to play word search", 24)
    y = put_par(page, y, "Find every word of the list in the grid and tick it off. Words run in "
                "a straight line, " + DIRECTION_WORDS[band] + ", and may cross each other.")
    y = put_par(page, y, "Spaces, hyphens and apostrophes are left out of the grid: ICE CREAM "
                "is hidden as ICECREAM. Every word of a list appears exactly once in its grid.")
    y = put_par(page, y, "The arrows show the directions the words can run in this book:", gap=4)
    radius = 30.0
    pdf_interior.compass(page, page.x0 + page.width / 2.0, y - radius - 6, radius, ws.BANDS[band])
    return page


def howto_nonogram(doc):
    page = doc.new_page()
    y = put_heading(page, page.y1, "How to play nonograms", 24)
    y = put_par(page, y, "The numbers beside each row and above each column give the lengths of "
                "the runs of shaded squares in that line, in order. Two runs are always "
                "separated by at least one empty square.")
    y = put_par(page, y, "Shade the squares to reveal a picture. Each puzzle has one solution and "
                "can be solved one line at a time, without guessing. A dot in a square you know "
                "is empty helps. Example:", gap=10)
    row_clues, col_clues = nonogram.clues(nonogram.parse(DEMO_PICTURE))
    cell, size, pitch, pad = 20.0, 12.0, 13.0, 4.0
    band_w = max(pdf_interior.clue_width(c, size) for c in row_clues) + 2 * pad
    band_h = max(len(c) or 1 for c in col_clues) * pitch + pad
    side = 5 * cell
    slot = page.width / 2.0
    for k in range(2):
        gx = page.x0 + k * slot + (slot - band_w - side) / 2.0 + band_w
        gtop = y - band_h
        pdf_interior.nono_clues(page, gx, gtop, cell, row_clues, col_clues, size, pitch, pad)
        if k:
            for r, row in enumerate(DEMO_PICTURE):
                for c, ch in enumerate(row):
                    if ch == "#":
                        page.rect(gx + c * cell, gtop - (r + 1) * cell, cell, cell, stroke=0,
                                  fill_gray=0.0)
        pdf_interior.nono_grid_lines(page, gx, gtop, cell, 5, 0.75, 0.75, 1.5)
        page.text(gx + side / 2.0, gtop - side - 18, "Puzzle" if k == 0 else "Solved", SANSB, 12,
                  "center")
    return page


def puzzle_header(page, number, right):
    base = page.y1 - ascent(BOLD, 22)
    page.text(page.x0, base, "Puzzle %d" % number, BOLD, 22)
    page.text(page.x1, base, right, SANSB, 13, "right")
    return base - descent(BOLD, 22)


def sudoku_page(doc, p):
    page = doc.new_page()
    y = puzzle_header(page, p["number"], "Sudoku  ·  Level %d" % p["level"])
    needs = "Needs: " + pdf_interior.books.join_words(p["techniques"]) + "."
    size = fit_size(needs, SERIF, 12, page.width, 9)
    y = page.paragraph(page.x0, y - 6, page.width, needs, SERIF, size, size * 1.3) - 14
    side = min(page.width, y - (page.y0 + FOOTER))
    x = page.x0 + (page.width - side) / 2.0
    top = y - (y - (page.y0 + FOOTER) - side) / 2.0
    pdf_interior.sudoku_frame(page, x, top, side)
    pdf_interior.sudoku_digits(page, x, top, side, [int(ch) for ch in p["givens"]], SANSB,
                               round(side / 9.0 * 0.6, 1))
    return page


def word_list(page, y, words, size, leading, columns):
    """The words in `columns` columns, each with a tick box. Returns the y below."""
    rows = math.ceil(len(words) / columns)
    col_w = page.width / columns
    box = size * 0.62
    for index, word in enumerate(words):
        col, row = divmod(index, rows)
        x = page.x0 + col * col_w
        base = y - ascent(SANS, size) - row * leading
        page.rect(x, base - 0.5, box, box, stroke=0.8)
        page.text(x + box + 6, base, word, SANS, size)
    return y - rows * leading


def word_list_size(page, words):
    """(size, leading, columns) for the word list: the largest type that fits."""
    for columns in (2, 3):
        col_w = page.width / columns
        for size in (15, 14, 13, 12, 11, 10):
            box = size * 0.62
            if max(text_width(w, SANS, size) for w in words) + box + 10 <= col_w:
                if columns == 2 or len(words) > 16:
                    return size, size * 1.32, columns
                break
    return 10, 13.2, 2


def wordsearch_page(doc, p):
    page = doc.new_page()
    y = puzzle_header(page, p["number"], "Word search")
    size = fit_size(p["title"], ITALIC, 16, page.width - 40, 10)
    page.text(page.x0, y - 4 - ascent(ITALIC, size), p["title"], ITALIC, size)
    y = y - 4 - ascent(ITALIC, size) - descent(ITALIC, size) - 10
    words = p["words"]
    list_size, leading, columns = word_list_size(page, words)
    list_h = math.ceil(len(words) / columns) * leading
    n = len(p["grid"])
    side = min(page.width, y - (page.y0 + FOOTER) - list_h - 16)
    cell = side / n
    x = page.x0 + (page.width - side) / 2.0
    page.rect(x, y - side, side, side, stroke=1.2, radius=4)
    pdf_interior.letters(page, x, y, cell, p["grid"], SANSB, round(cell * 0.62, 1))
    word_list(page, y - side - 16, words, list_size, leading, columns)
    return page


def nonogram_page(doc, p, area):
    page = doc.new_page()
    n = p["size"]
    y = puzzle_header(page, p["number"], "Nonogram  ·  %d x %d" % (n, n))
    fit = nonogram_fit(p["row_clues"], p["col_clues"], area)
    if fit is None:
        raise layout.LayoutError("puzzle %d: the clues do not fit the page" % p["number"])
    cell, size, pitch, pad = fit
    band_w = max(pdf_interior.clue_width(c, size) for c in p["row_clues"]) + 2 * pad
    band_h = max(len(c) or 1 for c in p["col_clues"]) * pitch + pad
    side = n * cell
    room = y - (page.y0 + FOOTER)
    gx = page.x0 + (page.width - band_w - side) / 2.0 + band_w
    gtop = y - (room - band_h - side) / 2.0 - band_h
    pdf_interior.nono_clues(page, gx, gtop, cell, p["row_clues"], p["col_clues"], size, pitch, pad)
    pdf_interior.nono_grid_lines(page, gx, gtop, cell, n)
    return page


def solutions_heading(page, chunk):
    """"Solutions" and the numbers of the puzzles on the page ("Puzzle 7" when there is
    one). Returns the heading's baseline."""
    base = page.y1 - ascent(BOLD, 22)
    page.text(page.x0, base, "Solutions", BOLD, 22)
    first, last = chunk[0]["number"], chunk[-1]["number"]
    span = "Puzzles %d to %d" % (first, last) if len(chunk) > 1 else "Puzzle %d" % first
    page.text(page.x1, base, span, SERIF, pdf_interior.BODY, "right")
    return base


def sudoku_solutions(doc, chunk, first):
    """Sudoku answers, four to a page: pdf_interior.sudoku_solution_page's layout with
    solutions_heading, so a lone answer reads "Puzzle 7", not "Puzzles 7 to 7"."""
    page = doc.new_page()
    y = solutions_heading(page, chunk) - 16
    if first:
        y = page.paragraph(page.x0, y, page.width,
                           "Bold digits were given. Lighter digits are the ones to find.",
                           SERIF, pdf_interior.BODY, pdf_interior.LEAD) - 4
    size = min(3.45 * INCH, (page.width - 30) / 2.0)
    half = page.width / 2.0
    xs = [page.x0 + (half - size) / 2.0, page.x0 + half + (half - size) / 2.0]
    block = size + 30
    gap = (y - (page.y0 + 22) - 2 * block) / 3.0
    for k, p in enumerate(chunk):
        x = xs[k % 2]
        top_label = y - gap - (k // 2) * (block + gap)
        page.text(x, top_label - ascent(SANSB, 14), "Puzzle %d" % p["number"], SANSB, 14)
        top = top_label - 24
        pdf_interior.sudoku_frame(page, x, top, size, 0.75, 1.8)
        givens = [int(ch) for ch in p["givens"]]
        solution = [int(ch) for ch in p["solution"]]
        pdf_interior.sudoku_digits(page, x, top, size, solution, SANSB, 14, 0.0,
                                   only=lambda i: givens[i])
        pdf_interior.sudoku_digits(page, x, top, size, solution, SANS, 14, 0.3,
                                   only=lambda i: not givens[i])
    return page


def nonogram_solutions(doc, chunk):
    """Nonogram answers, six to a page: pdf_interior.nonogram_solution_page's layout
    with solutions_heading."""
    page = doc.new_page()
    top = solutions_heading(page, chunk) - 16
    slot_w = page.width / 2.0
    slot_h = (top - (page.y0 + 22)) / 3.0
    side = min(slot_w - 24, slot_h - 30)
    for k, p in enumerate(chunk):
        sx = page.x0 + (k % 2) * slot_w + (slot_w - side) / 2.0
        sy = top - (k // 2) * slot_h
        page.text(sx, sy - ascent(SANSB, 12) - 2, "%d.  %s" % (p["number"], p["name"]),
                  SANSB, 12)
        pdf_interior.nono_picture(page, sx, sy - 20, side / p["size"], p["solution"])
    return page


def wordsearch_solutions(doc, chunk, rows):
    """Word search answers, two per row and `rows` rows, with the same heading as the
    sudoku and nonogram answer pages. Drawn with pdf_interior's loops and letters."""
    page = doc.new_page()
    base = solutions_heading(page, chunk)
    label = 18.0
    top0 = base - descent(BOLD, 22) - 8
    room = top0 - (page.y0 + FOOTER)
    size = min((page.width - 18) / 2.0, room / rows - label - 10)
    gap = (room - rows * (size + label)) / rows
    n = len(chunk[0]["grid"])
    cell = size / n
    shade = CMYKColor(0, 0, 0, 0.14)
    for k, p in enumerate(chunk):
        x = page.x0 if k % 2 == 0 else page.x1 - size
        top_label = top0 - gap / 2.0 - (k // 2) * (size + label + gap)
        page.text(x, top_label - ascent(SANSB, 11), "Puzzle %d" % p["number"], SANSB, 11)
        top = top_label - label
        used = {c for q in p["placements"] for c in ws.word_cells(q)}
        page.rect(x, top - size, size, size, stroke=0.75)
        pdf_interior.loops(page, x, top, cell, p["placements"], 0.75, shade=shade)
        font = round(cell * 0.6, 1)
        pdf_interior.letters(page, x, top, cell, p["grid"], SANS, font, 0.45,
                             only=lambda r, c: (r, c) not in used)
        pdf_interior.letters(page, x, top, cell, p["grid"], SANSB, font, 0.0,
                             only=lambda r, c: (r, c) in used)
    return page


def solutions_page(doc, kind, chunk, first, trim):
    if kind == "sudoku":
        return sudoku_solutions(doc, chunk, first)
    if kind == "word-search":
        return wordsearch_solutions(doc, chunk, answer_rows(trim))
    slot = (doc.width - doc.margins(1)[0] - doc.margins(1)[1]) / 2.0 - 4
    named = [dict(p, name=short_name(p["number"], p["name"], slot)) for p in chunk]
    return nonogram_solutions(doc, named)


# ------------------------------------------------------------------ the book


def build(spec, puzzles, path, font_dir=None):
    """Write the interior PDF. Returns (page count, KDP's minimum gutter in inches, items,
    page map); the inside margin drawn is that gutter plus STROKE_PAD_IN. Puzzles must
    already carry their numbers."""
    items = plan(spec, puzzles)
    pages = len(items)
    gutter = kdp.min_gutter(pages)
    width, height = spec["trim"]
    margins = layout.book_margins(pages, gutter + STROKE_PAD_IN, OUTSIDE_IN, TOP_IN, BOTTOM_IN)
    doc = layout.Document(path, width * INCH, height * INCH, margins,
                          title=spec["title"], author=spec["author"],
                          subject="Puzzle book interior", font_dir=font_dir)
    doc.c.setCreator("puzzle-book-interior")
    area = safe_area(spec["trim"], pages)
    solutions_start = next(i for i, (k, _) in enumerate(items) if k == "solutions") + 1
    band = next((p["band"] for p in puzzles if p["type"] == "word-search"), 3)
    for kind, payload in items:
        if kind == "title":
            title_page(doc, spec, puzzles)
        elif kind == "copyright":
            copyright_page(doc, spec, solutions_start)
        elif kind == "contents":
            contents_page(doc, items, puzzles)
        elif kind == "howto":
            if payload == "sudoku":
                howto_sudoku(doc, puzzles)
            elif payload == "word-search":
                howto_wordsearch(doc, puzzles, band)
            else:
                howto_nonogram(doc)
        elif kind == "puzzle":
            if payload["type"] == "sudoku":
                sudoku_page(doc, payload)
            elif payload["type"] == "word-search":
                wordsearch_page(doc, payload)
            else:
                nonogram_page(doc, payload, area)
        elif kind == "solutions":
            solutions_page(doc, *payload, spec["trim"])
        else:
            pdf_interior.notes_page(doc, "")
    count = doc.save()
    if count != pages:
        raise layout.LayoutError("planned %d pages, drew %d" % (pages, count))
    return pages, gutter, items, page_numbers(items)
