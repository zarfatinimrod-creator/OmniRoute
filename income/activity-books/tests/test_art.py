"""The art library: objects, animals and places only; every drawing a book names exists."""
import unittest

from helpers import ROOT  # noqa: F401

from abooks import book as bookmod
from abooks import checks, library


def art_names(book):
    names = set()
    for m in book["maze_kinds"].values():
        names.update([m["start"], m["finish"]])
    names.update(d["art"] for d in book["dots"])
    names.update(c["art"] for c in book["coloring"])
    names.update(book["cover_art"])
    h = book["hidden"]
    names.update([h["main"]] + h["others"] + h["decoys"])
    names.update(book.get("plague_art", {}).values())
    names.update(book.get("seder_card_art", {}).values())
    names.update(book.get("word_icons", {}).values())
    return names


class ArtTest(unittest.TestCase):
    def test_every_drawing_builds(self):
        self.assertGreater(len(library.NAMES), 80)
        for name in library.NAMES:
            d = library.get(name)
            self.assertTrue(len(d) > 0, name)
            for part in d:
                self.assertTrue(part.geom.is_valid or part.is_line, name)

    def test_no_person_face_or_villain(self):
        for name in library.NAMES:
            tokens = set(name.lower().split("_"))
            self.assertFalse(tokens & checks.FORBIDDEN_SUBJECTS, name)

    def test_books_name_existing_drawings(self):
        for slug in bookmod.SLUGS:
            book = bookmod.load(slug)
            missing = sorted(n for n in art_names(book) if n not in library.REGISTRY)
            self.assertEqual(missing, [], slug)

    def test_tenth_plague_has_no_drawing(self):
        book = bookmod.load("passover")
        plagues = [p["english"] for p in book["hebrew"]["ten_plagues_in_order"]]
        self.assertEqual(len(plagues), 10)
        self.assertNotIn(plagues[9], book["plague_art"])
        self.assertEqual(sorted(book["plague_art"]), sorted(plagues[:9]))


if __name__ == "__main__":
    unittest.main()
