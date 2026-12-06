"""The daily selection: the fixed filter and order, one plan per product, the same output for
the same input."""
import json
import unittest

from deals import choose, cli
from tests.helpers import DAY, WEEK, Case, row


class Plan(Case):
    def test_order_is_rating_then_sold_then_a_list_price_before_a_sale_price(self):
        self.write_pool([
            row("101", rating=4.7, sold_floor=10000, query="laptop stand"),
            row("102", rating=4.9, sold_floor=1000, query="desk organizer"),
            row("103", rating=4.9, sold_floor=5000, price_usd=3.0, price_kind="sale", query="shoe organizer"),
            row("104", rating=4.9, sold_floor=5000, price_usd=40.0, query="drawer organizer"),
            row("105", rating=4.9, sold_floor=7000, price_usd=9.0, price_kind="sale"),
        ])
        self.assertEqual(self.plan()[0], 0)
        # 104 costs 37 dollars more than 103 and still comes first: a list price before a sale price.
        self.assertEqual(self.ids(), ["105", "104", "103", "102", "101"])

    def test_the_lower_price_is_not_a_key_of_the_order(self):
        """Rows equal in rating, "sold" and price kind are ordered by the day's hash, not by price:
        over several days the cheapest row is not always first."""
        rows = [row(str(150 + n), price_usd=3.0 + 4 * n, query=q)
                for n, q in enumerate(["phone stand", "laptop stand", "desk organizer", "shoe organizer"])]
        self.write_pool(rows)
        firsts = set()
        for day in ("2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"):
            out = self.tmp / f"out-{day}"
            self.assertEqual(self.run_cli("plan", "--week", WEEK, "--date", day, "--count", "1", "--out", str(out))[0], 0)
            firsts.add(json.loads((out / day / "posts.json").read_text(encoding="utf-8"))[0]["product_id"])
        self.assertGreater(len(firsts), 1)

    def test_low_rating_low_sales_low_price_and_missing_rating_are_never_chosen(self):
        self.write_pool([
            row("201", rating=None, sold_floor=10000), row("202", rating=4.5, sold_floor=10000),
            row("203", rating=5.0, sold_floor=499), row("204", rating=4.6, sold_floor=500),
            row("205", rating=5.0, sold_floor=20000, price_usd=0.59, price_kind="sale", query="laptop stand"),
            row("206", rating=5.0, sold_floor=20000, price_usd=2.99, query="desk organizer"),
            row("207", rating=4.6, sold_floor=500, price_usd=3.0, query="shoe organizer"),
        ])
        self.assertEqual(self.plan("--count", "20")[0], 0)
        self.assertEqual(sorted(self.ids()), ["204", "207"])

    def test_a_price_under_three_dollars_is_never_posted_however_good_its_numbers(self):
        self.assertEqual(cli._config()["min_price_usd"], 3.0)
        self.write_pool([row("211", rating=5.0, sold_floor=50000, price_usd=2.99, price_kind="sale"),
                         row("212", rating=5.0, sold_floor=50000, price_usd=0.5, query="laptop stand")])
        code, _, said = self.plan("--count", "20")
        self.assertEqual(code, 2, said)   # nothing left for the day: refused, nothing written
        self.assertEqual(self.out_files(), [])
        self.write_pool([row("211", rating=5.0, sold_floor=50000, price_usd=2.99, price_kind="sale"),
                         row("213", rating=4.6, sold_floor=500, price_usd=3.0, query="laptop stand")])
        self.assertEqual(self.plan("--count", "20")[0], 0)
        self.assertEqual(self.ids(), ["213"])

    def test_a_listing_title_with_a_banned_word_is_never_posted(self):
        """The real title from the 2026-11-29 pool: a phone shaker that fakes a step count."""
        shaker = "Phone Swing Shaker Pedometer Step Counter Mobile Wiggler"
        self.write_pool([row("221", title=shaker, rating=4.9, sold_floor=5000, price_usd=3.09, price_kind="sale"),
                         row("222", rating=4.6, query="laptop stand")])
        self.assertEqual(self.plan("--count", "20")[0], 0)
        self.assertEqual(self.ids(), ["222"])
        self.assertNotIn("221", "".join(p.read_text(encoding="utf-8") for p in self.out_files()))
        self.assertEqual(choose.banned_listing(shaker, cli._config()).lower(), "shaker")

    def test_banned_listing_words_are_whole_words_and_ignore_case(self):
        cfg = cli._config()
        self.assertLessEqual({"pedometer", "step counter", "wiggler", "shaker", "fake", "replica", "spy",
                              "hidden camera", "tracker for people", "weapon", "knife", "vape", "e-cigarette",
                              "adult", "medical", "supplement", "pill"}, set(cfg["listing_banned_words"]))
        for title in ("PEDOMETER clip for walking", "Mini Step-Counter", "Hidden  Camera Clock", "E Cigarette Case",
                      "Kitchen Knife Holder", "Weekly Pill Box", "GPS Tracker for People and Kids", "spy pen"):
            self.assertIsNotNone(choose.banned_listing(title, cfg), title)
        for title in ("Decorative Pillow Cover", "Spyglass Toy", "Folding Phone Stand", "Shakerless Lid",
                      "Adulting Mug"):
            self.assertIsNone(choose.banned_listing(title, cfg), title)

    def test_shown_shipping_comes_before_assumed_shipping(self):
        self.write_pool([
            row("231", rating=5.0, sold_floor=20000),                                  # shipping assumed
            row("232", rating=4.6, sold_floor=500, ship_usd=0.0, ship_assumed=False, query="laptop stand"),
            row("233", rating=4.8, sold_floor=1000, query="desk organizer"),           # shipping assumed
            row("234", rating=4.7, sold_floor=900, ship_usd=1.2, ship_assumed=False, query="shoe organizer"),
        ])
        self.assertEqual(self.plan("--count", "4")[0], 0)
        # Shown shipping first (then rating), then assumed shipping (then rating).
        self.assertEqual(self.ids(), ["234", "232", "231", "233"])

    def test_without_prefer_shown_shipping_the_rating_leads(self):
        cfg = {**cli._config(), "prefer_shown_shipping": False}
        rows = [row("241", rating=5.0), row("242", rating=4.6, ship_assumed=False, ship_usd=0.0, query="laptop stand")]
        self.assertEqual([r["product_id"] for r in choose.choose(rows, DAY, 2, cfg)], ["241", "242"])
        cfg["prefer_shown_shipping"] = True
        self.assertEqual([r["product_id"] for r in choose.choose(rows, DAY, 2, cfg)], ["242", "241"])

    def test_at_most_four_products_of_one_query_in_any_seven_days(self):
        self.write_pool([row(str(350 + n), rating=5.0) for n in range(12)]
                        + [row(str(380 + n), rating=4.6, query="laptop stand") for n in range(12)])
        # Two of each a day until the week's four are used; then nothing, and the day is refused,
        # until the first day is seven days back.
        expected = {"2026-11-30": 2, "2026-12-01": 2, "2026-12-02": 0, "2026-12-03": 0, "2026-12-06": 0,
                    "2026-12-07": 2, "2026-12-08": 2}
        for day, count in expected.items():
            code = self.plan(day=day)[0]
            if count == 0:
                self.assertEqual(code, 2, day)
                self.assertFalse((self.out / day).exists())
                continue
            self.assertEqual(code, 0, day)
            queries = [post["query"] for post in self.posts(day)]
            self.assertEqual((queries.count("phone stand"), queries.count("laptop stand")), (count, count), day)

    def test_the_week_around_a_day_counts_later_days_too(self):
        """Planning an earlier day again, after later days were planned, keeps the same limit."""
        self.write_pool([row(str(450 + n), rating=5.0) for n in range(8)])
        for day in ("2026-12-02", "2026-12-03"):
            self.assertEqual(self.plan(day=day)[0], 0)
        self.assertEqual(self.plan(day="2026-12-01")[0], 2)   # the two later days already hold the week's four
        self.assertEqual(self.plan(day="2026-12-02")[0], 0)   # a day's own plan does not count against itself
        self.assertEqual(len(self.ids("2026-12-02")), 2)

    def test_at_most_two_products_of_one_query_a_day(self):
        self.write_pool([row(str(300 + n), rating=5.0) for n in range(6)] + [row("399", rating=4.6, query="laptop stand")])
        self.plan()
        queries = [post["query"] for post in self.posts()]
        self.assertEqual(queries.count("phone stand"), 2)
        self.assertEqual(queries.count("laptop stand"), 1)

    def test_the_plan_says_how_many_posts_carry_only_the_product_type(self):
        self.write_pool([row("321"), row("322", query="laptop stand")])
        titles = self.tmp / "he.json"
        titles.write_text(json.dumps({"321": "מעמד מתקפל לטלפון"}, ensure_ascii=False), encoding="utf-8")
        self.assertIn("בלי שם שאדם כתב: 2.", self.plan()[1])
        self.assertIn("בלי שם שאדם כתב: 1.", self.plan("--titles", str(titles))[1])

    def test_the_default_is_five_posts_a_day(self):
        queries = ["phone stand", "laptop stand", "desk organizer", "shoe organizer"]
        self.write_pool([row(str(400 + n), query=queries[n % 4]) for n in range(12)])
        self.plan()
        self.assertEqual(len(self.ids()), 5)

    def test_the_same_input_gives_the_same_bytes(self):
        self.write_pool([row(str(500 + n), query=q) for n, q in enumerate(["phone stand", "laptop stand"] * 4)])
        self.plan()
        first = {p.name: p.read_bytes() for p in self.out_files()}
        self.plan()
        self.assertEqual({p.name: p.read_bytes() for p in self.out_files()}, first)
        other = self.tmp / "out2"
        self.run_cli("plan", "--week", WEEK, "--date", DAY, "--out", str(other))
        self.assertEqual((other / DAY / "posts.json").read_bytes(), first["posts.json"])

    def test_equal_rows_are_ordered_by_the_day_not_by_the_file(self):
        rows = [row(str(600 + n), query=q) for n, q in enumerate(["phone stand", "laptop stand", "desk organizer"] * 2)]
        self.write_pool(rows)
        self.plan("--count", "3")
        first = self.ids()
        self.write_pool(list(reversed(rows)))
        self.plan("--count", "3")
        self.assertEqual(self.ids(), first)

    def test_a_product_is_planned_for_one_day_only_and_never_after_it_was_sent(self):
        self.write_pool([row(str(700 + n), query=q) for n, q in enumerate(["phone stand", "laptop stand"] * 3)])
        self.plan("--count", "2")
        self.plan("--count", "2", day="2026-12-02")
        self.assertEqual(set(self.ids()) & set(self.ids("2026-12-02")), set())
        (self.out / "posted.jsonl").write_text(
            json.dumps({"date": "2026-11-30", "week": WEEK, "product_id": "704", "message_id": 1}) + "\n", encoding="utf-8")
        self.plan("--count", "6", day="2026-12-03")
        third = self.ids("2026-12-03")
        self.assertNotIn("704", third)
        self.assertEqual(set(third) & (set(self.ids()) | set(self.ids("2026-12-02"))), set())

    def test_a_day_whose_posts_went_out_is_closed(self):
        self.write_pool([row("801"), row("802", query="laptop stand")])
        self.plan()
        before = (self.out / DAY / "posts.json").read_bytes()
        (self.out / "posted.jsonl").write_text(
            json.dumps({"date": DAY, "week": WEEK, "product_id": "801", "message_id": 1}) + "\n", encoding="utf-8")
        self.assertEqual(self.plan()[0], 2)
        self.assertEqual((self.out / DAY / "posts.json").read_bytes(), before)

    def test_planning_again_keeps_the_links_already_given(self):
        self.write_pool([row("901"), row("902", query="laptop stand")])
        self.plan()
        self.run_cli("links", "--file", str(self.write_links(["901"])))
        self.plan()
        self.assertEqual({p["product_id"]: p.get("link") for p in self.posts()},
                         {"901": "https://s.click.aliexpress.com/e/_fixture901", "902": None})

    def test_an_old_pool_or_a_day_before_the_week_is_refused(self):
        self.write_pool([row("1001")])
        self.assertEqual(self.plan(day="2026-12-09")[0], 0)   # 10 days after the week's Sunday
        self.assertEqual(self.plan(day="2026-12-10")[0], 2)   # 11 days
        self.assertEqual(self.plan(day="2026-11-28")[0], 2)
        self.assertFalse((self.out / "2026-12-10").exists())

    def test_a_week_is_named_by_its_sunday_and_the_newest_pool_is_the_default(self):
        self.write_pool([row("1101")])
        self.assertEqual(self.run_cli("plan", "--week", "2026-11-30", "--date", DAY)[0], 2)
        self.assertEqual(self.run_cli("plan", "--week", "29.11.2026", "--date", DAY)[0], 2)
        (self.pool_dir / f"{WEEK}.repeats.jsonl").write_text("", encoding="utf-8")
        self.assertEqual(self.run_cli("plan", "--date", DAY)[0], 0)
        self.assertEqual(self.posts()[0]["week"], WEEK)

    def test_no_suitable_product_is_refused_with_nothing_written(self):
        self.write_pool([row("1201", rating=None)])
        self.assertEqual(self.plan()[0], 2)
        self.assertEqual(self.out_files(), [])

    def test_a_torn_or_misshapen_pool_is_unreadable(self):
        good = json.dumps(row("1301")) + "\n"
        bad_rows = ['{"product_id": "13', json.dumps({**row("1302"), "price_usd": "4"}) + "\n",
                    json.dumps({**row("1303"), "url_path": "/search/x"}) + "\n",
                    json.dumps({k: v for k, v in row("1304").items() if k != "sold_floor"}) + "\n"]
        for bad in bad_rows:
            (self.pool_dir / f"{WEEK}.jsonl").write_text(good + bad, encoding="utf-8")
            self.assertEqual(self.plan()[0], 3, bad)
            self.assertEqual(self.out_files(), [])
        (self.pool_dir / f"{WEEK}.jsonl").unlink()
        self.assertEqual(self.plan()[0], 3)

    def test_an_unknown_query_has_no_hebrew_name_and_is_refused(self):
        self.write_pool([row("1401", query="garden hose")])
        code, _, said = self.plan()
        self.assertEqual(code, 2)
        self.assertEqual(self.out_files(), [])

    def test_hebrew_names_from_the_titles_file(self):
        self.write_pool([row("1501"), row("1502", query="laptop stand")])
        titles = self.tmp / "he.json"
        titles.write_text(json.dumps({"1501": "מעמד מתקפל לטלפון"}, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.plan("--titles", str(titles))[0], 0)
        self.assertEqual({p["product_id"]: p["title_he"] for p in self.posts()},
                         {"1501": "מעמד מתקפל לטלפון", "1502": "מעמד למחשב נייד"})

    def test_planning_again_without_the_titles_file_keeps_the_hebrew_names(self):
        self.write_pool([row("1551"), row("1552", query="laptop stand")])
        titles = self.tmp / "he.json"
        titles.write_text(json.dumps({"1551": "מעמד מתקפל לטלפון"}, ensure_ascii=False), encoding="utf-8")
        self.plan("--titles", str(titles))
        first = (self.out / DAY / "posts.json").read_bytes()
        self.assertEqual(self.plan()[0], 0)
        self.assertEqual((self.out / DAY / "posts.json").read_bytes(), first)

    def test_a_hebrew_name_with_a_banned_word_or_an_exclamation_mark_is_refused(self):
        self.write_pool([row("1601")])
        titles = self.tmp / "he.json"
        for name in ("מעמד מומלץ לטלפון", "מעמד לטלפון!", "המעמד הכי זול", "שורה\nשנייה", "א" * 81, "",
                     "מעמד עמיד לטלפון", "מעמד אוניברסלי", "מעמד Premium", "מעמד תואם MagSafe"):
            titles.write_text(json.dumps({"1601": name}, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(self.plan("--titles", str(titles))[0], 2, name)
            self.assertEqual(self.out_files(), [])

    def test_the_plan_never_carries_the_paper_stores_resale_numbers(self):
        self.write_pool([row("1701", planned_price_ils=123.0, margin=0.4567)])
        self.plan()
        written = "".join(p.read_text(encoding="utf-8") for p in self.out_files())
        self.assertNotIn("planned_price_ils", written)
        self.assertNotIn("margin", written)
        self.assertNotIn("123", written)
        self.assertNotIn("4567", written)

    def test_the_owners_list_of_plain_product_addresses(self):
        self.write_pool([row("1801", rating=5.0), row("1802", query="laptop stand")])
        self.plan()
        self.assertEqual((self.out / DAY / "links-needed.txt").read_text(encoding="utf-8"),
                         "https://www.aliexpress.com/item/1801.html\nhttps://www.aliexpress.com/item/1802.html\n")


if __name__ == "__main__":
    unittest.main()
