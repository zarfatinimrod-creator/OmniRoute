"""Which pool rows are posted on a day: a fixed filter and a fixed order, no judgement call."""
import hashlib
from collections import Counter


def eligible(rows: list[dict], excluded: set[str], taken: set[str], cfg: dict) -> list[dict]:
    """The rows that may be posted: outside the experiment (`excluded`), not posted or planned
    before (`taken`), with a rating shown and at least the configured rating, "sold" floor and
    price. The price floor leaves out the search page's cents-level prices: such a price is
    likely to carry terms (a bundle, a first order) that a reader does not get at checkout."""
    return [
        row for row in rows
        if row["product_id"] not in excluded
        and row["product_id"] not in taken
        and row["rating"] is not None
        and row["rating"] >= cfg["min_rating"]
        and row["sold_floor"] >= cfg["min_sold_floor"]
        and row["price_usd"] >= cfg["min_price_usd"]
    ]


def _tie(day: str, product_id: str) -> str:
    return hashlib.sha256(f"{day}|{product_id}".encode()).hexdigest()


def choose(rows: list[dict], day: str, count: int, cfg: dict, nearby: Counter | None = None) -> list[dict]:
    """Up to `count` rows: highest rating first, then most sold, then a list price before a sale
    price; equal rows in an order fixed by the day. The price itself is not a key: the cheapest
    rows are the ones most likely to cost more at checkout. At most the configured number per
    search query on the day, and in the week around it: `nearby` counts, per query, the posts
    of the other days less than seven days away."""
    nearby = nearby or Counter()
    ordered = sorted(rows, key=lambda row: (
        -row["rating"], -row["sold_floor"], row["price_kind"] != "regular", _tie(day, row["product_id"])))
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
