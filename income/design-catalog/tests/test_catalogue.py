"""The catalogue contract: registry, CSV metadata rules, TeePublic listings, batches,
the output-folder guard and the owner's handover text."""
import itertools
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import build  # noqa: E402
from designcat import handover, listings, metadata, palettes, registry  # noqa: E402
from designcat.svg import colour  # noqa: E402

registry.load_all()
STOCK = registry.stock_specs()
POD = registry.pod_specs()


class RegistryTest(unittest.TestCase):
    def test_counts_and_ids(self):
        self.assertEqual(len(STOCK), 60)
        self.assertEqual(len(POD), 20)
        for s in registry.STOCK_SETS:
            ids = [sp.fid for sp in STOCK if sp.set == s]
            self.assertEqual(ids, ["%s%02d" % (s, k) for k in range(1, 11)])
        self.assertEqual([sp.fid for sp in POD], ["TP%02d" % k for k in range(1, 21)])

    def test_generator_rule(self):
        uses = {}
        for sp in STOCK + POD:
            uses[sp.generator] = uses.get(sp.generator, 0) + 1
            self.assertNotRegex(sp.generator.lower(), r"checker|plaid|monogram|tartan|gingham")
        self.assertLessEqual(max(uses.values()), 2)

    def test_file_names_and_sizes(self):
        for sp in STOCK:
            self.assertRegex(sp.filename, r"^[a-z0-9-]+\.svg$")
            self.assertLessEqual(len(sp.filename), 30, sp.filename)
            self.assertLessEqual(max(sp.width, sp.height), 4800)
            self.assertTrue(15_000_000 <= sp.width * sp.height <= 65_000_000)
            self.assertEqual(sp.category, 9 if sp.set == "PP" else 8)
        for sp in POD:
            self.assertEqual((sp.width, sp.height), (5000, 5500))
            self.assertTrue(sp.filename.endswith(".png"))

    def test_every_stock_file_has_an_accepted_type(self):
        # Adobe takes generative-AI vectors only as these three types (spec section 2.1)
        self.assertEqual(set(registry.STOCK_TYPES), {"seamless pattern", "icon", "scene or subject"})
        for sp in STOCK:
            self.assertIn(sp.stock_type, registry.STOCK_TYPES, sp.fid)
            self.assertNotEqual(sp.kind, "background", sp.fid)
            self.assertEqual(sp.tiled, sp.stock_type == "seamless pattern", sp.fid)
        for sp in POD:
            self.assertIsNone(sp.stock_type, sp.fid)

    def test_contour_fields_are_tiles_and_two_scenes(self):
        cf = {sp.fid: sp for sp in STOCK if sp.set == "CF"}
        tiles = {"CF01", "CF02", "CF04", "CF05", "CF06", "CF07", "CF09", "CF10"}
        self.assertEqual({k for k, sp in cf.items() if sp.tiled}, tiles)
        for k in set(cf) - tiles:
            self.assertEqual(cf[k].stock_type, "scene or subject", k)
        self.assertIn("CF", registry.tiled_sets())

    def test_gr05_is_a_seamless_tile_and_the_other_gr_files_subjects(self):
        gr = {sp.fid: sp for sp in STOCK if sp.set == "GR"}
        self.assertEqual({k for k, sp in gr.items() if sp.tiled}, {"GR05"})
        self.assertEqual(gr["GR05"].stock_type, "seamless pattern")
        self.assertIn("GR", registry.tiled_sets())
        for k, sp in gr.items():
            if k != "GR05":
                self.assertEqual(sp.stock_type, "scene or subject", k)

    def test_registry_refuses_a_third_use(self):
        @registry.design("ZZ01", "a", "pattern", (10, 10), 8, generator="shared-test")
        def a(rng):
            return None

        @registry.design("ZZ02", "b", "pattern", (10, 10), 8, generator="shared-test")
        def b(rng):
            return None

        try:
            with self.assertRaises(ValueError):
                @registry.design("ZZ03", "c", "pattern", (10, 10), 8, generator="shared-test")
                def c(rng):
                    return None
        finally:
            for k in ("ZZ01", "ZZ02", "ZZ03"):
                registry.REGISTRY.pop(k, None)
            registry.GENERATOR_USE.pop("shared-test", None)


class MetadataTest(unittest.TestCase):
    def rows(self):
        for sp in STOCK:
            yield sp, metadata.title_for(sp), metadata.keywords_for(sp, set())

    def test_every_row_passes(self):
        for sp, title, kws in self.rows():
            self.assertEqual(metadata.row_problems(sp.filename, title, kws, sp.category, sp.stock_type), [], sp.fid)

    def test_titles_unique(self):
        titles = [t for _, t, _ in self.rows()]
        self.assertEqual(len(titles), len(set(titles)))

    def test_seamless_only_on_seamless_patterns(self):
        for sp, title, kws in self.rows():
            has = "seamless" in title.lower() or "seamless" in kws
            if sp.stock_type == "seamless pattern":
                self.assertIn("seamless", title.lower(), sp.fid)
                self.assertTrue(sp.tiled, sp.fid)
            else:
                self.assertFalse(has, sp.fid)
            self.assertNotIn("abstract background", kws, sp.fid)
            if sp.stock_type == "scene or subject":
                self.assertEqual(metadata.background_words(kws), [], sp.fid)

    def test_keyword_overlap_at_most_30(self):
        # bound without drawing: every word a file can carry (its own words, set words,
        # general words and the colour words of its whole set palette)
        def reach(sp):
            pal = getattr(palettes, sp.set)
            cw = metadata.colour_words({colour(v) for v in pal.values()})
            _, own = metadata.FILES[sp.fid]
            return set(own) | set(metadata.set_words(sp)) | set(metadata.GENERAL) | set(cw)

        kw = {sp.fid: reach(sp) for sp in STOCK}
        for a, b in itertools.combinations(sorted(kw), 2):
            self.assertLessEqual(len(kw[a] & kw[b]), 30, (a, b))

    def test_row_checker_catches_mistakes(self):
        good = ["k%02d" % i for i in range(30)]
        pat, icon, scene = registry.STOCK_TYPES
        self.assertTrue(metadata.row_problems("Bad Name.svg", "Seamless title", good, 8, pat))
        self.assertTrue(metadata.row_problems("a.svg", "Seamless title!", good, 8, pat))
        self.assertTrue(metadata.row_problems("a.svg", "Seamless title", good[:10], 8, pat))
        self.assertTrue(metadata.row_problems("a.svg", "Seamless title", good + ["K"], 8, pat))
        self.assertTrue(metadata.row_problems("a.svg", "Title", good + ["spirograph"], 8, scene))
        self.assertTrue(metadata.row_problems("a.svg", "Seamless title", good, 7, pat))
        # the accepted types: a pattern says seamless, nothing else does, and no background
        self.assertTrue(metadata.row_problems("a.svg", "Wave pattern", good, 8, pat))
        self.assertTrue(metadata.row_problems("a.svg", "Seamless hills", good, 8, scene))
        self.assertTrue(metadata.row_problems("a.svg", "Hills", good + ["seamless"], 8, scene))
        self.assertTrue(metadata.row_problems("a.svg", "Hills", good + ["abstract background"], 8, scene))
        self.assertTrue(metadata.row_problems("a.svg", "Blue wave background", good, 8, scene))
        for word in ("security background", "backdrop", "poster backgrounds"):
            self.assertTrue(metadata.row_problems("a.svg", "Hills", good + [word], 8, scene), word)
        self.assertEqual(metadata.row_problems("a.svg", "Seamless wave pattern", good + ["background"], 8, pat), [])
        self.assertTrue(metadata.row_problems("a.svg", "Hills", good, 8, "background"))
        self.assertTrue(metadata.row_problems("a.svg", "Hills", good, 8, None))
        self.assertEqual(metadata.row_problems("a.svg", "Seamless wave pattern", good, 8, pat), [])
        self.assertEqual(metadata.row_problems("a.svg", "Hills", good, 8, scene), [])
        self.assertEqual(metadata.row_problems("a.svg", "Bell icon", good, 8, icon), [])

    def test_banned_scan_is_whole_word(self):
        self.assertEqual(metadata.banned_hits("detail, said, rain"), [])
        self.assertEqual(metadata.banned_hits("an AI pattern"), ["ai"])
        self.assertIn("in the style of", metadata.banned_hits("drawn in the style of someone"))


class ListingTest(unittest.TestCase):
    def test_one_listing_per_design_and_all_pass(self):
        self.assertEqual(sorted(listings.LISTINGS), [sp.fid for sp in POD])
        for fid in listings.LISTINGS:
            self.assertEqual(listings.listing_problems(fid), [], fid)

    def test_csv_and_markdown(self):
        names = {sp.fid: sp.filename for sp in POD}
        strokes = {sp.fid: 40 for sp in POD}
        text = listings.to_csv(names, strokes)
        self.assertEqual(text.count("\n"), 21)
        md = listings.to_markdown(names, strokes)
        for sp in POD:
            self.assertIn(sp.filename, md)

    def test_listing_checker_catches_mistakes(self):
        listings.LISTINGS["ZZ"] = ("Two Words", "x", ["a"] * 3, "d.", "", "")
        try:
            self.assertTrue(listings.listing_problems("ZZ"))
        finally:
            del listings.LISTINGS["ZZ"]


class BuildTest(unittest.TestCase):
    def test_batches_mix_all_sets(self):
        order = build.batch_order(STOCK)
        self.assertEqual(sorted(s.fid for s in order), sorted(s.fid for s in STOCK))
        for k in range(3):
            sets = {s.set for s in order[20 * k:20 * (k + 1)]}
            self.assertEqual(sets, set(registry.STOCK_SETS))

    def test_refuses_output_inside_the_code_folder(self):
        with self.assertRaises(SystemExit):
            build.main(["--out", os.path.join(HERE, "out-test"), "--seed", "1"])
        self.assertFalse(os.path.exists(os.path.join(HERE, "out-test")))


def _handover(notes=None, strokes=None):
    order = build.batch_order(STOCK)
    batches = [("adobe-stock-batch%d.csv" % (k + 1), order[20 * k:20 * (k + 1)]) for k in range(3)]
    return handover.handover_text(batches, POD, notes, strokes)


class HandoverTest(unittest.TestCase):
    def test_text(self):
        text = _handover()
        self.assertIn("adobe-stock-batch1.csv", text)
        self.assertIn("זה לא ייעוץ מס", text)
        self.assertRegex(text, r"[֐-׿]")
        self.assertNotRegex(text, "/tmp/|/home/|" + "scratch" + "pad")

    def test_ai_label_and_dark_garments(self):
        text = _handover()
        self.assertIn("סמן `Created using generative AI tools` בכל 60 הקבצים", text)
        self.assertIn("את הקוד שמצייר את העיצובים כתב Claude, כלי AI, לפי מפרט טקסט", text)
        self.assertIn("אל תסמן `People and Property are fictional`", text)
        self.assertIn(listings.DARK_GARMENTS, text)
        self.assertNotIn("לא מסומנת", text)

    def test_types_batches_and_listings_come_from_the_code(self):
        text = _handover()
        n_pat = sum(1 for sp in STOCK if sp.stock_type == "seamless pattern")
        n_scene = sum(1 for sp in STOCK if sp.stock_type == "scene or subject")
        self.assertIn("%d דוגמאות שחוזרות בלי תפר ו-%d סצנות ונושאים" % (n_pat, n_scene), text)
        # the accepted-types note, the CF and GR tiles and the GR risk line
        self.assertIn("כל הקבצים בסדרות qg, pg ו-ss, וגם cf01, cf02, cf04 עד cf07, cf09, cf10 ו-gr05", text)
        self.assertIn("הנופים cf03 ו-cf08, הפאזלים (pp) והקישוטים (gr חוץ מ-gr05)", text)
        self.assertIn("לא אומת: ש-Adobe רואה בקישוטים של gr נושא", text)
        self.assertIn("-tiled-sheet.png", text)
        self.assertIn("- שבוע 1: `adobe-stock-batch1.csv` עם qg01 עד qg04, pg01 עד pg04, cf01 עד cf03,", text)
        for k, sp in enumerate(POD, 1):
            title = listings.LISTINGS[sp.fid][0]
            self.assertIn("**%d. `%s`**\n\nTitle: `%s`" % (k, sp.filename, title), text)
        self.assertIn("השאר רק `t-shirt`, `mug`, `tote bag`, `poster`. בלי מדבקות", text)
        # a design with thick lines gets a sticker, and every block then names its products
        text = _handover(strokes={"TP02": 60})
        self.assertIn("Products: `t-shirt, mug, tote bag, poster, sticker`", text)

    def test_owner_notes_fill_the_lines(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "notes.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"title": "TITLE-T", "tax_form": "TAX-LINE-X", "tax_note": "NOTE-LINE-Y",
                           "money": ["MONEY-{stock}"], "open_items": ["OPEN-Z"], "private_words": ["SECRET-W"]}, fh)
            notes = handover.load_notes(p)
            self.assertIn("secret-w", handover.private_words(p))
        text = _handover(notes)
        self.assertTrue(text.startswith("# TITLE-T\n"))
        self.assertIn("3. TAX-LINE-X", text)
        self.assertIn("\nNOTE-LINE-Y\n", text)
        self.assertIn("- MONEY-60", text)
        self.assertRegex(text, r"\n6\. OPEN-Z\n")
        self.assertIn(handover.GENERIC["payout"], text)
        self.assertNotIn("SECRET-W", text)
        self.assertNotIn(handover.GENERIC["money"][0], text)
        with self.assertRaises(ValueError):
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, "bad.json")
                with open(p, "w", encoding="utf-8") as fh:
                    json.dump({"pasword": "x"}, fh)
                handover.load_notes(p)

    def test_public_code_holds_no_private_words(self):
        # the words come from outside the repository: DESIGNCAT_PRIVATE_WORDS and the
        # "private_words" list of the owner-notes file (as verify B3 reads them)
        words = handover.private_words(os.environ.get("DESIGNCAT_OWNER_NOTES"))
        if not words:
            self.skipTest("no private-word list: set DESIGNCAT_PRIVATE_WORDS or DESIGNCAT_OWNER_NOTES")
        for dp, dn, fn in os.walk(HERE):
            dn[:] = [x for x in dn if x not in ("__pycache__", ".git")]
            for f in fn:
                if not f.endswith((".py", ".md", ".cjs", ".txt")):
                    continue
                with open(os.path.join(dp, f), encoding="utf-8") as fh:
                    text = fh.read().lower()
                for w in words:
                    self.assertNotIn(w, text, os.path.join(dp, f))


if __name__ == "__main__":
    unittest.main()
