"""Reads AliExpress search pages: products with their "sold" floors, within robots.txt and the terms.

Only `/w/` search pages and `/item/` pages are ever asked for, a few a week, slowly, and only after
the site's robots.txt (read once per run) allows the address, its query string included. A page
that cannot be read (a login redirect, a captcha, a changed layout) raises Unreadable; it never
reads as an empty result.

The cost of a product is the price a returning buyer pays. A signed-out search page shows some
cards at a "New shoppers" deal, several times below that price; for those cards the cost is the
card's list price (the deal's "save US $x" is counted from it), and a card that shows no list
price has no cost at all.
"""
import http.client
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from shopbot.config import ROOT, load_config

HOST = "www.aliexpress.com"
ALLOWED_PATHS = ("/w/", "/item/")  # robots.txt disallows /search/* and /api/*; nothing else is needed
ROBOTS_PATH = "/robots.txt"  # the one other path asked for, to check the two above against it
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
# The site's own display preference: prices in USD, shipping to Israel, English text.
PREFERENCE_COOKIE = "aep_usuc_f=site=glo&c_tp=USD&region=IL&b_locale=en_US"
PAGES_PATH = ROOT / "state" / "aliexpress_pages.json"  # the pages asked for this week, and when the last one was

_sleep = time.sleep  # replaced in tests, with _now and _urlopen below, so no test reaches the network or waits
_now = time.time
_robots = None  # the site's robots.txt, asked for once per run: its rules for every agent, or the Unreadable of a failed read

_SOLD = re.compile(r"\s*(\d[\d,]*(?:\.\d+)?)\s*([KM]?)\+?\s*sold\s*", re.IGNORECASE)
_SOLD_UNITS = {"": 1, "K": 1_000, "M": 1_000_000}
_DATA_BLOCK = re.compile(r"_init_data_\s*=\s*\{\s*data:\s*")
_TAG = re.compile(r"<[^>]+>")
_BLOCKED_MARKERS = ("login.aliexpress.com", "/_____tmd_____/", "captcha")
_ROBOTS_RULES = re.compile(r"^\s*user-agent\s*:", re.IGNORECASE | re.MULTILINE)
_SLUG_WORD = re.compile(r"[^\W_]+")  # a run of letters and digits
_NEW_SHOPPER_TAG = "welcomedeal"  # in the tag id or the source of a selling point ("welcomedeal_test", ...)
_NEW_SHOPPER_TEXT = "new shoppers"  # how the text of such a selling point starts


class Unreadable(Exception):
    """The page could not be read as data; the caller records nothing and tries again later."""


@dataclass
class Product:
    product_id: str
    title: str
    price_usd: float | None  # None: the page shows only a new-shopper deal, not what a returning buyer pays
    price_kind: str | None  # "sale": the card's sale price; "regular": its list price (the sale price is a deal)
    ship_usd: float | None  # None: the page does not say
    sold_floor: int | None  # None: the page shows no "sold" count
    rating: float | None
    url_path: str


def parse_sold(text: str | None) -> int | None:
    """The floor of a "sold" label: "1.2K+ sold" is 1200; None when there is no count to read."""
    match = _SOLD.fullmatch(text or "")
    if not match:
        return None
    number, unit = match.groups()
    return round(float(number.replace(",", "")) * _SOLD_UNITS[unit.upper()])


def _selling_points(item: dict) -> list[tuple[str, list[str]]]:
    """The card's selling points, each as (its tag id and source, its texts without markup). The
    page has written the text in two places: `tagContent.tagText`, and `materials` of type TEXT."""
    points = []
    for point in item.get("sellingPoints") or []:
        if not isinstance(point, dict):
            continue
        content, materials = point.get("tagContent"), point.get("materials")
        texts = [content.get("tagText")] if isinstance(content, dict) else []
        for material in materials if isinstance(materials, list) else []:
            if isinstance(material, dict) and material.get("type") == "TEXT":
                texts.append(material.get("value"))
        tag = f"{point.get('sellingPointTagId')} {point.get('source')}"
        points.append((tag, [_TAG.sub("", text).strip() for text in texts if isinstance(text, str)]))
    return points


def _ship_usd(points) -> float | None:
    """0.0 when the card says "Free shipping"; None otherwise (the search page shows no other cost)."""
    return 0.0 if any(text == "Free shipping" for _, texts in points for text in texts) else None


def _new_shopper_deal(points) -> bool:
    """Whether the card's sale price is a deal for new shoppers only."""
    return any(
        _NEW_SHOPPER_TAG in tag.lower() or any(text.lower().startswith(_NEW_SHOPPER_TEXT) for text in texts)
        for tag, texts in points
    )


def _usd(price) -> float | None:
    """The amount of one price of the card's `prices`; None unless it is a positive number of USD."""
    if not isinstance(price, dict) or price.get("currencyCode") != "USD":
        return None
    amount = price.get("minPrice")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
        return None
    return float(amount)


def _product(item: dict) -> Product | None:
    """One item of the data block as a Product; None when it has no id, no title or no USD price.
    A card whose only readable price is a new-shopper deal is a Product with price_usd None."""
    try:
        product_id = item["productId"]
        title = item["title"]["displayTitle"]
        prices = item["prices"]
        price, kind = _usd(prices["salePrice"]), "sale"
    except (KeyError, TypeError):
        return None
    if not (isinstance(product_id, str) and product_id.isdigit() and isinstance(title, str) and title):
        return None
    if price is None:
        return None
    points = _selling_points(item)
    if _new_shopper_deal(points):
        # ponytail: the list price is the most a returning buyer pays, so the margin is never
        # overstated; the price after the seller's own discount is on the /item/ page only.
        regular = _usd(prices.get("originalPrice"))
        price, kind = (regular, "regular") if regular is not None and regular > price else (None, None)
    rating = (item.get("evaluation") or {}).get("starRating")
    return Product(
        product_id=product_id,
        title=title,
        price_usd=price,
        price_kind=kind,
        ship_usd=_ship_usd(points),
        sold_floor=parse_sold((item.get("trade") or {}).get("tradeDesc")),
        rating=float(rating) if isinstance(rating, (int, float)) and not isinstance(rating, bool) else None,
        url_path=f"/item/{product_id}.html",
    )


def parse_search_page(html: str) -> list[Product]:
    """The products of a search page, read from its embedded product data. Raises Unreadable when
    the data block is missing or no longer has the known shape, also when only the "sold" field
    stopped reading: a page where no product has one is a changed layout. A page without shipping
    text is readable (ship_usd None on every card): its "sold" floors are still what was asked for."""
    start = _DATA_BLOCK.search(html)
    if not start:
        raise Unreadable("no product data block in the page")
    try:
        data, _ = json.JSONDecoder().raw_decode(html, start.end())
        items = data["data"]["root"]["fields"]["mods"]["itemList"]["content"]
    except (ValueError, KeyError, TypeError):
        raise Unreadable("the product data block has an unknown shape") from None
    if not isinstance(items, list):
        raise Unreadable("the product data block has an unknown shape")
    products = [p for p in (_product(item) for item in items if isinstance(item, dict)) if p]
    if items and not products:
        raise Unreadable(f"none of the {len(items)} items in the page reads as a product")
    if products and all(p.sold_floor is None for p in products):
        raise Unreadable(f'none of the {len(products)} products in the page shows a "sold" count')
    return products


def _allowed(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    return (
        parts.scheme == "https"
        and parts.netloc == HOST
        and (parts.path.startswith(ALLOWED_PATHS) or parts.path == ROBOTS_PATH)
        and ".." not in parts.path
    )


def _week_of(now: float) -> str:
    """The Sunday (UTC) that starts the week of this moment, as an ISO date."""
    day = datetime.fromtimestamp(now, timezone.utc).date()
    return (day - timedelta(days=(day.weekday() + 1) % 7)).isoformat()


def _take_a_page(cfg: dict, counted: bool = True) -> None:
    """Waits out the gap since the last request, then counts one page against the week's maximum
    (robots.txt keeps the gap but is not a page: counted=False).
    Raises Unreadable when the week's pages are spent or the counter cannot be trusted."""
    # ponytail: no lock on the counter: one session reads the site at a time. Two at once could both
    # pass the maximum and skip the gap; an exclusive lock file around this function if that changes.
    seen = {"week": "", "pages": 0, "last": 0.0}
    if PAGES_PATH.exists():
        try:
            seen = json.loads(PAGES_PATH.read_text(encoding="utf-8"))
            seen = {"week": str(seen["week"]), "pages": int(seen["pages"]), "last": float(seen["last"])}
        except (ValueError, KeyError, TypeError):
            raise Unreadable(f"the page counter {PAGES_PATH.name} is broken; no page is asked for") from None
    week = _week_of(_now())
    pages = seen["pages"] if seen["week"] == week else 0
    if counted and pages >= cfg["max_pages_per_week"]:
        raise Unreadable(f"the week's {cfg['max_pages_per_week']} AliExpress pages are spent")
    gap = cfg["min_seconds_between_requests"]
    wait = min(gap, seen["last"] + gap - _now())  # a clock set back never waits longer than one gap
    if wait > 0:
        _sleep(wait)
    # Counted before the request: a request that fails has still reached the site.
    PAGES_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PAGES_PATH.with_name(PAGES_PATH.name + ".tmp")
    tmp.write_text(json.dumps({"week": week, "pages": pages + counted, "last": _now()}) + "\n", encoding="utf-8")
    os.replace(tmp, PAGES_PATH)


def _clear(url: str, cfg: dict) -> None:
    """What comes before every request, a redirect's next hop included: robots.txt must allow the
    path with its query string, the gap is kept and the page is counted. Raises Unreadable
    otherwise."""
    parts = urllib.parse.urlsplit(url)
    if parts.path == ROBOTS_PATH:
        _take_a_page(cfg, counted=False)
        return
    if not robots_allows(f"{parts.path}?{parts.query}" if parts.query else parts.path):
        raise Unreadable("robots.txt does not allow this page")
    _take_a_page(cfg)


class _AllowedRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to a page fetch_url itself would ask for; urllib would otherwise
    send up to ten more requests, to any address, before the caller sees where it landed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(req.full_url).path == ROBOTS_PATH:
            # Never followed: the rules must come from the one address, and clearing the next hop
            # would ask for robots.txt again, without end.
            raise Unreadable("robots.txt redirects; no page is asked for")
        if not _allowed(newurl):
            raise Unreadable(f"redirected away from the page, to {urllib.parse.urlsplit(newurl).netloc}")
        _clear(newurl, load_config())
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_urlopen = urllib.request.build_opener(_AllowedRedirects).open


def fetch_url(url: str) -> str:
    """The text of one AliExpress `/w/` or `/item/` page (or the site's robots.txt). Any other URL
    is refused with ValueError before anything is sent. Asks only for what robots.txt allows, keeps
    the configured gap between requests and the weekly page maximum; raises Unreadable when the
    page cannot be had."""
    if not _allowed(url):
        raise ValueError("refused: only /w/ and /item/ pages of the site are read")
    cfg = load_config()
    _clear(url, cfg)
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9", "Cookie": PREFERENCE_COOKIE}
    )
    try:
        with _urlopen(request, timeout=cfg["fetch_timeout_seconds"]) as response:
            landed, body = response.geturl(), response.read()
    except (OSError, http.client.HTTPException) as error:  # URLError, HTTPError, timeouts; a cut-off answer
        raise Unreadable(f"AliExpress did not answer: {type(error).__name__}") from None
    if urllib.parse.urlsplit(url).path == ROBOTS_PATH and landed != url:
        raise Unreadable("robots.txt redirects; no page is asked for")
    if not _allowed(landed):
        raise Unreadable(f"redirected away from the page, to {urllib.parse.urlsplit(landed).netloc}")
    return body.decode("utf-8", errors="replace")


def _robots_rules(text: str) -> list[tuple[bool, str, re.Pattern]]:
    """The rules robots.txt gives every agent (the groups that name "User-agent: *"), each as
    (allow or disallow, the rule as written, the rule as a pattern): "*" in a rule stands for
    any run of characters and "$" at its end for the end of the address. An empty rule is no rule."""
    rules, agents, group_has_rules = [], [], False
    for line in text.splitlines():
        field, colon, value = line.split("#", 1)[0].partition(":")
        field, value = field.strip().lower(), value.strip()
        if not colon:
            continue
        if field == "user-agent":
            if group_has_rules:  # a user-agent line after rules starts the next group
                agents, group_has_rules = [], False
            agents.append(value)
        elif field in ("allow", "disallow"):
            group_has_rules = True
            if "*" in agents and value:
                to_end = value.endswith("$")
                pattern = ".*".join(re.escape(part) for part in re.split(r"\*+", value.rstrip("$")))
                rules.append((field == "allow", value, re.compile(pattern + ("$" if to_end else ""))))
    return rules


def robots_allows(target: str, fetch=fetch_url) -> bool:
    """Whether the site's robots.txt allows this address: its path, with "?" and the query string
    when it has one. The file is asked for once per run; a file that cannot be had, or comes back
    as something other than rules, raises Unreadable (never "allowed"), and so does every later
    call of the run, without asking for the file again."""
    global _robots
    if _robots is None:
        try:
            text = fetch(f"https://{HOST}{ROBOTS_PATH}")
            if not _ROBOTS_RULES.search(text):
                raise Unreadable("robots.txt did not come back as rules")
        except Unreadable as failed:
            _robots = failed  # remembered: a failed read is not retried per query and page
            raise
        _robots = _robots_rules(text)
    if isinstance(_robots, Unreadable):
        raise Unreadable(str(_robots))
    # The standard's order (RFC 9309): the longest rule that matches decides, and "allow" wins a tie.
    # ponytail: the address is held against the rules as written, with no percent-decoding of
    # either side. The addresses asked for are letters, digits, hyphens and "?page=N"; decode
    # both sides before matching if a query ever carries anything else.
    matching = [(len(rule), allow) for allow, rule, pattern in _robots if pattern.match(target)]
    return max(matching)[1] if matching else True


def search(query: str, page: int, fetch=fetch_url) -> list[Product]:
    """One `/w/` search page of the query as products. Raises Unreadable on a login redirect, a
    captcha or a page without the product block; ValueError, before anything is asked for, when
    the query has no letter or digit to search for."""
    # Letters, digits and single hyphens only: no dot, slash or "?" of a query reaches the path.
    slug = urllib.parse.quote("-".join(_SLUG_WORD.findall(query)), safe="")
    if not slug:
        raise ValueError("refused: the query has no letter or digit to search for")
    html = fetch(f"https://{HOST}/w/wholesale-{slug}.html?page={int(page)}")
    if not _DATA_BLOCK.search(html):
        blocked = any(marker in html for marker in _BLOCKED_MARKERS)
        raise Unreadable("a login or captcha page came back" if blocked else "no product data block in the page")
    return parse_search_page(html)
