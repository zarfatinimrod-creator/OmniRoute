"""Book 2 data: the 27 letter rows, picture words, review groups and dot pictures."""
import unittest

import support  # noqa: F401
from hebbooks import book2, hebrew, pictures


class LetterTableTests(unittest.TestCase):
    def setUp(self):
        self.letters = book2.load_letters()

    def test_rows_pass_the_picture_word_checks(self):
        self.assertEqual(book2.letter_problems(self.letters), [])
        self.assertEqual("".join(x["letter"] for x in self.letters),
                         hebrew.LETTERS + hebrew.FINALS)

    def test_checks_catch_a_wrong_word(self):
        rows = [dict(x) for x in self.letters]
        rows[1]["word"] = rows[2]["word"]          # Bet given Gimel's word
        faults = book2.letter_problems(rows)
        self.assertTrue(any("does not start with it" in f for f in faults), faults)

    def test_dagesh_and_shin_dot_required(self):
        rows = [dict(x) for x in self.letters]
        rows[1]["word"] = "בַיִת"                   # no dagesh
        self.assertTrue(any("dagesh" in f for f in book2.letter_problems(rows)))

    def test_every_picture_word_has_a_drawing(self):
        for x in self.letters:
            self.assertIn(x["english"], pictures.PICTURES, x["name"])

    def test_review_groups_cover_the_22_letters(self):
        stops = sorted(book2.REVIEW_AFTER, key=hebrew.LETTERS.index)
        self.assertEqual(stops[-1], "ת")
        self.assertEqual([book2.REVIEW_AFTER[s] for s in stops], [1, 2, 3, 4])

    def test_word_search_letters(self):
        self.assertEqual(len(book2.SEARCH_WORDS), 16)
        self.assertEqual(len(set(book2.SEARCH_WORDS)), 16)
        self.assertLessEqual(set(book2.SEARCH_WORDS), {x["letter"] for x in self.letters})


class DotPictureTests(unittest.TestCase):
    def test_outlines_are_simple_and_dots_follow_them(self):
        for i, (name, poly, corners, extras) in enumerate(pictures.DOT_PICTURES):
            pts = pictures.dot_points(i)
            self.assertEqual(len(pts), 22, name)
            self.assertTrue(pictures.simple_polygon(pts), name)
            for c in corners:
                self.assertTrue(any(abs(c[0] - p[0]) < 1e-6 and abs(c[1] - p[1]) < 1e-6
                                    for p in pts), (name, c))

    def test_dots_are_far_enough_apart_on_the_page(self):
        size = 471.0                          # the dot box on a 8.5 x 11 page, in points
        for i, (name, _, _, _) in enumerate(pictures.DOT_PICTURES):
            pts = [(x * size / 100, y * size / 100) for x, y in pictures.dot_points(i)]
            gap = min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
                      for k, a in enumerate(pts) for b in pts[k + 1:])
            self.assertGreaterEqual(gap, book2.MIN_DOT_GAP, name)

    def test_house_is_mirror_symmetric(self):
        pts = {(round(x, 6), round(y, 6)) for x, y in pictures.HOUSE_DOTS}
        self.assertEqual(len(pts), 22)
        self.assertEqual({(round(100 - x, 6), y) for x, y in pts}, pts)
        self.assertIn((6, 54), pts)            # both eaves stick out past the walls
        self.assertIn((94, 54), pts)

    def test_crowding_rule(self):
        far = [(0, 0), (40, 0), (80, 0)]
        labels = [(0, 20), (40, 20), (80, 20)]
        self.assertEqual(book2.dot_crowding(far, labels), "")
        self.assertIn("dots", book2.dot_crowding([(0, 0), (10, 0), (80, 0)], labels))
        self.assertIn("labels", book2.dot_crowding(far, [(0, 20), (5, 20), (80, 20)]))
        self.assertIn("sits on dot", book2.dot_crowding(far, [(38, 4), (40, 20), (80, 20)]))

    def test_simple_polygon_detects_a_crossing(self):
        self.assertTrue(pictures.simple_polygon([(0, 0), (10, 0), (10, 10), (0, 10)]))
        self.assertFalse(pictures.simple_polygon([(0, 0), (10, 10), (10, 0), (0, 10)]))


if __name__ == "__main__":
    unittest.main()
