"""The owner's weekly summary and the plan sheet of one pool product: short Hebrew, read from
the journals alone. Nothing here asks a site for anything."""
import json
from datetime import date, timedelta
from pathlib import Path

from shopbot import gate, grade, picks, pool
from shopbot.config import ROOT
from shopbot.journal import TornJournal, read, read_torn
from shopbot.sources import aliexpress

REPORTS_DIR = ROOT / "reports"
ARMS = (("pick", "בחירות"), ("control", "ביקורת"))
PRICE_KINDS = {"regular": "מחיר רגיל", "sale": "מחיר מבצע"}
COST_LINE = 'עלות השבוע: 0 ש"ח.'  # Stage 1 spends nothing


def torn(week: date) -> list[str]:
    """The names of the journals under the week's report that hold a torn line."""
    paths = (pool.pool_path(week), picks.PICKS_PATH, grade.GRADES_PATH, picks.REGISTRATION_PATH, gate.GATE_PATH)
    return [path.name for path in paths if read_torn(path)]


def _pages_spent(week: date) -> int | None:
    """The AliExpress pages asked for in the week of this day (weeks start on Sunday, as the
    counter's do); None when the counter does not read."""
    if not aliexpress.PAGES_PATH.exists():
        return 0
    sunday = week - timedelta(days=(week.weekday() + 1) % 7)
    try:
        seen = json.loads(aliexpress.PAGES_PATH.read_text(encoding="utf-8"))
        return int(seen["pages"]) if str(seen["week"]) == sunday.isoformat() else 0
    except (ValueError, KeyError, TypeError):
        return None


def _pool_lines(week: date, cfg: dict) -> list[str]:
    path = pool.pool_path(week)
    pages = _pages_spent(week)
    spent = "מונה דפי AliExpress לא קריא." if pages is None else f"דפי AliExpress השבוע: {pages} מתוך {cfg['max_pages_per_week']}."
    if not path.exists():
        return ["מאגר: לא נבנה השבוע.", spent]
    # One product, one trial: a product an earlier week recorded is not in the pool again.
    return [f"מאגר: {len(read(path))} מוצרים.", f"הושמטו מהמאגר, נרשמו כבר בשבוע קודם: {pool.left_out(week)}.", spent]


def _pick_lines(week: date, cfg: dict) -> list[str]:
    """How many picks and controls the week holds, and the names of the picks that get a full plan."""
    rows = [row for row in read(picks.PICKS_PATH) if row["week"] == week.isoformat()]
    if not rows:
        return ["בחירות השבוע: לא נרשמו."]
    chosen = sorted((row for row in rows if row["arm"] == "pick"), key=lambda row: row["rank"])
    lines = [f"בחירות: {len(chosen)}, ביקורת: {len(rows) - len(chosen)}.", "המובילות:"]
    return lines + [f"{row['rank']}. {row['readings']['title']}" for row in chosen[: cfg["full_plans"]]]


def _hits(rows: list[dict], reading: str) -> int:
    """The hits among these grades: (a) and (b) under this Zap reading."""
    return sum(row["status"] == "graded" and bool(row["a"]) and bool(row[f"b_{reading}"]) for row in rows)


def _missing_by_page(grades: list[dict]) -> list[str]:
    """The missing products so far on each search page that has one, per arm: a page that lost
    its products shows here, and so does an arm that sits on such pages more than the other."""
    gone = [row for row in grades if row["status"] == "missing"]
    if not gone:
        return []
    pages = {grade._key(row): row["readings"]["page"] for row in read(picks.PICKS_PATH)}
    missing = [(pages.get(grade._key(row)), row["arm"]) for row in gone]
    parts = []
    for page in sorted({page for page, _ in missing}, key=lambda page: (page is None, page)):
        counts = ", ".join(f"{name} {missing.count((page, arm))}" for arm, name in ARMS)
        parts.append(f"{'דף לא ידוע' if page is None else f'דף {page}'} - {counts}")
    return [f"חסרים לפי דף: {'; '.join(parts)}."]


def _uncounted_lines() -> list[str]:
    """Each week that was recorded and is not counted, and why: it was recorded before the
    registration, or with a picker prompt file that is not the registered one."""
    registration = (read(picks.REGISTRATION_PATH) or [None])[0]
    reasons = {}
    for row in read(picks.PICKS_PATH):
        if not row["counted"]:
            before = registration is None or row.get("t", "") < registration.get("registered_at", "")
            reasons.setdefault(row["week"], "נרשם לפני הרישום" if before else "קובץ ההנחיות של הבוחר שונה מזה שנרשם")
    if not reasons:
        return []
    return ["שבועות שנרשמו ולא נספרים:"] + [f"- {week}: {reasons[week]}" for week in sorted(reasons)]


def _grade_lines(week: date) -> list[str]:
    """The grades written in the seven days that end on `week` (the report's day), per arm, and
    the missing (in all, and per search page) and unreadable products so far. The report runs on
    Sunday after that day's grading, so a grade written on a retry day lands in the next Sunday's
    report, each grade in exactly one. Before the registration there is no one reading of (b), so
    the hits are shown under both."""
    grades = read(grade.GRADES_PATH)
    days = {(week - timedelta(days=n)).isoformat() for n in range(7)}
    matured = [row for row in grades if row.get("t", "")[:10] in days]
    if not matured:
        lines = ["ציונים שהבשילו השבוע: אין."]
    else:
        registration = read(picks.REGISTRATION_PATH)
        lines = ["ציונים שהבשילו השבוע:"]
        for arm, name in ARMS:
            rows = [row for row in matured if row["arm"] == arm]
            if registration:
                hits = f"פגיעות {_hits(rows, registration[0]['zap_reading'])}"
            else:
                hits = "פגיעות " + ", ".join(f"לפי {reading} {_hits(rows, reading)}" for reading in grade.ZAP_READINGS)
            missing, unreadable = (sum(row["status"] == status for row in rows) for status in ("missing", "unreadable"))
            lines.append(f"- {name}: {len(rows)} ציונים, {hits}, חסרים {missing}, לא קריאים {unreadable}")
    if grades:
        for status, lead in (("missing", "חסרים עד כה"), ("unreadable", "לא קריאים עד כה")):
            counts = [f"{name} {sum(row['arm'] == arm and row['status'] == status for row in grades)}" for arm, name in ARMS]
            lines.append(f"{lead}: {', '.join(counts)}.")
            if status == "missing":
                lines += _missing_by_page(grades)
    return lines


def _arm_counts(numbers: dict) -> str:
    return f"בחירות {numbers['hits_picks']}/{numbers['counted_picks']}, ביקורת {numbers['hits_controls']}/{numbers['counted_controls']}"


def gate_lines(cfg: dict) -> list[str]:
    """Where the test stands: the pilot, or the counted hit rates, the progress to the registered
    size and the gate's result once it was read. Raises TornJournal with the gate's journals."""
    status = gate.gate_status(cfg)
    registration = read(picks.REGISTRATION_PATH)
    if not registration:
        return ["התקדמות: פיילוט, דבר לא נספר."]
    size = registration[0]["n_per_group"]
    lines = [
        "שיעורי פגיעה בספירה:",
        f"- בחירות: פגיעות {status['hits_picks']} מתוך {status['counted_picks']} ({status['rate_picks']:.1%})",
        f"- ביקורת: פגיעות {status['hits_controls']} מתוך {status['counted_controls']} ({status['rate_controls']:.1%})",
        f"התקדמות: בחירות {status['counted_picks']}/{size}, ביקורת {status['counted_controls']}/{size}.",
    ]
    if not status["ready"]:
        return lines + ["השער: טרם נקרא."]
    lines.append(f"השער: {'עבר' if status['passed'] else 'לא עבר'} (p = {status['p']:.3f}).")
    other = status["without_fallback"]
    if (other["counted_picks"], other["counted_controls"]) != (status["counted_picks"], status["counted_controls"]):
        # The same weeks without those products, at whatever size is left: its own counts, verdict and p.
        lines.append(f"בלי שבועות על מודל אחר, פגיעות: {_arm_counts(other)}, {'עבר' if other['passed'] else 'לא עבר'} (p = {other['p']:.3f}).")
    return lines


def build(week: date, cfg: dict) -> str:
    """The weekly summary of the week that starts on `week`: the pool, what it left out as
    already recorded and the pages spent, the picks, the grades that matured in the seven days
    ending on `week`, the weeks recorded but not counted, the counted hit rates, the progress,
    the gate, the cost.
    With a torn journal it says which, and shows no number."""
    lines = [f"# דוח שבועי - {week.isoformat()} (כסף נייר)", ""]
    names = torn(week)
    if names:
        lines.append(f"יומן קרוע: {', '.join(names)}. המספרים לא נקראים עד לתיקון.")
    else:
        lines += _pool_lines(week, cfg) + _pick_lines(week, cfg) + _grade_lines(week) + _uncounted_lines() + gate_lines(cfg)
        lines.append("פגיעה היא עדות לביקוש, לא הוכחה לביקוש בישראל.")
    lines.append(COST_LINE)
    return "\n".join(lines) + "\n"


def write(week: date, text: str) -> Path:
    """Writes the week's report to reports/weekly-<week>.md, over an earlier one; returns the path."""
    path = REPORTS_DIR / f"weekly-{week.isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def plan_sheet(week: date, product_id: str, cfg: dict) -> str:
    """The numbers of one product's plan, as the week's pool recorded them on day 0: the card
    price and its kind, the shipping (assumed when the card shows none), the landed cost, the
    rate, the planned price, the margin, the check against config `landed_max_usd`, the delivery
    time, the supplier link (text for the owner to open himself) and the card's rating. No page
    is read. A plan is for a pick: the product must be a recorded pick of the week.
    Raises ValueError ("refused: ...") when the week has no pool, or the product is not a
    recorded pick of the week (a control, a product never recorded, a pick of another week);
    TornJournal when the pool or picks.jsonl is torn."""
    path = pool.pool_path(week)
    for source in (path, picks.PICKS_PATH):
        if read_torn(source):
            raise TornJournal(f"{source.name} has a torn line; no plan is read from it until it is repaired")
    if not path.exists():
        raise ValueError(f"refused: the week {week.isoformat()} has no pool")
    is_pick = lambda row: (row["week"], row["arm"], row["product_id"]) == (week.isoformat(), "pick", product_id)
    if not any(map(is_pick, read(picks.PICKS_PATH))):
        raise ValueError(f"refused: not a recorded pick of {week.isoformat()}: {product_id}")
    row = next((row for row in read(path) if row["product_id"] == product_id), None)
    if row is None:
        raise ValueError(f"refused: not in the pool of {week.isoformat()}: {product_id}")
    if row["ship_assumed"]:
        shipping = f"משלוח משוער: {row['ship_usd']:.2f} דולר, הכרטיס לא מציג משלוח"
    else:
        shipping = f"משלוח: {row['ship_usd']:.2f} דולר, לפי הכרטיס"
    limit, days = cfg["landed_max_usd"], cfg["delivery_days"]
    under = "עובר" if row["landed_usd"] < limit else "לא עובר"
    rating = row.get("rating")
    return "\n".join([
        f"גיליון תכנון, שבוע {week.isoformat()} (כסף נייר): {row['title']} ({product_id})",
        f"מחיר בכרטיס: {row['price_usd']:.2f} דולר ({PRICE_KINDS[row['price_kind']]})",
        shipping,
        f"עלות כוללת: {row['landed_usd']:.2f} דולר, {row['landed_usd'] * row['usd_ils']:.2f} ש\"ח לפי שער {row['usd_ils']:.4f}",
        f"מחיר מתוכנן: {row['planned_price_ils']:.0f} ש\"ח",
        f"רווח אחרי עמלות: {row['margin']:.1%}",
        f"בדיקת {limit} דולר: {under} ({row['landed_usd']:.2f})",
        f"אספקה לישראל: חציון {days['median']} ימים, טווח {days['low']}-{days['high']}, בזעזוע מלחמה עד {days['shock']}",
        f"קישור לספק, לא נפתח: https://{aliexpress.HOST}/item/{product_id}.html",
        f"rating: {'none' if rating is None else rating}",
    ]) + "\n"
