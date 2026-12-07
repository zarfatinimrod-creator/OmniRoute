import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import collections as K  # noqa: E402
from sfpatterns import plan as P  # noqa: E402


def spec_files():
    app = [c.filename(f) for c, f in K.application_designs()]
    others = [c.filename(f) for c, f in K.designs() if c.filename(f) not in app]
    return app, others


class Plan(unittest.TestCase):
    def test_first_listings_plan_matches_spec(self):
        app, others = spec_files()
        self.assertEqual(len(app), 5)
        self.assertEqual(len(others), 19)
        rows = P.upload_plan(app, others)
        self.assertEqual(P.plan_problems(rows, app + others, app), [])
        self.assertEqual(rows[0], (0, 0, P.UPLOAD_APPLICATION, app))
        self.assertEqual(rows[1], (1, 1, P.SET_FOR_SALE, app))
        self.assertEqual([(w, b, len(f)) for w, b, a, f in rows[2:]], [(1, 1, 10), (1, 2, 9)])
        # the geometric application design goes first; then the other colourways in collection order
        self.assertTrue(app[0].startswith("sf-c6-"))
        self.assertTrue(all(re.match(r"^sf-c[1-5]-", f) for f in rows[2][3]))
        self.assertTrue(all(re.match(r"^sf-c[5-8]-", f) for f in rows[3][3]))

    def test_many_files_spill_into_later_weeks(self):
        app = ["a%d.png" % i for i in range(5)]
        others = ["o%03d.png" % i for i in range(120)]
        rows = P.upload_plan(app, others)
        self.assertEqual(P.plan_problems(rows, app + others, app), [])
        weeks = {}
        for w, b, a, files in rows:
            if a != P.UPLOAD_APPLICATION:
                weeks[w] = weeks.get(w, 0) + len(files)
        self.assertTrue(all(n <= 45 for n in weeks.values()))
        self.assertGreaterEqual(max(weeks), 3)

    def test_problems_are_found(self):
        app, others = spec_files()
        rows = P.upload_plan(app, others)
        bad = rows + [(1, 9, P.UPLOAD_AND_SELL, others[:1])]
        self.assertTrue(P.plan_problems(bad, app + others, app))
        big = [(0, 0, P.UPLOAD_APPLICATION, app)] + [(1, 1, P.UPLOAD_AND_SELL, others)]
        self.assertTrue(any("upload of" in p for p in P.plan_problems(big, app + others, app)))

    def test_csv_round_trip(self):
        app, others = spec_files()
        rows = P.upload_plan(app, others)
        self.assertEqual(P.read_plan(P.plan_csv(rows)), rows)

    def test_zip_parts(self):
        app, others = spec_files()
        rows = P.upload_plan(app, others)
        parts = P.zip_parts(rows)
        n = len(parts)
        self.assertEqual(
            [p[0] for p in parts], ["spoonflower-part-%d-of-%d.zip" % (i, n) for i in range(1, n + 1)]
        )
        self.assertTrue(all(len(files) <= P.PER_ZIP for _, _, files in parts))
        self.assertEqual(parts[0][1:], (1, app))
        # in upload order, every design once, each upload's files in order
        self.assertEqual(
            [f for _, _, files in parts for f in files],
            [f for _, _, a, fs in rows if a != P.SET_FOR_SALE for f in fs],
        )
        self.assertEqual([u for _, u, _ in parts], sorted(u for _, u, _ in parts))

    def test_owner_steps(self):
        app, others = spec_files()
        rows = P.upload_plan(app, others)
        text = P.owner_steps_he(rows)
        for button in (
            "Apply To Be An Artist",
            "Submit Application",
            "Not Proofed",
            "Looks Good",
            "For Sale",
            "W-8BEN",
        ):
            self.assertIn(button, text)
        for f in app + others:
            self.assertIn(f, text)
        self.assertIsNone(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text))
        numbers = [int(m) for m in re.findall(r"^(\d+)\. ", text, flags=re.M)]
        self.assertEqual(numbers, list(range(0, len(numbers))))
        # step 0 fetches the zips; the fields come from the paste cards
        step0 = re.search(r"^0\. (.*)$", text, flags=re.M).group(1)
        self.assertIn("zip", step0)
        for name, _, _ in P.zip_parts(rows):
            self.assertIn(name, text)
        self.assertIn("paste-cards.md", text)
        self.assertIn("Enter", text)
        self.assertIn("סעיף 14, פסקה 1(b)", text)
        with_url = P.owner_steps_he(rows, "https://example.org/kit")
        self.assertIn("https://example.org/kit", re.search(r"^0\. (.*)$", with_url, flags=re.M).group(1))
        with_page = P.owner_steps_he(rows, "https://example.org/kit", "https://example.org/page")
        self.assertIn("https://example.org/page", with_page.split("\n1. ")[0])  # under step 0
        self.assertEqual(with_page.count("\n1. "), text.count("\n1. "))  # numbering unchanged


if __name__ == "__main__":
    unittest.main()
