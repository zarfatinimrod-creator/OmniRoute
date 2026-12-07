"""Listing and post texts say what the spec asks and nothing banned; the code folder is clean."""
import os
import subprocess
import sys
import unittest

from hebprod import budget, checks, soldier, texts, wedding
from hebprod import config as c
from hebprod.kit import START

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUGS = ("budget", "wedding", "soldier")


class Texts(unittest.TestCase):
    def test_listing_has_every_part_and_no_banned_word(self):
        for slug in SLUGS:
            text = texts.listing(slug)
            self.assertEqual(checks.listing_problems(
                text, texts.PRODUCTS[slug]["title"], c.PRODUCTS[slug]["price"]), [], slug)
            for line in texts.PRODUCTS[slug]["inside"]:
                self.assertIn(line, text)
            self.assertIn(texts.PRODUCTS[slug]["not"], text)

    def test_no_text_claims_what_the_file_does_not_do(self):
        """The log is typed by hand; a late payment turns red, nobody is notified."""
        everything = " ".join(
            [texts.listing(slug) + texts.listing_lite(slug) + texts.post_text(slug)
             + str(texts.PRODUCTS[slug]) for slug in SLUGS]
            + budget.STEPS + budget.LITE_STEPS + wedding.STEPS + wedding.LITE_STEPS)
        for overclaim in ("יומן הוצאות שמתעדכן לבד", "התראה", "מתמלא לבד", "אוטומטי מהבנק"):
            self.assertNotIn(overclaim, everything)
        self.assertIn('מקלידים כל הוצאה, והעמודה "בפועל" מתעדכנת לבד',
                      texts.PRODUCTS["budget"]["inside"][1])
        self.assertIn("לוח תשלומים שמסמן באדום תשלום באיחור", texts.PRODUCTS["wedding"]["inside"])

    def test_every_listing_says_how_to_reach_the_seller(self):
        for slug in SLUGS:
            paid, free = texts.listing(slug), texts.listing_lite(slug)
            self.assertEqual(paid.count(texts.CONTACT), 2, slug)     # description + refund policy
            self.assertIn(f"{texts.REFUND} {texts.CONTACT}", paid)
            self.assertIn(texts.CONTACT_LITE, free)
            self.assertNotIn("החזר", free)                            # nothing to refund
            self.assertIn("עוסק פטור", paid.split("## שם המוצר")[0])  # the owner's checklist
        self.assertIn("מייל הקבלה", texts.CONTACT)

    def test_google_sheets_is_named_only_after_the_owner_checked_it(self):
        named = "גוגל שיטס"
        for slug in SLUGS:
            p = texts.PRODUCTS[slug]
            gate, pasted = texts.listing(slug).split("## שם המוצר")
            pasted = pasted.split("## הגדרות בעמוד")[0]
            self.assertEqual(named in p["title"] + p["tags"] + texts.post_text(slug),
                             c.SHEETS_CHECKED, slug)
            self.assertEqual("עצירה" in gate, not c.SHEETS_CHECKED)
            if not c.SHEETS_CHECKED:
                self.assertIn("HEBPROD_SHEETS_CHECKED=1", gate)
                self.assertIn(f"`{slug}.xlsx`", gate)
                self.assertIn(texts.SCREENSHOTS[slug], gate)
                self.assertNotIn("עובד באקסל ובגוגל שיטס", pasted)
                self.assertNotIn(named, texts.listing_lite(slug).split("## תיאור")[0])
                # the optional Excel step: only with an account the owner already has
                self.assertIn("**רשות, לא חובה:** אם כבר יש לכם חשבון Microsoft חינמי", gate)
                self.assertIn("Excel לאינטרנט", gate)
                self.assertIn("צילום מסך אחד", gate)
                self.assertIn("מפרסמים אחרי בדיקת גוגל שיטס", gate)
        self.assertEqual(texts.APPS, "אקסל וגוגל שיטס" if c.SHEETS_CHECKED else "אקסל")

    def test_guide_does_not_say_the_numbers_are_the_same_before_the_check(self):
        answer = dict(texts.FAQ)["הגרפים נראים אחרת בגוגל שיטס. זה תקין?"]
        self.assertEqual("זהים" in answer, c.SHEETS_CHECKED)
        if not c.SHEETS_CHECKED:
            self.assertIn("הנוסחאות בקובץ נשארות אותן נוסחאות", answer)
            self.assertIn("אם מספר נראה לכם שונה ממה שציפיתם, כתבו לנו", answer)
            self.assertIn("מייל הקבלה", answer)

    def test_debt_guide_line_asks_for_the_sign_on_small_rates(self):
        line = dict(texts.PRODUCTS["budget"]["sheets"])["חובות"][0]
        self.assertIn("מקלידים 12% או 12.", line)
        self.assertIn("ריבית של 1% או פחות מקלידים עם סימן האחוז, למשל 1% או 0.5%.", line)
        hint = budget.build("full")[budget.D]["A2"].value         # the sheet's own hint
        self.assertIn(budget.RATE_HOW, hint)

    def test_the_owner_check_switch_brings_the_full_claim_back(self):
        code = ("from hebprod import texts; p = texts.PRODUCTS['budget']; "
                "print(p['title']); print(p['inside'][-1]); print(p['tags']); "
                "print(texts.post_text('budget')); print(texts.listing('budget')); "
                "print(texts.FAQ[0][1])")
        env = {**os.environ, "HEBPROD_SHEETS_CHECKED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        out = subprocess.run([sys.executable, "-c", code], cwd=CODE, env=env, check=True,
                             capture_output=True, text=True, encoding="utf-8").stdout
        for needle in ("תקציב הבית בעברית - אקסל וגוגל שיטס בשקלים",
                       "עובד באקסל ובגוגל שיטס, מימין לשמאל, בלי מאקרו", "אקסל, גוגל שיטס,",
                       "לאקסל ולגוגל שיטס", "המספרים זהים"):
            self.assertIn(needle, out)
        self.assertNotIn("עצירה", out)

    def test_start_sheet_names_the_english_menu_path(self):
        for module in (budget, wedding, soldier):
            text = " ".join(str(cell.value) for cell in module.build("lite")[START]["B"])
            self.assertIn("Review\u00a0>\u00a0Unprotect\u00a0Sheet (בעברית, בערך:", text)

    def test_prices_follow_the_spec(self):
        self.assertEqual([c.PRODUCTS[slug]["price"] for slug in SLUGS], [39, 49, 29])

    def test_lite_listing_is_free_and_names_what_the_full_version_adds(self):
        for slug in SLUGS:
            text = texts.listing_lite(slug)
            self.assertIn(texts.PRODUCTS[slug]["lite_title"], text)
            self.assertIn("0 ₪", text)
            self.assertIn(texts.PRODUCTS[slug]["lite_adds"], text)
            self.assertIn(texts.PRODUCTS[slug]["lite_not"], text)
            self.assertIn("cover-lite.png", text)
            self.assertIn(f"`{slug}-guide-lite.pdf`", text)          # its own, shorter guide
            self.assertNotIn(f"`{slug}-guide.pdf`", text)
            self.assertFalse([word for word in texts.BANNED if word in text])

    def test_post_is_short_honest_and_says_who_made_it(self):
        for slug in SLUGS:
            text = texts.post_text(slug)
            self.assertLess(checks.word_count(text), 90, slug)
            self.assertTrue(text.startswith("בניתי"), slug)
            self.assertIn(texts.LITE_LINK, text)
            self.assertIn(f"{c.PRODUCTS[slug]['price']} ₪", text)
            self.assertIn("לא ייעוץ", text)
            self.assertFalse([word for word in texts.BANNED if word in text])
            self.assertNotIn("!", text)

    def test_banned_words_are_caught(self):
        problems = checks.listing_problems("רווח מובטח", "כותרת", 39)
        self.assertIn("banned: מובטח", problems)
        self.assertIn("missing title", problems)

    def test_soldier_texts_keep_to_the_two_official_pages(self):
        everything = texts.listing("soldier") + texts.listing_lite("soldier") + \
            texts.post_text("soldier") + str(texts.PRODUCTS["soldier"])
        for forbidden in ("נקודות זיכוי", "עבודה מועדפת", "עבודה נדרשת", "כדאי לכם", "מומלץ"):
            self.assertNotIn(forbidden, everything)
        self.assertEqual({url for _, url in texts.SOLDIER_SOURCES},
                         {soldier.GRANT_URL, soldier.DEPOSIT_URL})


class Repository(unittest.TestCase):
    def test_no_secret_scratch_path_or_built_file_in_the_code_folder(self):
        self.assertEqual(checks.repo_problems(CODE), [])

    def test_the_scan_catches_what_it_should(self):
        import tempfile
        folder = tempfile.mkdtemp()
        samples = {"a.py": "x = 'someone" + "@" + "example.org'\n",
                   "b.md": "see /" + "tmp" + "/out\n",
                   "c.py": "key = 'sk" + "-" + "a" * 24 + "'\n",
                   "e.py": "key = '" + "aB3" * 12 + "'\n",
                   "f.py": "def test_a_long_plain_name_is_not_a_token_at_all(): pass\n",
                   "d.xlsx": ""}
        for name, body in samples.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(body)
        found = checks.repo_problems(folder)
        self.assertEqual({label for _, label in found},
                         {"email address", "scratch path", "token-like string",
                          "built file inside the code folder"})
        self.assertEqual(sorted(where.split(":")[0] for where, _ in found),
                         ["a.py", "b.md", "c.py", "d.xlsx", "e.py"])


if __name__ == "__main__":
    unittest.main()
