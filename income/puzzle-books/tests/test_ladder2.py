"""The Sudoku Ladder, Book 2: grader levels 6-10, Book 1 unchanged, and the book's
own text and listing. All puzzles here were made with public test seeds, never the
seed of a published book."""
import copy
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from test_sudoku import RUNG, independent_solutions  # noqa: E402
from puzzlebooks import books, grader, kdp, layout, metadata, pdf_interior, pdfcheck  # noqa: E402
from puzzlebooks import registry, sudoku  # noqa: E402

# one puzzle per new rung (made with make_puzzle("public-test:rungN:k", N, 20))
RUNG2 = {
    6: "061000000008002307200070064000900058000706000980005000150060003807400500000000780",
    7: "560000007000201600003005000230100000001090400000004013000900500007608000400000092",
    8: "030004000008030040060092005002057180000000000043910700300420070070060500000700090",
    9: "002001000700400820008270109000300901200000004107009000605028400024007008000500600",
    10: "000041600000006039000720140038000010100000008060000570073014000610200000005690000",
}
# for each new technique: a position where the grader uses it, and its first removal
TECHNIQUE = {
    "skyscraper": ("040100059009040000800009640000060005085020190200090000052600001000050300930004080",
                   6, [(47, 6)]),
    "two_string_kite": ("002000090008007006006050108090000200000803000001000030204080600300400700070000900",
                        4, [(25, 4)]),
    "swordfish": ("040100059009040000800009640000060005085020190200090000052600001000050300930004080",
                  2, [(14, 2), (15, 2)]),
    "xyz_wing": ("000603001500890020007051000000420039050000060920016000000180600060075004800304000",
                 7, [(61, 7)]),
    "w_wing": ("002000090008007006006050108090000200000803000001000030204080600300400700070000900",
               9, [(13, 9)]),
    "color_wrap": ("107009800020000070003070004031200009006308700400007630300090500040000090009800306",
                   2, [(4, 2), (8, 2), (25, 2), (43, 2), (47, 2), (59, 2), (72, 2)]),
    "color_trap": ("002000090008007006006050108090000200000803000001000030204080600300400700070000900",
                   4, [(10, 4)]),
    "xy_chain": ("002000090008007006006050108090000200000803000001000030204080600300400700070000900",
                 5, [(1, 5), (15, 5)]),
}
FONTS = layout.fonts_available()


def first_step(givens, technique):
    result = grader.grade(sudoku.from_string(givens), 10)
    return next(s for s in result["steps"] if s["t"] == technique)


class NewTechniques(unittest.TestCase):
    def test_each_finds_its_removal_on_a_stored_position(self):
        for technique, (givens, digit, removed) in TECHNIQUE.items():
            step = first_step(givens, technique)
            self.assertEqual(step["digits"], [digit], technique)
            self.assertEqual(sorted(map(tuple, step["elim"])), removed, technique)
            solution = independent_solutions(sudoku.from_string(givens))
            self.assertEqual(len(solution), 1)
            for cell, d in removed:
                self.assertNotEqual(solution[0][cell], d, technique)

    def test_a_chain_is_drawn_from_real_links(self):
        step = first_step(TECHNIQUE["xy_chain"][0], "xy_chain")
        cells = [c for c, _, _ in step["chain"]]
        self.assertGreaterEqual(len(cells), 4)
        for (a, _, now), (b, before, _) in zip(step["chain"], step["chain"][1:]):
            self.assertIn(b, grader.PEER_SETS[a])
            self.assertEqual(now, before)  # each link passes on one digit
        self.assertEqual(step["chain"][0][1], step["digits"][0])
        self.assertEqual(step["chain"][-1][2], step["digits"][0])

    def test_every_new_step_is_true_across_thirty_puzzles(self):
        seen = set()
        for k in range(30):
            rng = random.Random("public-test:steps:%d" % k)
            solution = sudoku.random_solution(rng)
            givens = sudoku.dig(solution, rng, 10, 17)
            self.assertEqual(sudoku.solve(givens), solution)
            for step in grader.grade(givens, 10)["steps"]:
                if grader.LEVEL[step["t"]] < 6:
                    continue
                seen.add(step["t"])
                for cell, digit in step["elim"]:
                    self.assertNotEqual(solution[cell], digit, step["t"])
        self.assertGreaterEqual(len(seen), 3)

    def test_stored_puzzles_keep_their_new_rung(self):
        for level, text in RUNG2.items():
            grid = sudoku.from_string(text)
            self.assertEqual(grader.grade(grid, 10)["level"], level)
            self.assertTrue(grader.solvable(grid, level))
            self.assertFalse(grader.solvable(grid, level - 1))
            self.assertIsNone(grader.grade(grid))  # the default stops at level 5

    def test_book_one_puzzles_keep_levels_and_steps(self):
        for level, text in RUNG.items():
            grid = sudoku.from_string(text)
            five, ten = grader.grade(grid), grader.grade(grid, 10)
            self.assertEqual(five["level"], level)
            self.assertEqual(ten["level"], level)
            self.assertEqual(five["steps"], ten["steps"])
            self.assertEqual(five["score"], ten["score"])

    def test_levels_six_to_ten_have_names_and_weights(self):
        for t, level in grader.LEVEL.items():
            self.assertIn(t, grader.WEIGHT)
            self.assertIn(t, grader.NAMES)
        self.assertEqual(sorted({grader.LEVEL[t] for t in grader.LEVEL}), list(range(1, 11)))


class LadderTwoText(unittest.TestCase):
    def test_hints_and_moves_name_the_new_techniques(self):
        puzzle = sudoku.make_puzzle("public-test:rung6:26", 6, 20)
        entry = books.ladder_entry(1, 6, puzzle)
        self.assertTrue(entry["solves_with"].startswith("Book 1 moves"))
        self.assertIn("look for a", entry["hint"])
        self.assertIn("on the digit", entry["hint"])
        self.assertEqual(books.solves_with(["naked_single", "skyscraper", "xy_chain"], 10),
                         "Book 1 moves, skyscraper and XY-chain")
        self.assertEqual(books.solves_with(["hidden_single", "swordfish"], 7),
                         "Book 1 moves and swordfish")

    def test_generator_skips_grids_of_other_books(self):
        rung = {"level": 1, "count": 2, "clues": [38, 42]}
        first = books.pick_rung("public-test:avoid", rung, set(), None, batch=16)
        mark = sudoku.fingerprint(sudoku.from_string(first[0]["solution"]))
        again = books.pick_rung("public-test:avoid", rung, {mark}, None, batch=16)
        self.assertNotIn(first[0]["solution"], [p["solution"] for p in again])

    def test_registry_refuses_a_book_one_grid_turned_and_renamed(self):
        grid = sudoku.random_solution(random.Random("public-test:registry"))
        turned = [grid[i] for i in sudoku.SYMMETRIES[5]]
        renamed = [10 - d for d in turned]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "registry.json")
            registry.record(path, "sudoku-ladder", [sudoku.fingerprint(grid)])
            with self.assertRaises(registry.DuplicateError):
                registry.record(path, "sudoku-ladder-2", [sudoku.fingerprint(renamed)])

    def test_book_definition_is_complete(self):
        book = books.load_book("sudoku-ladder-2")
        self.assertEqual([r["level"] for r in book["rungs"]], [6, 7, 8, 9, 10])
        self.assertEqual(sum(len(r["lessons"]) for r in book["rungs"]), 10)
        self.assertEqual(len(book["recap"]), 10)
        for rung in book["rungs"]:
            for lesson in rung["lessons"]:
                self.assertEqual(grader.LEVEL[lesson["technique"]], rung["level"])
        self.assertEqual(metadata.banned_in_book(book), [])


def ladder2_meta():
    book = books.load_book("sudoku-ladder-2")
    data = {"puzzles": [{}] * 100}
    interior = {"pages": 142, "lesson_pages": 10, "gutter_in": 0.625, "min_reader_text_pt": 16}
    cover = {"width_in": 17.5698, "height_in": 11.25, "spine_in": 0.3198}
    return book, metadata.build(book, data, interior, cover, "Test Author")


class LadderTwoListing(unittest.TestCase):
    def test_listing_rules_series_and_money(self):
        book, meta = ladder2_meta()
        self.assertEqual(metadata.problems(meta), [])
        self.assertEqual(meta["series"], {"name": "The Sudoku Ladder", "number": 2})
        text = metadata.to_markdown(meta)
        self.assertIn("- Series: The Sudoku Ladder, number 2", text)
        self.assertIn("The Sudoku Ladder, Book 2.", meta["description"])
        self.assertIn("10 pages of lessons", meta["description"])
        self.assertIn("142 pages", meta["description"])
        self.assertLess(len(meta["title"]) + len(meta["subtitle"]) + 1, 200)
        price = meta["price"]
        self.assertEqual(price["printing_cost_usd"], 3.414)
        self.assertEqual(price["royalty_per_copy_usd"], 3.18)
        self.assertEqual(price["min_list_price_usd"], 6.83)
        # the cover's ladder design was laid out by an AI assistant: the safe answer is yes
        self.assertTrue(meta["ai_disclosure"]["images"].startswith("Yes"))
        self.assertIn("ladder design", meta["ai_disclosure"]["images"])
        self.assertIn("Images: Yes", metadata.to_markdown(meta))

    def test_series_without_its_name_in_the_listing_is_refused(self):
        book, meta = ladder2_meta()
        bad = copy.deepcopy(meta)
        bad["title"] = "The Sudoku Ladder"
        self.assertEqual(metadata.problems(bad), [])  # the description still names it
        bad["description"] = bad["description"].replace("The Sudoku Ladder, Book 2.", "")
        self.assertTrue(any("series" in f for f in metadata.problems(bad)))
        bad = copy.deepcopy(meta)
        bad["series"]["number"] = 0
        self.assertTrue(any("series number" in f for f in metadata.problems(bad)))

    def test_banned_brand_names_are_refused(self):
        book, meta = ladder2_meta()
        for word in ("Picross", "griddlers", "Hanjie", "Nintendo"):
            bad = copy.deepcopy(meta)
            bad["keywords"][-1] = "%s puzzles" % word
            self.assertTrue(any("brand" in f for f in metadata.problems(bad)), word)
        book = copy.deepcopy(book)
        book["back_cover"]["paragraphs"].append("Like Pic-a-Pix.")
        self.assertEqual(metadata.banned_in_book(book), ["pic-a-pix"])


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class LessonPages(unittest.TestCase):
    """Every new technique gets a lesson page that fits, with marks of 15 pt or more."""

    def test_each_technique_draws_a_lesson_page(self):
        book = books.load_book("sudoku-ladder-2")
        rung = dict(book["rungs"][0])
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "lessons.pdf")
            doc = layout.Document(path, 612, 792, layout.book_margins(142, 0.625))
            for technique, (givens, _, _) in TECHNIQUE.items():
                data = {"puzzles": [{"number": 1, "rung": 10, "givens": givens}]}
                example = books.lesson_example(data, 10, technique)
                self.assertIsNotNone(example, technique)
                plan = pdf_interior.diagram_plan(example)
                self.assertGreaterEqual(plan["mark_pt"], 15.0)
                for a, _, b, _, kind in plan.get("links", []):
                    self.assertIn(kind, ("strong", "weak"))
                caption = pdf_interior.explain(example)
                self.assertNotIn("%", caption)
                lesson = {"technique": technique, "title": grader.NAMES[technique].capitalize(),
                          "paragraphs": ["A short lesson."]}
                pdf_interior.lesson_page(doc, rung, lesson, example, (1, 20))
            pages = doc.save()
            self.assertEqual(pages, len(TECHNIQUE))
            self.assertEqual(pdfcheck.problems(path, pages=pages, size=(612, 792)), [])

    def test_page_plan_matches_the_spec(self):
        book = books.load_book("sudoku-ladder-2")
        puzzles = [{"number": n + 1, "rung": 6 + n // 20} for n in range(100)]
        items = pdf_interior.sudoku_items(book, {"puzzles": puzzles}, "paperback")
        kinds = [k for k, _ in items]
        self.assertEqual(len(items), 142)
        self.assertEqual(kinds[:5], ["title", "copyright", "contents", "recap", "works"])
        self.assertEqual(kinds.index("solutions") + 1, 117)
        self.assertEqual(kinds[-1], "notes")
        self.assertEqual(kinds.count("lesson"), 10)
        self.assertEqual(kinds.count("blank"), 0)
        self.assertEqual(kdp.min_gutter(142) + 0.25, 0.625)


class ReviewFixes(unittest.TestCase):
    def test_trap_caption_counts_the_cells(self):
        one = pdf_interior._caption_trap({"digits": [4], "elim": [(10, 4)]}, None, None)
        two = pdf_interior._caption_trap({"digits": [4], "elim": [(10, 4), (20, 4)]}, None, None)
        self.assertIn("mark, which sees a dark cell", one)
        self.assertIn("marks, each of which sees a dark cell", two)

    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_solves_with_line_keeps_clear_of_the_rung_icon(self):
        puzzle = {"number": 84, "rung": 10, "givens": "0" * 81, "hint": "A hint.",
                  "solves_with": ", ".join(["naked single", "hidden single", "pointing pair",
                                            "box line reduction", "naked pair", "x-wing",
                                            "skyscraper", "two-string kite"])}
        with tempfile.TemporaryDirectory() as folder:
            doc = layout.Document(os.path.join(folder, "p.pdf"), 612, 792,
                                  layout.book_margins(142, 0.625))
            page = pdf_interior.sudoku_puzzle_page(doc, puzzle, rungs=10)
            icon = (page.x1 - 18 - 0.6, page.y1 - 34, page.x1 + 0.6, page.y1)
            texts = [m for m in page.marks if m[0].startswith("text")]
            self.assertGreater(len(texts), 3)  # the line wraps
            for what, x0, y0, x1, y1 in texts:
                crosses = x0 < icon[2] and x1 > icon[0] and y0 < icon[3] and y1 > icon[1]
                self.assertFalse(crosses, what)
            doc.save()


if __name__ == "__main__":
    unittest.main()
