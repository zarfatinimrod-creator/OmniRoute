import unittest

from helpers import all_scripts, script

from puzzle_shorts import timeline as TL
from puzzle_shorts.tts import FakeTTS
from puzzle_shorts import audio


def plan(s, end_card="books"):
    lines = TL.narration(s, end_card)
    durs = [len(FakeTTS().synth(l["say"])) / audio.SR for l in lines]
    return lines, TL.build(s, lines, durs)


class Narration(unittest.TestCase):
    def test_order_and_spoken_forms(self):
        lines = TL.narration(script("001"))
        self.assertEqual([l["section"] for l in lines],
                         ["hook", "question", "question", "answer"] + ["explain"] * 5 + ["end"])
        self.assertEqual(lines[1]["say"], "three, five, nine, seventeen, thirty-three.")
        self.assertEqual(lines[1]["cue"], "terms")
        self.assertEqual(lines[3]["say"], "The answer is sixty-five.")
        self.assertEqual(lines[-1]["say"], "More puzzles on the channel.")
        self.assertEqual(TL.narration(script("001"), "books")[-1]["say"],
                         "Puzzle books: link on our channel page.")

    def test_the_default_end_card_is_the_one_that_may_be_published_today(self):
        self.assertEqual(TL.DEFAULT_END_CARD, "no-books")
        self.assertEqual(TL.narration(script("001")), TL.narration(script("001"), "no-books"))

    def test_no_end_card_promises_an_upload_schedule(self):
        for name, card in TL.END_CARDS.items():
            for text in [card["say"]] + card["lines"]:
                self.assertNotRegex(text.lower(), r"every ?day|daily|tomorrow|each day|weekly",
                                    f"{name}: {text}")

    def test_no_books_end_card_never_mentions_books(self):
        lines = TL.narration(script("001"), "no-books")
        self.assertNotIn("book", lines[-1]["say"].lower())
        with self.assertRaises(TL.TimelineError):
            TL.narration(script("001"), "merch")


class Timeline(unittest.TestCase):
    def test_phases_are_in_order_and_touch(self):
        for s in all_scripts():
            with self.subTest(s["id"]):
                _, tl = plan(s)
                ph = tl["phases"]
                self.assertEqual(ph["hook"]["t0"], 0.0)
                self.assertAlmostEqual(ph["hook"]["t1"], ph["question"]["t0"])
                self.assertAlmostEqual(ph["question"]["t1"], ph["countdown"]["t0"])
                self.assertAlmostEqual(ph["countdown"]["t1"], ph["reveal"]["t0"])
                self.assertAlmostEqual(ph["reveal"]["t1"], ph["end"]["t0"])
                self.assertAlmostEqual(ph["end"]["t1"], tl["duration"], places=3)
                self.assertAlmostEqual(ph["countdown"]["t1"] - ph["countdown"]["t0"],
                                       s["countdown_s"], places=3)
                self.assertTrue(20.0 <= tl["duration"] <= 45.0)
                self.assertEqual(tl["frames"], round(tl["duration"] * 30))
                end = ph["end"]["t1"] - ph["end"]["t0"]
                self.assertTrue(2.5 - 0.02 <= end <= 3.5 + 0.02, end)

    def test_nobody_speaks_during_the_countdown(self):
        for s in all_scripts():
            _, tl = plan(s)
            cd = tl["phases"]["countdown"]
            for line in tl["lines"]:
                self.assertFalse(line["t0"] < cd["t1"] and line["t1"] > cd["t0"], line["text"])

    def test_gap_between_lines(self):
        _, tl = plan(script("001"))
        question = [l for l in tl["lines"] if l["section"] in ("hook", "question")]
        for a, b in zip(question, question[1:]):
            self.assertAlmostEqual(b["t0"] - a["t1"], TL.GAP, places=3)
            self.assertTrue(0.15 <= b["t0"] - a["t1"] <= 0.25)

    def test_words_cover_their_line(self):
        _, tl = plan(script("002"))
        for line in tl["lines"]:
            self.assertAlmostEqual(line["words"][0]["t0"], line["t0"], places=3)
            self.assertAlmostEqual(line["words"][-1]["t1"], line["t1"], places=3)
            self.assertEqual([w["text"] for w in line["words"]], line["text"].split())

    def test_captions_never_overlap_and_skip_the_end_card(self):
        for s in all_scripts():
            _, tl = plan(s)
            chunks = [c for l in tl["lines"] for c in l["chunks"]]
            for a, b in zip(chunks, chunks[1:]):
                self.assertLessEqual(a["t1"], b["t0"] + 0.041)
            self.assertEqual(tl["lines"][-1]["chunks"], [])
            cd = tl["phases"]["countdown"]
            for c in chunks:   # the countdown owns the caption area
                self.assertFalse(c["t0"] < cd["t1"] - 0.05 and c["t1"] > cd["t0"] + 0.5)

    def test_first_caption_is_up_in_frame_zero(self):
        for s in all_scripts():
            _, tl = plan(s)
            first = tl["lines"][0]["chunks"][0]
            self.assertEqual(first["t0"], 0.0)       # frame 0 is the feed and thumbnail frame
            self.assertGreater(tl["lines"][0]["t0"], 0.0)   # the voice still starts a moment later

    def test_ticks_once_a_second_and_never_under_the_voice(self):
        _, tl = plan(script("004"))
        cd = tl["phases"]["countdown"]
        ticks = [e["t"] for e in tl["sfx"] if e["name"].startswith("tick")]
        self.assertEqual(len(ticks), cd["seconds"])
        for k, t in enumerate(ticks):
            self.assertAlmostEqual(t, cd["t0"] + k, places=3)
            for line in tl["lines"]:
                self.assertFalse(line["t0"] <= t <= line["t1"])
        chimes = [e["t"] for e in tl["sfx"] if e["name"] == "chime"]
        self.assertEqual(chimes, [cd["t1"]])

    def test_steps_and_cues(self):
        _, tl = plan(script("001"))
        self.assertEqual(sorted(tl["steps"]), ["1", "2", "3", "4"])
        times = [tl["steps"][k] for k in "1234"]
        self.assertEqual(times, sorted(times))
        self.assertGreater(times[0], tl["phases"]["reveal"]["t0"])
        self.assertEqual(len(tl["cues"]["terms"]["words"]), 5)
        self.assertLess(tl["cues"]["terms"]["t1"], tl["phases"]["countdown"]["t0"])

    def test_length_limits(self):
        s = script("001")
        lines = TL.narration(s)
        with self.assertRaisesRegex(TL.TimelineError, "limits"):
            TL.build(s, lines, [6.0] * (len(lines) - 1) + [2.0])   # far too long
        with self.assertRaisesRegex(TL.TimelineError, "limits"):
            TL.build(s, lines, [0.3] * len(lines))                 # too short
        with self.assertRaisesRegex(TL.TimelineError, "end card"):
            TL.build(s, lines, [1.0] * (len(lines) - 1) + [5.0])   # end line too long
        with self.assertRaises(TL.TimelineError):
            TL.build(s, lines, [1.0])                       # wrong number of clips

    def test_same_input_same_timeline(self):
        self.assertEqual(plan(script("003"))[1], plan(script("003"))[1])


if __name__ == "__main__":
    unittest.main()
