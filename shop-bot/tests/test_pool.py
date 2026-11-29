"""The weekly pool: the legal and price filters, the day-0 readings, and the page budget."""
import inspect
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from shopbot import journal, pool
from shopbot.config import load_config
from shopbot.pool import build_pool, excluded
from shopbot.sources.aliexpress import Product, Unreadable

WEEK = date(2026, 11, 30)
RATE = 3.5
CFG = {**load_config(), "queries": ["phone stand", "desk organizer"]}


def product(pid: str, title: str = "Aluminum Phone Stand Foldable Desk Holder Black", price=8.0, ship=0.0, sold=5000, kind="sale"):
    return Product(pid, title, price, kind, ship, sold, 4.5, f"/item/{pid}.html")


class FakeSearch:
    """Stands in for aliexpress.search: a page per (query, page), nothing for the rest; a page
    that is an exception is raised. Keeps what was asked for, in order."""

    def __init__(self, pages: dict):
        self.pages = pages
        self.asked = []

    def __call__(self, query, page):
        self.asked.append((query, page))
        found = self.pages.get((query, page), [])
        if isinstance(found, Exception):
            raise found
        return found


def fake_fx(today):
    return RATE


class PoolTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "pool"
        patch = mock.patch.object(pool, "POOL_DIR", self.dir)
        patch.start()
        self.addCleanup(patch.stop)

    def build(self, products, cfg=CFG):
        """The pool of a week whose first query's first page shows these products."""
        return build_pool(WEEK, cfg, search=FakeSearch({("phone stand", 1): products}), fx=fake_fx)

    def ids(self, products, cfg=CFG):
        return [row["product_id"] for row in self.build(products, cfg)]

    def test_excluded_categories_are_dropped(self):
        charger, toy, stand = product("1", "USB charger"), product("2", "kids toy"), product("3", "phone stand")
        self.assertEqual(excluded(charger, CFG), "chargers and power banks")
        self.assertEqual(excluded(toy, CFG), "toys and children's products")
        self.assertIsNone(excluded(stand, CFG))
        self.assertEqual(self.ids([charger, toy, stand]), ["3"])

    def test_keywords_match_whole_words_not_substrings(self):
        for title in ("Toyota Corolla Phone Stand", "Kidney Shaped Desk Organizer", "Stunning Marble Phone Stand"):
            with self.subTest(title=title):
                self.assertIsNone(excluded(product("1", title), CFG))
        for title in ("kids toy", "USB charger", "Fast USB Charger, 20W", "POWER BANK 10000mAh", "Plush Dog Toys Set"):
            with self.subTest(title=title):
                self.assertIsNotNone(excluded(product("1", title), CFG))

    def test_landed_75_or_more_is_dropped(self):
        under = product("1", price=74.99, ship=0.0)
        at = product("2", price=70.0, ship=5.0)
        over = product("3", price=80.0, ship=0.0)
        assumed = product("4", price=70.0, ship=None)  # the assumed shipping fee counts toward the landed cost
        self.assertEqual(CFG["landed_max_usd"], 75)
        self.assertEqual(self.ids([under, at, over, assumed]), ["1"])

    def test_unknown_sold_or_price_is_dropped(self):
        no_sold, no_price = product("1", sold=None), product("2", price=None, kind=None)
        self.assertEqual(self.ids([no_sold, no_price, product("3")]), ["3"])

    def test_unknown_shipping_is_costed_with_the_assumed_fee(self):
        rows = self.build([product("1", ship=None), product("2", ship=0.0), product("3", ship=1.25)])
        self.assertEqual(CFG["ship_usd_assumed"], 5.0)
        self.assertEqual(
            [(row["product_id"], row["ship_usd"], row["ship_assumed"], row["landed_usd"]) for row in rows],
            [("1", 5.0, True, 13.0), ("2", 0.0, False, 8.0), ("3", 1.25, False, 9.25)],
        )

    def test_no_planned_price_is_dropped(self):
        # 0.50 USD is 1.75 ILS; the lowest price, 9 ILS, is over 2.5x that.
        self.assertEqual(self.ids([product("1", price=0.5), product("2")]), ["2"])

    def test_pool_rows_carry_day0_readings_and_bands(self):
        title = "Aluminum Phone Stand Foldable Desk Holder Black"
        found = product("77", title, price=8.0, ship=None, sold=5000, kind="regular")
        search = FakeSearch({("desk organizer", 1): [product("1", "USB charger")], ("desk organizer", 2): [found]})
        rows = build_pool(WEEK, CFG, search=search, fx=fake_fx)
        self.assertEqual(
            rows,
            [
                {
                    "product_id": "77",
                    "title": title,
                    "price_usd": 8.0,
                    "price_kind": "regular",
                    "ship_usd": 5.0,
                    "ship_assumed": True,
                    "landed_usd": 13.0,
                    "sold_floor": 5000,
                    "usd_ils": RATE,
                    "planned_price_ils": 69.0,  # 13 USD is 45.50 ILS; 59 ILS leaves under 30%
                    "margin": 0.3088,
                    "queries": {"same_item": "Aluminum Phone Stand Foldable Desk", "same_type": "desk organizer"},
                    "query": "desk organizer",
                    "page": 2,
                    "sold_band": "1000-10000",
                    "price_band": "10-25",
                    "rating": 4.5,
                    "url_path": "/item/77.html",
                }
            ],
        )
        self.assertEqual(journal.read(self.dir / "2026-11-30.jsonl"), rows)

    def test_a_product_without_a_rating_is_kept_with_none(self):
        unrated = Product("5", "Aluminum Phone Stand", 8.0, "sale", 0.0, 5000, None, "/item/5.html")
        (row,) = self.build([unrated])
        self.assertEqual((row["rating"], row["url_path"]), (None, "/item/5.html"))

    def test_bands_follow_the_config_edges(self):
        rows = self.build(
            [product("1", price=9.99, sold=999), product("2", price=10.0, sold=1000), product("3", price=25.0, sold=10000)]
        )
        self.assertEqual(
            [(row["sold_band"], row["price_band"]) for row in rows],
            [("<1000", "<10"), ("1000-10000", "10-25"), ("10000+", "25-75")],
        )

    def test_the_pool_holds_no_zap_counts_and_takes_no_zap_reader(self):
        self.assertNotIn("zap", inspect.signature(build_pool).parameters)
        self.assertNotIn("zap_day0", self.build([product("1")])[0])

    def test_a_product_found_twice_is_kept_once_from_its_first_page(self):
        search = FakeSearch({("phone stand", 1): [product("1")], ("desk organizer", 1): [product("1"), product("2")]})
        rows = build_pool(WEEK, CFG, search=search, fx=fake_fx)
        self.assertEqual([(row["product_id"], row["query"]) for row in rows], [("1", "phone stand"), ("2", "desk organizer")])

    def test_pages_are_read_page_1_of_every_query_first_within_the_budget(self):
        queries = ["phone stand", "desk organizer", "shoe organizer"]
        pages = {(q, p): [product(f"{q}-{p}")] for q in queries for p in range(1, 9)}
        search = FakeSearch(pages)
        rows = build_pool(WEEK, {**CFG, "queries": queries, "pool_pages_max": 5}, search=search, fx=fake_fx)
        self.assertEqual(
            search.asked,
            [("phone stand", 1), ("desk organizer", 1), ("shoe organizer", 1), ("phone stand", 2), ("desk organizer", 2)],
        )
        self.assertEqual(len(rows), 5)

    def test_the_config_budget_leaves_pages_for_the_day_28_reads(self):
        cfg = load_config()
        self.assertEqual(cfg["pool_pages_max"], 20)
        self.assertLess(cfg["pool_pages_max"], cfg["max_pages_per_week"])
        self.assertEqual(cfg["zap_min_seconds_between_calls"], 2)
        search = FakeSearch({(q, p): [product(f"{q}-{p}")] for q in cfg["queries"] for p in range(1, 9)})
        build_pool(WEEK, cfg, search=search, fx=fake_fx)
        self.assertEqual(len(search.asked), 20)

    def test_a_query_that_ran_out_or_failed_is_not_asked_again(self):
        search = FakeSearch({("phone stand", 1): Unreadable("captcha"), ("desk organizer", 1): [product("1")]})
        rows = build_pool(WEEK, {**CFG, "pool_pages_max": 6}, search=search, fx=fake_fx)
        self.assertEqual([row["product_id"] for row in rows], ["1"])  # one unreadable query does not stop the week
        # "desk organizer" page 2 came back empty, so page 3 is not asked for.
        self.assertEqual(search.asked, [("phone stand", 1), ("desk organizer", 1), ("desk organizer", 2)])

    def test_all_queries_unreadable_raises(self):
        search = FakeSearch({(q, 1): Unreadable("a login or captcha page came back") for q in CFG["queries"]})
        with self.assertRaises(Unreadable):
            build_pool(WEEK, CFG, search=search, fx=fake_fx)
        self.assertFalse(self.dir.exists())  # nothing recorded, so the week can be read again

    def test_a_readable_run_with_no_product_raises(self):
        search = FakeSearch({})  # every page reads, and every page is empty
        with self.assertRaises(Unreadable):
            build_pool(WEEK, CFG, search=search, fx=fake_fx)
        self.assertEqual(search.asked, [("phone stand", 1), ("desk organizer", 1)])
        self.assertFalse(self.dir.exists())

    def test_pool_written_once_per_week(self):
        first = self.build([product("1")])
        path = self.dir / "2026-11-30.jsonl"
        self.assertEqual(path, pool.pool_path(WEEK))
        search = FakeSearch({("phone stand", 1): [product("2")]})
        with self.assertRaises(journal.AlreadyWritten):
            build_pool(WEEK, CFG, search=search, fx=fake_fx)
        self.assertEqual(search.asked, [])  # refused before a page of the week's budget is spent
        self.assertEqual(journal.read(path), first)
        self.assertEqual([row["product_id"] for row in build_pool(date(2026, 12, 7), CFG, search=search, fx=fake_fx)], ["2"])


if __name__ == "__main__":
    unittest.main()
