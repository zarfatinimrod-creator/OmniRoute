import unittest

from tests import _util  # noqa: F401
from invite import intake, kit


class KitTest(unittest.TestCase):
    def test_prices_exact(self):
        t = kit.price_text()
        for s in ["59 ₪", "99 ₪", "119 ₪", "תוספת 20 ₪", "סבב תיקונים אחד"]:
            self.assertIn(s, t)
        html = kit.price_sheet_html()
        for s in ['<bdi dir="ltr">59</bdi>', '<bdi dir="ltr">99</bdi>', '<bdi dir="ltr">119</bdi>',
                  '<bdi dir="ltr">20</bdi>']:
            self.assertTrue(s in html, s)

    def test_reply_scripts(self):
        self.assertTrue(6 <= len(kit.REPLIES) <= 8)
        titles = " ".join(t for t, _ in kit.REPLIES)
        for word in ["כמה זה עולה", "כלול", "תשלום", "תיקון", "באותו יום", "סירוב"]:
            self.assertIn(word, titles)

    def test_spam_rule(self):
        t = kit.spam_text()
        for s in ["סטטוס", "פרופיל", "שפנה אליך", "במפורש", "רשימת תפוצה", "קבוצות", "שלא ביקש", "30א", "1,000"]:
            self.assertIn(s, t)

    def test_owner_texts_have_no_exclamation_marks_or_links(self):
        files = kit.text_files(["sample-01-wedding.png"])
        self.assertEqual(len(files), 9)
        for name, text in files.items():
            self.assertNotIn("!", text, name)
            self.assertNotIn("http", text, name)
            self.assertNotIn("www.", text, name)

    def test_runbook(self):
        t = kit.runbook_text()
        for s in ["59 ₪", "99 ₪", "119 ₪", "תוספת 20 ₪", "סעיף 2.3", "למטרה עסקית", "25,000",
                  "קבצים סופיים עד 24 שעות", "slate.co.il", "spam-rule.txt"]:
            self.assertIn(s, t)
        self.assertNotIn("!", t)
        self.assertNotIn("http", t)
        self.assertLess(t.index("למטרה עסקית"), t.index("## כל הזמנה"))  # a one-time step

    def test_wording_does_not_claim_bespoke_design(self):
        for text in [kit.price_text(), kit.captions_text(), kit.price_sheet_html()]:
            self.assertNotIn("מעצב", text)
            self.assertNotIn("בעיצוב אישי", text)

    def test_order_form_is_the_intake_form(self):
        self.assertEqual(kit.text_files([])["order-form.txt"], intake.form_text())

    def test_ai_note_one_line(self):
        self.assertEqual(kit.AI_NOTE.count("\n"), 0)
        self.assertIn("בינה מלאכותית", kit.AI_NOTE)


if __name__ == "__main__":
    unittest.main()
