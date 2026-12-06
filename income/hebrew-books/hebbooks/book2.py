"""Book 2: Alef-Bet Step by Step (8.5 x 11 in, ages 4-7, left to right, English).

120 pages: front matter (6), the 22 letters (3 pages each) with a review (2 pages) after
Hey, Yod, Samekh and Tav, the 5 final letters (2 pages each) and their review, dot-letter
pairs and same-sound letters (4), first words to trace (4), look-alike letters (2), the whole
Alef-Bet to trace (2), connect-the-dots (6), mini word searches (4), my best letters (1),
certificate (1), answers (4).
"""
import json
import math
import os
import random

from . import hebgrid, hebrew, pdfdoc, pictures, strokes, vocab

TITLE = "Alef-Bet Step by Step"
SUBTITLE = ("A Hebrew Letter Tracing and Activity Workbook for Ages 4-7, with Stroke Arrows, "
            "Picture Words, Final Letters and Games")
SLUG = "alef-bet"
TRIM = (8.5, 11.0)
MARGINS = (0.625, 0.5, 0.5, 0.5)
PAGES = 120
PRICE_USD = 11.99
REVIEW_AFTER = {"ה": 1, "י": 2, "ס": 3, "ת": 4}
FONT_LINE = ("Hebrew letters are set in Noto Sans Hebrew and Noto Serif Hebrew, English in "
             "Liberation Sans and Liberation Serif; all four fonts are under the SIL Open Font "
             "License 1.1. Every picture and dot picture in this book was drawn by program code.")
LOOKALIKE_GROUPS = [
    ("בכ", "Bet has a flat foot that sticks out at the bottom right. Kaf is round, with no foot."),
    ("דרך", "Dalet has a sharp corner. Resh has a round corner. Final Khaf goes down below the "
            "line."),
    ("החת", "Hey has a gap at the top left. Chet is closed at the top. Tav has a foot at the "
            "bottom left."),
    ("וזן", "Vav is a straight line. Zayin wears a hat. Final Nun goes down below the line."),
    ("גנ", "Gimel stands on two little feet. Nun sits on a flat base."),
    ("סם", "Samekh is round at the bottom. Final Mem is square."),
    ("עצ", "Ayin's two arms meet at the bottom. Tsadi has a flat base."),
    ("טמ", "Tet is open at the top. Mem is open at the bottom left."),
]
DOT_PAIRS = [("בּ", "ב", "b", "v", "Bet", "Vet"), ("כּ", "כ", "k", "kh", "Kaf", "Khaf"),
             ("פּ", "פ", "p", "f", "Pe", "Fe"), ("שׁ", "שׂ", "sh", "s", "Shin", "Sin")]
SAME_SOUND = [("טת", "t", "Tet and Tav both say t."), ("כּק", "k", "Kaf and Kof both say k."),
              ("סשׂ", "s", "Samekh and Sin both say s."),
              ("חכ", "ch", "Chet (ch) and Khaf (kh) make the same sound, like ch in Bach."),
              ("אע", "silent", "Alef and Ayin are both silent; they carry a vowel."),
              ("בו", "v", "Vet and Vav both say v.")]
WORDS = ["ב", "ו", "ש", "ס", "ק", "ך", "ן", "י"]   # letters whose 3-letter picture words are traced
TRACE_LINE = 1.0           # pt; KDP warns that lines under 0.75 pt may not print
MIN_DOT_GAP = 0.25 * 72    # pt between any two connect-the-dots dots
MIN_LABEL_GAP = 16.0       # pt between the centres of two dot labels


class BuildError(Exception):
    pass


def load_letters():
    rows = vocab.read_tsv("letters.tsv")
    out = []
    for r in rows:
        r = r + [""] * (8 - len(r))
        out.append({"letter": r[0], "name": r[1], "sound": r[2], "word": hebrew.nfd(r[3]),
                    "translit": r[4], "english": r[5], "lookalikes": r[6], "base": r[7]})
    return out


def letter_problems(letters):
    """Picture-word checks: first consonant = the letter (finals: last consonant); a dagesh
    for the בּ כּ פּ examples; a shin dot for ש; every word passes the Hebrew run check."""
    faults = []
    order = [x["letter"] for x in letters]
    if order != list(hebrew.LETTERS + hebrew.FINALS):
        faults.append("letters out of order: %s" % "".join(order))
    for x in letters:
        word, ch = x["word"], x["letter"]
        try:
            hebrew.check_run(word)
        except hebrew.HebrewError as error:
            faults.append(str(error))
            continue
        units = hebrew.letters_with_marks(word)
        if ch in hebrew.FINALS:
            if units[-1][0] != ch:
                faults.append("%s: picture word %s does not end in it" % (x["name"], word))
        elif units[0][0] != ch:
            faults.append("%s: picture word %s does not start with it" % (x["name"], word))
        if ch in "בכפ" and hebrew.DAGESH not in units[0][1]:
            faults.append("%s: picture word needs a dagesh" % x["name"])
        if ch == "ש" and hebrew.SHIN_DOT not in units[0][1]:
            faults.append("Shin: picture word needs the shin dot")
        if x["english"] not in pictures.PICTURES:
            faults.append("%s: no drawing for %r" % (x["name"], x["english"]))
        for other in x["lookalikes"]:
            if other not in hebrew.ALL_CONSONANTS or other == ch:
                faults.append("%s: bad look-alike %r" % (x["name"], other))
    return faults


# ------------------------------------------------------------------ drawing helpers


class Kit:
    """The fonts and data the page functions share."""

    def __init__(self, doc, fonts, letters, table, rng):
        self.doc, self.fonts, self.letters, self.table, self.rng = doc, fonts, letters, table, rng
        self.big = fonts["sans-700"]
        self.grid = fonts["sans-500"]
        self.serif = fonts["serif-600"]
        self.by = {x["letter"]: x for x in letters}
        self.answers = {"find": [], "final": [], "review_match": [], "review_find": [],
                        "dots": [], "search": []}


def header(k, text, size=30, sub=None):
    doc = k.doc
    x0, _, x1, y1 = doc.live()
    doc.text((x0 + x1) / 2, y1 - size, text, size, "sans-bold", align="center", role="header")
    y = y1 - size - 12
    if sub:
        y = doc.wrap(x0 + 20, y - 8, x1 - x0 - 40, sub, 15, "sans", align="center",
                     role="instruction")
    return y - 6


def stroke_pts(k, ch, left, base, size):
    s = size / k.big.upem
    return [[(left + x * s, base + y * s) for x, y in st["points"]]
            for st in k.table["letters"][ch]["strokes"]]


def _arrow(poly, size):
    """(start, tip, angle) of the arrow drawn on a stroke's first segment."""
    (x0, y0), (x1, y1) = poly[0], poly[1]
    ang = math.atan2(y1 - y0, x1 - x0)
    tip = min(math.hypot(x1 - x0, y1 - y0) * 0.6, size * 0.16)
    return (x0, y0), (x0 + tip * math.cos(ang), y0 + tip * math.sin(ang)), ang


def label_spots(polys, size, radius=24.0, clear=25.0):
    """Where the stroke numbers go: near each start, behind the arrow when possible, never
    on another number, an arrow or another start dot. Returns [(x, y)]."""
    arrows = [_arrow(p, size) for p in polys]
    heads = [((a[0], a[1]), (b[0] + 9 * math.cos(g), b[1] + 9 * math.sin(g)))
             for a, b, g in arrows]
    placed = []
    for n, poly in enumerate(polys):
        (sx, sy), _, ang = arrows[n]
        best = None
        for r in (radius, radius + 6, radius + 12):
            for step in range(18):
                turn = math.radians(20 * ((step + 1) // 2) * (1 if step % 2 else -1))
                a = ang + math.pi + turn
                lx, ly = sx + r * math.cos(a), sy + r * math.sin(a)
                cost = abs(turn) * 4 + (r - radius) * 0.4
                if any(math.hypot(lx - px, ly - py) < clear for px, py in placed):
                    cost += 1000
                if any(strokes._seg_dist(lx, ly, h0, h1) < 13 for h0, h1 in heads):
                    cost += 200
                if any(math.hypot(lx - q[0][0], ly - q[0][1]) < 13 for q in polys):
                    cost += 200
                if any(strokes._seg_dist(lx, ly, u, v) < 10 for q in polys
                       for u, v in zip(q, q[1:])):
                    cost += 8
                own = math.hypot(lx - sx, ly - sy)
                if any(strokes._seg_dist(lx, ly, h0, h1) < own for m, (h0, h1) in
                       enumerate(heads) if m != n):
                    cost += 50     # it would read as the number of another arrow
                if best is None or cost < best[0]:
                    best = (cost, lx, ly)
        placed.append((best[1], best[2]))
    return placed


def big_letter(k, ch, cx, base, size, numbered=True, level=0.16):
    """Big light-grey letter with its strokes, numbered arrows at each stroke start."""
    doc, c = k.doc, k.doc.c
    left = cx - k.big.width(ch, size) / 2
    doc.heb(k.big, left, base, ch, size, role="big-letter", level=level)
    if not numbered:
        return
    polys = stroke_pts(k, ch, left, base, size)
    c.saveState()
    c.setStrokeColor(pdfdoc.grey(0.55))
    c.setLineWidth(2.2)
    c.setDash(6, 5)
    for poly in polys:
        path = c.beginPath()
        path.moveTo(*poly[0])
        for q in poly[1:]:
            path.lineTo(*q)
        c.drawPath(path, stroke=1, fill=0)
    c.setDash()
    c.setStrokeColor(pdfdoc.grey(1.0))
    c.setFillColor(pdfdoc.grey(1.0))
    c.setLineWidth(2.6)
    for poly in polys:
        (x0, y0), (tx, ty), ang = _arrow(poly, size)
        c.line(x0, y0, tx, ty)
        pictures.arrowhead(c, tx + 7 * math.cos(ang), ty + 7 * math.sin(ang), ang, 15)
        c.circle(x0, y0, 4.5, stroke=0, fill=1)
    placed = label_spots(polys, size)
    for n, (lx, ly) in enumerate(placed, 1):
        c.setFillColor(pdfdoc.grey(1.0))
        c.setStrokeColor(pdfdoc.grey(0.0))
        c.setLineWidth(1.6)
        c.circle(lx, ly, 11, stroke=1, fill=1)
        doc.text(lx, ly - 5.5, str(n), 15, "sans-bold", align="center", role="stroke-number",
                 level=0.0)
    c.restoreState()
    k.doc.log.append({"page": doc.page, "kind": "strokes", "letter": ch, "role": "arrows",
                      "starts": [[round(p[0][0], 1), round(p[0][1], 1)] for p in polys],
                      "labels": [[round(a, 1), round(b, 1)] for a, b in placed]})


def trace_letter(k, ch, left, base, size, dots=True):
    """Tracing letter: light outline (1 pt, the font's merged contours, so no seams show
    inside the letter), dashed centreline, solid start dots."""
    doc, c = k.doc, k.doc.c
    doc.heb(k.big, left, base, ch, size, role="trace", level=0.5, mode="outline",
            line=TRACE_LINE)
    c.saveState()
    c.setStrokeColor(pdfdoc.grey(0.55))
    c.setLineWidth(max(1.0, size / 90))
    c.setDash(3, 3)
    polys = stroke_pts(k, ch, left, base, size)
    for poly in polys:
        path = c.beginPath()
        path.moveTo(*poly[0])
        for q in poly[1:]:
            path.lineTo(*q)
        c.drawPath(path, stroke=1, fill=0)
    c.setDash()
    if dots:
        c.setFillColor(pdfdoc.grey(1.0))
        for poly in polys:
            c.circle(poly[0][0], poly[0][1], max(1.8, size / 55), stroke=0, fill=1)
    c.restoreState()
    return k.big.width(ch, size)


def guide(k, x0, x1, base, size, dots_at=None):
    """Writing lines: a baseline and a light top line (letter height)."""
    c = k.doc.c
    top = base + size * 0.603
    c.saveState()
    c.setLineWidth(0.9)
    c.setStrokeColor(pdfdoc.grey(0.5))
    c.line(x0, base, x1, base)
    c.setStrokeColor(pdfdoc.grey(0.3))
    c.setDash(2, 4)
    c.line(x0, top, x1, top)
    c.restoreState()


def trace_row(k, chars, x0, x1, base, size, gap=None):
    """Tracing letters from the right end of the row leftwards, cycling through chars and
    spread evenly; the first (rightmost) letter is shaded as the model."""
    guide(k, x0, x1, base, size)
    gap = gap if gap is not None else size * 0.28
    widths, total = [], 0.0
    while True:
        w = k.big.width(chars[len(widths) % len(chars)], size)
        if total + w + (gap if widths else 0) > x1 - x0 - 12:
            break
        total += w + (gap if widths else 0)
        widths.append(w)
    if len(widths) > 1:
        gap += (x1 - x0 - 12 - total) / (len(widths) - 1) * 0.5
    x = x1 - 6
    for i, w in enumerate(widths):
        ch = chars[i % len(chars)]
        if i == 0:
            k.doc.heb(k.big, x - w, base, ch, size, role="model", level=0.18)
        trace_letter(k, ch, x - w, base, size)
        x -= w + gap


def free_row(k, ch, x0, x1, base, size):
    """Empty writing row with a start dot where stroke 1 of each letter would begin."""
    guide(k, x0, x1, base, size)
    c = k.doc.c
    w = k.big.width(ch, size)
    gap = size * 0.28
    x = x1 - 6
    c.saveState()
    c.setFillColor(pdfdoc.grey(1.0))
    while x - w >= x0:
        sx, sy = k.table["letters"][ch]["strokes"][0]["points"][0]
        s = size / k.big.upem
        c.circle(x - w + sx * s, base + sy * s, 2.4, stroke=0, fill=1)
        x -= w + gap
    c.restoreState()


def picture_word(k, x, y, entry, pic=130, word_size=40):
    """Picture to color with its word, transliteration and English beside it."""
    doc = k.doc
    c = doc.c
    c.saveState()
    c.setStrokeColor(pdfdoc.grey(1.0))
    pictures.draw(c, entry["english"], x, y, pic, line=2.4)
    c.restoreState()
    tx = x + pic + 24
    doc.heb(k.serif, tx, y + pic * 0.55, entry["word"], word_size, role="word",
            extra={"translit": entry["translit"], "english": entry["english"]})
    doc.text(tx, y + pic * 0.55 - 30, entry["translit"], 20, "sans-bold", role="translit")
    doc.text(tx, y + pic * 0.55 - 54, entry["english"], 20, "sans", role="english")


# ------------------------------------------------------------------ front matter


def title_page(k, author):
    doc = k.doc
    doc.role("title")
    x0, y0, x1, y1 = doc.live()
    mid = (x0 + x1) / 2
    doc.text(mid, y1 - 120, "Alef-Bet", 54, "sans-bold", align="center", role="title")
    doc.text(mid, y1 - 180, "Step by Step", 40, "sans-bold", align="center", role="title")
    doc.wrap(x0 + 40, y1 - 230, x1 - x0 - 80, SUBTITLE, 16, "sans", align="center", role="title")
    for i, ch in enumerate("אבג"):
        big_letter(k, ch, mid + (1 - i) * 150, y0 + 220, 190, numbered=i == 0, level=0.3)
    doc.text(mid, y0 + 40, author, 18, "sans", align="center", role="author")


def copyright_page(k, author):
    doc = k.doc
    doc.role("copyright")
    x0, y0, x1, y1 = doc.live()
    w = x1 - x0
    y = y1 - 30
    y = doc.wrap(x0, y, w, TITLE, 13, "sans-bold")
    y = doc.wrap(x0, y, w, "Copyright © %s. All rights reserved." % author, 12, "serif")
    y -= 10
    y = doc.wrap(x0, y, w, FONT_LINE, 12, "serif")
    y -= 8
    y = doc.wrap(x0, y, w, "The picture words are Modern Hebrew. The transliterations follow "
                 "today's Israeli speech. Print letters only; script letters are not included.",
                 12, "serif")
    y -= 8
    doc.wrap(x0, y, w, "Permission is given to copy the practice pages of this book for use "
             "at home by the buyer's own family.", 12, "serif")


def grownups_page(k):
    doc = k.doc
    doc.role("grown-ups")
    x0, y0, x1, y1 = doc.live()
    w = x1 - x0
    y = header(k, "For grown-ups") - 14
    paras = [
        "This book teaches the 22 Hebrew print letters and the 5 final letters. Each letter "
        "gets three pages: meet the letter, trace it, then write it alone and find it among "
        "letters that look like it. Each final letter gets two pages.",
        "Hebrew is read and written from right to left. The rows in this book start at the "
        "right: begin each row at its right end.",
        "The big letter on each first page shows the strokes. The number says which stroke "
        "comes first, the dot shows where it starts and the arrow shows which way it goes. The "
        "strokes in this book start at the top or the right; lines across go from right to "
        "left, lines down go from top to bottom, and the top line comes first. Families and "
        "schools vary: if your child's school teaches another order, use theirs.",
        "Some letters change their sound with a dot. With a dot inside, Bet, Kaf and Pe say "
        "b, k and p; without it they say v, kh and f. The dot on top of Shin says sh when it "
        "sits on the right and s when it sits on the left.",
        "Short sessions work best: one page a day is plenty at the start. Praise the effort, "
        "not the neatness.",
        "Answers to the games are on the last four pages.",
    ]
    for para in paras:
        y = doc.wrap(x0, y, w, para, 15, "serif", leading=20) - 10
    doc.folio(12)


def chart_page(k):
    doc = k.doc
    doc.role("chart")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "The Alef-Bet", sub="Read the chart from right to left, starting at the top.")
    cols, cw = 5, (x1 - x0) / 5
    ch_h = 98
    for i, x in enumerate(k.letters):
        row, col = divmod(i, cols)
        cx = x1 - (col + 0.5) * cw
        top = y - row * ch_h
        doc.c.setLineWidth(1)
        doc.c.roundRect(cx - cw / 2 + 4, top - ch_h + 6, cw - 8, ch_h - 8, 8, stroke=1, fill=0)
        doc.heb(k.big, cx, top - 58, x["letter"], 50, align="center", role="chart")
        name = x["name"]
        doc.text(cx, top - 80, name, 12.5 if len(name) < 12 else 11, "sans", align="center",
                 role="chart")
    doc.folio(12)


def warmup_pages(k):
    doc, c = k.doc, k.doc.c
    shapes = [
        ("Warm up: lines", "Start at the dot on the right. Draw along the dashes to the left.",
         ["line", "line", "down", "down", "slant"]),
        ("Warm up: curves and zigzags", "Start at the dot on the right and follow the dashes.",
         ["wave", "zigzag", "hump", "loop", "zigzag"]),
    ]
    for title, sub, rows in shapes:
        doc.role("warm-up")
        x0, y0, x1, y1 = doc.live()
        y = header(k, title, sub=sub)
        pitch = (y - y0 - 40) / len(rows)
        for r, kind in enumerate(rows):
            mid = y - pitch * (r + 0.5)
            pts = _warm_path(kind, x0 + 20, x1 - 20, mid, pitch * 0.32)
            c.saveState()
            c.setStrokeColor(pdfdoc.grey(0.55))
            c.setLineWidth(2.2)
            c.setDash(5, 5)
            for seg in pts:
                path = c.beginPath()
                path.moveTo(*seg[0])
                for q in seg[1:]:
                    path.lineTo(*q)
                c.drawPath(path, stroke=1, fill=0)
            c.setDash()
            c.setFillColor(pdfdoc.grey(1.0))
            for seg in pts:
                c.circle(seg[0][0], seg[0][1], 5, stroke=0, fill=1)
            c.restoreState()
        doc.folio(12)
        doc.next_page()


def _warm_path(kind, x0, x1, mid, amp):
    n = 80
    if kind == "line":
        return [[(x1, mid), (x0, mid)]]
    if kind == "down":
        segs = []
        x = x1
        while x > x0:
            segs.append([(x, mid + amp), (x, mid - amp)])
            x -= 44
        return segs
    if kind == "slant":
        segs = []
        x = x1
        while x - 30 > x0:
            segs.append([(x, mid + amp), (x - 30, mid - amp)])
            x -= 50
        return segs
    if kind == "wave":
        return [[(x1 - (x1 - x0) * i / n, mid + amp * math.sin(i / n * 2 * math.pi * 5))
                 for i in range(n + 1)]]
    if kind == "zigzag":
        steps = 12
        return [[(x1 - (x1 - x0) * i / steps, mid + (amp if i % 2 == 0 else -amp))
                 for i in range(steps + 1)]]
    if kind == "hump":
        return [[(x1 - (x1 - x0) * i / n, mid - amp + 2 * amp * abs(math.sin(i / n * math.pi * 6)))
                 for i in range(n + 1)]]
    # loops
    out = []
    for i in range(n * 2 + 1):
        t = i / float(n * 2)
        a = t * 2 * math.pi * 7
        out.append((x1 - (x1 - x0) * t * 0.92 - amp * 0.8 * math.sin(a), mid + amp * math.cos(a)))
    return [out]


# ------------------------------------------------------------------ letter pages


def meet_page(k, x, number):
    doc = k.doc
    ch = x["letter"]
    doc.role("letter-meet", letter=ch, part="meet")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "Meet " + x["name"], size=34)
    big_letter(k, ch, (x0 + x1) / 2, y - 330, 400)
    sy = doc.wrap(x0, y - 398, x1 - x0, "Sound: " + x["sound"] + ".", 18, "sans", role="sound")
    doc.text(x0, sy - 8, "Color the picture.", 16, "sans-italic", role="instruction")
    picture_word(k, x0 + 10, max(y0 + 34, sy - 60 - 190), x, pic=190, word_size=50)
    doc.folio(12)


def trace_page(k, x):
    doc = k.doc
    ch = x["letter"]
    doc.role("letter-trace", letter=ch, part="trace")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "Trace " + x["name"].split(" /")[0],
               sub="Start at each dot and follow the dashes. Begin each row at the right.")
    rows = [(150, 2), (100, 3)]
    pitch = {150: 128, 100: 98}
    base = y - 10
    for size, count in rows:
        for _ in range(count):
            base -= pitch[size]
            trace_row(k, ch, x0, x1, base, size)
    doc.folio(12)


def find_game(k, target, others, top, x0, x1, rows=4, cols=8, size=44, kind="find"):
    """Letters in a box; the target appears a known number of times."""
    doc = k.doc
    rng = k.rng
    total = rows * cols
    n = rng.randint(7, 10)
    cells = [target] * n + [rng.choice(others) for _ in range(total - n)]
    rng.shuffle(cells)
    cw = (x1 - x0) / cols
    ch_h = size * 1.35
    doc.c.setLineWidth(1.2)
    doc.c.roundRect(x0 + 1, top - rows * ch_h - 10, x1 - x0 - 2, rows * ch_h + 10, 10, stroke=1,
                    fill=0)
    for i, ch in enumerate(cells):
        r, col = divmod(i, cols)
        cx = x1 - (col + 0.5) * cw
        doc.heb(k.grid, cx, top - (r + 1) * ch_h + size * 0.2, ch, size, align="center",
                role="find", extra={"target": target, "game": kind})
    return n


def write_page(k, x):
    doc = k.doc
    ch = x["letter"]
    doc.role("letter-write", letter=ch, part="write")
    x0, y0, x1, y1 = doc.live()
    name = x["name"].split(" /")[0]
    y = header(k, "Write " + name, sub="Write the letter on each line. Start at the dot.")
    base = y - 20
    for _ in range(3):
        base -= 92
        free_row(k, ch, x0, x1, base, 100)
    gy = base - 50
    doc.text(x0, gy, "Circle every", 18, "sans-bold", role="instruction")
    w = pdfdoc.string_width("Circle every ", "sans-bold", 18)
    doc.heb(k.big, x0 + w + 4, gy - 2, ch, 30, role="target")
    doc.text(x0 + w + 4 + k.big.width(ch, 30) + 8, gy, "in the box.", 18, "sans-bold",
             role="instruction")
    n = find_game(k, ch, x["lookalikes"], gy - 20, x0, x1)
    k.answers["find"].append({"page": doc.page, "letter": ch, "name": name, "count": n})
    doc.folio(12)


def final_write_page(k, x):
    doc = k.doc
    ch = x["letter"]
    base_ch = x["base"]
    doc.role("letter-write", letter=ch, part="write")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "Write " + x["name"], sub="Write the letter on each line. Start at the dot.")
    base = y - 20
    for _ in range(2):
        base -= 100
        free_row(k, ch, x0, x1, base, 110)
    gy = base - 54
    doc.text(x0, gy, "Start or end?", 22, "sans-bold", role="instruction")
    gy = doc.wrap(x0, gy - 26, x1 - x0, "%s goes only at the end of a word. Color every "
                  "letter in the box that can go only at the end of a word." % x["name"], 16,
                  "sans", role="instruction")
    n = find_game(k, ch, base_ch, gy - 10, x0, x1, rows=3, cols=6, size=60, kind="final")
    k.answers["final"].append({"page": doc.page, "letter": ch, "name": x["name"], "count": n})
    doc.folio(12)


def final_meet_trace(k, x):
    """Final letters: meet and trace on one page."""
    doc = k.doc
    ch = x["letter"]
    doc.role("letter-meet", letter=ch, part="meet")
    x0, y0, x1, y1 = doc.live()
    y = header(k, x["name"], size=32)
    mid = (x0 + x1) / 2
    big_letter(k, ch, mid + 70, y - 215, 260)
    base = k.by[x["base"]]
    doc.heb(k.big, x0 + 70, y - 150, base["letter"], 80, align="center", role="base-letter",
            level=0.8)
    doc.text(x0 + 70, y - 176, base["name"].split(" /")[0], 14, "sans", align="center")
    doc.text(x0 + 70, y - 194, "at the start or", 12, "sans", align="center")
    doc.text(x0 + 70, y - 208, "middle of a word", 12, "sans", align="center")
    sy = doc.wrap(x0, y - 270, x1 - x0, "Sound: " + x["sound"] + ".", 16, "sans",
                  role="sound")
    picture_word(k, x0 + 10, sy - 120, x, pic=105, word_size=38)
    base_y = sy - 150
    for _ in range(2):
        base_y -= 95
        trace_row(k, ch, x0, x1, base_y, 100)
    doc.folio(12)


def review_pages(k, number, group):
    doc = k.doc
    rng = k.rng
    doc.role("review", review=number, part="match")
    x0, y0, x1, y1 = doc.live()
    finals = all(x["letter"] in hebrew.FINALS for x in group)
    y = header(k, "Review %d: match" % number,
               sub="Draw a line from each picture to the letter its word %s with." %
               ("ends" if finals else "starts"))
    pics = list(group)
    lets = list(group)
    rng.shuffle(lets)
    while lets == pics and len(lets) > 1:
        rng.shuffle(lets)
    pitch = (y - y0 - 30) / len(pics)
    pic = min(90, pitch - 12)
    for i, x in enumerate(pics):
        cy = y - pitch * (i + 0.5)
        pictures.draw(doc.c, x["english"], x0 + 10, cy - pic / 2, pic, line=2.2)
        doc.text(x0 + 115, cy + 2, x["english"], 16, "sans", role="english")
        doc.text(x0 + 115, cy - 16, x["translit"], 14, "sans-bold", role="translit")
        doc.c.circle(x0 + 230, cy, 5, stroke=0, fill=1)
        lx = lets[i]
        doc.c.circle(x1 - 120, cy, 5, stroke=0, fill=1)
        doc.heb(k.big, x1 - 40, cy - 22, lx["letter"], 64, align="center", role="review-letter")
    k.answers["review_match"].append({"review": number, "pairs": [
        [x["english"], x["letter"]] for x in pics], "page": doc.page})
    doc.folio(12)
    doc.next_page()
    doc.role("review", review=number, part="find")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "Review %d: find" % number,
               sub="Circle the letter in the box each time it comes in its row.")
    pitch = (y - y0 - 40) / len(group)
    counts = []
    for i, x in enumerate(group):
        cy = y - pitch * (i + 0.5)
        doc.c.setLineWidth(1.4)
        doc.c.roundRect(x1 - 64, cy - 30, 60, 60, 8, stroke=1, fill=0)
        doc.heb(k.big, x1 - 34, cy - 16, x["letter"], 44, align="center", role="review-target")
        n = rng.randint(2, 3)
        others = [o for o in x["lookalikes"]]
        cells = [x["letter"]] * n + [rng.choice(others) for _ in range(7 - n)]
        rng.shuffle(cells)
        cw = (x1 - 90 - x0) / 7
        for j, ch in enumerate(cells):
            doc.heb(k.grid, x1 - 90 - (j + 0.5) * cw, cy - 15, ch, 42, align="center",
                    role="find", extra={"target": x["letter"], "game": "review-%d-%d" % (number, i)})
        counts.append([x["letter"], n])
    k.answers["review_find"].append({"review": number, "counts": counts, "page": doc.page})
    doc.folio(12)


def letter_section(k, x, number):
    if x["letter"] in hebrew.FINALS:
        final_meet_trace(k, x)
        k.doc.next_page()
        final_write_page(k, x)
        k.doc.next_page()
        return
    meet_page(k, x, number)
    k.doc.next_page()
    trace_page(k, x)
    k.doc.next_page()
    write_page(k, x)
    k.doc.next_page()


# ------------------------------------------------------------------ activity pages


def pairs_pages(k):
    doc = k.doc
    for half in (0, 1):
        doc.role("pairs", part="dots")
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Dot letters", sub="A dot changes the sound. Trace each letter.")
        for j, (a, b, sa, sb, na, nb) in enumerate(DOT_PAIRS[half * 2:half * 2 + 2]):
            top = y - j * 300
            for i, (ch, snd, nm) in enumerate(((a, sa, na), (b, sb, nb))):
                cx = x1 - 130 - i * 250
                doc.heb(k.big, cx, top - 150, ch, 150, align="center", role="pair-letter")
                doc.text(cx, top - 180, "%s says %s" % (nm, snd), 18, "sans-bold",
                         align="center")
            row_base = top - 270
            base_ch = hebrew.consonants(a)
            trace_row(k, base_ch, x0, x1, row_base, 80)
        doc.folio(12)
        doc.next_page()
    for half in (0, 1):
        doc.role("pairs", part="same-sound")
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Same sound, different letter",
                   sub="Each pair says the same sound. Trace both letters.")
        for j, (pair, snd, line) in enumerate(SAME_SOUND[half * 3:half * 3 + 3]):
            top = y - j * 200
            letters = hebrew.consonants(pair)
            runs = _runs(pair)
            for i, run in enumerate(runs):
                doc.heb(k.big, x1 - 70 - i * 140, top - 100, run, 100, align="center",
                        role="pair-letter")
            doc.wrap(x0, top - 40, x1 - x0 - 320, line, 17, "sans", role="instruction")
            trace_row(k, letters, x0, x1 - 300, top - 170, 60)
        doc.folio(12)
        doc.next_page()


def _runs(pair):
    """Split a pair like 'כּק' into its letters with their marks."""
    return [ch + marks for ch, marks in hebrew.letters_with_marks(pair)]


def words_pages(k):
    doc = k.doc
    entries = [k.by[ch] for ch in WORDS]
    for p in range(4):
        doc.role("words")
        x0, y0, x1, y1 = doc.live()
        y = header(k, "First words", sub="Trace each word from right to left.")
        for j, x in enumerate(entries[p * 2:p * 2 + 2]):
            top = y - j * 320
            picture_word(k, x0 + 10, top - 130, x, pic=110, word_size=40)
            word = hebrew.consonants(x["word"])
            base = top - 200
            for _ in range(2):
                _trace_word(k, word, x0, x1, base, 80)
                base -= 80
        doc.folio(12)
        doc.next_page()


def _trace_word(k, word, x0, x1, base, size):
    guide(k, x0, x1, base, size)
    gap = size * 0.08
    x = x1 - 10
    while True:
        widths = [k.big.width(ch, size) for ch in word]
        if x - sum(widths) - gap * len(word) < x0:
            break
        for ch, w in zip(word, widths):
            trace_letter(k, ch, x - w, base, size)
            x -= w + gap
        x -= size * 0.6


def lookalike_pages(k):
    doc = k.doc
    for p in range(2):
        doc.role("look-alikes")
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Look-alike letters", sub="These letters look alike. Look for the "
                   "difference, then trace them.")
        for j, (group, hint) in enumerate(LOOKALIKE_GROUPS[p * 4:p * 4 + 4]):
            top = y - j * 160
            # names sit below the lowest descender of the group (final letters go below the line)
            low = min(k.big.ink_box(ch, 70)[1] for ch in group)
            label_y = min(top - 90, top - 70 + low - 14)
            for i, ch in enumerate(group):
                cx = x1 - 45 - i * 95
                doc.heb(k.big, cx, top - 70, ch, 70, align="center", role="lookalike")
                doc.text(cx, label_y, k.by[ch]["name"].split(" /")[0], 11, "sans",
                         align="center")
            doc.wrap(x0, top - 30, x1 - x0 - 45 - len(group) * 95, hint, 14, "sans")
            trace_row(k, group, x0, x1, top - 140, 50)
        doc.folio(12)
        doc.next_page()


def trace_all_pages(k):
    doc = k.doc
    chunks = [k.letters[:14], k.letters[14:]]
    for p, chunk in enumerate(chunks):
        doc.role("trace-all")
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Trace the whole Alef-Bet" if p == 0 else "Trace the whole Alef-Bet "
                   "(continued)", sub="Go in order, from right to left.")
        cols = 4
        cw = (x1 - x0) / cols
        rh = 148
        for i, x in enumerate(chunk):
            r, col = divmod(i, cols)
            cx = x1 - (col + 0.5) * cw
            base = y - r * rh - 110
            size = 120
            trace_letter(k, x["letter"], cx - k.big.width(x["letter"], size) / 2, base, size)
            doc.text(cx, base - (40 if x["letter"] in "ךןףץק" else 22), x["name"], 12, "sans",
                     align="center")
        doc.folio(12)
        doc.next_page()


def dots_pages(k):
    doc, c = k.doc, k.doc.c
    letters = hebrew.LETTERS
    for idx in range(len(pictures.DOT_PICTURES)):
        doc.role("dots", picture=idx)
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Connect the dots", sub="Join the dots in Alef-Bet order. Start at "
                   "Alef and finish back at Alef.")
        name, _, _, extras = pictures.DOT_PICTURES[idx]
        pts = pictures.dot_points(idx, len(letters))
        size = min(x1 - x0 - 60, y - y0 - 80)
        bx, by = (x0 + x1) / 2 - size / 2, y0 + 50
        doc.page_meta[doc.page]["box"] = [round(bx, 3), round(by, 3), round(size, 3)]
        page_pts = [(bx + px * size / 100, by + py * size / 100) for px, py in pts]
        cx = sum(p[0] for p in page_pts) / len(page_pts)
        cy = sum(p[1] for p in page_pts) / len(page_pts)
        f = size / 100.0
        segs = []      # lines on the page a label must keep clear of
        c.saveState()
        c.setLineWidth(2)
        for e in extras:
            if e[0] == "ring":
                c.circle(bx + e[1] * f, by + e[2] * f, e[3] * f, stroke=1, fill=0)
                segs.append(((bx + e[1] * f, by + e[2] * f), (bx + e[1] * f, by + e[2] * f)))
            elif e[0] == "rect":
                c.rect(bx + e[1] * f, by + e[2] * f, e[3] * f, e[4] * f, stroke=1, fill=0)
                a, b = (bx + e[1] * f, by + e[2] * f), (bx + (e[1] + e[3]) * f,
                                                          by + (e[2] + e[4]) * f)
                segs += [(a, (b[0], a[1])), ((b[0], a[1]), b), (b, (a[0], b[1])), ((a[0], b[1]), a)]
            elif e[0] == "line":
                a, b = (bx + e[1] * f, by + e[2] * f), (bx + e[3] * f, by + e[4] * f)
                c.line(a[0], a[1], b[0], b[1])
                segs.append((a, b))
        c.restoreState()
        path = list(zip(page_pts, page_pts[1:] + page_pts[:1]))
        labels = []
        for i, (px, py) in enumerate(page_pts):
            c.circle(px, py, 4.2, stroke=0, fill=1)
            ang = math.atan2(py - cy, px - cx)
            best = None
            for r in (17, 22):
                for turn in (0, 25, -25, 50, -50, 75, -75, 100, -100, 140, -140, 180):
                    a = ang + math.radians(turn)
                    lx, ly = px + r * math.cos(a), py + r * math.sin(a)
                    cost = abs(turn) / 25.0 + (r - 17) * 0.3
                    if any(math.hypot(lx - qx, ly - qy) < 13 for j, (qx, qy) in
                           enumerate(page_pts) if j != i):
                        cost += 100
                    if any(math.hypot(lx - qx, ly - qy) < 17 for qx, qy in labels):
                        cost += 100
                    if any(strokes._seg_dist(lx, ly, u, v) < 10 for u, v in path + segs):
                        cost += 40
                    if best is None or cost < best[0]:
                        best = (cost, lx, ly)
            labels.append((best[1], best[2]))
            doc.heb(k.big, best[1], best[2] - 7, letters[i], 20, align="center",
                    role="dot-label", extra={"order": i, "dot": [round(px, 2), round(py, 2)]})
        crowd = dot_crowding(page_pts, labels)
        if crowd:
            raise BuildError("connect-the-dots %s: %s" % (name, crowd))
        k.answers["dots"].append({"page": doc.page, "picture": name,
                                  "points": [[round(a, 2), round(b, 2)] for a, b in page_pts]})
        doc.folio(12)
        doc.next_page()


def dot_crowding(dots, labels):
    """Why a dot page is too crowded to read, or "": two dots closer than MIN_DOT_GAP, two
    labels closer than MIN_LABEL_GAP, or a label sitting on another letter's dot."""
    def close(points, limit):
        return [(i, j) for i in range(len(points)) for j in range(i + 1, len(points))
                if math.hypot(points[i][0] - points[j][0], points[i][1] - points[j][1]) < limit]
    if close(dots, MIN_DOT_GAP):
        return "dots %s closer than %.0f pt" % (close(dots, MIN_DOT_GAP)[0], MIN_DOT_GAP)
    if close(labels, MIN_LABEL_GAP):
        return "labels %s closer than %.0f pt" % (close(labels, MIN_LABEL_GAP)[0],
                                                  MIN_LABEL_GAP)
    for i, (lx, ly) in enumerate(labels):
        for j, (dx, dy) in enumerate(dots):
            if j != i and math.hypot(lx - dx, ly - dy) < 11:
                return "label %d sits on dot %d" % (i, j)
    return ""


SEARCH_WORDS = ["ב", "ו", "ש", "ס", "ק", "ך", "ן", "ת", "ח", "כ", "ז", "ר", "ט", "י", "פ",
                "ג"]


def search_pages(k, seed):
    doc = k.doc
    entries = [k.by[ch] for ch in SEARCH_WORDS]
    forms = [hebrew.consonants(x["word"]) for x in k.letters]
    forbidden = {f for f in forms if len(f) >= 3} | set(hebrew.DIVINE_FORMS)
    weights = {ch: 1 for ch in hebrew.LETTERS}
    for p in range(4):
        group = entries[p * 4:p * 4 + 4]
        words = [hebrew.consonants(x["word"]) for x in group]
        grid, placements, _ = hebgrid.make(words, 6, "A", weights, forbidden,
                                           seed=seed * 100 + p)
        doc.role("search", search=p + 1)
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Word search %d" % (p + 1),
                   sub="Find the four words. They run from right to left or down.")
        cell = 56
        gx = (x0 + x1) / 2 - 3 * cell
        top = y - 20
        for r in range(6):
            for col in range(6):
                doc.heb(k.grid, gx + (col + 0.5) * cell, top - (r + 0.5) * cell - 12,
                        grid[r][col], 36, align="center", role="search-grid",
                        extra={"search": p + 1, "row": r, "col": col})
        doc.c.setLineWidth(1.4)
        doc.c.roundRect(gx - 8, top - 6 * cell - 8, 6 * cell + 16, 6 * cell + 16, 10, stroke=1,
                        fill=0)
        cy = top - 6 * cell - 40
        cw = (x1 - x0) / 2
        for i, x in enumerate(group):
            col, row = i % 2, i // 2
            bx = x0 + col * cw
            by = cy - (row + 1) * 105
            doc.c.saveState()
            pictures.draw(doc.c, x["english"], bx + 4, by, 80, line=2)
            doc.c.restoreState()
            doc.heb(k.serif, bx + 95, by + 45, x["word"], 30, role="word",
                    extra={"translit": x["translit"], "english": x["english"]})
            doc.text(bx + 95, by + 22, x["translit"], 15, "sans-bold")
            doc.text(bx + 95, by + 4, x["english"], 15, "sans")
        k.answers["search"].append({"page": doc.page, "grid": ["".join(r) for r in grid],
                                    "placements": placements, "words": words})
        doc.folio(12)
        doc.next_page()


def best_letters_page(k):
    doc = k.doc
    doc.role("best-letters")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "My best letters", sub="Write the letters you like best. Start each row at "
               "the right.")
    base = y - 20
    for _ in range(6):
        base -= 100
        guide(k, x0, x1, base, 100)
        doc.c.circle(x1 - 6, base + 60, 3, stroke=0, fill=1)
    doc.folio(12)


def certificate_page(k):
    doc, c = k.doc, k.doc.c
    doc.role("certificate")
    x0, y0, x1, y1 = doc.live()
    c.setLineWidth(4)
    c.roundRect(x0 + 6, y0 + 6, x1 - x0 - 12, y1 - y0 - 12, 18, stroke=1, fill=0)
    c.setLineWidth(1.5)
    c.roundRect(x0 + 18, y0 + 18, x1 - x0 - 36, y1 - y0 - 36, 12, stroke=1, fill=0)
    mid = (x0 + x1) / 2
    doc.text(mid, y1 - 120, "Certificate", 48, "sans-bold", align="center", role="certificate")
    doc.text(mid, y1 - 175, "This certificate goes to", 20, "sans", align="center")
    c.setLineWidth(1.2)
    c.line(x0 + 90, y1 - 250, x1 - 90, y1 - 250)
    doc.text(mid, y1 - 300, "for finishing", 20, "sans", align="center")
    doc.text(mid, y1 - 340, TITLE, 30, "sans-bold", align="center")
    doc.text(mid, y1 - 380, "and writing all 27 Hebrew print letters.", 18, "sans",
             align="center")
    c.saveState()
    pictures.draw(c, "sun", x0 + 70, y0 + 120, 110, line=2.2)
    pictures.draw(c, "rainbow", x1 - 180, y0 + 120, 110, line=2.2)
    c.restoreState()
    doc.text(mid - 10, y0 + 90, "Date:", 16, "sans", align="right")
    c.line(mid, y0 + 88, mid + 150, y0 + 88)


def answer_pages(k):
    doc = k.doc
    a = k.answers
    doc.role("answers", part="counts")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "Answers", size=28, sub="How many times the letter is in the box.")
    col_w = (x1 - x0) / 3
    rows = [("Circle every %s" % f["name"], f["letter"], f["count"], f["page"]) for f in a["find"]]
    rows += [("%s, start or end?" % f["name"], f["letter"], f["count"], f["page"])
             for f in a["final"]]
    per = (len(rows) + 2) // 3
    for i, (label, ch, n, page) in enumerate(rows):
        col, r = divmod(i, per)
        bx = x0 + col * col_w
        by = y - 20 - r * 30
        doc.text(bx, by, "p. %d" % page, 12, "sans")
        doc.heb(k.big, bx + 50, by - 1, ch, 18, align="center", role="answer-letter")
        doc.text(bx + 66, by, label.split(",")[0].replace("Circle every ", ""), 12, "sans")
        doc.text(bx + col_w - 14, by, str(n), 14, "sans-bold", align="right", role="answer")
    doc.folio(12)
    doc.next_page()
    doc.role("answers", part="reviews")
    x0, y0, x1, y1 = doc.live()
    y = header(k, "Answers: reviews and dots", size=26)
    for m in a["review_match"]:
        f = [r for r in a["review_find"] if r["review"] == m["review"]][0]
        doc.text(x0, y, "Review %d (pages %d-%d)" % (m["review"], m["page"], f["page"]), 15,
                 "sans-bold")
        y -= 24
        x = x0
        for eng, ch in m["pairs"]:
            w = pdfdoc.string_width(eng + " →", "sans", 13)
            if x + w + 30 > x1:
                x = x0
                y -= 22
            doc.text(x, y, eng + " →", 13, "sans")
            doc.heb(k.big, x + w + 6, y - 1, ch, 18, role="answer-letter")
            x += w + 40
        y -= 24
        x = x0
        doc.text(x, y, "Find:", 13, "sans")
        x += 44
        for ch, n in f["counts"]:
            doc.heb(k.big, x, y - 1, ch, 18, role="answer-letter")
            doc.text(x + 20, y, "%d" % n, 13, "sans-bold", role="answer")
            x += 56
        y -= 34
    y -= 6
    doc.text(x0, y, "Connect the dots", 15, "sans-bold")
    y -= 22
    for d in a["dots"]:
        doc.text(x0, y, "page %d: %s" % (d["page"], d["picture"]), 13, "sans")
        y -= 19
    doc.folio(12)
    doc.next_page()
    for p in range(2):
        doc.role("answers", part="searches")
        x0, y0, x1, y1 = doc.live()
        y = header(k, "Answers: word searches", size=26)
        for j, s in enumerate(a["search"][p * 2:p * 2 + 2]):
            top = y - j * 320 - 30
            doc.text((x0 + x1) / 2, top + 4, "Word search %d (page %d)" % (p * 2 + j + 1,
                     s["page"]), 15, "sans-bold", align="center")
            cell = 42
            gx = (x0 + x1) / 2 - 3 * cell
            c = doc.c
            c.saveState()
            c.setLineCap(1)
            c.setLineWidth(cell * 0.7)
            c.setStrokeColor(pdfdoc.grey(0.18))
            for pl in s["placements"]:
                cells = hebgrid.cells_of(pl["row"], pl["col"], pl["dir"], len(pl["word"]))
                (r0, c0), (r1, c1) = cells[0], cells[-1]
                c.line(gx + (c0 + 0.5) * cell, top - 14 - (r0 + 0.5) * cell,
                       gx + (c1 + 0.5) * cell, top - 14 - (r1 + 0.5) * cell)
            c.restoreState()
            for r in range(6):
                for col in range(6):
                    doc.heb(k.grid, gx + (col + 0.5) * cell, top - 14 - (r + 0.5) * cell - 9,
                            s["grid"][r][col], 26, align="center", role="answer-grid")
        doc.folio(12)
        if p == 0:
            doc.next_page()


# ------------------------------------------------------------------ build


def render(out_dir, author, fonts, seed=1):
    letters = load_letters()
    faults = letter_problems(letters)
    table = strokes.load()
    faults += strokes.check_all(fonts["sans-700"], table)[0]
    if faults:
        raise BuildError("letter data faults:\n  " + "\n  ".join(faults))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "interior.pdf")
    doc = pdfdoc.Doc(path, TRIM[0], TRIM[1], *MARGINS, title=TITLE, author=author)
    k = Kit(doc, fonts, letters, table, random.Random(seed))
    sections = {}
    title_page(k, author)
    doc.next_page()
    copyright_page(k, author)
    doc.next_page()
    grownups_page(k)
    doc.next_page()
    chart_page(k)
    doc.next_page()
    warmup_pages(k)
    group = []
    for number, x in enumerate(letters, 1):
        sections[x["letter"]] = doc.page
        letter_section(k, x, number)
        group.append(x)
        if x["letter"] in REVIEW_AFTER:
            review_pages(k, REVIEW_AFTER[x["letter"]], group)
            doc.next_page()
            group = []
    review_pages(k, 5, [k.by[ch] for ch in hebrew.FINALS])
    doc.next_page()
    pairs_pages(k)
    words_pages(k)
    lookalike_pages(k)
    trace_all_pages(k)
    dots_pages(k)
    search_pages(k, seed)
    best_letters_page(k)
    doc.next_page()
    certificate_page(k)
    doc.next_page()
    answer_pages(k)
    pages = doc.save(os.path.join(out_dir, "drawlog.json"))
    if pages != PAGES:
        raise BuildError("Book 2 has %d pages, expected %d" % (pages, PAGES))
    record = {"title": TITLE, "seed": seed, "sections": sections, "answers": k.answers,
              "letters": letters}
    with open(os.path.join(out_dir, "activities.json"), "w", encoding="utf-8") as out:
        json.dump(record, out, ensure_ascii=False, indent=1)
    return path, pages, k


def contact_sheet(out_dir, author, fonts, samples=(), covers=()):
    """For the owner: all 27 letters with arrows, numbers, name, sound and picture word, then
    six sample interior pages and the covers (renders passed in by build.py)."""
    letters = load_letters()
    table = strokes.load()
    path = os.path.join(out_dir, "letters-contact-sheet.pdf")
    doc = pdfdoc.Doc(path, 11, 8.5, 0.4, 0.4, 0.4, 0.4, title="Letters contact sheet",
                     author=author)
    k = Kit(doc, fonts, letters, table, random.Random(0))
    per = 6
    for start in range(0, len(letters), per):
        if start:
            doc.next_page()
        x0, y0, x1, y1 = doc.live()
        doc.text(x0, y1 - 16, "Alef-Bet Step by Step: letters %d-%d of 27. Check each letter, "
                 "its stroke order, name, sound and picture word." % (start + 1,
                 min(start + per, len(letters))), 12, "sans-bold")
        cw = (x1 - x0) / 3
        rh = (y1 - y0 - 30) / 2
        for i, x in enumerate(letters[start:start + per]):
            col, row = i % 3, i // 3
            cx = x1 - (col + 0.5) * cw
            top = y1 - 30 - row * rh
            big_letter(k, x["letter"], cx, top - 140, 150)
            doc.text(cx, top - 184, x["name"], 15, "sans-bold", align="center")
            doc.wrap(cx - cw / 2 + 10, top - 199, cw - 20, x["sound"], 9.5, "sans",
                     align="center")
            pictures.draw(doc.c, x["english"], cx - 80, top - rh + 8, 44, line=1.6)
            doc.heb(k.serif, cx - 26, top - rh + 30, x["word"], 22, role="word")
            doc.text(cx - 26, top - rh + 12, "%s, %s" % (x["translit"], x["english"]), 10,
                     "sans")
    if samples:
        doc.next_page()
        x0, y0, x1, y1 = doc.live()
        doc.text(x0, y1 - 16, "Six sample pages of the interior. Check the layout and the "
                 "Hebrew.", 12, "sans-bold")
        cw, rh = (x1 - x0) / 3, (y1 - y0 - 30) / 2
        for i, (label, png) in enumerate(samples):
            col, row = i % 3, i // 3
            _sheet_image(doc, png, label, x0 + col * cw + 8, y1 - 30 - (row + 1) * rh + 18,
                         cw - 16, rh - 26)
    for label, png in covers:
        doc.next_page()
        x0, y0, x1, y1 = doc.live()
        doc.text(x0, y1 - 16, label + ": back, spine and front. Check the text and the "
                 "Hebrew.", 12, "sans-bold")
        _sheet_image(doc, png, "", x0, y0 + 10, x1 - x0, y1 - y0 - 40)
    doc.save(os.path.join(out_dir, "contact-sheet-log.json"))
    return path


def _sheet_image(doc, png, label, x, y, w, h):
    """A page render fitted into the box (x, y, w, h) with a thin frame and a label."""
    from PIL import Image
    with Image.open(png) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    dw, dh = iw * scale, ih * scale
    left, bottom = x + (w - dw) / 2, y + (h - dh)
    doc.c.drawImage(png, left, bottom, dw, dh)
    doc.c.setLineWidth(0.6)
    doc.c.rect(left, bottom, dw, dh, stroke=1, fill=0)
    if label:
        doc.text(x + w / 2, bottom - 13, label, 10, "sans", align="center")
