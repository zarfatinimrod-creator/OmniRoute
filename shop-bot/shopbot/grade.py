"""Day-28 grades: every pick and control is read again and held against the hit definition that
was fixed before any outcome existed. Data that cannot be read is never a miss: the grade waits."""
import time
from datetime import date

from shopbot import picks
from shopbot.config import ROOT
from shopbot.journal import TornJournal, append, read, read_torn
from shopbot.sources.aliexpress import Unreadable, search
from shopbot.sources.zap import zap_count

GRADES_PATH = ROOT / "state" / "grades.jsonl"
ZAP_READINGS = ("same_item", "same_type")  # the two readings of condition (b); one is registered after the pilot


def hit_a(day0: int, day28: int, cfg: dict) -> bool:
    """Condition (a): the "sold" floor multiplied (config `hit.sold_mult`) from a day-0 floor of at
    least `hit.sold_base_min`, or rose by at least `hit.sold_abs`."""
    rules = cfg["hit"]
    multiplied = day0 >= rules["sold_base_min"] and day28 >= rules["sold_mult"] * day0
    return multiplied or day28 - day0 >= rules["sold_abs"]


def hit_b(z0: dict, z28: dict) -> bool:
    """Condition (b) for one Zap reading: more offers than on day 0. The stores are recorded with
    the offers and never decide."""
    return z28["offers"] > z0["offers"]


def _key(row: dict) -> tuple:
    return row["week"], row["arm"], row["product_id"]


def _no_reading(status: str, a: bool | None) -> dict:
    """The outcome of a row with no day-28 reading to show."""
    return {"sold_day28": None, "zap_day28": None, "a": a, "b_same_item": None, "b_same_type": None, "status": status}


def grade_due(today: date, cfg: dict, search=search, zap=zap_count, sleep=time.sleep) -> list[dict]:
    """Grades every pick and control that is at least config `grade_after_days` old and has no
    grade; returns the rows it added to state/grades.jsonl.

    The "sold" floor is read from the search page the pool found the product on (its row's `query`
    and `page`), one read per page whatever the number of products on it; no item page is asked
    for. The pages of the due rows are read first, in sorted (query, page) order, whichever arm
    sits on them: when the week's page budget runs out part way, the rows left for a later day
    are those of the last pages, picks and controls alike. Zap is asked for both readings: same_item per product, same_type once per query, config
    `zap_min_seconds_between_calls` apart.

    A row's status is:
    - "graded": `a` and the two `b_...` say which conditions of a hit hold;
    - "missing": the product is no longer on its page; not a hit (a False), and Zap is not asked;
    - "unreadable": its page or a Zap count could not be read on any day up to config
      `grade_retry_days` after it fell due; it counts for neither arm.
    Before that last day, a row whose data cannot be read gets nothing written and is tried again
    on the next run. A page that comes back empty, or shows the product without a "sold" count,
    is data that cannot be read.

    Raises TornJournal, before anything is read, when picks.jsonl or grades.jsonl is torn."""
    for path in (picks.PICKS_PATH, GRADES_PATH):
        if read_torn(path):
            raise TornJournal(f"{path.name} has a torn line; nothing is graded until it is repaired")
    graded = {_key(row) for row in read(GRADES_PATH)}
    due = []  # (the row, the days since it fell due)
    for row in read(picks.PICKS_PATH):
        days_due = (today - date.fromisoformat(row["week"])).days - cfg["grade_after_days"]
        if days_due >= 0 and _key(row) not in graded:
            due.append((row, days_due))
    pages: dict[tuple, dict] = {}  # (query, page) -> its products by id; none when it could not be read
    for query, page in sorted({(row["readings"]["query"], row["readings"]["page"]) for row, _ in due}):
        try:
            found = search(query, page)
        except Unreadable:
            found = []
        pages[(query, page)] = {product.product_id: product for product in found}
    counts: dict[str, dict | None] = {}  # Zap query -> its offers and stores; None when it could not be read

    def count(query: str) -> dict | None:
        if query not in counts:
            if counts:
                sleep(cfg["zap_min_seconds_between_calls"])
            try:
                found = zap(query)
                counts[query] = {"offers": found.offers, "stores": found.stores}
            except Unreadable:
                counts[query] = None
        return counts[query]

    def outcome(row: dict) -> dict | None:
        """What day 28 shows for the row; None when it cannot be read today."""
        day0 = row["readings"]
        on_page = pages[(day0["query"], day0["page"])]
        if not on_page:
            return None
        if day0["product_id"] not in on_page:
            return _no_reading("missing", a=False)
        sold = on_page[day0["product_id"]].sold_floor
        if sold is None:
            return None
        zap_day28 = {}
        for kind in ZAP_READINGS:
            zap_day28[kind] = count(day0["queries"][kind])
            if zap_day28[kind] is None:
                return None
        return {
            "sold_day28": sold,
            "zap_day28": zap_day28,
            "a": hit_a(day0["sold_floor"], sold, cfg),
            **{f"b_{kind}": hit_b(row["zap_day0"][kind], zap_day28[kind]) for kind in ZAP_READINGS},
            "status": "graded",
        }

    written = []
    for row, days_due in due:
        result = outcome(row)
        if result is None:
            if days_due < cfg["grade_retry_days"]:
                continue  # no miss from missing data: tried again on a later day
            result = _no_reading("unreadable", a=None)
        grade = {"week": row["week"], "arm": row["arm"], "product_id": row["product_id"], "counted": row["counted"], **result}
        append(GRADES_PATH, grade)
        written.append(grade)
    return written
