"""The AliExpress reader: "sold" floors, the search page, unreadable pages, the fetch rules."""
import email.message
import http.client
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
FREE_SHIPPING_ID = "1005008280379083"  # the one card of the fixture with the "Free shipping" text
NO_LIST_PRICE_ID = "1005013613555190"  # the one card of the fixture with a sale price and no list price
NEW_SHOPPERS = "New shoppers save US $2.91"  # the text of a new-shopper deal on the live page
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


def welcome_item(**changes) -> dict:
    """A card with a "New shoppers" deal as the live page writes it: the deal in salePrice, the list price beside it."""
    prices = {
        "originalPrice": {"priceType": "original_price", "currencyCode": "USD", "minPrice": 4.01},
        "salePrice": {"priceType": "sale_price", "currencyCode": "USD", "minPrice": 1.1},
    }
    points = [
        {"sellingPointTagId": "m0000469", "source": "welcomedeal_test", "tagContent": {"tagText": NEW_SHOPPERS}},
        {"sellingPointTagId": "m0000376", "source": "Free_Shipping_atm", "tagContent": {"tagText": "Free shipping"}},
    ]
    return item(**{"prices": prices, "sellingPoints": points, **changes})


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
                price_kind="sale",
                ship_usd=None,  # the card shows a "Choice" image and no shipping text
                sold_floor=10000,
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

    def test_page_with_sold_counts_and_no_shipping_text_is_readable(self):
        # the day-28 re-read needs the "sold" floors of such a page; the pool drops ship_usd None on its own
        moved = [{"materials": [{"type": "TEXT", "value": "Free delivery"}]}]
        no_text = [item(sellingPoints=moved), item(productId="1005000000000002", sellingPoints=[])]
        ps = parse_search_page(page_with(no_text))
        self.assertEqual([(p.ship_usd, p.sold_floor) for p in ps], [(None, 1000), (None, 1000)])
        one_left = [item(sellingPoints=moved), item(productId="1005000000000002")]
        self.assertEqual([p.ship_usd for p in parse_search_page(page_with(one_left))], [None, 0.0])

    def test_free_shipping_is_read_from_both_card_layouts(self):
        by_id = {p.product_id: p for p in parse_search_page(FIX("search_ok.html"))}
        self.assertEqual(by_id[FREE_SHIPPING_ID].ship_usd, 0.0)  # tagContent.tagText, the layout of the live page
        self.assertEqual(sum(p.ship_usd is not None for p in by_id.values()), 1)
        self.assertEqual(parse_search_page(page_with([item()]))[0].ship_usd, 0.0)  # materials, the earlier layout
        for odd in ["x", None, {"materials": "x"}, {"tagContent": "x"}, {"materials": [None]}]:
            with self.subTest(odd=odd):  # a selling point of an unknown shape is no shipping text, not a crash
                self.assertIsNone(parse_search_page(page_with([item(sellingPoints=[odd])]))[0].ship_usd)

    def test_item_without_a_usd_price_or_an_id_is_left_out(self):
        items = [
            item(),
            item(productId="1005000000000002", prices={"salePrice": {"currencyCode": "ILS", "minPrice": 9}}),
            item(productId="1005000000000003", prices={}),
            item(productId=""),
        ]
        self.assertEqual([p.product_id for p in parse_search_page(page_with(items))], ["1005000000000001"])

    def test_welcome_deal_card_costs_the_regular_price_not_the_new_shopper_deal(self):
        by_id = {p.product_id: p for p in parse_search_page(FIX("search_ok.html"))}
        deal = by_id["1005010285418666"]  # the live card: US $1.10 for new shoppers, "save US $2.91"
        self.assertEqual((deal.price_usd, deal.price_kind), (4.01, "regular"))
        kinds = [p.price_kind for p in by_id.values()]
        self.assertEqual((kinds.count("regular"), kinds.count("sale")), (20, 39))
        self.assertNotIn(1.1, [p.price_usd for p in by_id.values()])  # the deal price of 12 cards of the page
        made = parse_search_page(page_with([welcome_item()]))[0]
        self.assertEqual((made.price_usd, made.price_kind), (4.01, "regular"))

    def test_welcome_deal_is_recognised_by_its_tag_or_its_text(self):
        prices = welcome_item()["prices"]
        for point in [
            {"sellingPointTagId": "m0000629", "source": "card_new_user_welcomedeal_atm"},  # an image, no text
            {"sellingPointTagId": "welcomedeal_save_atm", "materials": [{"type": "TEXT", "value": "<b>x</b>"}]},
            {"sellingPointTagId": "m1", "source": "s1", "tagContent": {"tagText": NEW_SHOPPERS}},
            {"materials": [{"type": "TEXT", "value": "<span>New shoppers - US $2.85</span>"}]},  # the earlier layout
        ]:
            with self.subTest(point=point):
                p = parse_search_page(page_with([item(prices=prices, sellingPoints=[point])]))[0]
                self.assertEqual((p.price_usd, p.price_kind), (4.01, "regular"))

    def test_card_with_only_a_promo_price_has_no_price(self):
        promo = {"currencyCode": "USD", "minPrice": 1.1}
        for prices in [
            {"salePrice": promo},
            {"salePrice": promo, "originalPrice": {}},
            {"salePrice": promo, "originalPrice": {"currencyCode": "ILS", "minPrice": 15}},
            {"salePrice": promo, "originalPrice": {"currencyCode": "USD", "minPrice": "4.01"}},
            {"salePrice": promo, "originalPrice": {"currencyCode": "USD", "minPrice": 1.1}},  # not above the deal
            {"salePrice": promo, "originalPrice": {"currencyCode": "USD", "minPrice": 0.9}},
        ]:
            with self.subTest(prices=prices):
                page = page_with([welcome_item(prices=prices), item(productId="1005000000000002")])
                p = parse_search_page(page)[0]
                self.assertEqual((p.price_usd, p.price_kind), (None, None))
                self.assertEqual((p.product_id, p.sold_floor), ("1005000000000001", 1000))  # still a product

    def test_plain_card_costs_its_sale_price(self):
        with_list_price = {**welcome_item()["prices"]}
        for plain in [item(), item(prices=with_list_price)]:  # a struck-through list price is not what is paid
            p = parse_search_page(page_with([plain]))[0]
            self.assertEqual((p.price_usd, p.price_kind), (plain["prices"]["salePrice"]["minPrice"], "sale"))
        by_id = {p.product_id: p for p in parse_search_page(FIX("search_ok.html"))}
        self.assertEqual((by_id[NO_LIST_PRICE_ID].price_usd, by_id[NO_LIST_PRICE_ID].price_kind), (5.45, "sale"))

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

    def slug_of(self, query: str) -> str:
        asked = []
        with self.assertRaises(Unreadable):
            search(query, 1, fetch=lambda u: asked.append(u) or "")
        (url,) = asked
        self.assertTrue(url.startswith("https://www.aliexpress.com/w/wholesale-") and url.endswith(".html?page=1"))
        return url[len("https://www.aliexpress.com/w/wholesale-") : -len(".html?page=1")]

    def test_search_query_cannot_leave_the_w_path(self):
        self.assertEqual(self.slug_of("../api/x?y=1 & z"), "api-x-y-1-z")

    def test_slug_keeps_letters_digits_and_single_hyphens_only(self):
        self.assertEqual(self.slug_of("phone stand..."), "phone-stand")
        self.assertEqual(self.slug_of("  3-in-1  desk -- organizer v2.0_new! "), "3-in-1-desk-organizer-v2-0-new")
        self.assertEqual(self.slug_of("מעמד לטלפון"), "%D7%9E%D7%A2%D7%9E%D7%93-%D7%9C%D7%98%D7%9C%D7%A4%D7%95%D7%9F")
        self.assertTrue(aliexpress._allowed(f"https://www.aliexpress.com/w/wholesale-{self.slug_of('a...b')}.html"))

    def test_query_with_nothing_to_search_for_asks_for_no_page(self):
        asked = []
        for query in ["", "...", " - _ "]:
            with self.subTest(query=query), self.assertRaises(ValueError):
                search(query, 1, fetch=asked.append)
        self.assertEqual(asked, [])


class FakeResponse:
    def __init__(self, body: str, url: str, cut_off: bool = False):
        self.body, self.url, self.cut_off = body, url, cut_off

    def read(self):
        if self.cut_off:
            raise http.client.IncompleteRead(self.body.encode("utf-8"))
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
        self.redirect_to, self.cut_off = None, False
        self.robots_txt, self.robots_asked, self.robots_lands_on = ROBOTS_OK, 0, ROBOTS_URL

        def sleep(seconds):
            self.slept.append(seconds)
            self.now += seconds

        def urlopen(request, timeout):
            if request.full_url == ROBOTS_URL:
                self.robots_asked += 1
                return FakeResponse(self.robots_txt, self.robots_lands_on)
            self.opened.append(request)
            self.timeouts.append(timeout)
            return FakeResponse("<html>ok</html>", self.redirect_to or request.full_url, self.cut_off)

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

    def test_answer_cut_off_midway_is_unreadable(self):
        self.cut_off = True
        with self.assertRaises(Unreadable) as cut:
            fetch_url(SEARCH_URL)
        self.assertIn("IncompleteRead", str(cut.exception))

        def bad_status(request, timeout):
            raise http.client.BadStatusLine("")

        self.now += GAP
        with mock.patch.object(aliexpress, "_urlopen", bad_status), self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        with mock.patch.object(aliexpress, "_robots", None), mock.patch.object(aliexpress, "_urlopen", bad_status):
            with self.assertRaises(Unreadable):  # robots.txt cut off: no page is asked for
                search("phone stand", 1)

    def test_robots_txt_that_lands_elsewhere_stops_the_fetch(self):
        self.robots_lands_on = "https://www.aliexpress.com/w/wholesale-robots.html"  # served from another address
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        with self.assertRaises(Unreadable):
            search("phone stand", 1)
        self.assertEqual(self.opened, [])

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

    def test_a_rule_on_the_query_string_stops_the_search_before_any_page(self):
        # The search address carries "?page=N": the rules are held against the path with its query.
        for rule in ["/w/*?*", "/*?page=", "/w/*.html?", "*page=1$"]:
            with self.subTest(rule=rule):
                aliexpress._robots = None
                self.robots_asked = 0
                self.robots_txt = f"User-agent: *\nDisallow: {rule}\n"
                with self.assertRaises(Unreadable):
                    search("phone stand", 1)
                self.assertEqual((self.opened, self.robots_asked), ([], 1))  # nothing is sent after robots.txt
                self.assertTrue(robots_allows("/w/wholesale-phone-stand.html"))  # the same page without a query
                self.assertTrue(robots_allows("/item/1005000000000001.html"))
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 0)

    def test_robots_rules_are_matched_as_the_standard_says(self):
        self.robots_txt = "\n".join([
            "User-agent: Googlebot",
            "Disallow: /item/",  # another agent's group is not ours
            "",
            "User-agent: somebot",
            "User-agent: *",  # a group may name several agents
            "Disallow: /w/*?*SortType=",
            "Disallow: /w/wholesale-private",
            "Allow: /w/wholesale-private-label",  # the longer rule wins
            "Disallow: /item/*.htm$",  # "$" ends the address
            "Disallow:",  # an empty rule disallows nothing
            "Disallow: /search/* # a comment",
            "",
        ])
        cases = {
            "/w/wholesale-phone-stand.html?page=2": True,
            "/w/wholesale-phone-stand.html?page=2&SortType=price_asc": False,
            "/w/wholesale-private.html?page=1": False,
            "/w/wholesale-private-label.html?page=1": True,
            "/item/1.html": True,
            "/item/1.htm": False,
            "/search/x": False,
        }
        self.assertEqual({target: robots_allows(target) for target in cases}, cases)
        self.assertEqual(self.robots_asked, 1)

    def test_robots_txt_that_is_not_rules_stops_the_fetch(self):
        self.robots_txt = FIX("login.html")  # a block page in place of the file must not read as "all allowed"
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(self.opened, [])
        self.robots_txt = ROBOTS_OK  # remembered for the run: the file is not asked for again
        self.now += GAP
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual((self.opened, self.robots_asked), ([], 1))

    def test_unreachable_robots_txt_is_asked_for_once_per_run(self):
        asked = []

        def down(request, timeout):
            asked.append(request.full_url)
            raise OSError("no route")

        with mock.patch.object(aliexpress, "_urlopen", down):
            for query in ["phone stand", "desk lamp"]:  # a caller that goes on to its next query
                with self.assertRaises(Unreadable) as failed:
                    search(query, 1)
                self.assertIn("did not answer", str(failed.exception))
                self.now += GAP
        self.assertEqual(asked, [ROBOTS_URL])
        self.assertEqual(self.slept, [])  # no gap was waited for a second request
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 0)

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

    def __init__(self, redirects: dict, robots_txt: str = ROBOTS_OK):
        super().__init__()
        self.redirects, self.robots_txt, self.sent = redirects, robots_txt, []

    def https_open(self, req):
        self.sent.append(req.full_url)
        body, code, headers = b"<html>ok</html>", 200, email.message.Message()
        if req.full_url in self.redirects:
            body, code, headers["Location"] = b"", 302, self.redirects[req.full_url]
        elif req.full_url == ROBOTS_URL:
            body = self.robots_txt.encode()
        response = urllib.response.addinfourl(io.BytesIO(body), headers, req.full_url, code)
        response.msg = "Found" if code == 302 else "OK"
        return response

    http_open = https_open  # a redirect to plain http must not reach the network either


class RedirectTest(unittest.TestCase):
    """fetch_url through the module's own redirect rule, with only the socket replaced."""

    def site(self, redirects: dict, robots_txt: str = ROBOTS_OK) -> FakeSite:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pages = Path(tmp.name) / "state" / "aliexpress_pages.json"
        self.now, self.slept = 1_795_348_800.0, []
        site = FakeSite(redirects, robots_txt)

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

    def test_redirecting_robots_txt_is_unreadable_and_is_asked_for_once(self):
        for target in [
            "https://www.aliexpress.com/w/wholesale-phone-holder.html?page=1",  # an allowed page: it used to recurse
            "https://www.aliexpress.com/item/1005000000000001.html",
            "https://www.aliexpress.com/robots.txt?x=1",
            "https://login.aliexpress.com/?return_url=x",
        ]:
            with self.subTest(target=target):
                site = self.site({ROBOTS_URL: target})
                with self.assertRaises(Unreadable) as refused:
                    search("phone stand", 1)
                self.assertEqual(site.sent, [ROBOTS_URL])
                self.assertNotIn("http", str(refused.exception))
                self.assertFalse(self.slept)  # no gap was waited for a second request
                self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 0)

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

    def test_redirect_to_a_query_robots_txt_disallows_is_not_followed(self):
        other = "https://www.aliexpress.com/w/wholesale-phone-stand.html?page=1&SortType=price_asc"
        site = self.site({SEARCH_URL: other}, robots_txt="User-agent: *\nDisallow: /w/*?*SortType=\n")
        with self.assertRaises(Unreadable):
            fetch_url(SEARCH_URL)
        self.assertEqual(site.sent, [ROBOTS_URL, SEARCH_URL])  # the hop's path is allowed; its query is not
        self.assertEqual(json.loads(self.pages.read_text(encoding="utf-8"))["pages"], 1)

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
