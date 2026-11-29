"""Reads AliExpress search pages: products with their "sold" floors, within robots.txt and the terms.

Only `/w/` search pages and `/item/` pages are ever asked for, a few a week, slowly, and only after
the site's robots.txt (read once per run) allows the path. A page that cannot be read (a login
redirect, a captcha, a changed layout) raises Unreadable; it never reads as an empty result.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request
import urllib.robotparser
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
_robots = None  # the site's parsed robots.txt, read once per run

_SOLD = re.compile(r"\s*(\d[\d,]*(?:\.\d+)?)\s*([KM]?)\+?\s*sold\s*", re.IGNORECASE)
_SOLD_UNITS = {"": 1, "K": 1_000, "M": 1_000_000}
_DATA_BLOCK = re.compile(r"_init_data_\s*=\s*\{\s*data:\s*")
_TAG = re.compile(r"<[^>]+>")
_BLOCKED_MARKERS = ("login.aliexpress.com", "/_____tmd_____/", "captcha")
_ROBOTS_RULES = re.compile(r"^\s*user-agent\s*:", re.IGNORECASE | re.MULTILINE)
_TRAILING_STAR = re.compile(r"\*+\s*$")


class Unreadable(Exception):
    """The page could not be read as data; the caller records nothing and tries again later."""


@dataclass
class Product:
    product_id: str
    title: str
    price_usd: float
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


def _ship_usd(item: dict) -> float | None:
    """0.0 when the card says "Free shipping"; None otherwise (the search page shows no other cost)."""
    for point in item.get("sellingPoints") or []:
        for material in point.get("materials") or []:
            if material.get("type") == "TEXT" and _TAG.sub("", material.get("value") or "").strip() == "Free shipping":
                return 0.0
    return None


def _product(item: dict) -> Product | None:
    """One item of the data block as a Product; None when it has no id, no title or no USD price."""
    try:
        product_id = item["productId"]
        title = item["title"]["displayTitle"]
        sale = item["prices"]["salePrice"]
        price, currency = sale["minPrice"], sale["currencyCode"]
    except (KeyError, TypeError):
        return None
    if not (isinstance(product_id, str) and product_id.isdigit() and isinstance(title, str) and title):
        return None
    if currency != "USD" or isinstance(price, bool) or not isinstance(price, (int, float)) or price <= 0:
        return None
    rating = (item.get("evaluation") or {}).get("starRating")
    return Product(
        product_id=product_id,
        title=title,
        price_usd=float(price),
        ship_usd=_ship_usd(item),
        sold_floor=parse_sold((item.get("trade") or {}).get("tradeDesc")),
        rating=float(rating) if isinstance(rating, (int, float)) and not isinstance(rating, bool) else None,
        url_path=f"/item/{product_id}.html",
    )


def parse_search_page(html: str) -> list[Product]:
    """The products of a search page, read from its embedded product data. Raises Unreadable when
    the data block is missing or no longer has the known shape, also when only the "sold" or the
    shipping field stopped reading: a page where no product has one is a changed layout."""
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
    if products and all(p.ship_usd is None for p in products):
        raise Unreadable(f"none of the {len(products)} products in the page shows a shipping cost")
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
    path, the gap is kept and the page is counted. Raises Unreadable otherwise."""
    path = urllib.parse.urlsplit(url).path
    if path == ROBOTS_PATH:
        _take_a_page(cfg, counted=False)
        return
    if not robots_allows(path):
        raise Unreadable("robots.txt does not allow this page")
    _take_a_page(cfg)


class _AllowedRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to a page fetch_url itself would ask for; urllib would otherwise
    send up to ten more requests, to any address, before the caller sees where it landed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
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
    except OSError as error:  # URLError, HTTPError and timeouts are all OSError
        raise Unreadable(f"AliExpress did not answer: {type(error).__name__}") from None
    if not _allowed(landed):
        raise Unreadable(f"redirected away from the page, to {urllib.parse.urlsplit(landed).netloc}")
    return body.decode("utf-8", errors="replace")


def robots_allows(path: str, fetch=fetch_url) -> bool:
    """Whether the site's robots.txt allows this path. The file is read once per run; a file that
    cannot be had, or comes back as something other than rules, raises Unreadable (never "allowed")."""
    global _robots
    if _robots is None:
        text = fetch(f"https://{HOST}{ROBOTS_PATH}")
        if not _ROBOTS_RULES.search(text):
            raise Unreadable("robots.txt did not come back as rules")
        # ponytail: urllib.robotparser matches by prefix only. A trailing "*" (the site writes
        # "/search/*") means the same as no star, so it is dropped; a star inside a rule never
        # matches. Enough for /w/ and /item/; a wildcard-aware parser if the site ever needs one.
        parser = urllib.robotparser.RobotFileParser()
        parser.parse([_TRAILING_STAR.sub("", line) for line in text.splitlines()])
        _robots = parser
    return _robots.can_fetch("*", f"https://{HOST}{path}")


def search(query: str, page: int, fetch=fetch_url) -> list[Product]:
    """One `/w/` search page of the query as products. Raises Unreadable on a login redirect, a
    captcha or a page without the product block."""
    slug = urllib.parse.quote("-".join(query.split()), safe="")
    html = fetch(f"https://{HOST}/w/wholesale-{slug}.html?page={int(page)}")
    if not _DATA_BLOCK.search(html):
        blocked = any(marker in html for marker in _BLOCKED_MARKERS)
        raise Unreadable("a login or captcha page came back" if blocked else "no product data block in the page")
    return parse_search_page(html)
