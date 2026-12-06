"""Which pool rows are posted on a day: a fixed filter and a fixed order, no judgement call."""
import hashlib
import re
from collections import Counter


def _part(word: str) -> str:
    """One configured word or phrase as a pattern: a space or a hyphen inside it matches any run
    of spaces and hyphens, so "step counter" also finds "Step-Counter"."""
    return r"[\s-]+".join(re.escape(piece) for piece in re.split(r"[\s-]+", word.strip()))


def banned_listing(title: str, cfg: dict) -> str | None:
    """The first word of config `listing_banned_words` that the seller's listing title holds as a
    whole word (case ignored), or None. Whole words: "pill" stops "Pill Box", not "Pillow"."""
    parts = [_part(word) for word in cfg["listing_banned_words"] if word.strip()]
    if not parts:
        return None
    found = re.search(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", title, re.IGNORECASE)
    return found.group(0) if found else None


def eligible(rows: list[dict], excluded: set[str], taken: set[str], cfg: dict) -> list[dict]:
    """The rows that may be posted: outside the experiment (`excluded`), not posted or planned
    before (`taken`), with a rating shown and at least the configured rating, "sold" floor and
    price, and no word of `listing_banned_words` in the listing title. The price floor leaves
    out the search page's cents-level prices: such a price is likely to carry terms (a bundle,
    a first order) that a reader does not get at checkout. The word list leaves out product
    kinds the channel does not post (step-count fakers, spy gear, weapons, vapes, pills)."""
    return [
        row for row in rows
        if row["product_id"] not in excluded
        and row["product_id"] not in taken
        and row["rating"] is not None
        and row["rating"] >= cfg["min_rating"]
        and row["sold_floor"] >= cfg["min_sold_floor"]
        and row["price_usd"] >= cfg["min_price_usd"]
        and banned_listing(row["title"], cfg) is None
    ]


def _tie(day: str, product_id: str) -> str:
    return hashlib.sha256(f"{day}|{product_id}".encode()).hexdigest()


def choose(rows: list[dict], day: str, count: int, cfg: dict, nearby: Counter | None = None) -> list[dict]:
    """Up to `count` rows: with `prefer_shown_shipping`, the rows whose shipping the search card
    showed come first (their total is a reading, not our guess); then highest rating, most sold,
    a list price before a sale price; equal rows in an order fixed by the day. The price itself
    is not a key: the cheapest rows are the ones most likely to cost more at checkout. At most
    the configured number per search query on the day, and in the week around it: `nearby`
    counts, per query, the posts of the other days less than seven days away."""
    nearby = nearby or Counter()
    shown_first = cfg["prefer_shown_shipping"]
    ordered = sorted(rows, key=lambda row: (
        shown_first and row["ship_assumed"], -row["rating"], -row["sold_floor"], row["price_kind"] != "regular",
        _tie(day, row["product_id"])))
    chosen, today = [], Counter()
    for row in ordered:
        if len(chosen) == count:
            break
        query = row["query"]
        if (today[query] < cfg["max_per_query_per_day"]
                and today[query] + nearby[query] < cfg["max_per_query_per_week"]):
            today[query] += 1
            chosen.append(row)
    return chosen
