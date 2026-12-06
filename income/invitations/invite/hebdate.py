"""Gregorian and Hebrew date strings for invitations (Hebrew date via pyluach, MIT)."""

import datetime
import sys

from . import VENDOR_DIR

try:  # an installed pyluach wins; the vendored copy (2.3.0, MIT) is the offline fallback
    from pyluach import dates as _pl_dates
except ImportError:  # pragma: no cover - depends on the machine
    sys.path.insert(0, VENDOR_DIR)
    from pyluach import dates as _pl_dates

# pyluach weekday(): 1 = Sunday ... 7 = Saturday
WEEKDAYS = {
    1: "יום ראשון",
    2: "יום שני",
    3: "יום שלישי",
    4: "יום רביעי",
    5: "יום חמישי",
    6: "יום שישי",
    7: "שבת",
}
WEEKDAYS_SHORT = {1: "א׳", 2: "ב׳", 3: "ג׳", 4: "ד׳", 5: "ה׳", 6: "ו׳", 7: "שבת"}

GREG_MONTHS = [
    "",
    "ינואר",
    "פברואר",
    "מרץ",
    "אפריל",
    "מאי",
    "יוני",
    "יולי",
    "אוגוסט",
    "ספטמבר",
    "אוקטובר",
    "נובמבר",
    "דצמבר",
]


def parse_iso(text):
    """'2027-01-12' -> datetime.date; raises ValueError with a clear message."""
    try:
        return datetime.date.fromisoformat(str(text).strip())
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {text!r}") from exc


def to_hebrew(day):
    return _pl_dates.GregorianDate(day.year, day.month, day.day).to_heb()


def hebrew_date_text(day):
    """'ד׳ בשבט תשפ״ז' - the usual invitation form (day, 'ב' + month, year)."""
    h = to_hebrew(day)
    return f"{h.hebrew_day()} ב{h.month_name(hebrew=True)} {h.hebrew_year()}"


def pyluach_plain(day):
    """pyluach's own string ('ד׳ שבט תשפ״ז'), kept for cross-checks."""
    return to_hebrew(day).hebrew_date_string()


def weekday_text(day, first_time=None):
    """Hebrew weekday. A Saturday event that starts at 17:00 or later reads 'מוצאי שבת'."""
    wd = to_hebrew(day).weekday()
    if wd == 7 and first_time:
        try:
            hh = int(first_time.split(":")[0])
        except ValueError:
            hh = 0
        if hh >= 17:
            return "מוצאי שבת"
    return WEEKDAYS[wd]


def evening_text(day):
    """'אור ליום רביעי, ה׳ בשבט תשפ״ז': the night before that Hebrew day (event after sunset)."""
    nxt = day + datetime.timedelta(days=1)
    wd = to_hebrew(nxt).weekday()
    name = "שבת קודש" if wd == 7 else WEEKDAYS[wd]
    return f"אור ל{name}, {hebrew_date_text(nxt)}"


def greg_numeric(day):
    return f"{day.day:02d}.{day.month:02d}.{day.year}"


def greg_short(day):
    return f"{day.day:02d}.{day.month:02d}.{day.year % 100:02d}"


def greg_long(day):
    return f"{day.day} ב{GREG_MONTHS[day.month]} {day.year}"
