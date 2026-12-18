import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import books, kdp, metadata

COVER = {"width_in": 17.6193, "height_in": 11.25, "spine_in": 0.3693}


def sudoku_meta():
    book = books.load_book("sudoku-ladder")
    data = {"puzzles": [{}] * 120}
    interior = {"pages": 164, "lesson_pages": 8, "gutter_in": 0.75, "min_reader_text_pt": 16}
    return book, metadata.build(book, data, interior, COVER, "Test Author")


def birds_meta():
    book = books.load_book("birdwatcher")
    data = {
        "puzzles": [{}] * 90,
        "habitats": [{}] * 8,
        "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415},
    }
    interior = {"pages": 120, "gutter_in": 0.625, "min_reader_text_pt": 16}
    cover = {"width_in": 12.5202, "height_in": 9.25, "spine_in": 0.2702}
    return book, metadata.build(book, data, interior, cover, "Test Author")


class Rules(unittest.TestCase):
    def check(self, meta):
        self.assertEqual(metadata.problems(meta), [])
        self.assertLess(len(meta["title"]) + len(meta["subtitle"]) + 1, 200)
        self.assertLessEqual(len(meta["description"]), 4000)
        low = meta["description"].lower()
        for word in ("http", "@", "bestsell", "free", "review"):
            self.assertNotIn(word, low)
        self.assertEqual(len(meta["keywords"]), 7)
        self.assertTrue(all(len(k) <= 50 for k in meta["keywords"]))
        self.assertTrue(2 <= len(meta["categories"]) <= 3)
        self.assertNotIn("{", meta["description"])

    def test_sudoku_listing(self):
        book, meta = sudoku_meta()
        self.check(meta)
        self.assertEqual(meta["counts"]["puzzles"], 120)
        self.assertIn("120 puzzles", meta["description"])
        self.assertIn("8 pages of lessons", meta["description"])
        self.assertIn("164 pages", meta["description"])
        self.assertTrue(meta["subtitle"].startswith("120 "))
        self.assertEqual(meta["counts"]["rungs"] * meta["counts"]["puzzles_per_rung"], 120)

    def test_bird_listing(self):
        book, meta = birds_meta()
        self.check(meta)
        self.assertIn("90 puzzles hide 1,020 bird names", meta["description"])
        self.assertIn("415 different birds", meta["description"])
        self.assertIn("120 pages", meta["description"])
        self.assertTrue(meta["subtitle"].startswith("90 "))

    def test_bird_listing_says_the_puzzles_are_easy(self):
        # long names fill whole lines of the grid: the listing must not promise a hard book
        book, meta = birds_meta()
        self.assertIn("the last 30 add backwards words. Bird names are long, so most puzzles "
                      "are relaxing rather than hard; the last 30 are the real test.",
                      meta["description"])
        for word in ("challeng", "difficult", "expert", "tough"):
            self.assertNotIn(word, meta["description"].lower())

    def test_money_comes_from_the_formulas(self):
        book, meta = sudoku_meta()
        price = meta["price"]
        self.assertEqual(price["list_price_usd"], book["price_usd"])
        self.assertEqual(price["royalty_per_copy_usd"], round(kdp.royalty(10.99, 164, 8.5, 11), 2))
        self.assertEqual(price["royalty_per_copy_usd"], 2.81)
        self.assertEqual(price["royalty_after_10pct_withholding_usd"], 2.53)
        self.assertEqual(price["min_list_price_usd"], 7.58)
        book, meta = birds_meta()
        self.assertEqual(meta["price"]["royalty_per_copy_usd"], 3.55)
        self.assertEqual(meta["price"]["royalty_after_10pct_withholding_usd"], 3.20)
        self.assertEqual(meta["price"]["printing_cost_usd"], 2.44)

    def test_print_settings(self):
        book, meta = sudoku_meta()
        self.assertEqual(meta["print"]["pages"], 164)
        self.assertEqual(meta["print"]["bleed"], "No bleed")
        self.assertTrue(meta["print"]["low_content"].startswith("No"))
        self.assertEqual(meta["print"]["large_print"], "Yes")
        self.assertEqual(meta["print"]["isbn"], "Get a free KDP ISBN")

    def test_ai_answer_is_yes_for_text_and_images(self):
        # fix round 2: both covers were laid out by an AI assistant as drawing code, as
        # Book 2's was, so both books answer Images Yes with the same kind of note
        for book, meta in (birds_meta(), sudoku_meta()):
            self.assertTrue(meta["ai_disclosure"]["text"].startswith("Yes. AI-generated: "))
            self.assertEqual(meta["ai_disclosure"]["images"], book["ai_images"])
            self.assertTrue(meta["ai_disclosure"]["images"].startswith(
                "Yes. AI-generated: the cover's "))
            self.assertIn("pictures qualify", meta["ai_disclosure"]["why"])
            self.assertTrue(meta["ai_disclosure"]["translations"].startswith("No"))
        ladder2 = books.load_book("sudoku-ladder-2")
        self.assertEqual(books.load_book("sudoku-ladder")["ai_images"], ladder2["ai_images"])

    def test_the_sudoku_books_form_one_ordered_series_and_the_birds_stand_alone(self):
        book, meta = sudoku_meta()
        self.assertEqual(meta["series"], {"name": "The Sudoku Ladder", "number": 1})
        self.assertTrue(meta["description"].endswith("\n\nThe Sudoku Ladder, Book 1."))
        self.assertEqual(metadata.problems(meta), [])
        self.assertIn("- Series: The Sudoku Ladder, number 1", metadata.to_markdown(meta))
        book, meta = birds_meta()
        self.assertNotIn("series", meta)
        self.assertNotIn("Series", meta["description"])
        self.assertIn("- Series, edition: leave empty", metadata.to_markdown(meta))
        with open(os.path.join(books.BOOKS_DIR, "series.json"), encoding="utf-8") as handle:
            series = json.load(handle)
        self.assertTrue(series["ordered"])
        for entry in series["books"]:
            self.assertEqual(books.load_book(entry["slug"])["series"],
                             {"name": series["name"], "number": entry["number"]})
        for slug in series["standalone"]:
            self.assertNotIn("series", books.load_book(slug))

    def test_ai_answer_names_only_the_text_each_book_holds(self):
        book, meta = sudoku_meta()
        text = meta["ai_disclosure"]["text"]
        self.assertIn("the 8 lesson pages", text)
        self.assertTrue(text.endswith(" were drafted with an AI assistant and then edited."))
        for absent in ("word list", "bird", "About the names", "{"):
            self.assertNotIn(absent, text)
        book, meta = birds_meta()
        text = meta["ai_disclosure"]["text"]
        self.assertIn("'About the names' page", text)
        self.assertIn("habitat grouping of the bird list", text)
        # the bird book has no lessons, and the habitat blurbs of the word file are not printed
        for absent in ("lesson", "blurb", "{"):
            self.assertNotIn(absent, text)
        self.assertIn("Text: " + text, metadata.to_markdown(meta))

    def test_ai_explanation_names_the_code_that_makes_the_puzzles(self):
        book, meta = birds_meta()
        why = meta["ai_disclosure"]["why"]
        self.assertIn("(a word-placement search and fairness checks)", why)
        self.assertNotIn("grader", why)   # only the sudoku book has a grader
        self.assertNotIn("{", why)
        self.assertIn(why, metadata.to_markdown(meta))
        book, meta = sudoku_meta()
        self.assertIn("(a search and a rule-based grader)", meta["ai_disclosure"]["why"])

    def test_a_book_must_say_which_text_was_ai_drafted(self):
        book = books.load_book("birdwatcher")
        del book["ai_text_parts"]
        data = {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}}
        interior = {"pages": 120, "gutter_in": 0.625, "min_reader_text_pt": 16}
        with self.assertRaises(KeyError):
            metadata.build(book, data, interior, COVER, "Test Author")

    def test_large_print_is_not_claimed_when_the_rule_fails(self):
        book = books.load_book("birdwatcher")
        data = {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}}
        interior = {"pages": 120, "gutter_in": 0.625, "min_reader_text_pt": 14}
        meta = metadata.build(book, data, interior, COVER, "Test Author")
        self.assertEqual(meta["print"]["large_print"], "No")


class Violations(unittest.TestCase):
    def test_each_rule_is_caught(self):
        book, good = sudoku_meta()
        cases = {
            "free": lambda m: m.update(description=m["description"] + " Free bonus inside."),
            "http": lambda m: m.update(description=m["description"] + " See http://example.com"),
            "keywords": lambda m: m.update(keywords=m["keywords"][:6]),
            "too long": lambda m: m.update(keywords=m["keywords"][:6] + ["x" * 51]),
            "repeated": lambda m: m.update(keywords=m["keywords"][:6] + [m["keywords"][0]]),
            "categories": lambda m: m.update(categories=m["categories"][:1]),
            "count": lambda m: m["counts"].update(puzzles=119),
            "minimum": lambda m: m["price"].update(list_price_usd=5.0),
            "description is": lambda m: m.update(description="120 " + "a" * 4001),
            "title": lambda m: m.update(subtitle="120 " + "s" * 200),
        }
        for expect, damage in cases.items():
            meta = copy.deepcopy(good)
            damage(meta)
            faults = metadata.problems(meta)
            self.assertTrue(any(expect in fault for fault in faults), (expect, faults))

    def test_unfilled_placeholder_is_an_error(self):
        with self.assertRaises(ValueError):
            metadata.fill("{puzzles} puzzles and {mystery}", {"puzzles": 3})


class Markdown(unittest.TestCase):
    def test_paste_sheet_holds_every_value(self):
        book, meta = birds_meta()
        text = metadata.to_markdown(meta)
        self.assertIn(meta["title"], text)
        self.assertIn(meta["subtitle"], text)
        for keyword in meta["keywords"]:
            self.assertIn(keyword, text)
        self.assertIn("9.99 USD", text)
        self.assertIn("| Royalty per copy sold on Amazon.com | 3.55 |", text)
        self.assertIn("0.60 x 9.99 - 2.440 = 3.55", text)
        self.assertIn("Text: Yes", text)
        self.assertIn("Images: Yes. AI-generated: the cover's swallow design", text)

    def test_paste_sheet_says_what_to_do_if_kdp_wants_larger_print(self):
        for slug, (book, meta) in (("birdwatcher", birds_meta()), ("sudoku-ladder", sudoku_meta())):
            self.assertIn("Large-Print", meta["subtitle"])
            text = metadata.to_markdown(meta)
            self.assertIn("- Large print: Yes (tick the box only if KDP shows one)", text)
            self.assertIn("asks for a size larger than 16 pt", text)
            self.assertIn("untick Large print", text)
            self.assertIn('remove "Large-Print" from the subtitle', text)
            self.assertIn("books/%s.json" % slug, text)
            # the advice is only for a book that claims large print
            meta["print"]["large_print"] = "No"
            self.assertNotIn("untick Large print", metadata.to_markdown(meta))


if __name__ == "__main__":
    unittest.main()
