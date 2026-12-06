"""Affiliate links: only a link of the affiliate programme's link tool is taken from the owner's
file, a plain product address never, and a post without a link is never sent or shown."""
import unittest

from deals import links
from deals.errors import Refused
from tests.helpers import DAY, TEMPLATE, Case, row

GOOD = "https://s.click.aliexpress.com/e/_fixtureA"


PRODUCT_PAGES = [
    "https://www.aliexpress.com/item/1005007170012084.html", "https://he.aliexpress.com/item/1005007170012084.html",
    "https://m.aliexpress.com/item/1005007170012084.html", "https://www.aliexpress.com/item/1.html?aff_fcid=x",
    "https://he.aliexpress.com/item/1.html?a=b", "https://www.aliexpress.com/i/1005007170012084.html",
    "https://he.aliexpress.com/item/Some-Stand/1005007170012084.html", "https://s.click.aliexpress.com/item/1.html",
]


class Accepted(unittest.TestCase):
    def test_accepted_addresses(self):
        for url in (GOOD, "https://s.click.aliexpress.com/deep_link.htm?k=x&u=https%3A%2F%2Fwww.aliexpress.com%2Fitem%2F1.html",
                    "https://www.aliexpress.com/gcp/300000512/x"):
            self.assertTrue(links.accepted(url), url)

    def test_a_product_page_is_never_accepted_on_any_host(self):
        for url in PRODUCT_PAGES:
            self.assertFalse(links.accepted(url), url)
            self.assertFalse(links.affiliate(url), url)

    def test_only_the_link_tools_host_gives_an_affiliate_link(self):
        self.assertTrue(links.affiliate(GOOD))
        self.assertTrue(links.affiliate("https://S.CLICK.aliexpress.com/e/_fixtureA"))
        for url in ("https://www.aliexpress.com/gcp/300000512/x", "https://a.aliexpress.com/_fixtureA",
                    "https://he.aliexpress.com/e/_fixtureA", "https://click.aliexpress.com/e/_fixtureA",
                    "https://s.click.aliexpress.com.example.com/e/_a", "http://s.click.aliexpress.com/e/_a", None, ""):
            self.assertFalse(links.affiliate(url), url)

    def test_refused_addresses(self):
        bad = [
            "http://s.click.aliexpress.com/e/_a", "https://example.com/e/_a", "https://aliexpress.com.example.com/x",
            "https://notaliexpress.com/x", "https://s.click.aliexpress.com/e/_a b", "https://s.click.aliexpress.com/e/_a\n",
            "https://s.click.aliexpress.com/" + "a" * 300, "https://user@s.click.aliexpress.com/e/_a",
            "https://s.click.aliexpress.com@example.com/e/_a", "https://s.click.aliexpress.com:8443/e/_a",
            "javascript:alert(1)", "https://s.click.aliexpress.com/e/\"onclick=", "https://s.click.aliexpress.com/<b>",
            "", None, 5, "s.click.aliexpress.com/e/_a", "https://[::1/x",
        ]
        for url in bad:
            self.assertFalse(links.accepted(url), url)

    def test_exactly_300_characters_is_accepted(self):
        url = "https://s.click.aliexpress.com/" + "a" * (300 - len("https://s.click.aliexpress.com/"))
        self.assertEqual(len(url), 300)
        self.assertTrue(links.accepted(url))
        self.assertFalse(links.accepted(url + "a"))


class Template(unittest.TestCase):
    def test_the_template_is_filled_and_the_address_is_escaped(self):
        builder = links.Builder("fixture_id-1", TEMPLATE)
        self.assertEqual(builder.link("https://www.aliexpress.com/item/7.html"),
                         "https://s.click.aliexpress.com/x?k=fixture_id-1&u=https%3A%2F%2Fwww.aliexpress.com%2Fitem%2F7.html")
        self.assertNotIn("fixture_id-1", builder.masked("https://www.aliexpress.com/item/7.html"))

    def test_a_bad_tracking_id_or_template_is_refused_without_showing_the_id(self):
        for tracking_id, template in (("bad id", TEMPLATE), ("a&b=c", TEMPLATE), ("x" * 65, TEMPLATE),
                                      ("goodid", "https://example.com/?k={tracking_id}&u={url}"),
                                      ("goodid", "https://s.click.aliexpress.com/?k={tracking_id}"),
                                      ("goodid", "https://s.click.aliexpress.com/?u={url}")):
            with self.assertRaises(Refused) as refused:
                links.Builder(tracking_id, template)
            self.assertNotIn(tracking_id, str(refused.exception))

    def test_no_builder_unless_both_values_are_set(self):
        self.assertIsNone(links.builder_from_env({}))
        self.assertIsNone(links.builder_from_env({"DEALS_AE_TRACKING_ID": "goodid"}))
        self.assertIsNone(links.builder_from_env({"DEALS_AE_LINK_TEMPLATE": TEMPLATE}))
        self.assertIsNotNone(links.builder_from_env({"DEALS_AE_TRACKING_ID": "goodid", "DEALS_AE_LINK_TEMPLATE": TEMPLATE}))

    def test_the_owners_own_link_comes_before_the_template(self):
        builder = links.Builder("goodid", TEMPLATE)
        post = {"url": "https://www.aliexpress.com/item/7.html", "link": GOOD}
        self.assertEqual(links.link_for(post, builder), GOOD)
        self.assertIsNone(links.link_for({"url": post["url"]}, None))
        self.assertIsNone(links.link_for({"url": post["url"], "link": "http://example.com"}, None))
        # A plain product address stored as a link (an older plan file could hold one) is no link.
        for plain in PRODUCT_PAGES:
            self.assertIsNone(links.link_for({"url": post["url"], "link": plain}, None), plain)
            self.assertEqual(links.link_for({"url": post["url"], "link": plain}, builder), builder.link(post["url"]))


class LinksCommand(Case):
    def setUp(self):
        super().setUp()
        self.write_pool([row("21", rating=5.0), row("22", rating=4.9, query="laptop stand"), row("23"),
                         row("24", query="laptop stand")])
        self.plan("--count", "2")
        self.before = (self.out / DAY / "posts.json").read_bytes()

    def links_file(self, text: str):
        path = self.tmp / "links.csv"
        path.write_text(text, encoding="utf-8")
        return self.run_cli("links", "--date", DAY, "--file", str(path))

    def test_links_are_merged_into_the_plan_and_the_preview(self):
        code, shown, _ = self.links_file(f"product_id,url\n21,{GOOD}\n\n999,{GOOD}x\n")
        self.assertEqual(code, 0)
        self.assertEqual({p["product_id"]: p.get("link") for p in self.posts()}, {"21": GOOD, "22": None})
        preview = (self.out / DAY / "posts.txt").read_text(encoding="utf-8")
        self.assertIn(GOOD, preview)
        self.assertEqual(preview.count("[אין עדיין מזהה שותפים"), 1)
        self.assertIn("שויכו 1", shown)

    def test_a_file_without_a_header_and_with_a_byte_order_mark(self):
        self.assertEqual(self.links_file(chr(0xFEFF) + f"22,{GOOD}\n")[0], 0)
        self.assertEqual(self.posts()[1]["link"], GOOD)

    def test_a_bad_address_refuses_the_whole_file(self):
        for bad in ("http://s.click.aliexpress.com/e/_a", "https://example.com/x", "https://s.click.aliexpress.com/a b",
                    "https://s.click.aliexpress.com/" + "a" * 300):
            code, _, _ = self.links_file(f"21,{GOOD}\n22,{bad}\n")
            self.assertEqual(code, 2, bad)
            self.assertEqual((self.out / DAY / "posts.json").read_bytes(), self.before)

    def test_misshapen_lines_are_refused(self):
        for text in (f"21;{GOOD}\n", f"abc,{GOOD}\n", f"21,{GOOD},extra\n", f"21,{GOOD}\n21,{GOOD}x\n", "21\n"):
            self.assertEqual(self.links_file(text)[0], 2, text)
            self.assertEqual((self.out / DAY / "posts.json").read_bytes(), self.before)

    def test_the_plain_product_address_is_not_an_affiliate_link(self):
        """Whatever the host (www, he, m), with or without a query: a product page credits nobody."""
        plain = ["https://www.aliexpress.com/item/21.html", "https://he.aliexpress.com/item/21.html",
                 "https://m.aliexpress.com/item/21.html", "https://he.aliexpress.com/item/21.html?spm=a.b.c",
                 "https://www.aliexpress.com/i/21.html", *PRODUCT_PAGES]
        for url in plain:
            code, _, said = self.links_file(f"21,{url}\n")
            self.assertEqual(code, 2, url)
            self.assertIn("אינה קישור שותפים", said)
            self.assertEqual((self.out / DAY / "posts.json").read_bytes(), self.before)
            self.assertEqual(self.links_file(f"21,{GOOD}\n22,{url}\n")[0], 2, url)  # one bad line refuses the file
            self.assertEqual((self.out / DAY / "posts.json").read_bytes(), self.before)

    def test_an_aliexpress_address_that_is_not_from_the_link_tool_is_refused(self):
        for url in ("https://a.aliexpress.com/_fixtureA", "https://www.aliexpress.com/gcp/300000512/x",
                    "https://he.aliexpress.com/e/_fixtureA"):
            self.assertEqual(self.links_file(f"21,{url}\n")[0], 2, url)
            self.assertEqual((self.out / DAY / "posts.json").read_bytes(), self.before)

    def test_a_plain_address_already_in_a_plan_is_not_sent_and_not_shown(self):
        """A plan written before this rule could hold a product address as its link."""
        import json
        from unittest import mock
        from tests.helpers import FAKE_CHAT, FAKE_TOKEN
        from tests.test_send import FakeTelegram
        posts = self.posts()
        posts[0]["link"] = "https://he.aliexpress.com/item/21.html"
        posts[1]["link"] = GOOD
        (self.out / DAY / "posts.json").write_text(json.dumps(posts, ensure_ascii=False), encoding="utf-8")
        fake = FakeTelegram()
        env = {"DEALS_TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "DEALS_TELEGRAM_CHAT": FAKE_CHAT}
        with mock.patch("urllib.request.urlopen", fake), mock.patch("time.sleep"):
            code, _, said = self.run_cli("send", "--date", DAY, env=env)
        self.assertEqual(code, 0)
        self.assertEqual([body["text"].splitlines()[-1] for body in fake.bodies()], [GOOD])
        self.assertIn("1 פוסטים בלי קישור שותפים", said)
        self.assertEqual(self.run_cli("page", "--preview")[0], 0)
        self.assertEqual(self.run_cli("page")[0], 0)
        for name in ("preview", "site"):
            html = (self.out / name / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("he.aliexpress.com", html)
            self.assertNotIn("/item/", html)
        self.assertEqual(self.plan("--count", "2")[0], 2)  # the day went out: its plan is closed

    def test_a_file_that_matches_no_planned_post_is_refused(self):
        self.assertEqual(self.links_file(f"999,{GOOD}\n")[0], 2)

    def test_without_a_date_every_planned_day_is_merged(self):
        self.plan("--count", "2", day="2026-12-02")
        other = self.ids("2026-12-02")[0]
        path = self.tmp / "week.csv"
        path.write_text(f"21,{GOOD}\n{other},{GOOD}b\n", encoding="utf-8")
        self.assertEqual(self.run_cli("links", "--file", str(path))[0], 0)
        self.assertEqual(self.posts()[0]["link"], GOOD)
        self.assertEqual(self.posts("2026-12-02")[0]["link"], GOOD + "b")

    def test_a_day_without_a_plan_is_refused(self):
        path = self.tmp / "links.csv"
        path.write_text(f"21,{GOOD}\n", encoding="utf-8")
        self.assertEqual(self.run_cli("links", "--date", "2026-12-05", "--file", str(path))[0], 2)


if __name__ == "__main__":
    unittest.main()
