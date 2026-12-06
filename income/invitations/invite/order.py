"""Load an order JSON, check it, fill defaults and build the view the templates draw."""

import datetime
import json
import re

from . import events, hebdate

TIME_RE = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d$")
HEB = "א-ת"
NIQQUD_RE = re.compile("[֑-ׇ]")

LIMITS = {  # soft limits in characters (niqqud not counted); the fit check has the last word
    "names": 26,
    "invite": 90,
    "opening": 50,
    "title": 24,
    "subtitle": 40,
    "venue": 50,
    "address": 70,
    "hosts": 70,
    "closing": 50,
    "note": 90,
    "label": 40,
}
MAX_NAMES, MAX_SCHEDULE, MAX_HOSTS = 2, 4, 4
PACKAGES = {"still": 59, "video": 99, "both": 119}
PACKAGE_OUTPUTS = {  # the files each package pays for; render.py makes only these unless --only says otherwise
    "still": ("status", "chat", "confirm"),
    "video": ("video", "confirm"),
    "both": ("status", "chat", "print", "video", "confirm"),
}
RUSH_EXTRA = 20


class OrderError(ValueError):
    """The order cannot be rendered as given."""


def outputs_for(package):
    """'still' -> ('status', 'chat', 'confirm'): the outputs the package pays for (None -> 'both')."""
    package = package or "both"
    if package not in PACKAGE_OUTPUTS:
        raise OrderError(f"package must be one of {', '.join(PACKAGES)}")
    return PACKAGE_OUTPUTS[package]


def visible_len(text):
    return len(NIQQUD_RE.sub("", text or ""))


def tidy(text):
    """Trim, collapse spaces, and use Hebrew geresh/gershayim after Hebrew letters (ב"ה -> ב״ה)."""
    if text is None:
        return ""
    s = re.sub(r"\s+", " ", str(text)).strip()
    s = re.sub(rf'(?<=[{HEB}֑-ׇ])"(?=[{HEB}])', "״", s)
    s = re.sub(rf"(?<=[{HEB}֑-ׇ])'", "׳", s)
    return s


def load(path):
    with open(path, encoding="utf-8") as fh:
        try:
            return json.load(fh)
        except json.JSONDecodeError as exc:
            raise OrderError(f"order file is not valid JSON: {exc}") from exc


def _pick(order, key, default):
    """Key absent -> default; key present (even "") -> the order's value."""
    if key in order and order[key] is not None:
        return tidy(order[key])
    return default


def build_view(order, today=None, template_override=None):
    """Return (view dict, warnings list). Raises OrderError on anything that cannot render."""
    from . import templates  # local import: templates imports this module's helpers

    today = today or datetime.date.today()
    warnings = []
    if not isinstance(order, dict):
        raise OrderError("order must be a JSON object")
    event = str(order.get("event", "")).strip()
    if event not in events.EVENTS:
        raise OrderError(f"unknown event {event!r}; use one of: {', '.join(events.EVENTS)}")

    gender = order.get("gender") or events.default_gender(event)
    if gender not in (None, "m", "f"):
        raise OrderError("gender must be 'm' or 'f'")
    age = tidy(order.get("age", ""))
    if age and not re.fullmatch(r"\d{1,3}", age):
        raise OrderError(f"age must be a number, got {age!r}")

    tpl_id = template_override or order.get("template") or templates.default_for(event)
    tpl = templates.get(tpl_id)
    if event not in tpl["events"]:
        warnings.append(f"template {tpl_id} is not listed for {event}; rendering anyway")

    d = events.defaults(event, gender=gender, age=age)
    view = {"event": event, "event_label": events.EVENTS[event], "template": tpl_id}
    view["gender"] = gender
    view["age"] = age
    view["big_number"] = tidy(order.get("big_number", "")) or events.default_big_number(event, age)
    for key in events.TEXT_FIELDS:
        view[key] = _pick(order, key, d[key])

    names = order.get("names", [])
    if isinstance(names, str):
        names = [names]
    names = [tidy(n) for n in names if tidy(n)]
    if len(names) > MAX_NAMES:
        raise OrderError(f"at most {MAX_NAMES} names (two names for a couple), got {len(names)}")
    view["names"] = names
    joiner = tidy(order.get("name_joiner", "&")) or "&"
    if joiner not in ("&", "ו"):
        raise OrderError("name_joiner must be '&' or 'ו'")
    view["name_joiner"] = joiner
    view["hero"] = "names" if names else "title"
    if not names and not view["title"]:
        raise OrderError("give names, or a title for the big line")

    # dates
    if not order.get("date"):
        raise OrderError("date is required (YYYY-MM-DD)")
    try:
        day = hebdate.parse_iso(order["date"])
    except ValueError as exc:
        raise OrderError(str(exc)) from exc
    view["date_iso"] = day.isoformat()
    if day < today:
        warnings.append(f"date {day.isoformat()} is in the past")
    elif (day - today).days > 730:
        warnings.append(f"date {day.isoformat()} is more than two years away; check the year")

    schedule = order.get("schedule")
    if schedule is None:
        schedule = d["schedule"]
    if not isinstance(schedule, list):
        raise OrderError("schedule must be a list of {time, label}")
    if len(schedule) > MAX_SCHEDULE:
        raise OrderError(f"at most {MAX_SCHEDULE} schedule lines, got {len(schedule)}")
    items = []
    for item in schedule:
        if isinstance(item, str):
            item = {"time": item, "label": ""}
        t = tidy(item.get("time", ""))
        if t and not TIME_RE.match(t):
            raise OrderError(f"time must be HH:MM (24h), got {t!r}")
        if t and len(t) == 4:
            t = "0" + t
        label = tidy(item.get("label", ""))
        place = tidy(item.get("place", ""))
        if not t and not label:
            continue
        items.append({"time": t, "label": label, "place": place})
        if visible_len(label) > LIMITS["label"]:
            warnings.append(f"schedule label is long ({visible_len(label)} chars): {label}")
    view["schedule"] = items
    first_time = items[0]["time"] if items and items[0]["time"] else None

    warnings.extend(hebdate.calendar_warnings(day, first_time, event))
    view["weekday"] = _pick(order, "weekday", hebdate.weekday_text(day, first_time))
    style = order.get("hebrew_date_style", "day")
    if style not in ("day", "evening"):
        raise OrderError("hebrew_date_style must be 'day' or 'evening'")
    computed_heb = hebdate.hebrew_date_text(day) if style == "day" else hebdate.evening_text(day)
    view["hebrew_date"] = _pick(order, "hebrew_date", computed_heb)
    if order.get("hebrew_date") and tidy(order["hebrew_date"]) != computed_heb:
        warnings.append(
            f"hebrew_date override {tidy(order['hebrew_date'])!r} differs from computed {computed_heb!r}"
        )
    view["hebrew_date_computed"] = computed_heb
    view["date_num"] = hebdate.greg_numeric(day)
    view["date_short"] = hebdate.greg_short(day)
    view["date_long"] = hebdate.greg_long(day)
    view["day_num"] = str(day.day)
    view["month_name"] = hebdate.GREG_MONTHS[day.month]
    view["year"] = str(day.year)

    view["venue"] = tidy(order.get("venue", ""))
    view["address"] = tidy(order.get("address", ""))
    if not view["venue"] and not view["address"]:
        warnings.append("no venue or address given")
    hosts = order.get("hosts", [])
    if isinstance(hosts, str):
        hosts = [hosts]
    hosts = [tidy(h) for h in hosts if tidy(h)]
    if len(hosts) > MAX_HOSTS:
        raise OrderError(f"at most {MAX_HOSTS} host lines, got {len(hosts)}")
    view["hosts"] = hosts

    for key in ("invite", "opening", "title", "subtitle", "venue", "address", "closing", "note"):
        if visible_len(view[key]) > LIMITS[key]:
            warnings.append(f"{key} is long ({visible_len(view[key])} chars); the fit check decides")
    for n in names:
        if visible_len(n) > LIMITS["names"]:
            warnings.append(f"name is long ({visible_len(n)} chars): {n}")
    for h in hosts:
        if visible_len(h) > LIMITS["hosts"]:
            warnings.append(f"host line is long ({visible_len(h)} chars): {h}")

    package = order.get("package", "both")
    if package not in PACKAGES:
        raise OrderError(f"package must be one of {', '.join(PACKAGES)}")
    view["package"] = package
    view["rush"] = bool(order.get("rush", False))
    view["price"] = PACKAGES[package] + (RUSH_EXTRA if view["rush"] else 0)
    view["client_name"] = tidy((order.get("client") or {}).get("name", ""))
    view["has_niqqud"] = any(NIQQUD_RE.search(v) for v in _all_text(view))
    return view, warnings


def _all_text(view):
    for key in events.TEXT_FIELDS + ["venue", "address", "weekday", "hebrew_date"]:
        yield view.get(key, "")
    yield from view["names"]
    yield from view["hosts"]
    for item in view["schedule"]:
        yield item["label"]
        yield item["place"]


def all_text(view):
    return [t for t in _all_text(view) if t]
