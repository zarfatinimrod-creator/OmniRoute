import datetime
import unittest

from tests import _util  # noqa: F401
from invite import confirm
from invite import order as om

TODAY = datetime.date(2026, 12, 6)


class ConfirmTest(unittest.TestCase):
    def test_spell(self):
        self.assertEqual(confirm.spell("אֲבִיגַיִל־שׁוֹשַׁנָּה"), "א-ב-י-ג-י-ל (מקף) ש-ו-ש-נ-ה")
        self.assertEqual(confirm.spell("בת-אל"), "ב-ת (מקף) א-ל")
        self.assertEqual(confirm.spell("אור חיה"), "א-ו-ר (רווח) ח-י-ה")

    def text(self, proof, **kw):
        o = {"event": "wedding", "names": ["נועה", "איתי"], "date": "2027-03-16", "venue": "גני הדוגמה",
             "address": "רחוב הדוגמה 1", "package": "both", "client": {"name": "דוגמה"}}
        o.update(kw)
        v, _ = om.build_view(o, today=TODAY)
        return confirm.text(v, proof=proof)

    def test_spells_back_every_detail(self):
        t = self.text(True)
        for part in ["טיוטה לאישור", "נועה", "איתי", "נ-ו-ע-ה", "יום שלישי, 16.03.2027", "16 במרץ 2027",
                     "ז׳ באדר ב׳ תשפ״ז", "גני הדוגמה", "רחוב הדוגמה 1", "119 ₪", "מאושר", "שלום דוגמה"]:
            self.assertIn(part, t)

    def test_proof_has_rush_price(self):
        self.assertIn("79 ₪ (כולל תוספת דחוף)", self.text(True, rush=True, package="still"))

    def test_final_is_a_short_delivery_note(self):
        t = self.text(False, package="still")
        self.assertNotIn("טיוטה לאישור", t)
        self.assertNotIn("מאושר", t)
        self.assertIn("הקבצים הסופיים מצורפים: תמונה לסטטוס ותמונה לצ׳אט.", t)
        self.assertNotIn("PDF", t)
        self.assertIn("PDF", self.text(False, package="both"))
        self.assertLessEqual(len(t.splitlines()), 6)

    def test_evening_note_only_after_sunset(self):
        note = "אור ל"
        self.assertIn(note, self.text(True))  # wedding 19:30 in March, after sunset
        brit = {"event": "brit", "date": "2027-02-03", "venue": "בית הכנסת", "names": [],
                "schedule": [{"time": "07:30", "label": "תפילת שחרית"}]}
        v, _ = om.build_view(brit, today=TODAY)
        self.assertNotIn(note, confirm.text(v, proof=True))
        kids = {"event": "kids_birthday", "names": ["מיכל"], "date": "2027-06-15", "venue": "פארק",
                "schedule": [{"time": "17:00", "label": ""}]}
        v, _ = om.build_view(kids, today=TODAY)
        t = confirm.text(v, proof=True)
        self.assertNotIn(note, t)  # 17:00 in June is daytime
        self.assertIn("סוג האירוע: יום הולדת\n", t)  # not the form's 'לילד או לילדה'


if __name__ == "__main__":
    unittest.main()
