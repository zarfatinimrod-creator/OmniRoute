"""The shop bot's picks journal, read only: which products the experiment has recorded.

The shop bot compares its picks with random controls. A product recorded there, in either arm
and in any week, is never posted by this tool. Nothing here prints a product id."""
import json
from pathlib import Path

from deals.errors import Unreadable


def read_journal(path: Path) -> list[dict]:
    """Every row of picks.jsonl. A missing file, a torn line or a row without a product id is
    unreadable: any of them could hide a product of the experiment."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise Unreadable("יומן הבחירות של בוט החנות לא נקרא") from None
    rows = []
    # Split on "\n" only, as the shop bot's journal does: a title may hold U+2028.
    for line in text.split("\n"):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict) or not str(row.get("product_id") or "").strip():
            raise Unreadable("ביומן הבחירות של בוט החנות יש שורה קטועה")
        rows.append(row)
    return rows


def excluded_ids(rows: list[dict]) -> set[str]:
    """Every product the experiment recorded: any arm, any week, counted or not."""
    return {str(row["product_id"]).strip() for row in rows}


def week_recorded(rows: list[dict], week: str) -> bool:
    """True when the week has at least one pick and one control. The controls are drawn after
    the picks, so a week without both could still gain products that must not be posted."""
    arms = {row.get("arm") for row in rows if row.get("week") == week}
    return {"pick", "control"} <= arms
