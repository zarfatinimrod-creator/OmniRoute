"""The pages behind the images and the guide: built here as HTML, checked without a browser."""
import html
import os
import re
import tempfile
import unittest

from PIL import Image

from hebprod import budget, media, soldier, texts, wedding
from hebprod import config as c

SLUGS = ("budget", "wedding", "soldier")
FONTS = {400: "/fonts/Heebo-400.ttf", 700: "/fonts/Heebo-700.ttf"}
PAID_ONLY = {"budget": ["יעדי חיסכון", "חובות", "12 חודשים"],
             "wedding": ["מוזמנים", "מתנות", "לוח תשלומים"],
             "soldier": ["שימושים בפיקדון", "שנה הראשונה", "יעדים"]}


def picture(width=400, height=200, margin=40):
    """A white page with a dark block in it, like a rendered sheet with page margins."""
    path = os.path.join(tempfile.mkdtemp(), "sheet.png")
    image = Image.new("RGB", (width, height), "white")
    image.paste((20, 60, 90), (margin, margin, width - margin, height - margin))
    image.save(path)
    return path


class Pages(unittest.TestCase):
    def test_trim_cuts_the_white_margin(self):
        path = picture()
        self.assertEqual(media.trim(path), (320, 120))
        self.assertEqual(media.png_size(path), (320, 120))

    def test_cover_names_the_product_without_a_price(self):
        for slug in SLUGS:
            page = media.cover(slug, FONTS, picture(), 500, "מותג")
            self.assertIn(c.PRODUCTS[slug]["name"], page)
            self.assertIn(c.SAMPLE_TAG, page)
            for bullet in texts.PRODUCTS[slug]["bullets"]:
                self.assertIn(bullet, page)
            self.assertNotIn("₪", page)  # prices change; never on the image
            self.assertIn('dir="rtl"', page)
            self.assertEqual("גוגל שיטס" in page, c.SHEETS_CHECKED)  # only after the owner's check
            lite = media.cover(slug, FONTS, picture(), 500, "מותג", lite=True)
            self.assertIn("גרסה חינמית", lite)
            for bullet in texts.PRODUCTS[slug]["lite_bullets"]:
                self.assertIn(bullet, lite)
            for paid_only in PAID_ONLY[slug]:  # the lite cover never shows what it lacks
                self.assertNotIn(paid_only, lite)
            self.assertNotIn("₪", lite)

    def test_preview_is_labelled_as_sample_data(self):
        page = media.preview("budget", FONTS, picture(), 1500, "כיתוב")
        self.assertIn(c.SAMPLE_TAG, page)
        self.assertIn("cut-x", page)        # wider than the frame: the cut edge fades
        narrow = media.preview("budget", FONTS, picture(), 900, "כיתוב")
        self.assertNotIn('class="shot cut-x', narrow)

    def test_guide_has_every_part(self):
        for slug in SLUGS:
            text = texts.PRODUCTS[slug]
            images = {name: picture() for name, _ in text["previews"]}
            page = media.guide(slug, FONTS, images, "מותג", [100, 120])
            for needle in (c.DISCLAIMER, "פותחים באקסל", "פותחים בגוגל שיטס", "שאלות נפוצות",
                           "עשר הדקות הראשונות", "Always show right-to-left controls",
                           texts.REFUND, text["first10"][0]):
                self.assertIn(html.escape(needle), page, (slug, needle))
            for name, _ in text["sheets"]:
                self.assertIn(f"<h3>{name}</h3>", page)
            self.assertEqual(soldier.GRANT_URL in page, slug == "soldier")
            self.assertEqual(soldier.CHECK_LINE in page, slug == "soldier")
            self.assertNotIn("http://", page)                 # no remote resources
            self.assertEqual(page.count("https://"), 2 if slug == "soldier" else 0)
            self.assertIn(texts.CONTACT, page)                # how to reach the seller
            self.assertIn("Review &gt; Unprotect Sheet", page)
            self.assertNotIn("בגרסה החינמית יש חלק מזה", page)  # the free file has its own guide

    def test_lite_guide_covers_only_the_lite_file(self):
        lite_sheets = {"budget": [budget.LITE_MONTH, budget.Y], "wedding": [wedding.DB, wedding.V],
                       "soldier": [soldier.M, soldier.F]}
        for slug in SLUGS:
            text = texts.PRODUCTS[slug]
            sheet, _ = text["lite_preview"]
            page = media.guide(slug, FONTS, {sheet: picture()}, "מותג", [100], lite=True)
            headings = [name for name, _ in text["lite_sheets"]]
            self.assertEqual(sorted(headings), sorted(lite_sheets[slug]))
            for name in headings:
                self.assertIn(f"<h3>{name}</h3>", page)
            for name, _ in text["sheets"]:                    # no heading for a paid-only sheet
                self.assertEqual(f"<h3>{name}</h3>" in page, name in headings, (slug, name))
            for needle in (text["lite_name"], "גרסה חינמית", texts.LITE_ADDS[slug], c.DISCLAIMER,
                           text["lite_not"], texts.CONTACT_LITE, texts.LITE_STEPS[slug][0],
                           "פותחים בגוגל שיטס"):
                self.assertIn(html.escape(needle), page, (slug, needle))
            self.assertNotIn(texts.REFUND, page)              # a free file has no refund
            self.assertNotIn("₪", page)                       # a PDF outlives a price
            self.assertNotIn(c.PERSONAL_USE, page)
            self.assertNotIn('class="flow"', page)            # the flow drawing is the full file
            self.assertEqual(soldier.GRANT_URL in page, slug == "soldier")

    def test_free_budget_and_wedding_guides_drop_late_from_the_legend(self):
        for slug in SLUGS:
            text = texts.PRODUCTS[slug]
            full = media.guide(slug, FONTS, {n: picture() for n, _ in text["previews"]}, "מ",
                               [100, 120])
            lite = media.guide(slug, FONTS, {text["lite_preview"][0]: picture()}, "מ", [100],
                               lite=True)
            self.assertIn(texts.LEGEND + " או איחור.", full)
            self.assertIn(texts.LEGEND, lite)
            self.assertEqual("חריגה או איחור" in lite, slug == "soldier", slug)

    def test_pages_load_one_static_font_file_per_weight(self):
        page = media.thumb("budget", FONTS)
        self.assertEqual(page.count("@font-face"), 2)
        self.assertIn('url("file:///fonts/Heebo-700.ttf"); font-weight: 700;', page)
        self.assertNotIn("100 900", page)             # no variable font: it embeds as Type 3

    def test_font_download_is_pinned_and_checked(self):
        self.assertRegex(media.FONT_COMMIT, r"^[0-9a-f]{40}$")
        self.assertIn(f"/google/fonts/{media.FONT_COMMIT}/", media.FONT_SOURCE)
        self.assertNotIn("/main/", media.FONT_SOURCE)
        for _, sha256 in media.FONT_FILES.values():
            self.assertRegex("".join(sha256.split()), r"^[0-9a-f]{64}$")
        path = os.path.join(tempfile.mkdtemp(), "file.bin")
        with open(path, "wb") as handle:
            handle.write(b"abc")
        media.check_file(path, "ba7816bf 8f01cfea 414140de 5dae2223 b00361a3 96177a9c b410ff61 "
                               "f20015ad")                    # the SHA-256 of "abc"
        with self.assertRaises(SystemExit) as stopped:
            media.check_file(path, "00" * 32)
        self.assertIn("SHA-256", str(stopped.exception))

    def test_english_phrases_stay_on_one_line(self):
        self.assertEqual(media._rich("לוחצים (Enable Editing) ואז"),
                         'לוחצים (<span class="en">Enable Editing</span>) ואז')
        self.assertEqual(media._rich("סעיפים (ארנונה) <b>"), "סעיפים (ארנונה) &lt;b&gt;")
        self.assertEqual(media._rich("(File > Import)"),
                         '(<span class="en">File &gt; Import</span>)')
        # the English path leads and the approximate Hebrew follows in brackets
        self.assertEqual(media._rich("באקסל: Review > Unprotect Sheet (בעברית, בערך: סקירה)."),
                         'באקסל: <span class="en">Review &gt; Unprotect Sheet</span> '
                         "(בעברית, בערך: סקירה).")
        plain = "בין 0 ל-100, למשל 12% או 12"
        self.assertEqual(media._rich(plain), plain)

    def test_menu_paths_lead_with_english_and_mark_the_hebrew_as_approximate(self):
        steps = " ".join(texts.OPEN_EXCEL + texts.OPEN_SHEETS + [a for _, a in texts.FAQ])
        for english in ("Enable Editing", "File > Import > Upload", "Direction",
                        "Always show right-to-left controls", "Review > Unprotect Sheet",
                        "Data > Protect sheets and ranges"):
            self.assertRegex(steps, re.escape(english) + r"[^()]{0,12}\(בעברית, בערך: ")
        for hebrew_first in ("סקירה > בטל הגנה", "עיצוב > כיוון", "קובץ > הגדרות"):
            self.assertNotIn(hebrew_first, steps)


if __name__ == "__main__":
    unittest.main()
