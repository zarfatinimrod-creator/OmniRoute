"""Puzzle Book Interior Generator: input checks, determinism, independent re-checks of
every puzzle from the dataset rows, layout rules, and charging."""
import asyncio
import json
import os
import re
import subprocess
import tempfile
import unittest
from decimal import Decimal
from unittest import mock

import helpers
from helpers import needs_pdftoppm
from common.fake_actor import FakeActor
from puzzlebooks import kdp, layout
from tools import sample_data as sd

_, core, main = helpers.interior_actor()
from puzzle_book_interior_src import interior  # noqa: E402  (loaded by interior_actor)

PRICES = {"puzzle": 0.01, "expert-sudoku": 0.06}
SMALL = {"title": "Test Book", "author": "Test Author", "year": 2026, "trim": "6x9",
         "seed": "unit-test", "sudoku": {"count": 3, "minLevel": 1, "maxLevel": 3},
         "wordSearches": sd.word_searches(2),
         "nonograms": sd.nonograms(sd.PICTURES[:2] + [sd.AMBIGUOUS_PICTURE])}


# ------------------------------------------------------------------ independent solvers
# Written here on purpose: they share no code with puzzlebooks, so they check it.


def sudoku_count(cells, limit=2):
    """Solutions of an 81-character sudoku (0 = empty), counted up to `limit`."""
    grid = [int(c) for c in cells]

    def ok(i, d):
        r, c = divmod(i, 9)
        for k in range(9):
            if grid[r * 9 + k] == d or grid[k * 9 + c] == d:
                return False
        br, bc = r - r % 3, c - c % 3
        return all(grid[(br + a) * 9 + bc + b] != d for a in range(3) for b in range(3))

    def solve():
        try:
            i = grid.index(0)
        except ValueError:
            return 1
        found = 0
        for d in range(1, 10):
            if ok(i, d):
                grid[i] = d
                found += solve()
                grid[i] = 0
                if found >= limit:
                    break
        return found

    return solve()


def word_hits(grid, word):
    n, hits = len(grid), 0
    for r in range(n):
        for c in range(n):
            for dr, dc in ((0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)):
                rr, cc = r + dr * (len(word) - 1), c + dc * (len(word) - 1)
                if 0 <= rr < n and 0 <= cc < n and all(
                        grid[r + dr * k][c + dc * k] == ch for k, ch in enumerate(word)):
                    hits += 1
    return hits


def runs(line):
    out, n = [], 0
    for ch in list(line) + ["."]:
        if ch == "#":
            n += 1
        elif n:
            out.append(n)
            n = 0
    return out


def line_solve(row_clues, col_clues):
    """Solve a nonogram line by line (every placement of each line); the grid as rows
    of # and ., or None when line logic stops short."""
    n = len(row_clues)
    grid = [[None] * n for _ in range(n)]

    def placements(clue, size):
        if not clue:
            return [[False] * size]
        out = []
        first, rest = clue[0], clue[1:]
        room = size - (sum(rest) + len(rest))
        for start in range(0, room - first + 1):
            head = [False] * start + [True] * first
            if rest:
                for tail in placements(rest, size - len(head) - 1):
                    out.append(head + [False] + tail)
            else:
                out.append(head + [False] * (size - len(head)))
        return out

    lines = [("r", i, placements(c, n)) for i, c in enumerate(row_clues)]
    lines += [("c", i, placements(c, n)) for i, c in enumerate(col_clues)]
    changed = True
    while changed:
        changed = False
        for kind, i, options in lines:
            cells = grid[i] if kind == "r" else [grid[r][i] for r in range(n)]
            fits = [o for o in options if all(k is None or k == v for k, v in zip(cells, o))]
            if not fits:
                return None
            for k in range(n):
                if cells[k] is None and all(o[k] == fits[0][k] for o in fits):
                    if kind == "r":
                        grid[i][k] = fits[0][k]
                    else:
                        grid[k][i] = fits[0][k]
                    changed = True
    if any(v is None for row in grid for v in row):
        return None
    return ["".join("#" if v else "." for v in row) for row in grid]


# ------------------------------------------------------------------ tests


def book(raw=None, jobs=1):
    spec, rejected = core.validate(dict(SMALL, **(raw or {})))
    folder = tempfile.mkdtemp()
    puzzles, rows, output, files = core.make_book(spec, rejected, folder, jobs)
    return folder, rows, output


class SmallBook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actor = helpers.run(main, dict(SMALL), PRICES)
        cls.output = cls.actor.store["OUTPUT"]
        cls.rows = cls.actor.dataset

    def test_same_seed_same_bytes(self):
        again = helpers.run(main, dict(SMALL), PRICES)
        for key in ("interior.pdf", "cover-template.pdf", "cover-template.png", "puzzles.json"):
            self.assertEqual(self.actor.store[key], again.store[key], key)

    def test_another_seed_other_puzzles(self):
        other = helpers.run(main, dict(SMALL, seed="another"), PRICES)
        self.assertNotEqual(self.actor.store["interior.pdf"], other.store["interior.pdf"])

    def test_every_sudoku_has_one_solution(self):
        sudokus = [r for r in self.rows if r["type"] == "sudoku"]
        self.assertEqual(len(sudokus), 3)
        for r in sudokus:
            self.assertEqual(sudoku_count(r["puzzle"]), 1)
            self.assertTrue(all(p in ("0", s) for p, s in zip(r["puzzle"], r["solution"])))
            self.assertEqual(sudoku_count(r["solution"]), 1)
            self.assertEqual(sorted(r["solution"][:9]), list("123456789"))

    def test_sudoku_levels_rise_and_are_named(self):
        levels = [r["level"] for r in self.rows if r["type"] == "sudoku"]
        self.assertEqual(levels, sorted(levels))
        self.assertEqual(levels, [1, 2, 3])
        self.assertTrue(all(r["techniques"] for r in self.rows if r["type"] == "sudoku"))

    def test_every_word_is_found_exactly_once(self):
        searches = [r for r in self.rows if r["type"] == "word-search"]
        self.assertEqual(len(searches), 2)
        for r in searches:
            grid = r["puzzle"]["grid"]
            self.assertEqual(len(grid), 15)
            for word in r["puzzle"]["hidden"]:
                self.assertEqual(word_hits(grid, word), 1, word)
            for place in r["solution"]:
                self.assertIn(place["word"], r["puzzle"]["hidden"])

    def test_every_nonogram_is_unique_by_line_logic(self):
        pictures = [r for r in self.rows if r["type"] == "nonogram"]
        self.assertEqual([r["title"] for r in pictures], ["Fish", "House"])  # easiest first
        for r in pictures:
            rows = r["solution"]
            self.assertEqual(r["puzzle"]["rowClues"], [runs(x) for x in rows])
            self.assertEqual(r["puzzle"]["colClues"],
                             [runs("".join(x[c] for x in rows)) for c in range(len(rows))])
            self.assertEqual(line_solve(r["puzzle"]["rowClues"], r["puzzle"]["colClues"]), rows)

    def test_the_ambiguous_picture_is_rejected_and_not_charged(self):
        rejected = [x for x in self.output["rejected"] if x["type"] == "nonogram"]
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["name"], "Steaming cup")
        rows = sd.AMBIGUOUS_PICTURE[1]
        self.assertIsNone(line_solve([runs(x) for x in rows],
                                     [runs("".join(x[c] for x in rows)) for c in range(10)]))
        self.assertEqual(self.actor.charged("puzzle"), len(self.rows))

    def test_charges_match_the_rows_and_are_recorded(self):
        self.assertEqual(self.actor.charged("puzzle"), 7)
        self.assertEqual(self.actor.charged("expert-sudoku"), 0)
        self.assertEqual(self.output["charged"], {"puzzle": 7, "expert-sudoku": 0})
        self.assertAlmostEqual(self.output["priceUsd"], 0.07)

    def test_files_and_rows_are_saved_before_the_charge(self):
        calls = self.actor.calls
        first_charge = next(i for i, c in enumerate(calls) if c[0] == "charge")
        saved = [c[1] for c in calls[:first_charge] if c[0] == "set_value"]
        self.assertEqual(saved, ["interior.pdf", "puzzles.json", "cover-template.pdf",
                                 "cover-template.png"])
        self.assertIn(("push_data", 7), calls[:first_charge])
        self.assertEqual(calls[-1], ("set_value", "OUTPUT"))

    def test_pages_gutter_and_page_size(self):
        pages = self.output["pages"]
        self.assertGreaterEqual(pages, 24)
        self.assertEqual(pages % 2, 0)
        self.assertEqual(self.output["gutterIn"], kdp.min_gutter(pages))
        boxes = helpers.media_box(self.actor.store["interior.pdf"])
        self.assertEqual(len(boxes), pages)
        self.assertEqual(set(boxes), {(432.0, 648.0)})

    def test_page_numbers_in_rows(self):
        start = self.output["solutionsStartPage"]
        self.assertEqual(start % 2, 1)
        for r in self.rows:
            self.assertLess(r["page"], start)
            self.assertGreaterEqual(r["solutionPage"], start)
        self.assertEqual(sorted(r["number"] for r in self.rows), list(range(1, 8)))
        self.assertEqual(json.loads(self.actor.store["puzzles.json"]), self.rows)

    def test_cover_template_matches_the_page_count(self):
        cover = self.output["cover"]
        self.assertEqual(cover["pagesUsed"], self.output["pages"])
        box = helpers.media_box(self.actor.store["cover-template.pdf"])[0]
        self.assertAlmostEqual(box[0], cover["coverWidthIn"] * 72, delta=0.5)

    def test_pdf_has_the_title_and_a_fixed_date(self):
        pdf = self.actor.store["interior.pdf"]
        self.assertIn(b"Test Book", pdf)
        self.assertIn(b"(D:20000101000000", pdf)  # invariant date: same bytes every run


class InsideMargin(unittest.TestCase):
    """No ink reaches KDP's minimum inside margin: the widest line (the 2.5 pt sudoku
    frame) is measured by geometry, so half of it spills past the safe area."""

    @classmethod
    def setUpClass(cls):
        cls.margins = []
        real = layout.Document.__init__

        def spy(doc, *args, **kwargs):
            real(doc, *args, **kwargs)
            cls.margins.append(doc.margins)

        with mock.patch.object(layout.Document, "__init__", spy):
            cls.folder, cls.rows, cls.output = book()

    def test_margins_clear_the_minimum_by_half_the_widest_line(self):
        pages = self.output["pages"]
        floor = (kdp.min_gutter(pages) + 1.25 / 72) * 72 + 0.6  # + layout's check slack
        self.assertEqual(len(self.margins), 1)
        for number in range(1, pages + 1):
            left, right, _, _ = self.margins[0](number)
            inside = left if number % 2 else right
            self.assertGreaterEqual(inside, floor, number)
        self.assertEqual(self.output["gutterIn"], kdp.min_gutter(pages))

    @needs_pdftoppm
    def test_rendered_ink_stays_off_the_minimum(self):
        from PIL import Image

        pages = self.output["pages"]
        limit = kdp.min_gutter(pages) * 300  # in pixels at 300 dpi
        picked = {}
        for r in self.rows:
            picked.setdefault((r["type"], r["page"] % 2), r["page"])
        pdf = os.path.join(self.folder, "interior.pdf")
        for (kind, odd), page in sorted(picked.items()):
            with self.subTest(kind=kind, page=page):
                base = os.path.join(self.folder, "p%d" % page)
                subprocess.run(["pdftoppm", "-r", "300", "-aa", "no", "-aaVector", "no", "-gray",
                                "-png", "-singlefile", "-f", str(page), "-l", str(page), pdf,
                                base], check=True)
                with Image.open(base + ".png") as image:
                    ink = image.point(lambda v: 255 if v < 128 else 0).getbbox()
                    width = image.size[0]
                self.assertIsNotNone(ink)
                if odd:  # a right-hand page: the binding edge is on the left
                    self.assertGreater(ink[0], limit)
                else:
                    self.assertLess(ink[2], width - limit)


class AnswerPages(unittest.TestCase):
    def test_a_lone_answer_says_puzzle_n(self):
        texts = []
        real = layout.Page.text

        def spy(page, x, y, text, *args, **kwargs):
            texts.append(text)
            return real(page, x, y, text, *args, **kwargs)

        with mock.patch.object(layout.Page, "text", spy):
            folder, rows, output = book({"sudoku": {"count": 1, "minLevel": 1, "maxLevel": 1},
                                         "wordSearches": sd.word_searches(1),
                                         "nonograms": sd.nonograms(sd.PICTURES[:1])})
        self.assertEqual([r["type"] for r in rows], ["sudoku", "word-search", "nonogram"])
        self.assertEqual([t for t in texts if re.search(r"Puzzles (\d+) to \1\b", t)], [])
        for number in (1, 2):  # the sudoku and the word search answer pages
            self.assertGreaterEqual(texts.count("Puzzle %d" % number), 2)  # heading + label
        self.assertGreaterEqual(texts.count("Puzzle 3"), 1)  # the nonogram heading
        self.assertGreaterEqual(texts.count("Solutions"), 3)

    def test_answer_pages_of_many_keep_their_span(self):
        texts = []
        real = layout.Page.text

        def spy(page, x, y, text, *args, **kwargs):
            texts.append(text)
            return real(page, x, y, text, *args, **kwargs)

        with mock.patch.object(layout.Page, "text", spy):
            book()
        self.assertIn("Puzzles 1 to 3", texts)  # the three sudoku of SMALL
        self.assertIn("Puzzles 6 to 7", texts)  # the two usable pictures


class Charging(unittest.TestCase):
    def test_money_shows_the_digits_that_matter(self):
        self.assertEqual(main.money(Decimal("0.1")), "$0.10")
        self.assertEqual(main.money(Decimal("0.09995")), "$0.09995")
        self.assertEqual(main.money(Decimal("1.5")), "$1.50")
        self.assertEqual(main.money(Decimal("0.066")), "$0.066")
        self.assertEqual(main.money(Decimal("inf")), "no limit")

    def test_limit_equal_to_the_price_after_the_start_event(self):
        # the SDK charges apify-actor-start ($0.00005) first, so a maximum charge equal to
        # the book price leaves $0.06995 for a $0.07 book: refused, both amounts shown
        prices = dict(PRICES, **{"apify-actor-start": 0.00005})
        actor = helpers.run(main, dict(SMALL), prices, max_total=0.07)
        message = actor.status[-1]
        self.assertIn("costs up to $0.07 ", message)
        self.assertIn("leaves $0.06995", message)
        self.assertIn("at least $0.001 above", message)
        self.assertEqual(actor.dataset, [])
        self.assertEqual(actor.charged("puzzle"), 0)
        # the README's advice: $0.001 more and the whole book is made and charged
        actor = helpers.run(main, dict(SMALL), prices, max_total=0.071)
        self.assertEqual(actor.charged("puzzle"), 7)
        self.assertEqual(actor.charged("apify-actor-start"), 1)

    def test_spending_limit_too_low_stops_before_work(self):
        actor = helpers.run(main, dict(SMALL), PRICES, max_total=0.05)
        self.assertEqual(actor.charged(), 0)
        self.assertEqual(sorted(actor.store), ["OUTPUT"])
        self.assertEqual(actor.dataset, [])
        message = actor.status[-1]
        self.assertIn("$0.07", message)  # 7 usable puzzles; the ambiguous picture is out
        self.assertIn("$0.05", message)
        self.assertIsNone(actor.failed)

    def test_a_failed_check_fails_the_run_and_charges_nothing(self):
        with mock.patch.object(core, "check", side_effect=core.CheckError("forced")):
            actor = helpers.run(main, dict(SMALL), PRICES)
        self.assertIn("forced", actor.failed)
        self.assertEqual(actor.charged(), 0)
        self.assertNotIn("interior.pdf", actor.store)

    def test_input_error_fails_and_charges_nothing(self):
        actor = helpers.run(main, dict(SMALL, trim="8.25x11"), PRICES)
        self.assertIn("trim", actor.failed)
        self.assertEqual(actor.charged(), 0)

    def test_abort_after_saving_does_not_charge_twice(self):
        actor = FakeActor(dict(SMALL, nonograms=[]), PRICES)
        asyncio.run(main.run(actor, aborting_event="aborting"))
        self.assertEqual(len(actor.listeners["aborting"]), 1)
        asyncio.run(actor.listeners["aborting"][0]())
        self.assertEqual(actor.charged("puzzle"), 5)

    def test_not_pay_per_event_charges_nothing(self):
        actor = helpers.run(main, dict(SMALL, nonograms=[]))
        self.assertEqual(actor.charged(), 0)
        self.assertEqual(actor.store["OUTPUT"]["charged"]["puzzle"], 0)

    def test_expert_counts_and_price(self):
        spec, _ = core.validate(dict(SMALL, sudoku={"count": 8, "minLevel": 5, "maxLevel": 8}))
        self.assertEqual(spec["sudoku"], {5: 2, 6: 2, 7: 2, 8: 2})
        # 4 sudoku of levels 5-6, 2 word searches and 2 usable pictures; 4 expert sudoku
        self.assertEqual(core.requested(spec), (4 + 2 + 2, 4))
        self.assertAlmostEqual(core.price(8, 4), 0.08 + 0.24)
        puzzles = [{"type": "sudoku", "level": lv} for lv in (1, 6, 7, 10)] + [{"type": "nonogram"}]
        self.assertEqual(core.counts(puzzles), (3, 2))


class InputChecks(unittest.TestCase):
    def validate(self, **raw):
        return core.validate(dict(SMALL, **raw))

    def test_book_level_errors(self):
        bad = [dict(title=""), dict(author=None), dict(title="x" * 81), dict(trim="5x8"),
               dict(binding="hardcover", trim="8.5x11"), dict(paper="premium-color"),
               dict(sudoku={"count": 201}), dict(sudoku={"count": 5, "minLevel": 4, "maxLevel": 2}),
               dict(sudoku={"count": 31, "minLevel": 7, "maxLevel": 10}),
               dict(sudoku={}, wordSearches=[], nonograms=[]), dict(seed=5),
               dict(wordSearchDirections="up"), dict(includeHowTo="yes"), dict(year=1800)]
        for raw in bad:
            with self.subTest(raw=raw), self.assertRaises(core.InputError):
                self.validate(**raw)

    def test_nulls_mean_defaults(self):
        spec, _ = self.validate(binding=None, trim=None, paper=None, year=None,
                                wordSearchDirections=None, includeHowTo=None)
        self.assertEqual((spec["binding"], spec["trimName"], spec["paper"], spec["band"],
                          spec["includeHowTo"]), ("paperback", "6x9", "white", 3, True))

    def test_word_and_list_rejections(self):
        lists = [{"title": "Short", "words": ["fog", "apple", "grape", "lemon", "mango", "peach",
                                             "melon", "papaya", "cherry", "rain", "rainbow",
                                             "level", "kiwi fruit", "über"]},
                 {"title": "Too few", "words": ["apple", "grape"]}, "not a list"]
        spec, rejected = self.validate(wordSearches=lists, nonograms=[])
        reasons = {(r.get("word") or r.get("title") or r.get("item")): r["reason"] for r in rejected}
        self.assertIn("3", reasons["fog"])
        self.assertIn("inside RAINBOW", reasons["rain"])
        self.assertIn("backwards", reasons["level"])
        self.assertIn("A to Z", reasons["über"])
        self.assertIn("8 to 24", reasons["Too few"])
        self.assertIn(3, reasons)
        self.assertEqual(len(spec["lists"]), 1)
        self.assertIn("KIWIFRUIT", spec["lists"][0]["hidden"])

    def test_palindromes_allowed_when_words_only_run_forwards(self):
        words = ["level", "apple", "grape", "lemon", "mango", "peach", "melon", "papaya"]
        spec, rejected = self.validate(wordSearchDirections="forward",
                                       wordSearches=[{"title": "P", "words": words}])
        self.assertEqual([r for r in rejected if r["type"] == "word"], [])

    def test_picture_rejections(self):
        mirrored = ("Fish again", [row[::-1] for row in sd.PICTURES[1][1]])
        pictures = sd.nonograms([sd.PICTURES[0], mirrored, sd.PICTURES[1], sd.AMBIGUOUS_PICTURE,
                                 ("Not square", ["##", "#."]), ("Empty", ["." * 10] * 10)])
        spec, rejected = self.validate(nonograms=pictures)
        self.assertEqual([p["name"] for p in spec["pictures"]], ["House", "Fish again"])
        reasons = {r["name"]: r["reason"] for r in rejected}
        self.assertIn("repeats", reasons["Fish"])
        self.assertIn("one line at a time", reasons["Steaming cup"])
        self.assertIn("square", reasons["Not square"])
        self.assertIn("empty", reasons["Empty"])

    def test_clue_ranges_follow_the_ladder_books(self):
        for name in ("sudoku-ladder.json", "sudoku-ladder-2.json"):
            path = os.path.join(helpers.INCOME, "puzzle-books", "books", name)
            with open(path, encoding="utf-8") as handle:
                for rung in json.load(handle)["rungs"]:
                    self.assertEqual(core.CLUES[rung["level"]], tuple(rung["clues"]), name)


class Layout(unittest.TestCase):
    def test_hardcover_reaches_76_pages(self):
        spec, _ = core.validate(dict(SMALL, binding="hardcover"))
        fake = [{"type": "sudoku", "number": 1}]
        self.assertEqual(len(interior.plan(spec, fake)), kdp.HC_MIN_PAGES)

    def test_solutions_start_on_a_right_hand_page(self):
        spec, _ = core.validate(dict(SMALL))
        for n in range(1, 12):
            items = interior.plan(spec, [{"type": "sudoku", "number": k} for k in range(n)])
            first = next(i for i, (k, _) in enumerate(items) if k == "solutions")
            self.assertEqual(first % 2, 0, n)  # index 0-based: page first + 1 is odd

    def test_no_lone_answer_page(self):
        for n in range(1, 30):
            pages = interior.chunks(list(range(n)), 6)
            self.assertEqual(sum(map(len, pages)), n)
            if n > 6:
                self.assertGreater(len(pages[-1]), 1, n)

    def test_word_search_answers_per_page(self):
        self.assertEqual(interior.per_page("word-search", (6, 9)), 4)
        self.assertEqual(interior.per_page("word-search", (8.5, 11)), 6)

    def test_big_book_on_letter_paper(self):
        folder, rows, output = book({"trim": "8.5x11", "paper": "cream",
                                     "sudoku": {"count": 2, "minLevel": 1, "maxLevel": 2},
                                     "wordSearches": sd.word_searches(7),
                                     "nonograms": sd.nonograms(sd.PICTURES[5:])})
        with open(os.path.join(folder, "interior.pdf"), "rb") as handle:
            self.assertEqual(set(helpers.media_box(handle.read())), {(612.0, 792.0)})
        self.assertEqual(output["counts"]["wordSearch"], 7)
        self.assertEqual(output["counts"]["nonogram"], 1)
        self.assertEqual(output["cover"]["paper"], "cream")

    def test_check_catches_a_broken_puzzle(self):
        spec, rejected = core.validate(dict(SMALL, nonograms=[]))
        puzzles = core.generate(spec, rejected)
        puzzles[0] = dict(puzzles[0], givens="0" * 81)
        with self.assertRaises(core.CheckError):
            core.check(puzzles)
        puzzles = core.generate(spec, rejected)
        puzzles[3] = dict(puzzles[3], hidden=puzzles[3]["hidden"] + ["ZZZZ"])
        with self.assertRaises(core.CheckError):
            core.check(puzzles)


if __name__ == "__main__":
    unittest.main()
