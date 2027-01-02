import unittest

import helpers  # noqa: F401  (puts the package on the path)

from puzzle_shorts import captions as C


class SpokenForm(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(C.number_words(0), "zero")
        self.assertEqual(C.number_words(17), "seventeen")
        self.assertEqual(C.number_words(33), "thirty-three")
        self.assertEqual(C.number_words(40), "forty")
        self.assertEqual(C.number_words(105), "one hundred five")
        self.assertEqual(C.number_words(1200), "one thousand two hundred")
        self.assertEqual(C.number_words(-4), "minus four")

    def test_pieces_keep_their_punctuation(self):
        self.assertEqual(C.spoken_form("17,"), "seventeen,")
        self.assertEqual(C.spoken_form("="), "equals")
        self.assertEqual(C.spoken_form("+"), "plus")
        self.assertEqual(C.spoken_form("3:"), "three:")
        self.assertEqual(C.spoken_form("rule."), "rule.")

    def test_say_text(self):
        self.assertEqual(C.say_text("8 + 2 = 6 is not true."),
                         "eight plus two equals six is not true.")
        self.assertEqual(C.say_text("3, 5, 9, 17, 33."),
                         "three, five, nine, seventeen, thirty-three.")


class WordTiming(unittest.TestCase):
    def test_words_fill_the_phrase_in_order(self):
        words = "So the next jump is 32.".split()
        times = C.time_words(words, 10.0, 11.8)
        self.assertEqual(len(times), len(words))
        self.assertAlmostEqual(times[0][0], 10.0)
        self.assertAlmostEqual(times[-1][1], 11.8)
        for (a0, a1), (b0, b1) in zip(times, times[1:]):
            self.assertAlmostEqual(a1, b0)
            self.assertLess(a0, a1)

    def test_longer_spoken_word_gets_more_time(self):
        times = C.time_words(["3,", "17,"], 0.0, 2.0)   # "three," against "seventeen,"
        self.assertLess(times[0][1] - times[0][0], times[1][1] - times[1][0])

    def test_minimum_word_length(self):
        words = ["a", "extraordinarily", "I"]
        times = C.time_words(words, 0.0, 1.0)
        for a, b in times:
            self.assertGreaterEqual(b - a, C.MIN_WORD_S - 1e-9)
        self.assertAlmostEqual(times[-1][1], 1.0)

    def test_phrase_too_short_for_the_minimum_is_split_evenly(self):
        times = C.time_words(["one", "two", "three", "four"], 0.0, 0.2)
        self.assertTrue(all(abs((b - a) - 0.05) < 1e-9 for a, b in times))

    def test_empty(self):
        self.assertEqual(C.time_words([], 0.0, 1.0), [])


class Wrapping(unittest.TestCase):
    def lines(self, text):
        words = text.split()
        return [[" ".join(words[i] for i in ln) for ln in ch] for ch in C.chunk(words)]

    def test_short_phrase_is_one_line(self):
        self.assertEqual(self.lines("Find the rule."), [["Find the rule."]])

    def test_two_lines_are_balanced(self):
        self.assertEqual(self.lines("Which number does not belong?"),
                         [["Which number", "does not belong?"]])

    def test_break_prefers_punctuation(self):
        self.assertEqual(self.lines("Even 91. That is 7 times 13."),
                         [["Even 91.", "That is 7 times 13."]])
        self.assertEqual(self.lines("57 is 7 times 8, plus 1."),
                         [["57 is 7 times 8,", "plus 1."]])

    def test_no_line_is_wider_than_the_plate(self):
        for text in ("Take the top right match of the 8.", "Honest guards never say: we all lie.",
                     "a very long sentence that needs more than two caption lines to be shown"):
            for ch in self.lines(text):
                self.assertLessEqual(len(ch), 2)
                for ln in ch:
                    self.assertLessEqual(len(ln), C.MAX_LINE_CHARS)

    def test_long_text_becomes_several_chunks_that_keep_every_word(self):
        text = "a very long sentence that needs more than two caption lines to be shown"
        words = text.split()
        chunks = C.chunk(words)
        self.assertGreater(len(chunks), 1)
        self.assertEqual([i for ch in chunks for ln in ch for i in ln], list(range(len(words))))


if __name__ == "__main__":
    unittest.main()
