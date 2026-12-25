import datetime
import unittest

from tests import _util  # noqa: F401
from invite import intake, samples

TODAY = datetime.date(2026, 12, 6)

WEDDING_FORM = """[10:22, 7.12.2026] דוגמה: טופס הזמנה
העתיקו את ההודעה, מלאו אחרי כל נקודתיים ושלחו לי בחזרה.
‏סוג האירוע (חתונה, אירוסין...): חתונה
שמות (בדיוק כמו שיופיעו בהזמנה): נועה ואיתי
תאריך (יום.חודש.שנה, למשל 16.3.2027): 20/5/27
שעות (שעה ומה קורה בה, שורה לכל שעה. למשל: 19:30 קבלת פנים):
קבלת פנים 19:30
20.30 - חופה וקידושין
שם המקום: גני הדוגמה
כתובת: רחוב הדוגמה 1, תל אביב
מזמינים (למשל: הורי הכלה: ... שורה לכל משפחה. לא חובה):
הורי הכלה: רונית ויוסי פלוני
הורי החתן: מיכל ודני אלמוני
ב"ה בראש ההזמנה (כן או לא): כן
הערה בתחתית: אין
עיצוב: 1
חבילה (תמונה 59 / סרטון 99 / הכול 119): הכל
דחוף לאותו יום: לא
שם לקבלה: דוגמה
"""


class IntakeTest(unittest.TestCase):
    def test_form_lists_every_field_and_parses_back_empty(self):
        text = intake.form_text()
        for _key, label, _hint, _req in intake.FORM_FIELDS:
            self.assertIn(label + " (", text)
        fields = intake.split_fields(text)
        self.assertEqual(set(fields), {k for k, *_ in intake.FORM_FIELDS})
        self.assertTrue(all(v == [] for v in fields.values()))

    def test_full_wedding_form(self):
        order, warnings, missing = intake.parse(WEDDING_FORM, today=TODAY)
        self.assertEqual(missing, [])
        self.assertEqual(order["event"], "wedding")
        self.assertEqual(order["names"], ["נועה", "איתי"])
        self.assertEqual(order["date"], "2027-05-20")
        self.assertEqual(order["schedule"], [{"time": "19:30", "label": "קבלת פנים"},
                                             {"time": "20:30", "label": "חופה וקידושין"}])
        self.assertEqual(order["hosts"], ["הורי הכלה: רונית ויוסי פלוני", "הורי החתן: מיכל ודני אלמוני"])
        self.assertEqual(order["bsd"], "ב״ה")
        self.assertEqual(order["note"], "")
        self.assertEqual(order["template"], samples.CATALOG[0])
        self.assertEqual(order["package"], "both")
        self.assertFalse(order["rush"])
        self.assertEqual(order["client"], {"name": "דוגמה"})
        self.assertTrue(any("פיצלתי" in w for w in warnings))  # the ו split is flagged for a check

    def test_kids_birthday_short_labels(self):
        text = """סוג האירוע: יום הולדת לבת
שמות: מיכל
גיל: 6
בן או בת: בת
תאריך: 23.4
שעות: בשעה 16:30
מקום: פארק הדוגמה
חבילה: סרטון
דחוף: כן
שם לקבלה: דוגמה"""
        order, warnings, missing = intake.parse(text, today=TODAY)
        self.assertEqual(missing, [])
        self.assertEqual(order["event"], "kids_birthday")
        self.assertEqual(order["gender"], "f")
        self.assertEqual(order["age"], "6")
        self.assertEqual(order["date"], "2027-04-23")  # no year: next 23 April
        self.assertEqual(order["schedule"], [{"time": "16:30", "label": ""}])
        self.assertEqual(order["venue"], "פארק הדוגמה")
        self.assertEqual((order["package"], order["rush"]), ("video", True))
        self.assertTrue(any("שנה" in w for w in warnings))

    def test_brit_without_names_and_niqqud_names_kept(self):
        order, _w, missing = intake.parse(
            "סוג האירוע: ברית\nתאריך: 3.2.2027\nשעות: 07:30 תפילת שחרית, 08:15 ברית המילה\n"
            "שם המקום: בית הכנסת הדוגמה\nחבילה: תמונה\nשם לקבלה: דוגמה", today=TODAY)
        self.assertEqual(missing, [])
        self.assertEqual(order["event"], "brit")
        self.assertNotIn("names", order)
        self.assertEqual([i["label"] for i in order["schedule"]], ["תפילת שחרית", "ברית המילה"])
        order, _w, missing = intake.parse(
            "סוג האירוע: חתונה\nשמות: אֲבִיגַיִל & יְהוֹנָתָן\nתאריך: 16.3.2027\nמקום: גני הדוגמה\n"
            "חבילה: הכול\nשם לקבלה: דוגמה", today=TODAY)
        self.assertEqual(order["names"], ["אֲבִיגַיִל", "יְהוֹנָתָן"])

    def test_missing_fields_reported(self):
        _order, _w, missing = intake.parse("סוג האירוע: חתונה\nחבילה: תמונה", today=TODAY)
        self.assertIn("שמות", missing)
        self.assertIn("תאריך", missing)
        self.assertIn("מקום או כתובת", missing)

    def test_bad_values_reported_not_raised(self):
        _order, warnings, missing = intake.parse(
            "סוג האירוע: מסיבת פיג׳מות\nתאריך: 31.2.2027\nמקום: x", today=TODAY)
        self.assertIn("סוג האירוע", missing)
        self.assertTrue(any("תאריך" in m for m in missing))

    def test_design_not_suited_to_event_is_dropped(self):
        order, warnings, _m = intake.parse(
            "סוג האירוע: ברית\nתאריך: 3.2.2027\nמקום: x\nעיצוב: 5\nחבילה: תמונה", today=TODAY)
        self.assertNotIn("template", order)  # 5 is a kids design
        self.assertTrue(any("לא מתאים" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()
