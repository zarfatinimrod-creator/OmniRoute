import os
import unittest

from tests import _util  # noqa: F401
from invite import CSS_DIR, events, ornaments, samples, templates
from invite import order as om


class TemplateRegistryTest(unittest.TestCase):
    def test_count_between_14_and_18(self):
        self.assertGreaterEqual(len(templates.T), 14)
        self.assertLessEqual(len(templates.T), 18)

    def test_every_event_has_two_designs(self):
        for ev in events.EVENTS:
            self.assertGreaterEqual(len(templates.for_event(ev)), 2, ev)

    def test_files_and_builders_exist(self):
        for tid, t in templates.T.items():
            self.assertTrue(os.path.isfile(os.path.join(CSS_DIR, f"{tid}.css")), tid)
            self.assertIn(tid, ornaments.BUILDERS)
            for ev in t["events"]:
                self.assertIn(ev, events.EVENTS)

    def test_defaults_suit_their_event(self):
        for ev in events.EVENTS:
            self.assertIn(ev, templates.T[templates.default_for(ev)]["events"])

    def test_every_template_has_a_valid_fictional_sample(self):
        self.assertEqual(set(samples.SAMPLES), set(templates.T))
        for tid, o in samples.SAMPLES.items():
            view, _ = om.build_view(o)
            self.assertEqual(view["template"], tid)
            text = " ".join(om.all_text(view))
            self.assertTrue("הדוגמה" in text or "פלוני" in text or "אלמוני" in text, tid)

    def test_sample_dates_are_calendar_safe(self):
        """A sales sample with a date a traditional viewer would spot as wrong undercuts the product."""
        from invite import hebdate

        for tid, o in samples.SAMPLES.items():
            view, warns = om.build_view(o)
            self.assertEqual([w for w in warns if "past" not in w], [], tid)
            day = hebdate.parse_iso(o["date"])
            h = hebdate.to_hebrew(day)
            first = hebdate.to_minutes(view["schedule"][0]["time"]) if view["schedule"] else None
            self.assertNotIn((h.month, h.day), hebdate.YOM_TOV, tid)
            if h.weekday() == 7:  # Saturday: only after Shabbat
                self.assertIsNotNone(first, tid)
                self.assertGreaterEqual(first, hebdate.shabbat_end_minutes(day), tid)
            if h.weekday() == 6:  # Friday: only in the morning
                self.assertLess(first, 13 * 60, tid)
            if view["event"] in ("wedding", "henna", "engagement"):
                omer = hebdate.omer_day(h)
                self.assertTrue(omer in (0, 33), f"{tid}: Omer day {omer}")
                self.assertFalse((h.month == 4 and h.day >= 17) or (h.month == 5 and h.day <= 9), tid)

    def test_catalog_numbers(self):
        self.assertEqual(len(samples.SALES), 8)
        self.assertEqual(samples.CATALOG[:8], samples.SALES)
        self.assertEqual(sorted(samples.CATALOG), sorted(templates.T))

    def test_unknown_template(self):
        with self.assertRaises(ValueError):
            templates.get("nope")


if __name__ == "__main__":
    unittest.main()
