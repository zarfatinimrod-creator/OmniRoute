"""The page plan of both books: 112 pages, coloring on right-hand pages with an empty
back, types interleaved, answers at the end, every count consistent."""
import unittest

from helpers import ROOT  # noqa: F401

from abooks import book as bookmod
from abooks import checks, hidden, library, plan

PLANS = {}


def planned(slug):
    if slug not in PLANS:
        PLANS[slug] = plan.make(bookmod.load(slug), "unit-test")
    return PLANS[slug]


class PlanTest(unittest.TestCase):
    def check(self, slug, coloring):
        book = bookmod.load(slug)
        content, pages = planned(slug)
        self.assertEqual(len(pages), 112)
        self.assertEqual([p["number"] for p in pages], list(range(1, 113)))
        self.assertEqual([p["kind"] for p in pages[:4]], ["title", "copyright", "howto",
                                                          "glossary"])
        self.assertEqual(pages[-1]["kind"], "certificate")
        colored = [p for p in pages if p["kind"] == "coloring"]
        self.assertEqual(len(colored), coloring)
        for p in colored:
            self.assertEqual(p["number"] % 2, 1, "coloring on a left-hand page")
            self.assertEqual(pages[p["number"]]["kind"], "coloring_back")
        answers = [p["number"] for p in pages if p["kind"].startswith("answers")]
        self.assertEqual(answers, list(range(answers[0], answers[0] + 15)))
        run, last = 0, None
        for p in pages:                       # never more than 2 of one kind in a row
            run = run + 1 if p["kind"] == last else 1
            last = p["kind"]
            if p["kind"] in ("maze", "wordsearch", "hidden", "dots"):
                self.assertLessEqual(run, 2, p)
        for kind in ("mazes", "wordsearches", "dots", "hidden"):
            levels = [x["level"] for x in content[kind]]
            self.assertEqual(levels, sorted(levels), kind)
        counts = plan.counts(book, content, pages)
        self.assertEqual((counts["mazes"], counts["hidden"], counts["wordsearch"],
                          counts["dots"]), (18, 8, 12, 12))
        self.assertGreaterEqual(counts["dots_min"], 12)
        self.assertLessEqual(counts["dots_max"], 50)
        for p in pages:
            if p["kind"] in ("maze", "wordsearch", "hidden"):
                self.assertTrue(p.get("strip"), p)
            if p["kind"] == "dots":     # its own subject's word, or none
                self.assertEqual(p.get("strip"), content["dots"][p["ref"]].get("strip"), p)
        sp = content["specials"]
        for key in ("match_names", "match_hebrew", "match_baskets", "match_mitzvot"):
            if key in sp:
                self.assertEqual(plan.fixed_points(sp[key]["left"], sp[key]["right"]), [], key)
        self.assertEqual(checks.count_frames(sp), [])
        self.assertEqual(checks.dot_strips(content, pages), [])
        for hp in content["hidden"]:
            # nothing on the page shows a target besides the targets themselves
            self.assertEqual(hidden.problems(library.get, hp, hp["scene_box"], library.kinds),
                             [], hp["number"])
            for it in hp["items"]:
                shown = library.kinds(it["name"]) - ({it["name"]} if it["role"] == "target"
                                                     else set())
                self.assertFalse(shown & set(hp["targets"]), (hp["number"], it["name"]))

    def test_passover(self):
        self.check("passover", 16)
        sp = planned("passover")[0]["specials"]
        self.assertEqual(len(sp["count_hail"]["stones"]), sp["count_hail"]["count"])

    def test_purim(self):
        self.check("purim", 17)
        sp = planned("purim")[0]["specials"]
        self.assertEqual(sp["story_order"]["answer"], list(range(6)))
        self.assertNotEqual(sp["story_order"]["cards"], list(range(6)))

    def test_scene_decor_that_shows_a_target_is_left_out(self):
        # flowers in the vase on a find-the-flowers page; the gift boxes of the party scene
        self.assertTrue(plan.shows_target("vase_flowers", ["afikoman_bag", "flower_small"]))
        self.assertTrue(plan.shows_target("gift_box", ["grogger", "gift_box"]))
        self.assertFalse(plan.shows_target("gift_box", ["grogger", "crown"]))
        self.assertTrue(plan.shows_target("afikoman_bag", ["matzah"], is_target=True))
        self.assertFalse(plan.shows_target("afikoman_bag", ["afikoman_bag", "frog"],
                                           is_target=True))
        # find-the-books pages stood beside a full bookshelf
        self.assertTrue(plan.shows_target("bookshelf", ["afikoman_bag", "book_closed"]))

    def test_dot_strip_names_the_drawing(self):
        # the scepter's page said "king" and the party hat's "costume"; the check compared
        # the page with its own copy of the book file, so it could never fail
        content = {"dots": [{"art": "scepter"}, {"art": "party_hat"}, {"art": "crown"}]}
        pages = [{"kind": "dots", "ref": 0, "number": 38, "strip": "king"},
                 {"kind": "dots", "ref": 1, "number": 79, "strip": "costume"},
                 {"kind": "dots", "ref": 2, "number": 73, "strip": "crown"}]
        faults = checks.dot_strips(content, pages)
        self.assertEqual([f.split(":")[0] for f in faults], ["page 38", "page 79"])
        pages[0]["strip"] = pages[1]["strip"] = None
        self.assertEqual(checks.dot_strips(content, pages), [])
        for spec in bookmod.load("purim")["dots"]:
            self.assertIn(spec["strip"], (None, checks.DOT_WORDS.get(spec["art"])), spec)

    def test_same_seed_same_plan(self):
        import json
        a = json.dumps(planned("purim")[0], default=list)
        b = json.dumps(plan.make(bookmod.load("purim"), "unit-test")[0], default=list)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
