"""Store texts: placeholders, the wording rules, store pages, and the Hebrew handover
carrying every paste value."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bookstores import config, docs, money, pages, texts, verify  # noqa: E402

AUTHOR = "Pen Name Puzzles"
VALUES = {"puzzles": 120, "pages": 163, "names": "1,020", "birds": 415, "band": 30}


def all_values(key):
    return dict(VALUES, puzzles=480) if key == "library-bundle" else VALUES


class RuleTest(unittest.TestCase):
    def test_fill_refuses_a_left_over_placeholder(self):
        self.assertEqual(texts.fill("{puzzles} puzzles", {"puzzles": 90}), "90 puzzles")
        with self.assertRaises(ValueError):
            texts.fill("{puzzles} puzzles, {pages} pages", {"puzzles": 90})

    def test_banned_words_whole_words_only(self):
        self.assertIn("banned word 'best'", texts.rule_problems("The best sudoku"))
        self.assertIn("banned word 'iq'", texts.rule_problems("Raise your IQ"))
        self.assertEqual(texts.rule_problems("Bestow a quiz; liquid paper"), [])
        self.assertIn("exclamation mark", texts.rule_problems("Have fun!"))

    def test_another_stores_name_is_refused(self):
        self.assertTrue(texts.rule_problems("Also on Gumroad", "itch"))
        self.assertEqual(texts.rule_problems("Also on Gumroad", "gumroad"), [])
        self.assertTrue(texts.rule_problems("The paperback is on Amazon", "payhip"))

    def test_every_product_text_passes_on_every_store(self):
        for key in config.PRODUCTS:
            t = texts.product_texts(key, all_values(key), AUTHOR)
            self.assertTrue(t["description"].endswith(config.AI_LINES[config.PRODUCTS[key]["ai"]]))
            for store in config.STORE_ORDER:
                page = texts.store_page(store, key, t, ["a.pdf"], [])
                for field, value in page["paste"]:
                    self.assertEqual(texts.rule_problems(value, store), [], (key, store, field))


class StorePageTest(unittest.TestCase):
    def page(self, store, key):
        return texts.store_page(store, key, texts.product_texts(key, all_values(key), AUTHOR), [], [])

    def test_itch_paid_and_free(self):
        paid = dict(self.page("itch", "birdwatcher-printable")["paste"])
        self.assertEqual((paid["Pricing"], paid["Price (USD)"]), ("Paid", "3.99"))
        free = dict(self.page("itch", "sampler")["paste"])
        self.assertEqual(free["Pricing"], "$0 or donate")
        self.assertNotIn("Price (USD)", free)

    def test_gumroad_carries_the_refund_policy_on_paid_products(self):
        for key, product in config.PRODUCTS.items():
            if product["price_usd"] not in ("0", "0.00"):
                self.assertEqual(dict(self.page("gumroad", key)["paste"])["Refund policy"],
                                 config.REFUND_POLICY, key)

    def test_free_sampler_has_no_refund_policy(self):
        self.assertNotIn("Refund policy", dict(self.page("gumroad", "sampler")["paste"]))

    def test_sudoku_printable_grants_what_its_file_says(self):
        description = texts.product_texts("sudoku-ladder-printable", VALUES, AUTHOR)["description"]
        self.assertIn("print the pages as often as you like for your own use at home or in your own "
                      "classroom. Please do not share the file.", description)
        self.assertNotIn("household", description)

    def test_garden_discloses_ai_images_on_itch(self):
        settings = self.page("itch", "garden-nonograms-printable")["settings"]
        self.assertIn("AI disclosure: yes, AI-generated text and images", settings)

    def test_itch_declares_images_exactly_for_the_lines_that_name_them(self):
        for key, product in config.PRODUCTS.items():
            images = "AI disclosure: yes, AI-generated text and images" in self.page("itch", key)["settings"]
            self.assertEqual(images, product["ai"] in config.AI_IMAGES, key)

    def test_every_line_that_declares_images_names_the_ai_made_pictures(self):
        for ai in config.AI_IMAGES:
            line = config.AI_LINES[ai]
            self.assertRegex(line, r"(design|designs|pictures) (was|were) (laid out|designed) [^.]*by an "
                                   r"AI assistant", ai)

    def test_the_v2_paperbacks_answer_yes_on_images_so_every_product_says_so(self):
        # KDP image answer of the v2 paperbacks (2026-12-06): Yes for all four books
        said = {s: True for s in config.BOOKS}
        self.assertEqual(texts.ai_images_unsaid(said, list(config.PRODUCTS)), [])

    def test_a_product_that_hides_its_paperbacks_ai_images_is_named(self):
        keep = set(config.AI_IMAGES)
        try:
            config.AI_IMAGES.discard("sudoku")
            said = {"sudoku-ladder": True, "birdwatcher": False}
            keys = ["sudoku-ladder-printable", "birdwatcher-printable", "sampler"]
            self.assertEqual(texts.ai_images_unsaid(said, keys),
                             ["sudoku-ladder", "sudoku-ladder-printable"])
            self.assertEqual(texts.ai_images_unsaid({"sudoku-ladder": False}, keys), [])
        finally:
            config.AI_IMAGES.clear()
            config.AI_IMAGES.update(keep)

    def test_images_said_reads_the_kdp_answer(self):
        self.assertTrue(texts.images_said({"ai_disclosure": {"images": "Yes. AI-generated: the cover"}}))
        self.assertFalse(texts.images_said({"ai_disclosure": {"images": "No. The cover and every drawing"}}))
        self.assertFalse(texts.images_said({}))

    def test_the_sampler_and_bundle_hold_their_books(self):
        self.assertEqual(texts.product_books("sampler"), ["sudoku-ladder", "birdwatcher"])
        self.assertEqual(texts.product_books("library-bundle"), list(config.BOOKS))
        self.assertEqual(texts.product_books("garden-nonograms-printable"), ["garden-nonograms"])

    def test_bundle_points_to_each_files_own_licence(self):
        description = texts.product_texts("library-bundle", all_values("library-bundle"), AUTHOR)["description"]
        self.assertIn("Each PDF carries its personal licence on page 2.", description)
        self.assertNotIn("household", description)

    def test_every_picture_a_page_names_is_listed(self):
        page = self.page("itch", "library-bundle")
        self.assertEqual(verify.named_images(page),
                         ["cover-630x500.png"] + ["shot-%d.png" % n for n in range(1, 5)])

    def test_unknown_store(self):
        with self.assertRaises(ValueError):
            texts.store_page("etsy", "sampler", texts.product_texts("sampler", VALUES, AUTHOR), [], [])


class HandoverTest(unittest.TestCase):
    PRINTABLES = {"sudoku-ladder": {"editions": {"letter": {
        "howto_page": 3, "first_puzzle_page": 6, "lesson_pages": [5, 30, 55]}}}}

    def test_review_gate_lists_the_pages_to_read(self):
        text = "\n".join(docs.review_gate(self.PRINTABLES))
        self.assertIn("printables/sudoku-ladder/sudoku-ladder-letter.pdf`: עמודים 3-5, 30, 55", text)
        self.assertIn("drafted with an AI assistant and edited", text)
        for line in config.AI_LINES.values():
            self.assertIn("drafted with an AI assistant and edited", line)

    def handover(self, country=""):
        products = {"p": {"name": "P", "price_usd": "3.99"}}
        lulu_info = {"birdwatcher": {"price": money.lulu_row("B", (6, 9), 120, "10.99")}}
        return docs.handover_he([], [], products, lulu_info, None, AUTHOR, country=country)

    def test_gate_zero_comes_only_from_the_owner_notes(self):
        self.assertNotIn("שער 0", self.handover())
        products = {"p": {"name": "P", "price_usd": "3.99"}}
        lulu_info = {"birdwatcher": {"price": money.lulu_row("B", (6, 9), 120, "10.99")}}
        notes = ["first note", "second note"]
        text = docs.handover_he([], [], products, lulu_info, None, AUTHOR, owner_notes=notes)
        self.assertIn("## שער 0", text)
        for note in notes:
            self.assertIn("- " + note, text)

    def test_handover_sends_the_owner_to_every_picture(self):
        handover = self.handover()
        for folder in ("lulu/*/previews", "printables/*/previews", "stores/<חנות>/<מוצר>/"):
            self.assertIn(folder, handover)

    def test_the_seller_country_appears_only_when_given(self):
        for text in (docs.where_md(), self.handover()):
            self.assertNotIn("Freedonia", text)
        self.assertIn("not available to authors in Freedonia", docs.where_md("Freedonia"))
        self.assertIn("Payhip needs a business PayPal for Freedonia", docs.where_md("Freedonia"))
        self.assertIn("Freedonia", self.handover("Freedonia"))

    def test_every_paste_value_is_in_the_handover_verbatim(self):
        pages, products = [], {}
        for key in config.PRODUCTS:
            t = texts.product_texts(key, all_values(key), AUTHOR)
            products[key] = {"name": t["name"], "price_usd": t["price_usd"], "values": VALUES, "files": []}
            for store in config.STORE_ORDER:
                pages.append(texts.store_page(store, key, t, ["printables/x.pdf"], ["image.png"]))
        pb = {"slug": "birdwatcher", "book": {"trim_in": [6, 9]},
              "meta": {"title": "Birdwatcher's Word Search", "subtitle": "90 Large-Print Puzzles",
                       "description": "A word search book.", "keywords": ["a", "b", "c", "d", "e", "f", "g"]}}
        row = money.lulu_row(pb["meta"]["title"], (6, 9), 120, "10.99")
        listing = texts.lulu_listing(pb, row, AUTHOR)
        handover = docs.handover_he(pages, [listing], products, {"birdwatcher": {"price": row}}, None, AUTHOR,
                                    printables=self.PRINTABLES, country="Freedonia")
        values = texts.paste_values(pages + [listing])
        self.assertGreater(len(values), 50)
        for value in values:
            self.assertIn(value, handover)

    def test_lulu_description_drops_large_print_throughout(self):
        text, changes = texts.lulu_description("Intro.\n\nLarge print throughout: big digits.")
        self.assertEqual(text, "Intro.\n\nLarge-print puzzles: big digits.")
        self.assertEqual([c[:2] for c in changes], [["Large print throughout:", "Large-print puzzles:"]])
        self.assertEqual(texts.lulu_description("No claim here.")[1], [])

    def test_lulu_listing_refuses_non_latin_titles(self):
        pb = {"slug": "birdwatcher", "book": {"trim_in": [6, 9]},
              "meta": {"title": "חידות", "subtitle": "x", "description": "d", "keywords": []}}
        row = money.lulu_row("x", (6, 9), 120, "10.99")
        with self.assertRaises(ValueError):
            texts.lulu_listing(pb, row, AUTHOR)


class ReadmeTest(unittest.TestCase):
    def test_title_page_note_names_the_first_book_page(self):
        self.assertEqual(pages.title_page_note(2), "Page 3 is the paperback’s own title page; the size "
                                                    "it names is that of the printed book.")

    def test_only_the_bird_book_names_a_size_on_its_title_page(self):
        for slug, book in config.BOOKS.items():
            flagged = book.get("printable_title_page_names_size", False)
            self.assertEqual(flagged, bool(book.get("printable_subtitle_cut")), slug)


if __name__ == "__main__":
    unittest.main()
