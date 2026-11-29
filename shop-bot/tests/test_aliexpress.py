"""The AliExpress reader: "sold" floors, the search page, unreadable pages, the fetch rules."""
import email.message
import io
import json
import tempfile
import unittest
import urllib.request
import urllib.response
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
    robots_allows,
    search,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "aliexpress"
CFG = load_config()
GAP = CFG["min_seconds_between_requests"]
MAX_PAGES = CFG["max_pages_per_week"]
SEARCH_URL = "https://www.aliexpress.com/w/wholesale-phone-stand.html?page=1"
ROBOTS_URL = "https://www.aliexpress.com/robots.txt"
ROBOTS_OK = "User-agent: *\nDisallow: /search/*\nDisallow: /api/*\n"  # the site's own form of the two rules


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
        bare = item(productId="1005000000000002", sellingPoints=[], evaluation={})
        _, p = parse_search_page(page_with([item(), bare]))
        self.assertIsNone(p.ship_usd)
        self.assertIsNone(p.rating)

    def test_page_where_no_product_has_a_sold_count_is_unreadable(self):
        # only the "sold" field moved: every item still reads, and none has a floor
        with self.assertRaises(Unreadable):
            parse_search_page(page_with([item(trade={}), item(productId="1005000000000002", trade={})]))
        with self.assertRaises(Unreadable):
            parse_search_page(page_with([item(trade={"tradeDesc": "1,000+ bought"})]))
        one_left = [item(trade={}), item(productId="1005000000000002")]
        self.assertEqual([p.sold_floor for p in parse_search_page(page_with(one_left))], [None, 1000])

    def test_page_where_no_product_has_a_shipping_cost_is_unreadable(self):
        # only the shipping text changed
        moved = [{"materials": [{"type": "TEXT", "value": "Free delivery"}]}]
        with self.assertRaises(Unreadable):
            parse_search_page(
                page_with([item(sellingPoints=moved), item(productId="1005000000000002", sellingPoints=[])])
            )
        one_left = [item(sellingPoints=moved), item(productId="1005000000000002")]
        self.assertEqual([p.ship_usd for p in parse_search_page(page_with(one_left))], [None, 0.0])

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
        self.robots_txt, self.robots_asked = ROBOTS_OK, 0

        def sleep(seconds):
            self.slept.append(seconds)
            self.now += seconds

        def urlopen(request, timeout):
            if request.full_url == ROBOTS_URL:
                self.robots_asked += 1
                return FakeResponse(self.robots_txt, ROBOTS_URL)
            self.opened.append(request)
            self.timeouts.append(timeout)
            return FakeResponse("<html>ok</html>", self.redirect_to or request.full_url)

        for name, fake in [
            ("PAGES_PATH", self.pages),
            ("_sleep", sleep),
            ("_now", lambda: self.now),
            ("_urlopen", urlopen),
            ("_robots", None),  # every test starts a new run: robots.txt not read yet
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
            with self.subTest(url=url), self.assertRaises(ValueError) as refused:
                fetch_url(url)
            self.assertNotIn("http", str(refused.exception))  # no URL in the error text
            self.assertNotIn("aliexpress.com", str(refused.exception))
        self.assertEqual((self.opened, self.robots_asked), ([], 0))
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
        self.assertEqual(self.slept, [GAP])  # robots.txt first, then the gap before the page
        self.slept.clear()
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

        self.assertTrue(robots_allows("/w/"))  # robots.txt was read while the site still answered
        with mock.patch.object(aliexpress, "_urlopen", down), self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 1)

    def test_unreachable_robots_txt_stops_the_fetch_before_any_page(self):
        def down(request, timeout):
            raise OSError("no route")

        with mock.patch.object(aliexpress, "_urlopen", down), self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 0)

    def test_redirect_to_login_is_unreadable(self):
        self.redirect_to = "https://login.aliexpress.com/?return_url=x"
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)

    def test_robots_txt_is_read_once_per_run_and_is_not_a_page(self):
        fetch_url(SEARCH_URL)
        self.now += GAP
        fetch_url("https://www.aliexpress.com/item/1005000000000001.html")
        self.assertEqual(self.robots_asked, 1)
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 2)

    def test_path_robots_txt_disallows_is_never_asked_for(self):
        for rule in ["/w/", "/w/*", "/"]:
            with self.subTest(rule=rule):
                aliexpress._robots = None
                self.robots_txt = f"User-agent: *\nDisallow: {rule}\n"
                with self.assertRaises(Unreadable):
                    fetch_url(SEARCH_URL)
                with self.assertRaises(Unreadable):
                    search("phone stand", 1)
        self.assertEqual(self.opened, [])

    def test_robots_txt_that_is_not_rules_stops_the_fetch(self):
        self.robots_txt = FIX("login.html")  # a block page in place of the file must not read as "all allowed"
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(self.opened, [])
        self.robots_txt = ROBOTS_OK  # not remembered: the next call asks again
        self.now += GAP
        self.assertEqual(fetch_url(SEARCH_URL), "<html>ok</html>")
        self.assertEqual(self.robots_asked, 2)

    def test_robots_allows_reads_the_rules_through_the_given_fetch(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return "User-agent: *\nDisallow: /search/*\nDisallow: /item/\n"

        self.assertEqual(
            [robots_allows(path, fetch=fetch) for path in ["/w/wholesale-x.html", "/item/1.html", "/search/x"]],
            [True, False, False],
        )
        self.assertEqual(asked, [ROBOTS_URL])

    def test_broken_page_counter_stops_the_fetch(self):
        self.pages.parent.mkdir(parents=True)
        self.pages.write_text("{not json", encoding="utf-8")
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(self.opened, [])


class FakeSite(urllib.request.HTTPSHandler):
    """Stands in for the network under the real opener: answers each request from a table of
    redirects, else with a page, and records every request that would have been sent."""

    def __init__(self, redirects: dict):
        super().__init__()
        self.redirects, self.sent = redirects, []

    def https_open(self, req):
        self.sent.append(req.full_url)
        body, code, headers = b"<html>ok</html>", 200, email.message.Message()
        if req.full_url == ROBOTS_URL:
            body = ROBOTS_OK.encode()
        elif req.full_url in self.redirects:
            body, code, headers["Location"] = b"", 302, self.redirects[req.full_url]
        response = urllib.response.addinfourl(io.BytesIO(body), headers, req.full_url, code)
        response.msg = "Found" if code == 302 else "OK"
        return response

    http_open = https_open  # a redirect to plain http must not reach the network either


class RedirectTest(unittest.TestCase):
    """fetch_url through the module's own redirect rule, with only the socket replaced."""

    def site(self, redirects: dict) -> FakeSite:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pages = Path(tmp.name) / "state" / "aliexpress_pages.json"
        self.now, self.slept = 1_795_348_800.0, []
        site = FakeSite(redirects)

        def sleep(seconds):
            self.slept.append(seconds)
            self.now += seconds

        for name, fake in [
            ("PAGES_PATH", self.pages),
            ("_sleep", sleep),
            ("_now", lambda: self.now),
            ("_urlopen", urllib.request.build_opener(site, aliexpress._AllowedRedirects).open),
            ("_robots", None),
        ]:
            patcher = mock.patch.object(aliexpress, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        return site

    def test_module_opener_carries_the_redirect_rule(self):
        opener = aliexpress._urlopen.__self__
        self.assertTrue(any(isinstance(h, aliexpress._AllowedRedirects) for h in opener.handlers))

    def test_redirect_to_a_refused_address_sends_no_second_request(self):
        for target in [
            "https://www.aliexpress.com/search/x",
            "https://www.aliexpress.com/api/x",
            "https://login.aliexpress.com/?return_url=x",
            "http://www.aliexpress.com/w/wholesale-phone-stand.html",
            "/search/x",  # a relative Location
        ]:
            with self.subTest(target=target):
                site = self.site({SEARCH_URL: target})
                with self.assertRaises(Unreadable) as refused:
                    fetch_url(SEARCH_URL)
                self.assertEqual(site.sent, [ROBOTS_URL, SEARCH_URL])
                self.assertNotIn("http", str(refused.exception))

    def test_redirect_rule_refuses_before_a_request_is_built(self):
        request = urllib.request.Request(SEARCH_URL)
        with self.assertRaises(Unreadable):
            aliexpress._AllowedRedirects().redirect_request(
                request, io.BytesIO(b""), 302, "Found", email.message.Message(), "https://www.aliexpress.com/search/x"
            )

    def test_redirect_inside_the_allowed_pages_is_followed_counted_and_paced(self):
        other = "https://www.aliexpress.com/w/wholesale-phone-holder.html?page=1"
        site = self.site({SEARCH_URL: other})
        self.assertEqual(fetch_url(SEARCH_URL), "<html>ok</html>")
        self.assertEqual(site.sent, [ROBOTS_URL, SEARCH_URL, other])
        self.assertEqual(self.slept, [GAP, GAP])  # a gap before the page, and again before the second hop
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 2)

    def test_redirect_past_the_weekly_maximum_is_not_followed(self):
        other = "https://www.aliexpress.com/w/wholesale-phone-holder.html?page=1"
        site = self.site({SEARCH_URL: other})
        self.pages.parent.mkdir(parents=True)
        self.pages.write_text(json.dumps({"week": "2026-11-22", "pages": MAX_PAGES - 1, "last": 0.0}), encoding="utf-8")
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(site.sent, [ROBOTS_URL, SEARCH_URL])


if __name__ == "__main__":
    unittest.main()
