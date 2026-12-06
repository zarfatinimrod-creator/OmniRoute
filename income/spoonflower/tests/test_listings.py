import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import collections as K  # noqa: E402
from sfpatterns import colourways as C  # noqa: E402
from sfpatterns import listings as L  # noqa: E402

PLUM = {h: 0.0 for h in C.hexes("plum dusk")}


def cover(family, shares):
    """shares: {colour name: fraction}"""
    out = {}
    for name, frac in shares.items():
        out[[h for n, _, h in C.FAMILIES[family] if n == name][0]] = frac
    return out


class Text(unittest.TestCase):
    def test_honest_line_length(self):
        self.assertEqual(len(L.HONEST), 86)

    def test_title_example_from_spec(self):
        cv = cover("plum dusk", {"plum black": 0.6, "dusty rose": 0.3, "antique gold": 0.1})
        t = L.make_title("Fern Fronds", "Botanical", "plum dusk", cv)
        self.assertEqual(t, "Fern Fronds - Plum Black and Dusty Rose Botanical")
        self.assertEqual(len(t), 49)
        self.assertEqual(L.title_problems(t), [])

    def test_sparse_inks_are_called_multicolour(self):
        cv = cover("olive butter", {"espresso": 0.76, "forest": 0.049, "olive": 0.048, "butter": 0.047,
                                    "wheat": 0.035, "caramel": 0.031, "apricot": 0.03})
        t = L.make_title("Terrazzo Chips", "Speckle", "olive butter", cv)
        self.assertEqual(t, "Terrazzo Chips - Espresso Multicolour Speckle")
        self.assertEqual(L.colour_word_problems("olive butter", cv, t, []), [])

    def test_long_title_drops_style_words(self):
        cv = cover("rose quartz", {"aubergine black": 0.5, "blush white": 0.4})
        t = L.make_title("A Very Long Motif Title Indeed", "Modern Abstract Speckle Words", "rose quartz", cv)
        self.assertLessEqual(len(t), 75)
        self.assertNotIn("Abstract", t)

    def test_description_example_from_spec(self):
        d = L.make_description("Fern Fronds", "12 x 12")
        self.assertEqual(d, "Fern Fronds in flat colour. 12 x 12 in repeat. " + L.HONEST)
        self.assertEqual(len(d), 133)
        self.assertEqual(L.description_problems(d), [])

    def test_every_collection_fits(self):
        for c in K.COLLECTIONS:
            d = L.make_description(c.motif, c.repeat_in)
            self.assertLessEqual(len(d), 150)
            self.assertEqual(len(c.base_tags), 8)
            self.assertEqual(L.tag_problems(list(c.base_tags)), [])
            self.assertEqual(L.banned_problems(list(c.base_tags) + [c.motif, c.style]), [])
            title_words = set((c.motif + " " + c.style).lower().split())
            for t in c.base_tags:
                self.assertFalse(set(t.split()) & title_words, (c.cid, t))
            for fam in C.FAMILIES:
                # the longest colour names still give a valid title
                names = sorted((n for n, _, _ in C.FAMILIES[fam]), key=len)[-2:]
                cv = cover(fam, {names[0]: 0.6, names[1]: 0.4})
                self.assertEqual(L.title_problems(L.make_title(c.motif, c.style, fam, cv)), [])


class Tags(unittest.TestCase):
    def test_colour_tags_skip_title_words_and_small_colours(self):
        cv = cover("harbour", {"pale blue": 0.5, "slate blue": 0.3, "fog": 0.12, "midnight": 0.06, "brick": 0.02})
        title = L.make_title("Nested Arches", "Retro Geometric", "harbour", cv)
        self.assertEqual(title, "Nested Arches - Pale Blue and Slate Blue Retro Geometric")
        self.assertEqual(L.colour_tags("harbour", cv, title), ["white", "navy"])

    def test_at_most_three_colour_tags(self):
        cv = cover("berry ink", {"chalk": 0.3, "berry": 0.2, "mint": 0.15, "mustard": 0.15, "deep teal": 0.1, "ink blue": 0.1})
        title = L.make_title("X", "Y", "berry ink", cv)
        tags = L.colour_tags("berry ink", cv, title)
        self.assertEqual(tags, ["white", "red", "green"])

    def test_base_tag_naming_a_sparse_colour_is_dropped(self):
        c = K.by_cid("c2")
        sparse = cover("olive butter", {"butter": 0.8, "espresso": 0.16, "forest": 0.03, "olive": 0.01})
        title = L.make_title(c.motif, c.style, "olive butter", sparse)
        tags = L.make_tags(c.base_tags, "olive butter", sparse, title)
        self.assertNotIn("forest", tags)
        self.assertEqual(L.colour_word_problems("olive butter", sparse, title, tags), [])
        rich = cover("olive butter", {"butter": 0.7, "espresso": 0.2, "forest": 0.1})
        self.assertIn("forest", L.make_tags(c.base_tags, "olive butter", rich, title))
        # on another family 'forest' is not a colour word
        other = cover("harbour", {"fog": 0.8, "midnight": 0.2})
        self.assertIn("forest", L.make_tags(c.base_tags, "harbour", other, "t"))

    def test_validators_catch_bad_tags(self):
        self.assertTrue(L.tag_problems([]))
        self.assertTrue(L.tag_problems(["a"] * 2))
        self.assertTrue(L.tag_problems(["x%d" % i for i in range(14)]))
        self.assertTrue(L.tag_problems(["Capital"]))
        self.assertTrue(L.tag_problems(["a" * 21]))
        self.assertTrue(L.tag_problems(["floral fabric"]))
        self.assertTrue(L.tag_problems(["gift wrap"]))
        self.assertEqual(L.tag_problems(["wavy lines", "mid-century", "a1"]), [])

    def test_colour_word_check(self):
        cv = cover("harbour", {"fog": 0.9, "midnight": 0.1})
        self.assertTrue(L.colour_word_problems("harbour", cv, "Arches - Fog and Brick", []))
        self.assertTrue(L.colour_word_problems("harbour", cv, "Arches", ["green"]))
        self.assertEqual(L.colour_word_problems("harbour", cv, "Arches - Fog and Midnight", ["white", "navy"]), [])
        # the 'blue' of a colour name is part of that name
        ink = cover("berry ink", {"ink blue": 0.8, "chalk": 0.2})
        self.assertEqual(L.colour_word_problems("berry ink", ink, "Florets - Ink Blue and Chalk", ["navy"]), [])
        self.assertTrue(L.colour_word_problems("berry ink", ink, "Florets - Ink Blue and Chalk", ["blue"]))


class Validators(unittest.TestCase):
    def test_title(self):
        self.assertTrue(L.title_problems("a" * 76))
        self.assertTrue(L.title_problems("Arches & Co"))
        self.assertTrue(L.title_problems("Arches!"))
        self.assertEqual(L.title_problems("Arches - Fog and \"Brick\" it's"), [])

    def test_description(self):
        self.assertTrue(L.description_problems("Short."))
        self.assertTrue(L.description_problems("x" * 100 + " " + L.HONEST))

    def test_banned_and_private(self):
        self.assertTrue(L.banned_problems(["Hand-drawn florals"]))
        self.assertTrue(L.banned_problems(["a unique print"]))
        self.assertTrue(L.banned_problems(["Truchet tiles"]))
        with mock.patch.dict(os.environ, {"SPOONFLOWER_PRIVATE_WORDS": "Zyxwq, ,qwzyx"}):
            words = L.private_words()
            self.assertEqual(words, ["zyxwq", "qwzyx"])
            p = L.banned_problems(["the zyxwq shop"], words)
            self.assertEqual(p, ["private word present"])

    def test_csv_round_trip(self):
        row = {c: "x" for c in L.CSV_COLUMNS}
        row["tags"] = ["a b", "c-d"]
        back = L.read_csv(L.to_csv([row]))
        self.assertEqual(back[0]["tags"], ["a b", "c-d"])
        self.assertEqual(back[0]["title"], "x")


if __name__ == "__main__":
    unittest.main()
