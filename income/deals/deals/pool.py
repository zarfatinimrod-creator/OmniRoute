"""The shop bot's weekly pool file, read only. The deals tool reads nothing else about a product."""
import json
import re
from datetime import date
from pathlib import Path

from deals.errors import Unreadable

# The fields a post may show. The paper store's resale plan (planned price, margin) is left out.
FIELDS = ("product_id", "title", "price_usd", "price_kind", "ship_usd", "ship_assumed",
          "sold_floor", "rating", "usd_ils", "query", "url_path")
_WEEK = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ITEM = re.compile(r"^/item/\d+\.html$")


def parse_day(text: str) -> date:
    """A YYYY-MM-DD date; ValueError otherwise."""
    if not _WEEK.match(text or ""):
        raise ValueError(text)
    return date.fromisoformat(text)


def newest_week(pool_dir: Path) -> str | None:
    """The newest week that has a pool file, or None."""
    weeks = [p.stem for p in Path(pool_dir).glob("*.jsonl") if _WEEK.match(p.stem)]
    return max(weeks) if weeks else None


def _number(value, low: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= low


def _valid(row) -> bool:
    return (
        isinstance(row, dict)
        and isinstance(row.get("product_id"), str) and row["product_id"].isdigit()
        and isinstance(row.get("title"), str) and row["title"].strip() != ""
        and _number(row.get("price_usd"), 0.01)
        and row.get("price_kind") in ("sale", "regular")
        and _number(row.get("ship_usd"), 0)
        and isinstance(row.get("ship_assumed"), bool)
        and _number(row.get("sold_floor"), 0)
        and (row.get("rating") is None or (_number(row["rating"], 0) and row["rating"] <= 5))
        and _number(row.get("usd_ils"), 0.01)
        and isinstance(row.get("query"), str)
        and isinstance(row.get("url_path"), str) and bool(_ITEM.match(row["url_path"]))
    )


def read_pool(pool_dir: Path, week: str) -> list[dict]:
    """The week's rows, each cut down to FIELDS. A missing file, a torn line or a row of another
    shape is unreadable: a number that cannot be trusted is never posted."""
    path = Path(pool_dir) / f"{week}.jsonl"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise Unreadable(f"קובץ המאגר של שבוע {week} לא נקרא") from None
    rows = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not _valid(row):
            raise Unreadable(f"בקובץ המאגר של שבוע {week} יש שורה שאינה קריאה")
        rows.append({field: row[field] for field in FIELDS})
    return rows
