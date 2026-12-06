"""The pages behind the images and the guide: built here as HTML, checked without a browser."""
import html
import os
import tempfile
import unittest

from PIL import Image

from hebprod import config as c
from hebprod import media, soldier, texts

SLUGS = ("budget", "wedding", "soldier")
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
            page = media.cover(slug, "/fonts/Heebo.ttf", picture(), 500, "מותג")
            self.assertIn(c.PRODUCTS[slug]["name"], page)
            self.assertIn(c.SAMPLE_TAG, page)
            for bullet in texts.PRODUCTS[slug]["bullets"]:
                self.assertIn(bullet, page)
            self.assertNotIn("₪", page)  # prices change; never on the image
            self.assertIn('dir="rtl"', page)
            lite = media.cover(slug, "/fonts/Heebo.ttf", picture(), 500, "מותג", lite=True)
            self.assertIn("גרסה חינמית", lite)
            for bullet in texts.PRODUCTS[slug]["lite_bullets"]:
                self.assertIn(bullet, lite)
            for paid_only in PAID_ONLY[slug]:  # the lite cover never shows what it lacks
                self.assertNotIn(paid_only, lite)
            self.assertNotIn("₪", lite)

    def test_preview_is_labelled_as_sample_data(self):
        page = media.preview("budget", "/fonts/Heebo.ttf", picture(), 1500, "כיתוב")
        self.assertIn(c.SAMPLE_TAG, page)
        self.assertIn("cut-x", page)        # wider than the frame: the cut edge fades
        narrow = media.preview("budget", "/fonts/Heebo.ttf", picture(), 900, "כיתוב")
        self.assertNotIn('class="shot cut-x', narrow)

    def test_guide_has_every_part(self):
        for slug in SLUGS:
            text = texts.PRODUCTS[slug]
            images = {name: picture() for name, _ in text["previews"]}
            page = media.guide(slug, "/fonts/Heebo.ttf", images, "מותג", [100, 120])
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

    def test_english_phrases_stay_on_one_line(self):
        self.assertEqual(media._rich("לוחצים (Enable Editing) ואז"),
                         'לוחצים (<span class="en">Enable Editing</span>) ואז')
        self.assertEqual(media._rich("סעיפים (ארנונה) <b>"), "סעיפים (ארנונה) &lt;b&gt;")
        self.assertEqual(media._rich("(File > Import)"),
                         '(<span class="en">File &gt; Import</span>)')


if __name__ == "__main__":
    unittest.main()
