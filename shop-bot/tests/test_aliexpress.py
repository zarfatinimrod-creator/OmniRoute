"""The AliExpress reader: "sold" floors, the search page, unreadable pages, the fetch rules."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shopbot.config import load_config
from shopbot.sources import aliexpress
from shopbot.sources.aliexpress import (
    Product,
    Unreadable,
    fetch_url,
    parse_search_page,
    parse_sold,
    search,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "aliexpress"
CFG = load_config()
GAP = CFG["min_seconds_between_requests"]
MAX_PAGES = CFG["max_pages_per_week"]
SEARCH_URL = "https://www.aliexpress.com/w/wholesale-phone-stand.html?page=1"


def FIX(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def page_with(items) -> str:
    """A search page whose product data block holds these items."""
    data = {"data": {"root": {"fields": {"mods": {"itemList": {"content": items}}}}}}
    return "<script>window._dida_config_._init_data_= { data: " + json.dumps(data) + " }</script>"


def item(**changes) -> dict:
    """One readable product of the data block, with the given keys replaced."""
    base = {
        "productId": "1005000000000001",
        "title": {"displayTitle": "Desk phone stand"},
        "prices": {"salePrice": {"currencyCode": "USD", "minPrice": 2.5}},
        "sellingPoints": [{"materials": [{"type": "TEXT", "value": "<span>Free shipping</span>"}]}],
        "evaluation": {"starRating": 4.5},
        "trade": {"tradeDesc": "1,000+ sold"},
    }
    return {**base, **changes}


class ParseSoldTest(unittest.TestCase):
    def test_parse_sold_variants(self):
        self.assertEqual(
            [parse_sold(s) for s in ["1,000+ sold", "10K+ sold", "1.2K+ sold", "5 sold", "", None]],
            [1000, 10000, 1200, 5, None, None],
        )

    def test_parse_sold_text_that_is_not_a_count_is_none(self):
        self.assertEqual([parse_sold(s) for s in ["sold", "New", "K+ sold", "1.2.3 sold"]], [None] * 4)
        self.assertEqual([parse_sold(s) for s in ["2M+ sold", " 964 sold ", "3k+ sold"]], [2_000_000, 964, 3000])


class ParseSearchPageTest(unittest.TestCase):
    def test_search_page_yields_products_with_floors(self):
        ps = parse_search_page(FIX("search_ok.html"))
        self.assertTrue(len(ps) >= 10 and all(p.product_id and p.price_usd > 0 for p in ps))
        self.assertTrue(all(isinstance(p, Product) and p.title for p in ps))
        self.assertGreaterEqual(sum(p.sold_floor is not None for p in ps), 10)

    def test_first_product_of_the_live_page_is_read_field_by_field(self):
        self.assertEqual(
            parse_search_page(FIX("search_ok.html"))[0],
            Product(
                product_id="1005010089247113",
                title="Silicone Suction Phone Holder Mat Multifunctional Suction Cup Wall Stand "
                "Square Anti-Slip Single-Sided Case Mount Back Sticker",
                price_usd=0.5,
                ship_usd=0.0,
                sold_floor=20000,
                rating=4.9,
                url_path="/item/1005010089247113.html",
            ),
        )

    def test_product_with_no_sold_text_has_no_floor_not_zero(self):
        by_id = {p.product_id: p for p in parse_search_page(FIX("search_ok.html"))}
        self.assertIsNone(by_id["1005013634679698"].sold_floor)  # the live page shows no "sold" for it

    def test_missing_shipping_and_rating_are_none_not_zero(self):
        (p,) = parse_search_page(page_with([item(sellingPoints=[], evaluation={})]))
        self.assertIsNone(p.ship_usd)
        self.assertIsNone(p.rating)

    def test_item_without_a_usd_price_or_an_id_is_left_out(self):
        items = [
            item(),
            item(productId="1005000000000002", prices={"salePrice": {"currencyCode": "ILS", "minPrice": 9}}),
            item(productId="1005000000000003", prices={}),
            item(productId=""),
        ]
        self.assertEqual([p.product_id for p in parse_search_page(page_with(items))], ["1005000000000001"])

    def test_page_without_a_product_block_is_unreadable(self):
        with self.assertRaises(Unreadable):
            parse_search_page("<html><body>nothing here</body></html>")

    def test_changed_layout_is_unreadable_not_an_empty_week(self):
        # the block is there but none of its items reads as a product any more
        with self.assertRaises(Unreadable):
            parse_search_page(page_with([{"id": "1005000000000001", "name": "Desk phone stand"}]))
        # the block moved inside the data
        with self.assertRaises(Unreadable):
            parse_search_page('<script>x._init_data_= { data: {"data": {"root": {}}} }</script>')
        with self.assertRaises(Unreadable):
            parse_search_page("<script>x._init_data_= { data: {broken </script>")

    def test_block_with_no_items_is_an_empty_result(self):
        self.assertEqual(parse_search_page(page_with([])), [])


class SearchTest(unittest.TestCase):
    def test_login_page_is_unreadable_not_empty(self):
        with self.assertRaises(Unreadable):
            search("phone stand", 1, fetch=lambda u: FIX("login.html"))

    def test_captcha_page_is_unreadable(self):
        captcha = '<html><body><script src="/_____tmd_____/punish?x5secdata=1"></script></body></html>'
        with self.assertRaises(Unreadable):
            search("phone stand", 1, fetch=lambda u: captcha)

    def test_search_reads_the_w_page_of_the_query(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return FIX("search_ok.html")

        self.assertEqual(len(search("phone stand", 1, fetch=fetch)), 59)
        search("kitchen storage rack", 3, fetch=fetch)
        self.assertEqual(
            asked,
            [SEARCH_URL, "https://www.aliexpress.com/w/wholesale-kitchen-storage-rack.html?page=3"],
        )

    def test_search_query_cannot_leave_the_w_path(self):
        asked = []
        with self.assertRaises(Unreadable):
            search("../api/x?y=1 & z", 1, fetch=lambda u: asked.append(u) or "")
        self.assertEqual(asked, ["https://www.aliexpress.com/w/wholesale-..%2Fapi%2Fx%3Fy%3D1-%26-z.html?page=1"])


class FakeResponse:
    def __init__(self, body: str, url: str):
        self.body, self.url = body, url

    def read(self):
        return self.body.encode("utf-8")

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FetchUrlTest(unittest.TestCase):
    """fetch_url with the network, the clock, the sleep and the page counter replaced."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pages = Path(tmp.name) / "state" / "aliexpress_pages.json"
        self.now = 1_795_348_800.0  # Sunday 2026-11-22, 12:00 UTC
        self.slept, self.opened, self.timeouts = [], [], []
        self.redirect_to = None

        def sleep(seconds):
            self.slept.append(seconds)
            self.now += seconds

        def urlopen(request, timeout):
            self.opened.append(request)
            self.timeouts.append(timeout)
            return FakeResponse("<html>ok</html>", self.redirect_to or request.full_url)

        for name, fake in [
            ("PAGES_PATH", self.pages),
            ("_sleep", sleep),
            ("_now", lambda: self.now),
            ("_urlopen", urlopen),
        ]:
            patcher = mock.patch.object(aliexpress, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_fetch_refuses_disallowed_paths(self):
        for url in [
            "https://www.aliexpress.com/search/x",
            "https://www.aliexpress.com/api/x",
            "https://www.aliexpress.com/",
            "https://www.aliexpress.com/w/../api/x",
            "https://login.aliexpress.com/w/x.html",
            "http://www.aliexpress.com/w/x.html",
        ]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                fetch_url(url)
        self.assertEqual(self.opened, [])
        self.assertFalse(self.pages.exists())  # a refused URL costs no page

    def test_fetch_returns_the_page_with_a_generic_user_agent(self):
        self.assertEqual(fetch_url(SEARCH_URL), "<html>ok</html>")
        self.assertEqual(fetch_url("https://www.aliexpress.com/item/1005000000000001.html"), "<html>ok</html>")
        agent = self.opened[0].get_header("User-agent")
        self.assertTrue(agent.startswith("Mozilla/5.0"))
        self.assertNotIn("shop", agent.lower())
        self.assertNotIn("bot", agent.lower())
        self.assertIn("region=IL", self.opened[0].get_header("Cookie"))  # prices as shipped to Israel
        self.assertIn("c_tp=USD", self.opened[0].get_header("Cookie"))
        self.assertEqual(self.timeouts, [CFG["fetch_timeout_seconds"]] * 2)

    def test_fetch_waits_the_configured_gap_between_requests(self):
        fetch_url(SEARCH_URL)
        self.assertEqual(self.slept, [])  # nothing was asked before
        self.now += 5
        fetch_url(SEARCH_URL)
        self.assertEqual(self.slept, [GAP - 5])
        self.now += GAP + 1
        fetch_url(SEARCH_URL)
        self.assertEqual(self.slept, [GAP - 5])  # the gap had passed on its own

    def test_fetch_counts_pages_and_stops_at_the_weekly_maximum(self):
        for _ in range(MAX_PAGES):
            fetch_url(SEARCH_URL)
            self.now += GAP
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(len(self.opened), MAX_PAGES)
        self.now += 7 * 86400  # the next week starts a new count
        fetch_url(SEARCH_URL)
        self.assertEqual(len(self.opened), MAX_PAGES + 1)
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 1)

    def test_week_of_the_count_starts_on_sunday(self):
        fetch_url(SEARCH_URL)  # Sunday 2026-11-22
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["week"], "2026-11-22")
        self.now += 6 * 86400  # Saturday 2026-11-28
        fetch_url(SEARCH_URL)
        self.assertEqual(
            json.loads(self.pages.read_text(encoding="utf-8")), {"week": "2026-11-22", "pages": 2, "last": self.now}
        )

    def test_failed_request_still_counts_and_is_unreadable(self):
        def down(request, timeout):
            raise OSError("no route")

        with mock.patch.object(aliexpress, "_urlopen", down), self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 1)

    def test_redirect_to_login_is_unreadable(self):
        self.redirect_to = "https://login.aliexpress.com/?return_url=x"
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)

    def test_broken_page_counter_stops_the_fetch(self):
        self.pages.parent.mkdir(parents=True)
        self.pages.write_text("{not json", encoding="utf-8")
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(self.opened, [])


if __name__ == "__main__":
    unittest.main()
