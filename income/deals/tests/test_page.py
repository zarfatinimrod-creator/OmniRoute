"""The deals page: right to left, no outside request, every link an accepted affiliate link
marked as sponsored, the advertisement line first."""
import json
import re
import unittest
from html.parser import HTMLParser
from unittest import mock

from deals import cli, links, page
from tests.helpers import DAY, FAKE_CHAT, FAKE_TOKEN, TEMPLATE, Case, amount, bare, row
from tests.test_send import FakeTelegram

ENV = {"DEALS_TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "DEALS_TELEGRAM_CHAT": FAKE_CHAT}
CFG = cli._config()


class Parsed(HTMLParser):
    """Every tag with its attributes, the visible text in order, and the text of <style>."""

    def __init__(self, html: str):
        super().__init__()
        self.tags, self.text, self.style, self._in = [], [], "", []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self._in.append(tag)

    def handle_endtag(self, tag):
        if tag in self._in:
            del self._in[len(self._in) - 1 - self._in[::-1].index(tag):]

    def handle_data(self, data):
        if "style" in self._in:
            self.style += data
        elif "title" not in self._in and data.strip():
            self.text.append(data.strip())

    def named(self, name: str) -> list[dict]:
        return [attrs for tag, attrs in self.tags if tag == name]


def luminance(colour: str) -> float:
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class Site(Case):
    def setUp(self):
        super().setUp()
        self.write_pool([
            row("31", rating=5.0, title='Seller Stand <i>"Quote"</i> & More', price_kind="sale"),
            row("32", rating=4.9, query="laptop stand", price_usd=71.0),
            row("33", query="desk organizer", ship_usd=0.0, ship_assumed=False),
        ])
        titles = self.tmp / "he.json"
        titles.write_text(json.dumps({"31": 'מעמד <b>"מתקפל"</b> & עוד'}, ensure_ascii=False), encoding="utf-8")
        self.plan("--titles", str(titles))

    def send(self, env=ENV):
        with mock.patch("urllib.request.urlopen", FakeTelegram()), mock.patch("time.sleep"):
            return self.run_cli("send", "--date", DAY, env=env)

    def site(self, *extra, env=None) -> str:
        self.assertEqual(self.run_cli("page", *extra, env=env)[0], 0)
        folder = "preview" if "--preview" in extra else "site"
        return (self.out / folder / "index.html").read_text(encoding="utf-8")

    def check_no_outside_request(self, html: str) -> Parsed:
        parsed = Parsed(html)
        self.assertEqual(parsed.named("html"), [{"lang": "he", "dir": "rtl"}])
        for tag, attrs in parsed.tags:
            self.assertNotIn(tag, ("script", "link", "img", "iframe", "object", "embed", "video", "audio", "source",
                                   "form", "input", "base"), tag)
            self.assertNotIn("src", attrs)
            self.assertNotIn("style", attrs)
            self.assertFalse([name for name in attrs if name.startswith("on")], attrs)
            if tag != "a":
                self.assertNotIn("href", attrs)
        self.assertNotIn("url(", parsed.style)
        self.assertNotIn("@import", parsed.style)
        self.assertNotIn("@font-face", parsed.style)
        self.assertIsNone(re.search(r"src=|<script|<link|@import|url\(", html))  # the reviewer's grep
        self.assertEqual(parsed.text[0], page.BANNER)  # the advertisement line is the first visible text
        return parsed

    def test_the_page_of_sent_posts(self):
        self.run_cli("links", "--file", str(self.write_links(["31", "32", "33"])))
        self.assertEqual(self.send()[0], 0)
        html = self.site()
        parsed = self.check_no_outside_request(html)
        anchors = parsed.named("a")
        # 33 is the one row whose shipping was shown, so it was planned and sent first.
        self.assertEqual([a["href"] for a in anchors], [f"https://s.click.aliexpress.com/e/_fixture{n}" for n in (33, 31, 32)])
        for anchor in anchors:
            self.assertEqual(anchor["rel"], "sponsored noopener")
            self.assertTrue(links.accepted(anchor["href"]))
        self.assertEqual(parsed.text.count(page.TAG), 3)
        self.assertEqual(parsed.text.count(page.BUTTON), 3)
        self.assertIn(page.NOT_TESTED, parsed.text)
        seen = [bare(line) for line in parsed.text]
        self.assertIn('הזמנה של 75$ ומעלה חייבת במע"מ 18% בייבוא (נכון ל-01.06.2026).', seen)
        self.assertIn('בהזמנה של 75$ ומעלה חל מע"מ 18% בייבוא (נכון ל-01.06.2026).', seen)  # the 71$ + 5$ card
        self.assertEqual(seen.count('בהזמנה של 75$ ומעלה חל מע"מ 18% בייבוא (נכון ל-01.06.2026).'), 1)
        self.assertFalse([line for line in seen if re.search(r"(^|\s)מעל\s", line)])  # "75 or more", never "above 75"
        self.assertIn("מעמד &lt;b&gt;&quot;מתקפל&quot;&lt;/b&gt; &amp; עוד", html)  # the name is escaped
        self.assertNotIn("Seller Stand", html)  # the seller's title is not on the page
        self.assertNotIn("Folding Stand", html)
        self.assertNotIn(page.DRAFT, html)
        self.assertEqual([p.name for p in (self.out / "site").iterdir()], ["index.html"])
        self.assertNotIn("!", "".join(parsed.text))

    def test_each_card_shows_the_estimated_total_with_shipping(self):
        html = self.site("--preview")
        parsed = Parsed(html)
        self.assertEqual(parsed.text.count('סה"כ'), 3)
        # 4.2$ + 5$ at 3.3 is 30 shekels; 71$ + 5$ is 251; 4.2$ with shipping shown as 0$ is 14.
        totals = [line for line in parsed.text if line.endswith("משוער, עם משלוח")]
        self.assertEqual(sorted(totals), sorted(f"כ-{amount(value)} משוער, עם משלוח" for value in ("₪30", "₪251", "₪14")))
        self.assertIn(f"בערך {amount('₪14')}, לפי שער 3.3", parsed.text)
        self.assertIn(page.NAMES, parsed.text)

    def test_a_post_that_was_not_sent_is_not_on_the_page(self):
        self.run_cli("links", "--file", str(self.write_links(["31", "33"])))
        self.send()
        parsed = self.check_no_outside_request(self.site())
        self.assertEqual(len(parsed.named("a")), 2)
        self.assertNotIn("/e/_fixture32", str(parsed.named("a")))

    def test_before_anything_is_sent_the_page_is_empty_but_whole(self):
        html = self.site()
        parsed = self.check_no_outside_request(html)
        self.assertEqual(parsed.named("a"), [])
        self.assertIn(page.EMPTY, parsed.text)

    def test_the_preview_is_marked_as_a_draft_and_links_only_what_has_a_link(self):
        self.run_cli("links", "--file", str(self.write_links(["31"])))
        html = self.site("--preview")
        parsed = self.check_no_outside_request(html)
        self.assertEqual(parsed.text[1], page.DRAFT)
        self.assertEqual([a["href"] for a in parsed.named("a")], ["https://s.click.aliexpress.com/e/_fixture31"])
        self.assertEqual(parsed.text.count(page.NO_LINK), 2)
        self.assertFalse((self.out / "site").exists())

    def test_the_preview_never_holds_the_tracking_id_and_the_site_links_through_the_template(self):
        env = {**ENV, "DEALS_AE_TRACKING_ID": "fixtureid77", "DEALS_AE_LINK_TEMPLATE": TEMPLATE}
        self.assertNotIn("fixtureid77", self.site("--preview", env=env))
        self.assertEqual(self.send(env=env)[0], 0)
        parsed = self.check_no_outside_request(self.site(env=env))
        hrefs = [a["href"] for a in parsed.named("a")]
        self.assertEqual(len(hrefs), 3)
        self.assertTrue(all(href.startswith("https://s.click.aliexpress.com/x?k=fixtureid77&u=") for href in hrefs))
        self.assertEqual(self.check_no_outside_request(self.site()).named("a"), [])  # no id, no link, no card

    def test_only_the_last_days_are_shown_newest_first(self):
        self.write_pool([row(str(40 + n), query=q) for n, q in enumerate(["phone stand", "laptop stand"] * 2)])
        for day in ("2026-11-30", "2026-12-09"):
            self.plan("--count", "1", day=day)
            self.run_cli("links", "--date", day, "--file", str(self.write_links(self.ids(day))))
            with mock.patch("urllib.request.urlopen", FakeTelegram()), mock.patch("time.sleep"):
                self.assertEqual(self.run_cli("send", "--date", day, env=ENV)[0], 0)
        both = Parsed(self.site("--days", "10"))
        self.assertEqual([t for t in both.text if re.fullmatch(r"\d\d\.\d\d\.\d{4}", t)], ["09.12.2026", "30.11.2026"])
        last = Parsed(self.site("--days", "9"))
        self.assertEqual([t for t in last.text if re.fullmatch(r"\d\d\.\d\d\.\d{4}", t)], ["09.12.2026"])


class Look(unittest.TestCase):
    def test_every_text_and_background_pair_has_a_contrast_of_at_least_4_5(self):
        for theme, colours in page.THEMES.items():
            for text_name, back_name in page.PAIRS:
                ratio = contrast(colours[text_name], colours[back_name])
                self.assertGreaterEqual(ratio, 4.5, f"{theme}: {text_name} on {back_name} is {ratio:.2f}")

    def test_the_stylesheet_uses_only_the_checked_colours(self):
        known = {value for colours in page.THEMES.values() for value in colours.values()}
        self.assertEqual(set(re.findall(r"#[0-9a-fA-F]{3,8}", page.CSS)) - known, set())
        self.assertNotIn("rgb", page.CSS)

    def test_the_button_is_a_tap_target_of_at_least_44_pixels(self):
        rule = re.search(r"\.go\{([^}]*)\}", page.CSS).group(1)
        self.assertGreaterEqual(int(re.search(r"min-height:(\d+)px", rule).group(1)), 44)

    def test_system_fonts_only(self):
        self.assertIn('font-family:system-ui,"Segoe UI",Arial,sans-serif', page.CSS)
        self.assertEqual(page.CSS.count("font-family"), 1)


if __name__ == "__main__":
    unittest.main()
