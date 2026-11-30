"""The weekly pool: the week's legal, sellable candidates, each with its day-0 AliExpress reading."""
import json
import re
from bisect import bisect_right
from datetime import date
from pathlib import Path

from shopbot.config import ROOT
from shopbot.journal import AlreadyWritten, TornJournal, read, read_torn, write_once
from shopbot.money import margin, planned_price_ils
from shopbot.sources.aliexpress import Product, Unreadable, search
from shopbot.sources.fx import usd_ils
from shopbot.sources.zap import queries_for

POOL_DIR = ROOT / "state" / "pool"


class RateUnreadable(Unreadable):
    """The dollar rate could not be read and none is kept: no pool is costed without it."""


def pool_path(week: date) -> Path:
    """The journal of the week's pool."""
    return POOL_DIR / f"{week.isoformat()}.jsonl"


def repeats_path(week: date) -> Path:
    """Beside the week's pool: the products left out of it because an earlier week recorded them."""
    return POOL_DIR / f"{week.isoformat()}.repeats.jsonl"


def left_out(week: date) -> int:
    """How many products the week's pool left out because an earlier week recorded them."""
    return len(read(repeats_path(week)))


def excluded(product: Product, cfg: dict) -> str | None:
    """The exclusion category (config `exclusions`) a keyword of which is in the title, or None.
    A keyword counts as a whole word or phrase, in either letter case, with or without a plural
    "s" or "es": "toy" is in "kids toy" and "Dog Toys", not in "Toyota"."""
    for category, by_language in cfg["exclusions"].items():
        keywords = "|".join(re.escape(keyword) for words in by_language.values() for keyword in words)
        if re.search(rf"(?<!\w)(?:{keywords})(?:e?s)?(?!\w)", product.title, re.IGNORECASE):
            return category
    return None


def _band(value: float, edges: list) -> str:
    """The band of the value between these rising edges: "<10", "10-25", "75+"."""
    i = bisect_right(edges, value)
    if i == 0:
        return f"<{edges[0]}"
    return f"{edges[-1]}+" if i == len(edges) else f"{edges[i - 1]}-{edges[i]}"


def _row(product: Product, query: str, page: int, rate: float, cfg: dict) -> dict | None:
    """The pool row of a product read on this page of the query; None when the pool leaves it out."""
    if product.price_usd is None or product.sold_floor is None or excluded(product, cfg):
        return None
    # A card without shipping text is costed with the assumed fee: an upper bound, never a free ride.
    ship_assumed = product.ship_usd is None
    ship_usd = cfg["ship_usd_assumed"] if ship_assumed else product.ship_usd
    landed_usd = round(product.price_usd + ship_usd, 2)
    if landed_usd >= cfg["landed_max_usd"]:
        return None
    price_ils = planned_price_ils(landed_usd, rate, cfg)
    if price_ils is None:
        return None
    return {
        "product_id": product.product_id,
        "title": product.title,
        "price_usd": product.price_usd,
        "price_kind": product.price_kind,
        "ship_usd": ship_usd,
        "ship_assumed": ship_assumed,
        "landed_usd": landed_usd,
        "sold_floor": product.sold_floor,
        "usd_ils": rate,
        "planned_price_ils": price_ils,
        "margin": round(margin(price_ils, landed_usd, rate, cfg), 4),
        "queries": queries_for(product, query),
        "query": query,
        "page": page,
        "sold_band": _band(product.sold_floor, cfg["sold_bands"]),
        "price_band": _band(landed_usd, cfg["price_bands_usd"]),  # of the landed cost, the cost the pool filters on
        "rating": product.rating,  # None: the card shows none
        "url_path": product.url_path,
    }


def build_pool(week: date, cfg: dict, search=search, fx=usd_ils) -> list[dict]:
    """Reads the week's candidates and writes the pool, once, to state/pool/<week>.jsonl.

    At most config `pool_pages_max` search pages: page 1 of every query (config `queries`), then
    page 2, and so on; a query whose page was unreadable or empty is not asked again. Left out:
    an excluded product, one without a price or a "sold" count, a landed cost of config
    `landed_max_usd` or more, and one with no planned price. A product found twice is kept from
    its first page.

    One product, one trial: a product that would be in the pool and that an earlier week recorded
    in state/picks.jsonl, as a pick or as a control, is left out, so neither the picker nor the
    control draw sees it again. Those are written beside the pool (`repeats_path`), each with the
    week of its first record.

    Raises AlreadyWritten, before any page is read, when the week has a pool; TornJournal, also
    before any page, when picks.jsonl is torn; RateUnreadable when there is no dollar rate;
    Unreadable, with nothing written, when no page showed a product."""
    from shopbot import picks  # here, not at the top: picks imports this module for pool_path

    path = pool_path(week)
    if path.exists():
        raise AlreadyWritten(f"{path} is already written")
    if read_torn(picks.PICKS_PATH):
        raise TornJournal(f"{picks.PICKS_PATH.name} has a torn line; no pool is built until it is repaired")
    tried = picks.recorded_before(week)
    try:
        rate = float(fx(week))
    except Unreadable as error:
        raise RateUnreadable(str(error)) from None
    rows, repeats, seen, pages_read = [], [], set(), 0
    queries, page = list(cfg["queries"]), 1
    while queries and pages_read < cfg["pool_pages_max"]:
        for query in list(queries):
            if pages_read == cfg["pool_pages_max"]:
                break
            pages_read += 1
            try:
                products = search(query, page)
            except Unreadable:
                products = []
            if not products:
                queries.remove(query)
            for product in products:
                if product.product_id in seen:
                    continue
                seen.add(product.product_id)
                row = _row(product, query, page, rate, cfg)
                if row is None:
                    continue
                if product.product_id in tried:
                    repeats.append({"product_id": product.product_id, "recorded": tried[product.product_id]})
                else:
                    rows.append(row)
        page += 1
    if not seen:
        # No product on any page is a failed read (a captcha, a changed layout), not a quiet week.
        raise Unreadable("no AliExpress page showed a product; the week's pool is not written")
    # Before the pool, and over whatever a run that died left: the list counts only beside a pool.
    path.parent.mkdir(parents=True, exist_ok=True)
    repeats_path(week).write_text("".join(json.dumps(row) + "\n" for row in repeats), encoding="utf-8")
    write_once(path, rows)
    return rows
