"""The Hebrew post: the advertisement line first, only the pool row's numbers, no pressure, and
none of the seller's own words."""
import json
import re
import unittest

from deals import cli, text
from tests.helpers import DAY, LRI, PDI, Case, amount, bare, row

CFG = cli._config()
LINK = "https://s.click.aliexpress.com/e/_fixture"
# Three listing titles as the pool holds them, and one made of the other words a seller uses:
# each carries a claim nobody checked.
SELLER_TITLES = [
    "Pet Hair Removal Comb Automatic Shedding Brush Durable Stainless Steel Cat Grooming Tool For Removing "
    "Loose Pet Fur Daily Care",
    "Phone Stand Japan NH35 Movement MagSafe Ring Phone Stand Holder Kickstand Compatible with MagSafe "
    "Magnets Accessories for iPhone 17 16 15 14 13 Pro Max Air Plus",
    "Universal Laptop Stand for All Notebooks - Compatible with MacBook Pro 13/15, MacBook Air, Lenovo, "
    "Samsung/More",
    "Luxury Premium Waterproof Leather Car Seat Storage Bag Universal Fit for Most Car Models",
]
SELLER_WORDS = ("durable", "stainless", "nh35", "magsafe", "compatible", "macbook", "universal", "notebooks",
                "luxury", "premium", "waterproof", "leather", "movement", "japan", "iphone", "lenovo", "samsung")


def post(**over) -> dict:
    base = {"product_id": "1", "date": DAY, "week": "2026-11-29", "query": "phone stand", "title_he": "מעמד לטלפון",
            "listing_title": "Folding Stand", "price_usd": 4.2, "price_kind": "regular", "ship_usd": 5.0,
            "ship_assumed": True, "sold_floor": 1000, "rating": 4.8, "usd_ils": 3.3,
            "url": "https://www.aliexpress.com/item/1.html"}
    return {**base, **over}


class PostText(unittest.TestCase):
    def test_the_whole_post(self):
        self.assertEqual(text.post_text(post(price_usd=8.19, price_kind="sale", usd_ils=3.293, sold_floor=10000,
                                             rating=4.9), CFG, LINK), "\n".join([
            "פרסומת | קישור שותפים של AliExpress. קנייה דרך הקישור מזכה אותנו בעמלה.",
            "מעמד לטלפון",
            f"מחיר: {amount('8.19$')} (בערך {amount('₪27')}, לפי שער 3.293) · מחיר מבצע כפי שהוצג",
            f"משלוח: לא הוצג בעמוד החיפוש. הערכה גסה שלנו: כ-{amount('5$')}",
            f"סה\"כ משוער עם משלוח: כ-{amount('₪43')}",
            "נמכרו: 10,000 ומעלה · דירוג 4.9 (כפי שהוצגו בעמוד החיפוש בשבוע של 29.11.2026)",
            "התיאור לפי כותרת המוצר באתר; לא בדקנו את המוצר בעצמנו.",
            "המחיר משתנה ולפעמים מותנה בתנאי מבצע. בדקו אותו בעמוד לפני הקנייה.",
            LINK,
        ]))

    def test_the_post_as_a_reader_sees_it(self):
        self.assertEqual(bare(text.post_text(post(), CFG, LINK)).splitlines()[2:5], [
            "מחיר: 4.20$ (בערך ₪14, לפי שער 3.3) · מחיר רגיל כפי שהוצג",
            "משלוח: לא הוצג בעמוד החיפוש. הערכה גסה שלנו: כ-5$",
            "סה\"כ משוער עם משלוח: כ-₪30",
        ])

    def test_the_sellers_title_is_not_part_of_the_post(self):
        for title in SELLER_TITLES:
            body = text.post_text(post(listing_title=title), CFG, LINK).lower()
            for word in SELLER_WORDS:
                self.assertNotIn(word, body, title)
        self.assertNotIn("Folding Stand", text.post_text(post(), CFG, LINK))

    def test_a_regular_price_is_not_called_a_sale(self):
        body = text.post_text(post(), CFG, LINK)
        self.assertNotIn("מחיר מבצע", body)
        self.assertIn("מחיר רגיל כפי שהוצג", body)

    def test_shipping_is_an_estimate_only_when_the_page_did_not_show_it(self):
        self.assertIn("הערכה", text.ship_line(post()))
        shown = text.ship_line(post(ship_usd=0.0, ship_assumed=False))
        self.assertEqual(shown, f"משלוח: {amount('0$')} כפי שהוצג בעמוד החיפוש")
        self.assertNotIn("הערכה", shown)

    def test_the_total_is_the_price_with_shipping_in_shekels(self):
        self.assertEqual(text.total_shekels(post(price_usd=0.59, usd_ils=3.293)), 18)   # 5.59 * 3.293 = 18.4
        self.assertEqual(text.total_shekels(post(price_usd=8.19, usd_ils=3.293)), 43)   # 13.19 * 3.293 = 43.4
        self.assertEqual(text.total_shekels(post(price_usd=4.0, ship_usd=0.0, usd_ils=3.0)), 12)
        self.assertEqual(text.total_shekels(post(price_usd=0.5, ship_usd=0.0, usd_ils=3.0)), 2)   # 1.5, half up
        self.assertEqual(text.total_line(post(price_usd=0.59, usd_ils=3.293)), f"סה\"כ משוער עם משלוח: כ-{amount('₪18')}")
        # The total stands right under the shipping line it is built from.
        lines = text.post_text(post(), CFG, LINK).splitlines()
        self.assertEqual(lines.index(text.total_line(post())), lines.index(text.ship_line(post())) + 1)

    def test_every_amount_is_its_own_left_to_right_run(self):
        """A currency sign is never left bare in a Hebrew line: each amount sits between the
        isolate marks, and the marks are balanced and hold nothing but the amount."""
        for planned in (post(), post(price_usd=70.0), post(ship_usd=0.0, ship_assumed=False, price_kind="sale")):
            body = text.post_text(planned, CFG, LINK)
            self.assertEqual(body.count(LRI), body.count(PDI))
            runs = re.findall(f"{LRI}(.*?){PDI}", body)
            self.assertGreaterEqual(len(runs), 4)
            for run in runs:
                self.assertRegex(run, r"^(\d+(\.\d\d)?\$|₪\d+)$")
            outside = re.sub(f"{LRI}.*?{PDI}", "", body).replace(LINK, "")
            self.assertNotIn("$", outside)
            self.assertNotIn("₪", outside)

    def test_the_vat_line_is_there_exactly_from_the_ceiling_and_says_so(self):
        line = f"בהזמנה של {amount('75$')} ומעלה חל מע\"מ 18% בייבוא (נכון ל-01.06.2026)."
        self.assertEqual(text.vat_line(CFG), line)
        self.assertNotRegex(line, r"(^|\s)מעל\s")  # the rule is "75 or more", so the words are not "above 75"
        for price, ship, expected in ((69.99, 5.0, False), (70.0, 5.0, True), (74.99, 0.0, False), (75.0, 0.0, True),
                                      (120.0, 5.0, True)):
            body = text.post_text(post(price_usd=price, ship_usd=ship), CFG, LINK)
            self.assertEqual(line in body.splitlines(), expected, (price, ship))
            self.assertEqual("מע\"מ" in body, expected)

    def test_shekels_are_rounded_half_up_and_never_zero(self):
        self.assertEqual(text.shekels(post(price_usd=0.5, usd_ils=3.0)), 2)   # 1.5
        self.assertEqual(text.shekels(post(price_usd=2.5, usd_ils=1.0)), 3)
        self.assertEqual(text.shekels(post(price_usd=0.01, usd_ils=3.3)), 1)
        self.assertEqual(text.shekels(post(price_usd=64.99, usd_ils=3.293)), 214)

    def test_money_and_rate(self):
        self.assertEqual([text.money(v) for v in (5.0, 0.91, 12.5, 75, 1234.0)], ["5", "0.91", "12.50", "75", "1234"])
        self.assertEqual([text.rate(post(usd_ils=v)) for v in (3.293, 3.3, 3.0, 3.29349)], ["3.293", "3.3", "3", "3.293"])

    def test_without_a_link_the_post_says_so_and_holds_no_address(self):
        body = text.post_text(post(), CFG, None)
        self.assertEqual(body.splitlines()[-1], "[אין עדיין מזהה שותפים: הקישור יתווסף לפני השליחה]")
        self.assertNotIn("http", body)

    def test_problem_names_what_may_not_be_posted(self):
        self.assertIsNone(text.problem(text.post_text(post(), CFG, LINK), CFG))
        self.assertEqual(text.problem("מעמד!", CFG), "סימן קריאה")
        for word in text.BANNED:
            self.assertIn("מילה אסורה", text.problem(f"מעמד {word.upper()} לטלפון", CFG))
        self.assertEqual(text.problem("א" * 1000, CFG), "ארוך מדי")

    def test_a_product_name_makes_no_claim_that_nobody_checked(self):
        for name in ("מעמד מתקפל לטלפון", "מעמד אלומיניום מתקפל ומתכוונן למחשב נייד", "מחזיק טלפון מגנטי לרכב",
                     "מברשת טיפוח לחיות", *CFG["query_he"].values()):
            self.assertIsNone(text.name_problem(name, CFG), name)
        claims = ["מעמד עמיד לטלפון", "מעמד איכותי", "תיק יוקרתי לרכב", "מעמד פרימיום", "מעמד אוניברסלי למחשב נייד",
                  "כיסוי עמיד למים", "מעמד תואם לכל טלפון", "טבעת תואמת MagSafe", "מעמד ל-MacBook", "מעמד לאייפון",
                  "Durable stand", "מעמד Universal", "מעמד WATERPROOF", "מעמד Luxury", "טבעת NH35", "מעמד מקצועי",
                  "מעמד חזק במיוחד", "מעמד שמתאים לכל מחשב"]
        for name in claims:
            self.assertIn("טענה שלא נבדקה", text.name_problem(name, CFG) or "", name)
        self.assertEqual(text.name_problem("מעמד מומלץ", CFG), "מילה אסורה: מומלץ")  # the post's own rules come first
        self.assertEqual(text.name_problem("מעמד!", CFG), "סימן קריאה")

    def test_the_posts_own_lines_use_none_of_the_claim_words(self):
        body = bare(text.post_text(post(price_usd=80.0), CFG, None)).lower()
        for word in CFG["name_banned_words"]:
            self.assertNotIn(word.lower(), body, word)


class PlannedPosts(Case):
    """Every post the planner writes, over a pool with awkward rows."""

    def test_every_planned_post_keeps_the_rules(self):
        queries = list(CFG["query_he"])
        rows = [
            row("11", title="AMAZING Stand!!! Best Price! Free Shipping " + "Very Long Words " * 30, rating=5.0),
            row("12", price_usd=70.0, query=queries[1]),
            row("13", ship_usd=0.0, ship_assumed=False, price_kind="sale", query=queries[2]),
            row("14", sold_floor=10000, rating=4.6, query=queries[3]),
            row("15", rating=None, sold_floor=100000, query=queries[4]),
        ] + [row(str(20 + n), query=queries[5 + n % 5]) for n in range(10)]
        self.write_pool(rows)
        self.assertEqual(self.plan("--count", "20")[0], 0)
        posts = self.posts()
        self.assertNotIn("15", [p["product_id"] for p in posts])  # a row without a rating is never posted
        self.assertEqual(len(posts), 14)
        by_id = {r["product_id"]: r for r in rows}
        for planned in posts:
            for link in (None, "https://s.click.aliexpress.com/e/_fixture"):
                body = text.post_text(planned, CFG, link)
                self.assertTrue(body.startswith("פרסומת | קישור שותפים של AliExpress"))
                self.assertLess(len(body), 1000)
                self.assertNotIn("!", body)
                for word in text.BANNED:
                    self.assertNotIn(word, body.lower())
                source = by_id[planned["product_id"]]
                self.assertEqual('מע"מ' in body, source["price_usd"] + source["ship_usd"] >= 75)
                self.assertEqual("הערכה" in body, source["ship_assumed"])
                self.assertEqual("מחיר מבצע" in body, source["price_kind"] == "sale")
                self.assertIn(f"{source['sold_floor']:,} ומעלה", body)
                self.assertIn(f"דירוג {source['rating']:.1f}", body)
                self.assertIn(f"מחיר: {text.money(source['price_usd'])}$", bare(body))
                total = int((source["price_usd"] + source["ship_usd"]) * source["usd_ils"] + 0.5)
                self.assertIn(f"סה\"כ משוער עם משלוח: כ-₪{total}", bare(body).splitlines())
        preview = (self.out / DAY / "posts.txt").read_text(encoding="utf-8")
        self.assertEqual(preview.count("פרסומת | קישור שותפים של AliExpress"), 14)
        self.assertNotIn("!", preview)

    def test_the_sellers_title_reaches_no_post_no_dry_run_and_no_page(self):
        """The listing title is kept in the plan for the person who writes the Hebrew name, and
        nowhere else: not in the post, the preview file, the dry run or either page."""
        queries = list(CFG["query_he"])
        self.write_pool([row(str(31 + n), title=title, query=queries[n]) for n, title in enumerate(SELLER_TITLES)])
        self.assertEqual(self.plan()[0], 0)
        self.assertEqual(sorted(p["listing_title"] for p in self.posts()), sorted(SELLER_TITLES))
        self.run_cli("links", "--file", str(self.write_links(self.ids())))
        code, shown, said = self.run_cli("send", "--date", DAY, "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(self.run_cli("page", "--preview")[0], 0)
        self.assertEqual(self.run_cli("page")[0], 0)
        published = {"dry run": shown + said}
        for path in self.out_files():
            if path.name != "posts.json":
                published[str(path.relative_to(self.out))] = path.read_text(encoding="utf-8")
        self.assertIn(f"{DAY}/posts.txt", published)
        self.assertIn("preview/index.html", published)
        for name, body in published.items():
            for word in SELLER_WORDS:
                self.assertNotIn(word, body.lower(), (name, word))
        self.assertEqual(shown.count("מעמד לטלפון"), 1)  # the product is named in Hebrew only

    def test_a_name_kept_from_an_earlier_plan_is_checked_again(self):
        self.write_pool([row("41")])
        self.assertEqual(self.plan()[0], 0)
        posts = self.posts()
        posts[0]["title_he"] = "מעמד עמיד לטלפון"  # as an older plan file could hold it
        (self.out / DAY / "posts.json").write_text(json.dumps(posts, ensure_ascii=False), encoding="utf-8")
        code, _, said = self.plan()
        self.assertEqual(code, 2)
        self.assertIn("טענה שלא נבדקה", said)


if __name__ == "__main__":
    unittest.main()
