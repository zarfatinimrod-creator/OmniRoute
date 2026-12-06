"""Gregorian and Hebrew date strings for invitations (Hebrew date via pyluach, MIT)."""

import datetime
import math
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


# ---------------------------------------------------------------- sunset and the Jewish calendar
# Sunset for central Israel (Tel Aviv, 32.08 N 34.78 E) from the NOAA "general solar position"
# equations (gml.noaa.gov/grad/solcalc/solareqns.PDF), accurate to a minute or two, with Israeli
# daylight saving time. Shabbat end is taken as sunset + 40 minutes and candle lighting as sunset
# - 20 minutes. ponytail: one city and fixed offsets; Jerusalem and Haifa differ by a few minutes
# and every family's custom differs, so these times only drive warnings and the 'מוצאי שבת' label.
LAT, LNG = 32.08, 34.78
SHABBAT_END_MIN = 40
CANDLES_MIN = 20


def _last_sunday(year, month):
    day = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    return day - datetime.timedelta(days=(day.weekday() + 1) % 7)


def israel_dst(day):
    """Israeli summer time: from the Friday before the last Sunday of March to the last Sunday of
    October (Daylight Saving Time Law, as amended in 2013)."""
    start = _last_sunday(day.year, 3) - datetime.timedelta(days=2)
    return start <= day < _last_sunday(day.year, 10)


def sunset_minutes(day):
    """Local sunset in central Israel, in minutes after midnight (DST applied)."""
    g = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    lat = math.radians(LAT)
    ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(lat) * math.cos(decl))
                                - math.tan(lat) * math.tan(decl)))
    utc = 720 - 4 * (LNG - ha) - eqtime
    return round(utc + (180 if israel_dst(day) else 120))


def shabbat_end_minutes(day):
    return sunset_minutes(day) + SHABBAT_END_MIN


def hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def to_minutes(text):
    """'19:30' -> 1170; None for anything else."""
    try:
        hh, mm = (int(x) for x in str(text).split(":"))
    except (ValueError, AttributeError):
        return None
    return hh * 60 + mm


def weekday_text(day, first_time=None):
    """Hebrew weekday. A Saturday event starting after Shabbat ends (sunset + 40 min) reads 'מוצאי שבת'."""
    wd = to_hebrew(day).weekday()
    t = to_minutes(first_time) if first_time else None
    if wd == 7 and t is not None and t >= shabbat_end_minutes(day):
        return "מוצאי שבת"
    return WEEKDAYS[wd]


# Yom Tov days in Israel, (Hebrew month, day); pyluach numbers months from Nisan = 1.
YOM_TOV = {(1, 15): "פסח", (1, 21): "שביעי של פסח", (3, 6): "שבועות", (7, 1): "ראש השנה",
           (7, 2): "ראש השנה", (7, 10): "יום כיפור", (7, 15): "סוכות", (7, 22): "שמיני עצרת"}
CHOL_HAMOED = {(1, d) for d in range(16, 21)} | {(7, d) for d in range(16, 22)}
TISHA_BEAV = "9 of Av"  # pyluach's name; on Shabbat the fast moves to 10 Av and keeps the name
JOY_EVENTS = {"wedding", "henna", "engagement"}  # not held in the Omer or the Three Weeks by many families


def _holy(h):
    """Name of the rest day or full fast that this Hebrew day is, else None."""
    if (h.month, h.day) in YOM_TOV:
        return YOM_TOV[(h.month, h.day)]
    if h.fast_day() == TISHA_BEAV:
        return "תשעה באב"
    if h.weekday() == 7:
        return "שבת"
    return None


# Yom HaShoah and Yom HaZikaron: pyluach does not know them, so the rules are here. Sources read 2026-12-06:
# - Yom HaShoah law, 1959 (fs.knesset.gov.il/3/law/3_lsr_210131.PDF): 27 Nisan; on a Friday, 26 Nisan.
#   Amendment 1961 (fs.knesset.gov.il/4/law/4_lsr_210130.PDF): the day runs from sunset on the eve to
#   nightfall the next day, and places of entertainment close on the eve.
#   Amendment 1997 (on a Sunday, 28 Nisan): read only in the consolidated text on he.wikisource.org,
#   not on an official page. UNVERIFIED there; 2024 (Mon 6 May, 28 Nisan) followed it.
# - Independence Day law, 1949, Knesset unofficial translation (m.knesset.gov.il/EN/About/Documents/
#   IndependenceDayLawEng.pdf): 5 Iyar; on Shabbat 3 Iyar, on a Friday 4 Iyar, on a Monday 6 Iyar.
# - Yom HaZikaron is always the day before Independence Day, from sunset on its eve: UNVERIFIED on an
#   official page (the Knesset texts I could read give 4 Iyar and the 2004 Monday move only).
def yom_hashoah(year):
    """Hebrew year -> HebrewDate of Yom HaShoah: 27 Nisan, 26 if that is a Friday, 28 if a Sunday."""
    d = _pl_dates.HebrewDate(year, 1, 27)
    return d + {6: -1, 1: 1}.get(d.weekday(), 0)


def yom_haatzmaut(year):
    """5 Iyar; Thursday 4 Iyar if that is a Friday, Thursday 3 Iyar if Shabbat, Tuesday 6 Iyar if a Monday."""
    d = _pl_dates.HebrewDate(year, 2, 5)
    return d + {6: -1, 7: -2, 2: 1}.get(d.weekday(), 0)


def yom_hazikaron(year):
    return yom_haatzmaut(year) - 1


MEMORIAL_DAYS = (("Yom HaShoah", yom_hashoah), ("Yom HaZikaron", yom_hazikaron))


def _memorial(h):
    """'Yom HaShoah' / 'Yom HaZikaron' when this Hebrew day is one, else None."""
    for name, rule in MEMORIAL_DAYS:
        if int(rule(h.year).jd) == int(h.jd):
            return name
    return None


def omer_day(h):
    """Day of the Omer count (1-49) for a Hebrew date, else 0."""
    start = _pl_dates.HebrewDate(h.year, 1, 16)
    n = int(h.jd - start.jd) + 1  # pyluach's date subtraction is unsigned, so use the day numbers
    return n if 1 <= n <= 49 else 0


def calendar_warnings(day, first_time=None, event=None):
    """Warnings for a date and first time that clash with Shabbat, Yom Tov, a fast, the Omer or the
    Three Weeks. Each one is a 'check', not a refusal: customs differ, and a synagogue event on
    Shabbat (an aliyah, a kiddush) is normal. Times are for central Israel and approximate."""
    out = []
    h = to_hebrew(day)
    t = to_minutes(first_time) if first_time else None
    sunset = sunset_minutes(day)
    end = sunset + SHABBAT_END_MIN
    today = _holy(h)
    if today:
        if t is None:
            out.append(f"the date is {today} ({hebrew_date_text(day)}) and no time is given; check the date")
        elif t < end:
            shul = today not in ("יום כיפור", "תשעה באב")
            out.append(
                f"the event starts at {hhmm(t)} on {today} ({hebrew_date_text(day)}), before it ends at about "
                f"{hhmm(end)} (central Israel, approximate). "
                + ("Fine for a synagogue event such as an aliyah or a kiddush; otherwise move " if shul else "Move ")
                + f"the time to {hhmm(end)} or later, or check the date")
    tomorrow = _holy(to_hebrew(day + datetime.timedelta(days=1)))
    if tomorrow and t is not None and t >= sunset - 180:
        start = sunset - (0 if tomorrow == "תשעה באב" else CANDLES_MIN)
        out.append(
            f"{tomorrow} starts this evening at about {hhmm(start)} (central Israel, approximate), and the event "
            f"starts at {hhmm(t)}; check that it ends well before, or move it")
    memorial = _memorial(h)
    if memorial and (t is None or t < end):
        out.append(
            f"{hebrew_date_text(day)} is {memorial}, a memorial day until nightfall at about {hhmm(end)} "
            f"(central Israel, approximate); a party then is out of place for most families. Move it to "
            f"{hhmm(end)} or later, or to another date")
    memorial_eve = _memorial(to_hebrew(day + datetime.timedelta(days=1)))
    if memorial_eve and t is not None and t >= sunset - 180:
        out.append(
            f"{memorial_eve} starts this evening at sunset, about {hhmm(sunset)} (central Israel, approximate), "
            f"and the event starts at {hhmm(t)}; a party that runs into the evening is out of place for most "
            f"families. End it before sunset, or move it")
    fast = h.fast_day()
    if fast and fast not in ("Yom Kippur", TISHA_BEAV) and (t is None or t < end - 10):
        out.append(f"{hebrew_date_text(day)} is a fast day ({fast}); most families hold a party only after the "
                   f"fast ends, at about {hhmm(end - 10)}; check the time")
    if event in JOY_EVENTS:
        n = omer_day(h)
        if n and n != 33:
            out.append(f"{hebrew_date_text(day)} is day {n} of the Omer count; many families do not hold a "
                       f"wedding, henna or engagement party until Lag BaOmer or after Shavuot (customs differ); "
                       f"check with the client")
        if (h.month == 4 and h.day >= 17) or (h.month == 5 and h.day <= 9):
            out.append(f"{hebrew_date_text(day)} is in the Three Weeks (17 Tammuz to 9 Av); weddings and parties "
                       f"are not held then by most families; check with the client")
    if event == "wedding" and (h.month, h.day) in CHOL_HAMOED:
        out.append(f"{hebrew_date_text(day)} is Chol HaMoed; weddings are not held then; check the date")
    return out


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
