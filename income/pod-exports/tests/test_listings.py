import re
import unittest

from _kit import podexports
from podexports import displate as D
from podexports import spreadshirt as S


def no_hand_claim(text):
    return not re.search(r"\bhand[- ]?(made|drawn|painted|crafted)\b", text, re.I)


class SpreadshirtListings(unittest.TestCase):
    def test_ten_designs_mixing_puzzles_and_botanical_geometric(self):
        ids = sorted(S.DESIGNS)
        self.assertEqual(len(ids), 10)
        puzzles = [f for f in ids if 1 <= int(f[2:]) <= 8]
        others = [f for f in ids if 9 <= int(f[2:]) <= 20]
        self.assertEqual(len(puzzles) + len(others), 10)
        self.assertGreaterEqual(len(puzzles), 4)
        self.assertGreaterEqual(len(others), 4)
        self.assertEqual(set(puzzles), S.PUZZLES)

    def test_titles_descriptions_tags(self):
        for fid in S.DESIGNS:
            title, _d, tags = S.DESIGNS[fid]
            self.assertEqual(S.listing_problems(fid), [], fid)
            self.assertLess(len(title), 35, fid)
            self.assertLessEqual(len(S.description(fid)), 200, fid)
            self.assertTrue(S.description(fid).endswith(podexports.HONEST_LINE), fid)
            self.assertEqual(len(tags), 10, fid)
            self.assertEqual(len(set(tags)), 10, fid)
            self.assertTrue(no_hand_claim(title + " " + S.description(fid)), fid)

    def test_tags_come_from_the_art(self):
        # every tag appears in the catalogue's own listing of that design or in the
        # description written here (Spreadshirt may refuse a design when half the tags miss)
        from designcat.listings import LISTINGS

        for fid, (title, desc, tags) in S.DESIGNS.items():
            ct, main, ctags, cdesc = LISTINGS[fid][:4]
            pool = " ".join([ct, main, " ".join(ctags), cdesc, title, desc]).lower()
            self.assertEqual([t for t in tags if t not in pool], [], fid)

    def test_garment_list_has_light_and_dark(self):
        from podexports import checks

        lums = [float(checks.luminance(checks.hex_rgb(h))) for _n, h in S.GARMENTS]
        self.assertGreater(max(lums), 0.9)
        self.assertLess(min(lums), 0.02)


class DisplateListings(unittest.TestCase):
    def test_twelve_pieces_in_the_asked_mix(self):
        names = [fn.__name__ for _p, fn in D.PIECES]
        self.assertEqual(len(names), 12)
        self.assertEqual(len({p for p, _ in D.PIECES}), 12)
        self.assertEqual(sum(n.startswith("hills") for n in names), 3)
        self.assertEqual(sum(n.startswith("medallion") for n in names), 3)
        self.assertEqual(sum(n.startswith("contour") for n in names), 2)
        self.assertEqual(len(names) - 8, 4)

    def test_titles_tags_descriptions(self):
        for pid, _fn in D.PIECES:
            stem, title, tags, _sentence = D.LISTINGS[pid]
            self.assertLess(len(title), 50, pid)
            self.assertTrue(7 <= len(tags) <= 20, pid)
            self.assertEqual(len(set(tags)), len(tags), pid)
            self.assertTrue(D.description(pid).endswith(podexports.HONEST_LINE), pid)
            self.assertTrue(no_hand_claim(title + " " + D.description(pid)), pid)
            self.assertRegex(D.file_name(pid), r"^displate-\d\d-[a-z0-9-]+\.png$")

    def test_upload_weeks_cover_every_piece_once(self):
        flat = [p for w in D.UPLOAD_WEEKS for p in w]
        self.assertEqual(sorted(flat), sorted(p for p, _ in D.PIECES))
        for w in D.UPLOAD_WEEKS:
            self.assertTrue(3 <= len(w) <= 4)

    def test_largest_size(self):
        self.assertEqual(D.largest_size(*D.PORTRAIT), "XL")
        self.assertEqual(D.largest_size(*D.LANDSCAPE), "L")


class DisplateLayouts(unittest.TestCase):
    """The quick layouts (the contour ones take about 20 s each and are left to the build)."""

    QUICK = ("01", "02", "03", "04", "09")

    def test_plan_margin_and_determinism(self):
        fns = dict(D.PIECES)
        for pid in self.QUICK:
            a = fns[pid]("test-seed")
            self.assertGreaterEqual(a.margin(), D.PLAN_MARGIN - 0.01, pid)
            self.assertIn((a.width, a.height), (D.LANDSCAPE, D.PORTRAIT), pid)
            self.assertEqual(a.to_string(), fns[pid]("test-seed").to_string(), pid)
        self.assertNotEqual(fns["01"]("test-seed").to_string(), fns["01"]("other-seed").to_string())


if __name__ == "__main__":
    unittest.main()
