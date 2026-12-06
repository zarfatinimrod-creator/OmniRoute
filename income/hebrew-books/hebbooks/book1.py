"""Book 1: Biblical Hebrew Word Search (6 x 9 in, large print, left to right, English).

Pages: 1 title, 2 copyright and credits, 3-4 how to use, 5 letters and final forms, 6
transliteration key, 7 contents, 8-9 short words, 10-97 the 44 puzzle spreads (word list on
the even page, grid on the facing odd page), 98-119 solutions (two per page), 120-133 the
300 core words in frequency order, 134 about the word data.
"""
import json
import os

from . import data, hebgrid, hebrew, pdfdoc, translit, vocab

TITLE = "Biblical Hebrew Word Search"
SUBTITLE = ("44 Large Print Puzzles of the Most Frequent Words in the Hebrew Bible, with Vowel "
            "Points, Transliteration and English Meanings")
SLUG = "biblical-word-search"
TRIM = (6.0, 9.0)
MARGINS = (0.625, 0.5, 0.5, 0.5)      # inside, outside, top, bottom (inches)
PRICE_USD = 10.99
GRID_SIZE = {"A": 11, "B": 12, "C": 12}
CORE_BANDS = ["A"] * 12 + ["B"] * 12
MIN_TEXT = 16                          # puzzle, list, solution and reference pages
MIN_GRID = 20
LEADING = 21                           # line pitch of 16 pt paragraphs
FIRST_SPREAD = 10
SOLUTIONS_PER_PAGE = 2
REFERENCE_ROWS = 22
REFERENCE_HEADER_DROP = 9              # pt between the 18 pt title and the column header row
CREDIT = ("Word data: Open Scriptures Hebrew Bible Project (morphhb and HebrewLexicon), licensed "
          "CC BY 4.0, creativecommons.org/licenses/by/4.0/. Counts were aggregated by Strong's "
          "number; headwords were shown without cantillation. The Westminster Leningrad Codex "
          "text and Strong's dictionary are in the public domain.")
MORPHHB_LINE = ("Original work of the Open Scriptures Hebrew Bible available at "
                "https://github.com/openscriptures/morphhb")
FONT_LINE = ("Hebrew is set in Noto Sans Hebrew and Noto Serif Hebrew, English in Liberation Sans "
             "and Liberation Serif; all four fonts are under the SIL Open Font License 1.1.")
GOD_LINE = "The names of God are not printed in this book."
LETTER_NAMES = [("א", "Alef", "silent"), ("ב", "Bet / Vet", "b / v"), ("ג", "Gimel", "g"),
                ("ד", "Dalet", "d"), ("ה", "Hey", "h"), ("ו", "Vav", "v"), ("ז", "Zayin", "z"),
                ("ח", "Chet", "ch"), ("ט", "Tet", "t"), ("י", "Yod", "y"),
                ("כ", "Kaf / Khaf", "k / kh"), ("ל", "Lamed", "l"), ("מ", "Mem", "m"),
                ("נ", "Nun", "n"), ("ס", "Samekh", "s"), ("ע", "Ayin", "silent"),
                ("פ", "Pe / Fe", "p / f"), ("צ", "Tsadi", "ts"), ("ק", "Kof", "k"),
                ("ר", "Resh", "r"), ("ש", "Shin / Sin", "sh / s"), ("ת", "Tav", "t")]
FINAL_NAMES = [("ך", "כ", "Final Khaf"), ("ם", "מ", "Final Mem"), ("ן", "נ", "Final Nun"),
               ("ף", "פ", "Final Fe"), ("ץ", "צ", "Final Tsadi")]


class BuildError(Exception):
    pass


# ------------------------------------------------------------------ data and words


class Context:
    """Everything the book is made from, read from the pinned data."""

    def __init__(self, data_dir, fetch=True):
        self.data_dir = data_dir
        self.paths = data.ensure(data_dir, fetch=fetch)
        tokens = list(data.all_tokens(self.paths))
        self.counts = data.count(tokens)
        self.counts_by = {
            "genesis": data.count(t for t in tokens if t.book == "Gen"),
            "genesis-1": data.count(t for t in tokens if t.book == vocab.GENESIS_1[0] and
                                    data.in_range(t, vocab.GENESIS_1[1], vocab.GENESIS_1[2])),
            "psalms": data.count(t for t in tokens if t.book == "Ps"),
        }
        self.letter_freq = data.consonant_frequencies(tokens)
        self.written = data.written_forms(tokens, vocab.written_class)
        self.token_total = sum(1 for t in tokens if t.strong is not None and data.is_hebrew(t))
        self.entries = data.strongs(self.paths["HebrewStrong.xml"])
        self.lex = vocab.Lexicon(self.entries, self.counts)
        self.core, self.rest = vocab.core_words(self.lex)
        self.rank = {sid: i + 1 for i, sid in enumerate(list(self.core) + list(self.rest))}
        self.short = vocab.short_words(self.lex)
        self.themes = vocab.build_themes(self.lex, self.core, self.rest, self.counts_by)
        self.groups = vocab.chunk_core(self.core, self.lex)
        self.glosses = vocab.load_glosses()
        self.overrides = vocab.load_translit_overrides()
        self.all_ids = list(self.core) + [s for k in vocab.THEME_ORDER for s in self.themes[k]
                                          if s not in self.core] + list(self.short)
        self._check_words()

    def _check_words(self):
        faults = []
        for sid in self.all_ids:
            if self.lex.why_not(sid):
                faults.append("H%d: %s" % (sid, self.lex.why_not(sid)))
            gloss = self.glosses.get(sid)
            faults += ["H%d gloss: %s" % (sid, f) for f in
                       vocab.gloss_problems(sid, gloss, self.entries[sid])]
            faults += vocab.translit_problems(sid, self.lex, self.overrides)
            faults += vocab.written_problems(sid, self.lex.grid_form(sid), self.entries[sid],
                                             self.written.get(sid))
        for sid, printed in self.lex.overrides.items():
            faults += vocab.headword_problems(sid, printed, self.entries[sid],
                                              self.written.get(sid))
        if faults:
            raise BuildError("word table faults:\n  " + "\n  ".join(faults))

    def word(self, sid):
        return {"id": sid, "form": self.lex.grid_form(sid), "pointed": self.lex.pointed(sid),
                "translit": vocab.transliteration(sid, self.lex, self.overrides),
                "gloss": self.glosses[sid], "count": self.counts[sid],
                "override": sid in self.overrides, "pos": self.entries[sid].pos}

    def book_forms(self):
        """Grid forms of every listed word of three letters or more."""
        return {self.lex.grid_form(s) for s in self.all_ids if self.lex.length(s) >= 3}


THEME_INFO = {key: (title, kind) for key, title, kind, _ in vocab.THEMES}


def make_puzzles(ctx, seed=1):
    """The 44 puzzles with their grids."""
    puzzles = []
    for i, group in enumerate(ctx.groups):
        band = CORE_BANDS[i]
        ids = sorted(group, key=ctx.rank.get)        # highest count first, ties by rank
        puzzles.append({"number": i + 1, "part": 1, "band": band, "size": GRID_SIZE[band],
                        "title": core_title(ids, ctx.rank), "note": "", "ids": ids})
    for j, key in enumerate(vocab.THEME_ORDER):
        title, _ = THEME_INFO[key]
        ids = list(ctx.themes[key])
        note = vocab.theme_note(key, ids, ctx.counts_by, ctx.rank)
        faults = vocab.note_problems(note, ids, ctx.lex, ctx.counts_by, ctx.rank)
        if faults:
            raise BuildError("puzzle %d note: %s" % (25 + j, "; ".join(faults)))
        puzzles.append({"number": 25 + j, "part": 2, "band": "C", "size": 12, "title": title,
                        "note": note, "theme": key, "ids": ids})
    forbidden = ctx.book_forms() | set(hebrew.DIVINE_FORMS)
    weights = {ch: ctx.letter_freq[ch] for ch in hebrew.ALL_CONSONANTS}
    seen_sets = set()
    for p in puzzles:
        p["words"] = [ctx.word(s) for s in p["ids"]]
        forms = [w["form"] for w in p["words"]]
        key = frozenset(forms)
        if key in seen_sets:
            raise BuildError("puzzle %d repeats a word set" % p["number"])
        seen_sets.add(key)
        grid, placements, restarts = hebgrid.make(forms, p["size"], p["band"], weights,
                                                  forbidden, seed=seed * 1000 + p["number"])
        p["grid"] = ["".join(row) for row in grid]
        p["placements"] = placements
        p["restarts"] = restarts
        del p["ids"]
    return puzzles


def core_title(ids, rank):
    """Heading of a Part 1 puzzle: the lowest and highest frequency rank of its words (a
    word swapped in from the next puzzle widens the range)."""
    ranks = [rank[s] for s in ids]
    return "Core words %d-%d" % (min(ranks), max(ranks))


# ------------------------------------------------------------------ drawing helpers


def _header(doc, title, sub=None, size=20):
    x0, _, x1, y1 = doc.live()
    doc.text((x0 + x1) / 2, y1 - size, title, size, "serif-bold", align="center", role="header")
    y = y1 - size - 8
    if sub:
        y -= 16
        doc.text((x0 + x1) / 2, y, sub, MIN_TEXT, "sans", align="center", role="header")
    return y - 10


def _grid(doc, font, rows, x0, top, cell, size, highlight=None, dim=None, role="grid",
          number=None):
    """Grid letters in cells from (x0, top) downwards; highlight: placements to mark."""
    n_r, n_c = len(rows), len(rows[0])
    c = doc.c
    if highlight:
        c.saveState()
        c.setLineCap(1)
        c.setLineWidth(cell * 0.74)
        c.setStrokeColor(pdfdoc.grey(0.18))
        for p in highlight:
            cells = hebgrid.cells_of(p["row"], p["col"], p["dir"], len(p["word"]))
            (r0, c0), (r1, c1) = cells[0], cells[-1]
            c.line(x0 + (c0 + 0.5) * cell, top - (r0 + 0.5) * cell,
                   x0 + (c1 + 0.5) * cell, top - (r1 + 0.5) * cell)
        c.restoreState()
    used = set()
    for p in highlight or []:
        used |= set(hebgrid.cells_of(p["row"], p["col"], p["dir"], len(p["word"])))
    for r in range(n_r):
        for col in range(n_c):
            ch = rows[r][col]
            cx = x0 + (col + 0.5) * cell
            base = top - (r + 0.5) * cell - size * 0.33
            level = 1.0 if (dim is None or (r, col) in used) else dim
            doc.heb(font, cx, base, ch, size, align="center", role=role, level=level,
                    extra={"grid": number, "row": r, "col": col})
    c.setLineWidth(1.2)
    c.roundRect(x0 - 6, top - n_r * cell - 6, n_c * cell + 12, n_r * cell + 12, 8, stroke=1,
                fill=0)


def _heb_row(doc, font, right, y, runs, size, gap=14):
    """Several Hebrew runs in a row, the first at the right."""
    x = right
    for run in runs:
        x -= doc.heb(font, x, y, run, size, align="right", role="key") + gap


def _fit(text, key, size, width):
    if pdfdoc.string_width(text, key, size) > width:
        raise BuildError("text does not fit (%d pt in %.0f pt): %r" % (size, width, text))


def _count(n):
    return "×{:,}".format(n)


DIRECTION_TEXT = {
    "A": "Words run right to left or down.",
    "B": "Words run right to left, down, or diagonally left.",
    "C": "Words run in all eight directions, also backwards.",
}


# ------------------------------------------------------------------ pages


def _title_page(doc, author):
    x0, y0, x1, y1 = doc.live()
    mid = (x0 + x1) / 2
    doc.role("title")
    doc.text(mid, y1 - 150, "Biblical Hebrew", 34, "serif-bold", align="center", role="title")
    doc.text(mid, y1 - 192, "Word Search", 34, "serif-bold", align="center", role="title")
    y = doc.wrap(x0 + 10, y1 - 240, x1 - x0 - 20, SUBTITLE, MIN_TEXT, "serif", role="title",
                 align="center")
    doc.text(mid, y0 + 40, author, 16, "sans", align="center", role="author")


def _copyright_page(doc, author, ctx):
    x0, y0, x1, y1 = doc.live()
    doc.role("copyright")
    w = x1 - x0
    y = y1 - 20
    y = doc.wrap(x0, y, w, "%s" % TITLE, 12, "serif-bold")
    y = doc.wrap(x0, y, w, "Copyright © %s. All rights reserved." % author, 11, "serif")
    y -= 10
    y = doc.wrap(x0, y, w, CREDIT, 11, "serif", role="credit")
    y = doc.wrap(x0, y, w, MORPHHB_LINE, 11, "serif", role="credit")
    y -= 8
    y = doc.wrap(x0, y, w, "Changes: the lemma counts, the choice of words, the puzzle grids, the "
                 "transliterations and the short English meanings were made for this book by "
                 "program code from those files. Each meaning uses only words found in that "
                 "word's entry in Strong's dictionary.", 11, "serif")
    y -= 8
    y = doc.wrap(x0, y, w, FONT_LINE, 11, "serif")
    y -= 8
    y = doc.wrap(x0, y, w, GOD_LINE, 11, "serif")
    y -= 8
    doc.wrap(x0, y, w, "This book is for reading practice. It is not a dictionary or a "
             "translation of the Bible.", 11, "serif")


def _paras(doc, x0, y, w, paras, floor):
    """Paragraphs at the large-print size; raises when they run into the folio."""
    for para in paras:
        y = doc.wrap(x0, y, w, para, MIN_TEXT, "serif", leading=LEADING) - 8
    if y + LEADING + 8 < floor:          # the baseline of the last line
        raise BuildError("page %d: text runs into the folio" % doc.page)
    return y


def _how_to(doc, ctx):
    x0, y0, x1, y1 = doc.live()
    w = x1 - x0
    doc.role("how-to")
    y = _header(doc, "How to use this book")
    _paras(doc, x0, y, w, [
        "Each puzzle is a spread. The left page lists the words; the grid is on the right page. "
        "Find each word in the grid and circle it.",
        "The grids write Hebrew the way the Bible text does: consonants only, no vowel points, "
        "with the five final letter forms kept at the end of a word (see page 5). "
        "Hebrew reads from right to left, so a word that runs across starts at its right end. "
        "Filler letters include the final forms.",
        "Each row of a word list gives the word with its vowel points, a simple "
        "transliteration, a short English meaning, and how many times the word occurs in the "
        "Hebrew Bible.",
        "Puzzles 1-12: words run right to left or down. Puzzles 13-24 add the two diagonals "
        "that read leftward. Puzzles 25-44 use all eight directions, so a word may also run "
        "backwards, from left to right.",
    ], y0 + 30)
    doc.folio(MIN_TEXT)
    doc.next_page()
    doc.role("how-to")
    x0, y0, x1, y1 = doc.live()
    w = x1 - x0
    _paras(doc, x0, y1 - 20, w, [
        "Part 1 holds the 300 most frequent words of three letters or more, in order of "
        "frequency, 12 or 13 to a puzzle. Part 2 holds 20 themed puzzles of 12 words.",
        "How the words were counted: every Hebrew word of the 39 books was counted by its "
        "dictionary entry (its Strong's number) in the Open Scriptures Hebrew Bible data. "
        "Aramaic passages were left out. The names of God are not printed in this book. "
        "Levite (Strong's 3881) is left out too: its dictionary headword is not the usual "
        "written form of the word. Two-letter words are too short to hide fairly; the most "
        "frequent 50 are on the Short words pages.",
        "Strong's dictionary files one verb under two entries: halakh, to walk or go (1980), "
        "and yalakh (3212), which holds forms of it such as lekh, go. Both appear in this "
        "book, each with its own count.",
        "Solutions start on page 98. The list of the 300 core words starts on page 120.",
    ], y0 + 30)
    doc.folio(MIN_TEXT)


def _letters_page(doc, heb_sans):
    x0, y0, x1, y1 = doc.live()
    doc.role("letters")
    y = _header(doc, "The letters")
    col_w = (x1 - x0) / 2
    pitch = 24
    for i, (ch, name, sound) in enumerate(LETTER_NAMES):
        col, row = divmod(i, 11)
        bx = x0 + col * col_w
        by = y - 14 - row * pitch
        doc.heb(heb_sans, bx + 26, by, ch, 22, align="right", role="key")
        doc.text(bx + 34, by, name, MIN_TEXT, "sans")
        doc.text(bx + col_w - 6, by, sound, MIN_TEXT, "sans-italic", align="right")
        _fit(name + "  " + sound, "sans", MIN_TEXT, col_w - 40)
    y = y - 14 - 11 * pitch - 10
    doc.text(x0, y, "Final forms, at the end of a word:", MIN_TEXT, "sans-bold")
    y -= 26
    for i, (fin, base, name) in enumerate(FINAL_NAMES):
        col, row = divmod(i, 3)
        bx = x0 + col * col_w
        by = y - row * pitch
        doc.heb(heb_sans, bx + 26, by, fin, 22, align="right", role="key")
        doc.text(bx + 34, by, name, MIN_TEXT, "sans")
        doc.heb(heb_sans, bx + col_w - 6, by, base, 16, align="right", role="key")
    y -= 3 * pitch + 4
    _paras(doc, x0, y, x1 - x0, [
        "With a dot inside, Bet, Kaf and Pe say b, k, p; without it, v, kh, f. Shin's dot on "
        "the right says sh, on the left s (Sin).",
        "Alef and Ayin are silent; the transliteration writes them ' only mid-word.",
    ], y0 + 30)
    doc.folio(MIN_TEXT)


def _translit_page(doc, heb_serif):
    x0, y0, x1, y1 = doc.live()
    doc.role("translit-key")
    w = x1 - x0
    y = _header(doc, "Transliteration")
    y = _paras(doc, x0, y, w, [
        "The transliteration follows simple rules from the vowel points. The letters are "
        "written as on page 5. Stress is not marked, doubled letters are written once, and a "
        "silent hey at the end of a word is not written.",
    ], y0 + 30)
    doc.text(x0, y - 6, "Vowels, shown on the letter mem:", MIN_TEXT, "sans-bold")
    y -= 10
    M = "מ"
    rows = [("a", [M + "ַ", M + "ָ", M + "ֲ"]),                    # patach, qamats, hataf patach
            ("e", [M + "ֶ", M + "ֵ", M + "ֱ", M + "ְ"]),          # segol, tsere, hataf segol, shva
            ("i", [M + "ִ", M + "ִי"]),                            # hiriq, hiriq yod
            ("o", [M + "ֹ", "מוֹ", M + "ׇ", M + "ֳ"]),           # holam, holam vav, qamats qatan,
            ("u", [M + "ֻ", "מוּ"])]                               # hataf qamats; qubuts, shuruk
    for sound, signs in rows:
        y -= 33
        doc.text(x0 + 6, y, sound, MIN_TEXT, "sans-bold")
        for k, sign in enumerate(signs):
            doc.heb(heb_serif, x0 + 84 + k * 62, y, sign, 24, align="right", role="key")
    y -= 26
    y = _paras(doc, x0, y, w, [
        "Shva, the two dots at the end of the e row, is written e where it is sounded and "
        "left out where it is silent.",
        "Qamats with a longer stem, the third sign of the o row, is read o, as in chokhma "
        "(wisdom).",
        "A patach under a final chet or ayin is read before the letter:",
    ], y0 + 66)                                    # leaves the ruach line above the folio
    doc.heb(heb_serif, x0 + 60, y - 6, "\u05e8\u05d5\u05bc\u05d7\u05b7", 24, align="right",
            role="key")
    doc.text(x0 + 72, y - 6, "ruach (wind)", MIN_TEXT, "sans")
    doc.folio(MIN_TEXT)


def _contents_page(doc, plan):
    x0, y0, x1, y1 = doc.live()
    doc.role("contents")
    y = _header(doc, "Contents")
    for label, page in plan:
        y -= 28
        doc.text(x0, y, label, MIN_TEXT, "serif")
        doc.text(x1, y, str(page), MIN_TEXT, "serif", align="right")
        _fit(label + "    " + str(page), "serif", MIN_TEXT, x1 - x0)
    doc.folio(MIN_TEXT)


def _short_pages(doc, ctx, heb_serif):
    words = [ctx.word(s) for s in ctx.short]
    per = (len(words) + 1) // 2
    for part in range(2):
        doc.role("short-words")
        x0, y0, x1, y1 = doc.live()
        if part == 0:
            y = _header(doc, "Short words", "The %d most frequent two-letter words" % len(words),
                        size=20)
        else:
            y = _header(doc, "Short words (continued)", size=20)
        pitch = (y - (y0 + 26)) / per
        for i, w in enumerate(words[part * per:(part + 1) * per]):
            by = y - pitch * (i + 0.8)
            doc.heb(heb_serif, x0 + 44, by, w["pointed"], 18, align="right", role="list")
            doc.text(x0 + 52, by, w["translit"], MIN_TEXT, "sans-bold", role="list")
            doc.text(x0 + 118, by, w["gloss"], MIN_TEXT, "sans", role="list")
            doc.text(x1, by, _count(w["count"]), MIN_TEXT, "sans", align="right", role="list")
            _fit(w["gloss"], "sans", MIN_TEXT, x1 - x0 - 118 - 66)
        doc.folio(MIN_TEXT)
        if part == 0:
            doc.next_page()


def _list_page(doc, p, heb_serif):
    doc.role("list")
    x0, y0, x1, y1 = doc.live()
    y = _header(doc, "Puzzle %d" % p["number"], p["title"])
    if p.get("note"):
        y -= 20
        _fit(p["note"], "serif-italic", MIN_TEXT, x1 - x0)
        doc.text((x0 + x1) / 2, y, p["note"], MIN_TEXT, "serif-italic", align="center",
                 role="list")
        y -= 14
    rows = len(p["words"])
    pitch = min(42.0, (y - (y0 + 24)) / rows)
    for i, w in enumerate(p["words"]):
        top = y - i * pitch
        b1 = top - 16
        b2 = b1 - 18
        doc.c.setLineWidth(0.8)
        doc.c.rect(x0 + 1, b1 - 1, 10, 10, stroke=1, fill=0)
        tw = doc.text(x0 + 18, b1, w["translit"], MIN_TEXT, "sans-bold", role="list")
        cw = doc.text(x0 + 18 + tw + 10, b1, _count(w["count"]), MIN_TEXT, "sans", role="list",
                      level=0.7)
        hw = doc.heb(heb_serif, x1, b1 - 10, w["pointed"], 24, align="right", role="list")
        doc.text(x0 + 18, b2, w["gloss"], MIN_TEXT, "sans", role="list")
        gw = pdfdoc.string_width(w["gloss"], "sans", MIN_TEXT)
        if 18 + max(tw + 10 + cw, gw) + 14 + hw > x1 - x0:
            raise BuildError("row too wide: %s / %s" % (w["translit"], w["gloss"]))
    doc.folio(MIN_TEXT)


def _grid_page(doc, p, heb_grid):
    doc.role("grid")
    x0, y0, x1, y1 = doc.live()
    y = _header(doc, "Puzzle %d" % p["number"], DIRECTION_TEXT[p["band"]])
    size = p["size"]
    cell = (x1 - x0 - 16) / size      # the frame's stroke stays inside the live area
    letter = 22 if size == 11 else 20.5
    top = y - 6 - max(0, (y - (y0 + 24) - size * cell) / 2 - 12)
    _grid(doc, heb_grid, p["grid"], x0 + 8, top - 6, cell, letter, number=p["number"])
    doc.folio(MIN_TEXT)


def _solution_pages(doc, puzzles, heb_grid):
    pages = []
    for i in range(0, len(puzzles), SOLUTIONS_PER_PAGE):
        doc.role("solutions")
        x0, y0, x1, y1 = doc.live()
        half = (y1 - (y0 + 22)) / SOLUTIONS_PER_PAGE
        for k, p in enumerate(puzzles[i:i + SOLUTIONS_PER_PAGE]):
            top = y1 - k * half
            doc.text((x0 + x1) / 2, top - 16, "Puzzle %d" % p["number"], MIN_TEXT, "serif-bold",
                     align="center", role="solution")
            size = p["size"]
            cell = min((x1 - x0 - 12) / size, (half - 36) / size)
            gx = (x0 + x1) / 2 - size * cell / 2
            _grid(doc, heb_grid, p["grid"], gx, top - 28, cell, MIN_TEXT,
                  highlight=p["placements"], dim=0.55, role="solution-grid", number=p["number"])
            p["solution_page"] = doc.page
        pages.append(doc.page)
        doc.folio(MIN_TEXT)
        doc.next_page()
    return pages


def list_pages(puzzles):
    """{word id: the page its Part 1 list row is printed on} for the reference list's p.
    column (the list page, not the puzzle number)."""
    return {w["id"]: p["list_page"] for p in puzzles if p["part"] == 1 for w in p["words"]}


def _reference_pages(doc, ctx, puzzles, heb_serif):
    where = list_pages(puzzles)
    words = [ctx.word(s) for s in ctx.core]
    pages = []
    for start in range(0, len(words), REFERENCE_ROWS):
        doc.role("reference")
        x0, y0, x1, y1 = doc.live()
        first = start == 0
        y = _header(doc, "The 300 core words" if first else "The 300 core words (continued)",
                    size=18) - REFERENCE_HEADER_DROP
        doc.text(x0 + 30, y, "#", MIN_TEXT, "sans-bold", align="right", role="reference")
        doc.text(x0 + 140, y, "transliteration", MIN_TEXT, "sans-bold", role="reference")
        doc.text(x1 - 34, y, "count", MIN_TEXT, "sans-bold", align="right", role="reference")
        doc.text(x1, y, "p.", MIN_TEXT, "sans-bold", align="right", role="reference")
        y -= 4
        pitch = (y - (y0 + 24)) / REFERENCE_ROWS
        for i, w in enumerate(words[start:start + REFERENCE_ROWS]):
            by = y - pitch * (i + 1) + 4
            doc.text(x0 + 30, by, str(start + i + 1), MIN_TEXT, "sans", align="right",
                     role="reference")
            doc.heb(heb_serif, x0 + 130, by, w["pointed"], 18, align="right", role="reference")
            doc.text(x0 + 140, by, w["translit"], MIN_TEXT, "sans", role="reference")
            doc.text(x1 - 34, by, _count(w["count"]), MIN_TEXT, "sans", align="right",
                     role="reference")
            doc.text(x1, by, str(where[w["id"]]), MIN_TEXT, "sans", align="right",
                     role="reference", extra={"page_of": w["id"]})
            _fit(w["translit"], "sans", MIN_TEXT, (x1 - 34 - 64) - (x0 + 140))
            if heb_serif.width(w["pointed"], 18) > 92:
                raise BuildError("reference Hebrew too wide: %s" % w["translit"])
        pages.append(doc.page)
        doc.folio(MIN_TEXT)
        doc.next_page()
    return pages


def _closing_page(doc, ctx):
    x0, y0, x1, y1 = doc.live()
    doc.role("closing")
    w = x1 - x0
    y = _header(doc, "About the word data")
    paras = [
        "The counts come from the Open Scriptures Hebrew Bible (morphhb), which tags every word "
        "of the Westminster Leningrad Codex with its dictionary entry. This book counted %s "
        "Hebrew words of the 39 books by entry; the 300 core words cover %s of them." % (
            "{:,}".format(ctx.token_total), _share(ctx)),
        "The vowel-pointed forms and the English meanings come from the Strong's Hebrew "
        "dictionary of the Open Scriptures HebrewLexicon. Each meaning uses only words found "
        "in that word's dictionary entry.",
        "A count is for the dictionary entry, so all the forms of a word count together: a "
        "verb's count includes every tense and person, and a noun's count includes its plural.",
        GOD_LINE,
    ]
    _paras(doc, x0, y, w, paras, y0 + 30)
    doc.folio(MIN_TEXT)


def _share(ctx):
    covered = sum(ctx.counts[s] for s in ctx.core)
    return "%.1f%%" % (100.0 * covered / ctx.token_total)


# ------------------------------------------------------------------ build


def page_plan(n_puzzles=44, ref_pages=14):
    sol_first = FIRST_SPREAD + 2 * n_puzzles
    sol_pages = (n_puzzles + SOLUTIONS_PER_PAGE - 1) // SOLUTIONS_PER_PAGE
    ref_first = sol_first + sol_pages
    return [("How to use this book", 3), ("The letters", 5), ("Transliteration", 6),
            ("Short words", 8), ("Part 1: Core words (puzzles 1-24)", FIRST_SPREAD),
            ("Part 2: Themes (puzzles 25-44)", FIRST_SPREAD + 48), ("Solutions", sol_first),
            ("The 300 core words", ref_first), ("About the word data", ref_first + ref_pages)]


def render(ctx, puzzles, out_dir, author, fonts):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "interior.pdf")
    doc = pdfdoc.Doc(path, TRIM[0], TRIM[1], *MARGINS, title=TITLE, author=author)
    serif, sans = fonts["serif-400"], fonts["sans-500"]
    ref_pages = (len(ctx.core) + REFERENCE_ROWS - 1) // REFERENCE_ROWS
    _title_page(doc, author)
    doc.next_page()
    _copyright_page(doc, author, ctx)
    doc.next_page()
    _how_to(doc, ctx)
    doc.next_page()
    _letters_page(doc, sans)
    doc.next_page()
    _translit_page(doc, serif)
    doc.next_page()
    _contents_page(doc, page_plan(len(puzzles), ref_pages))
    doc.next_page()
    _short_pages(doc, ctx, serif)
    doc.next_page()
    if doc.page != FIRST_SPREAD:
        raise BuildError("first spread on page %d, expected %d" % (doc.page, FIRST_SPREAD))
    for p in puzzles:
        p["list_page"] = doc.page
        _list_page(doc, p, serif)
        doc.next_page()
        p["grid_page"] = doc.page
        _grid_page(doc, p, sans)
        doc.next_page()
    _solution_pages(doc, puzzles, sans)
    _reference_pages(doc, ctx, puzzles, serif)
    _closing_page(doc, ctx)
    pages = doc.save(os.path.join(out_dir, "drawlog.json"))
    if pages % 2:
        raise BuildError("odd page count %d" % pages)
    return path, pages


def write_puzzles(ctx, puzzles, out_dir, seed):
    record = {"title": TITLE, "seed": seed, "bands": {k: list(v) for k, v in hebgrid.BANDS.items()},
              "divine_forms": list(hebrew.DIVINE_FORMS), "token_total": ctx.token_total,
              "core": [ctx.word(s) for s in ctx.core], "short": [ctx.word(s) for s in ctx.short],
              "puzzles": puzzles,
              "letter_frequencies": {ch: ctx.letter_freq[ch] for ch in sorted(ctx.letter_freq)}}
    path = os.path.join(out_dir, "puzzles.json")
    with open(path, "w", encoding="utf-8") as out:
        json.dump(record, out, ensure_ascii=False, indent=1)
    return path


def owner_sheet_words(ctx, seed=40):
    """40 words for the owner's check: 12 names of people or places (each labelled as which),
    10 verbs, 8 hard transliterations (every override, then words with a vocal shva, a
    furtive patach, a hataf vowel or a quiescent alef), 10 others that are neither names nor
    verbs; chosen by a fixed seed."""
    import random
    rng = random.Random(seed)
    ids = [s for s in ctx.all_ids]
    names = [s for s in ids if vocab.is_name(ctx.entries[s])]
    verbs = [s for s in ids if "v" in vocab.pos_tags(ctx.entries[s]) and s not in names]
    hard_all = [s for s in ids if s in ctx.overrides]

    def tricky(sid):
        p = ctx.lex.pointed(sid)
        return any(m in p for m in ("ֱ", "ֲ", "ֳ")) or \
            translit.transliterate(p).endswith(("ach", "a'")) or "e" in translit.vowels_of(p)[:1]
    pool = [s for s in ids if s not in hard_all and s not in names and s not in verbs and tricky(s)]
    hard = hard_all + rng.sample(pool, 8 - len(hard_all))
    taken = set(hard)
    pick_names = rng.sample([s for s in names if s not in taken], 12)
    taken |= set(pick_names)
    pick_verbs = rng.sample([s for s in verbs if s not in taken], 10)
    taken |= set(pick_verbs)
    others = rng.sample([s for s in ids if s not in taken and s not in names and
                         s not in verbs], 10)
    return ([(name_kind(ctx.entries[s]), s) for s in pick_names] +
            [("verb", s) for s in pick_verbs] +
            [("hard transliteration", s) for s in hard] + [("other", s) for s in others])


def name_kind(entry):
    """The owner-sheet label from Strong's tag; a bare n-pr (Seir: a mountain and its people)
    says neither, so it is labelled a proper name."""
    if vocab.is_place(entry):
        return "place name"
    return "name of a person" if vocab.is_person(entry) else "proper name"


def owner_sheet(ctx, out_dir, author, fonts):
    path = os.path.join(out_dir, "owner-check-40.pdf")
    doc = pdfdoc.Doc(path, 8.5, 11, 0.6, 0.6, 0.6, 0.6, title="Owner check: 40 words",
                     author=author)
    serif = fonts["serif-400"]
    rows = owner_sheet_words(ctx)
    per = 14
    for start in range(0, len(rows), per):
        x0, y0, x1, y1 = doc.live()
        y = y1 - 20
        doc.text(x0, y, "Owner check: 40 words (page %d of %d)" % (start // per + 1,
                 (len(rows) + per - 1) // per), 16, "sans-bold")
        y -= 20
        doc.text(x0, y, "Tick each row whose vowel points, transliteration and meaning are "
                 "right; write the fix beside any wrong one.", 11, "sans")
        y -= 14
        for i, (kind, sid) in enumerate(rows[start:start + per]):
            w = ctx.word(sid)
            by = y - 44 * (i + 1) + 14
            doc.text(x0, by, "%d." % (start + i + 1), 13, "sans")
            doc.heb(serif, x0 + 130, by - 2, w["pointed"], 28, align="right", role="owner")
            doc.text(x0 + 145, by + 6, w["translit"], 14, "sans-bold")
            doc.text(x0 + 145, by - 10, w["gloss"], 13, "sans")
            doc.text(x0 + 330, by + 6, "H%d, %s" % (sid, kind), 10, "sans")
            doc.text(x0 + 330, by - 10, "occurs %s" % "{:,}".format(w["count"]), 10, "sans")
            doc.c.rect(x1 - 14, by - 4, 12, 12, stroke=1, fill=0)
        if start + per < len(rows):       # no blank page after the last rows
            doc.next_page()
    doc.save(os.path.join(out_dir, "owner-check-log.json"))
    return path, rows


def build(data_dir, out_dir, author, fonts, seed=1, fetch=True):
    ctx = Context(data_dir, fetch=fetch)
    puzzles = make_puzzles(ctx, seed)
    path, pages = render(ctx, puzzles, out_dir, author, fonts)
    write_puzzles(ctx, puzzles, out_dir, seed)
    owner_sheet(ctx, out_dir, author, fonts)
    return ctx, puzzles, path, pages
