import datetime
import unittest

from tests import _util  # noqa: F401
from invite import order as om

TODAY = datetime.date(2026, 12, 6)


def base(**kw):
    o = {"event": "wedding", "names": ["נועה", "איתי"], "date": "2027-06-17", "venue": "גני הדוגמה"}
    o.update(kw)
    return o


class OrderTest(unittest.TestCase):
    def view(self, **kw):
        return om.build_view(base(**kw), today=TODAY)

    def test_defaults_fill_in(self):
        v, warns = self.view()
        self.assertEqual(v["template"], "classic-gold")
        self.assertEqual(v["opening"], "בשעה טובה ומוצלחת")
        self.assertTrue(v["invite"].startswith("אנו שמחים להזמינכם"))
        self.assertEqual([i["time"] for i in v["schedule"]], ["19:30", "20:30"])
        self.assertEqual(v["date_num"], "17.06.2027")
        self.assertEqual(v["hebrew_date"], "י״ב בסיון תשפ״ז")
        self.assertEqual(warns, [])

    def test_empty_string_hides_a_field(self):
        v, _ = self.view(opening="", closing="")
        self.assertEqual(v["opening"], "")
        self.assertEqual(v["closing"], "")

    def test_prices(self):
        self.assertEqual(om.PACKAGES, {"still": 59, "video": 99, "both": 119})
        self.assertEqual(om.RUSH_EXTRA, 20)
        self.assertEqual(self.view(package="still")[0]["price"], 59)
        self.assertEqual(self.view(package="video", rush=True)[0]["price"], 119)
        self.assertEqual(self.view(package="both", rush=True)[0]["price"], 139)

    def test_outputs_follow_the_package(self):
        import render

        self.assertEqual(om.outputs_for("still"), ("status", "chat", "confirm"))
        self.assertEqual(om.outputs_for("video"), ("video", "confirm"))
        self.assertEqual(om.outputs_for("both"), render.OUTPUTS)
        self.assertEqual(om.outputs_for(None), render.OUTPUTS)  # no package in the order means 'both'
        with self.assertRaises(om.OrderError):
            om.outputs_for("gold")

    def test_tidy_uses_hebrew_marks(self):
        self.assertEqual(om.tidy('ב"ה'), "ב״ה")
        self.assertEqual(om.tidy("ג'ורג'"), "ג׳ורג׳")
        self.assertEqual(om.tidy('  he said "hi"  '), 'he said "hi"')

    def test_niqqud_flag(self):
        v, _ = self.view(names=["נֹעָה", "אִיתַי"])
        self.assertTrue(v["has_niqqud"])
        self.assertFalse(self.view()[0]["has_niqqud"])

    def test_errors(self):
        bad = [
            dict(event="party"),
            dict(date="20.5.2027"),
            dict(date=""),
            dict(schedule=[{"time": "25:00", "label": "x"}]),
            dict(names=["א", "ב", "ג"]),
            dict(template="no-such"),
            dict(package="gold"),
        ]
        for kw in bad:
            with self.assertRaises((om.OrderError, ValueError), msg=str(kw)):
                self.view(**kw)

    def test_unlisted_template_warns_but_renders(self):
        v, warns = self.view(template="confetti")  # a kids design for a wedding
        self.assertEqual(v["template"], "confetti")
        self.assertTrue(any("not listed" in w for w in warns))

    def test_past_date_warns(self):
        _, warns = om.build_view(base(date="2026-01-01"), today=TODAY)
        self.assertTrue(warns)

    def test_brit_needs_no_names(self):
        v, _ = om.build_view({"event": "brit", "date": "2027-02-03", "venue": "בית הכנסת"}, today=TODAY)
        self.assertEqual(v["hero"], "title")
        self.assertEqual(v["title"], "ברית מילה")
        self.assertEqual(v["bsd"], "ב״ה")

    def test_calendar_clashes_warn(self):
        # a kids party on Friday 5.2.2027 at 17:30: Shabbat starts at about 16:57 that day
        _, warns = om.build_view({"event": "kids_birthday", "names": ["מיכל"], "date": "2027-02-05",
                                  "schedule": [{"time": "17:30", "label": ""}], "venue": "פארק"}, today=TODAY)
        self.assertTrue(any("שבת starts this evening" in w for w in warns), warns)
        # the old wedding sample: 20.5.2027 is 13 Iyar, day 28 of the Omer
        _, warns = self.view(date="2027-05-20")
        self.assertTrue(any("Omer" in w for w in warns), warns)
        # the same date is fine for a bar mitzvah
        _, warns = om.build_view({"event": "bar_mitzvah", "names": ["יונתן"], "date": "2027-05-20",
                                  "venue": "אולם"}, today=TODAY)
        self.assertEqual(warns, [])

    def test_kids_birthday_subtitle(self):
        v, _ = om.build_view(
            {"event": "kids_birthday", "names": ["מיכל"], "gender": "f", "age": "6", "date": "2027-04-23",
             "venue": "פארק"}, today=TODAY)
        self.assertEqual(v["subtitle"], "חוגגת 6")
        self.assertEqual(v["big_number"], "6")


if __name__ == "__main__":
    unittest.main()
