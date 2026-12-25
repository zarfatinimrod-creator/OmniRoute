"""C13: required lines, banned words, prices, Hebrew order, licence (spec sections 5 and 8)."""
import re
import unittest

from _paths import ROOT  # noqa: F401
import verify
from print3d import texts
from print3d.products import BY_ID, PRODUCTS

INV = dict(rows=[dict(file="x.stl", qty=1, cm3=1.0, grams=1.24)], n_files=1, n_plates=1,
           images_order=["images/01-iso-front.png"], images_square=["images/thumb.png"],
           bundle=[dict(pid=b, title=BY_ID[b].title_en, title_he=BY_ID[b].title_he)
                   for b in ("P1", "P2", "P4", "P6", "P7")])
SPEC_PRICES = {"P1": 6.90, "P2": 4.50, "P3": 3.50, "P4": 2.50, "P5": 0, "P6": 2.90, "P7": 2.90,
               "P8": 2.90, "P9": 0, "P10": 0, "P11": 13.90}
SPEC_NOTES = {"P1": {"food"}, "P2": {"magnet"}, "P4": {"sweets"}, "P6": {"mezuzah"},
              "P8": {"desk"}, "P10": {"food"}}


def all_texts(p):
    out = {"cults": texts.listing_cults(p, INV), "gumroad": texts.listing_gumroad(p, INV),
           "payhip": texts.listing_payhip(p, INV), "readme": texts.readme(p, INV),
           "settings": texts.print_settings(p, INV["rows"]) if not p.bundle else "",
           "licence": texts.license_text("Shop")}
    if p.free:
        out["printables"] = texts.listing_printables(p, INV, "Shop")
    return out


class Texts(unittest.TestCase):
    def test_prices_match_spec(self):
        for p in PRODUCTS:
            self.assertAlmostEqual(p.price, SPEC_PRICES[p.pid], places=2, msg=p.pid)
            want = "free (price 0)" if p.free else "USD %.2f" % p.price
            for name in ("cults", "gumroad", "payhip"):
                self.assertIn("PRICE: " + want, all_texts(p)[name], (p.pid, name))

    def test_required_lines(self):
        for p in PRODUCTS:
            notes = set(p.notes)
            self.assertTrue(SPEC_NOTES.get(p.pid, set()) <= notes, p.pid)
            for name, t in all_texts(p).items():
                if name in ("settings", "licence"):
                    continue
                for line in [texts.MAKING, texts.LICENCE_SUMMARY] + [
                        texts.REQUIRED[k][0] for k in notes]:
                    self.assertIn(line, t, (p.pid, name, line[:30]))

    def test_plain_style(self):
        emoji = re.compile("[\U0001F000-\U0001FAFF☀-➿]")
        for p in PRODUCTS:
            for name, t in all_texts(p).items():
                self.assertEqual(verify.banned_hits(t), [], (p.pid, name))
                self.assertNotIn("!", t, (p.pid, name))
                self.assertIsNone(emoji.search(t), (p.pid, name))
        hand = texts.handover_he(PRODUCTS, {}, None)
        self.assertEqual(verify.banned_hits(hand), [])
        self.assertNotIn("!", hand)

    def test_banned_word_detector(self):
        self.assertEqual(verify.banned_hits("the best gift"), ["best"])
        self.assertEqual(verify.banned_hits("No AI here"), ["no ai"])
        self.assertEqual(verify.banned_hits("a tested part"), ["tested"])
        self.assertEqual(verify.banned_hits("bestow nothing"), [])

    def test_hebrew_logical_order(self):
        self.assertIn("פורים", BY_ID["P4"].title_he)
        g = texts.listing_gumroad(BY_ID["P4"], INV)
        self.assertIn("פורים", g)
        self.assertNotIn("םירופ", g)
        self.assertIn(BY_ID["P5"].title_he, texts.listing_gumroad(BY_ID["P5"], INV))

    def test_licence_terms(self):
        lic = texts.license_text()
        for need in ("personal, non-commercial", "gifts", "may not sell prints",
                     "re-upload", "train machine-learning", "no warranty", "food safety"):
            self.assertIn(need, lic)

    def test_hold_and_no_test_claim(self):
        p = BY_ID["P3"]
        for t in all_texts(p).values():
            self.assertNotIn("Test-printed", t)
        self.assertIn("HOLD", texts.listing_cults(p, INV))
        self.assertTrue(p.hold)

    def test_opener(self):
        for p in PRODUCTS:
            first = texts.description_en(p, INV).split("\n")
            self.assertTrue(first[0].endswith("."), p.pid)
            self.assertEqual(first[1], texts.OPENER2, p.pid)


if __name__ == "__main__":
    unittest.main()
