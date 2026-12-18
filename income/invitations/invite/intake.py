"""The WhatsApp order form: the Hebrew text the client fills in, and a parser that turns the
filled-in text (as forwarded from a phone) into an order dict for render.py.

The parser is forgiving: labels can be shortened, values can sit on the label line or on the
lines below it, WhatsApp forward prefixes ("[10:22, 16.3.2027] name:") and direction marks are
removed. Anything it had to guess is reported as a warning so a person checks it.
"""

import datetime
import re

from . import events, hebdate, samples, templates
from .order import NIQQUD_RE, OrderError, build_view, tidy

# (key, label shown in the form, hint shown in brackets, required)
FORM_FIELDS = [
    ("event", "סוג האירוע", "חתונה, אירוסין, חינה, בר מצווה, בת מצווה, ברית, יום הולדת, שבע ברכות, חנוכת בית, מסיבת סיום", True),
    ("names", "שמות", "בדיוק כמו שיופיעו בהזמנה, עם ניקוד אם רוצים. זוג: שני שמות עם & ביניהם", True),
    ("age", "גיל", "ליום הולדת", False),
    ("gender", "בן או בת", "ליום הולדת", False),
    ("date", "תאריך", "יום.חודש.שנה, למשל 16.3.2027", True),
    ("schedule", "שעות", "שעה ומה קורה בה, שורה לכל שעה. למשל: 19:30 קבלת פנים", True),
    ("venue", "שם המקום", "אולם, גן, בית כנסת", True),
    ("address", "כתובת", "רחוב, מספר, עיר", True),
    ("hosts", "מזמינים", "למשל: הורי הכלה: ... שורה לכל משפחה. לא חובה", False),
    ("bsd", "ב״ה בראש ההזמנה", "כן או לא", False),
    ("opening", "שורה עליונה", "למשל: בשעה טובה ומוצלחת. ריק = הנוסח הרגיל", False),
    ("invite", "נוסח ההזמנה", "אם רוצים נוסח משלכם. ריק = הנוסח הרגיל", False),
    ("closing", "שורת סיום", "למשל: נשמח לראותכם. ריק = הנוסח הרגיל", False),
    ("note", "הערה בתחתית", "למשל: נא לאשר הגעה עד 10.3. לא חובה", False),
    ("template", "עיצוב", "מספר הדוגמה שאהבתם, או ריק ואבחר לפי האירוע", False),
    ("package", "חבילה", "תמונה 59 / סרטון 99 / הכול 119", True),
    ("rush", "דחוף לאותו יום", "כן או לא. תוספת 20 ₪", False),
    ("client", "שם לקבלה", "השם שיופיע על הקבלה", True),
]

# extra label spellings people write; longest match wins, so "שם המקום" beats "שם"
LABEL_ALIASES = {
    "event": ["סוג האירוע", "סוג אירוע", "האירוע", "אירוע"],
    "names": ["שמות", "שם החוגג", "שם החוגגת", "שם הילד", "שם הילדה", "שמות בני הזוג", "שם"],
    "age": ["גיל"],
    "gender": ["בן או בת", "בן/בת", "מין"],
    "date": ["תאריך האירוע", "תאריך"],
    "schedule": ["שעות", "שעה", "לוח זמנים"],
    "venue": ["שם המקום", "שם האולם", "מקום", "אולם"],
    "address": ["כתובת"],
    "hosts": ["מזמינים", "המזמינים", "משפחות"],
    "bsd": ["ב״ה בראש ההזמנה", "ב״ה"],
    "opening": ["שורה עליונה", "שורת פתיחה", "פתיחה"],
    "invite": ["נוסח ההזמנה", "נוסח"],
    "closing": ["שורת סיום", "סיום ההזמנה"],
    "note": ["הערה בתחתית", "הערה", "הערות"],
    "template": ["עיצוב", "סגנון", "מספר דוגמה", "דוגמה"],
    "package": ["חבילה"],
    "rush": ["דחוף לאותו יום", "דחוף", "באותו יום"],
    "client": ["שם לקבלה", "שם המזמין", "שם על הקבלה"],
}

EVENT_WORDS = [  # checked in order; first hit wins
    ("sheva_brachot", ["שבע ברכות"]),
    ("bat_mitzvah", ["בת מצו", "בת-מצו", "בת־מצו", "בתמצו"]),
    ("bar_mitzvah", ["בר מצו", "בר-מצו", "בר־מצו", "ברמצו"]),
    ("brit", ["ברית"]),
    ("housewarming", ["חנוכת בית", "חנוכת הבית", "חנוכת־בית"]),
    ("graduation", ["מסיבת סיום", "סיום"]),
    ("henna", ["חינה", "חנה"]),
    ("engagement", ["אירוסין", "ארוסין", "אירוסים", "מסיבת אירוסין"]),
    ("wedding", ["חתונה", "חתונת"]),
    ("birthday", ["יום הולדת", "יומולדת", "יום-הולדת", "יום־הולדת", "יום הלדת"]),
]
TWO_NAME_EVENTS = {"wedding", "engagement", "henna", "sheva_brachot"}
NO_NAME_EVENTS = {"brit", "housewarming", "graduation"}
EMPTY_WORDS = {"אין", "לא", "-", "–", "בלי", "ללא"}
YES_WORDS = {"כן", "כן.", "yes", "v", "✓"}

BIDI = re.compile("[‎‏‪-‮⁦-⁩﻿]")
FWD_PREFIX = [
    re.compile(r"^\[[^\]]{4,30}\]\s*[^:\n]{1,40}:\s*"),  # [16/03/2027, 10:22:05] name:   [10:22, 16.3.2027] name:
    re.compile(r"^\d{1,2}[./]\d{1,2}[./]\d{2,4},?\s*\d{1,2}:\d{2}\s*-\s*[^:\n]{1,40}:\s*"),  # 16.3.2027, 10:22 - name:
]
TIME_IN = re.compile(r"(?<![\d.:])([01]?\d|2[0-3])[:.]([0-5]\d)(?![\d.:])")
DATE_NUM = re.compile(r"(\d{1,2})\s*[./\-]\s*(\d{1,2})(?:\s*[./\-]\s*(\d{2,4}))?")


def form_text():
    """The text the owner sends to a client (plain, copy-paste friendly)."""
    lines = [
        "טופס הזמנה",
        "העתיקו את ההודעה, מלאו אחרי כל נקודתיים ושלחו לי בחזרה.",
        "שדה שלא רלוונטי - השאירו ריק.",
        "",
    ]
    for _key, label, hint, _req in FORM_FIELDS:
        lines.append(f"{label} ({hint}):")
    return "\n".join(lines) + "\n"


def _norm_label(text):
    s = BIDI.sub("", text)
    s = s.replace('"', "״").replace("''", "״").replace("'", "׳")
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"^[\s*•\-–\d.)]+", "", s)
    return re.sub(r"\s+", " ", s).strip(" :*")


def _split_label(line):
    """Split at the first ':' that is not inside brackets (hints in brackets may hold ':')."""
    depth = 0
    for i, ch in enumerate(line):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == ":" and depth == 0:
            return line[:i], line[i + 1:]
    return None, None


def _label_of(line):
    """Return (key, rest) when the line starts a field, else (None, None)."""
    head, rest = _split_label(line)
    if head is None or len(head) > 160 or re.fullmatch(r"\s*\d{1,2}\s*", head):
        return None, None
    label = _norm_label(head)
    if not label:
        return None, None
    best, best_len = None, 0
    for key, words in LABEL_ALIASES.items():
        for w in words:
            if (label == w or label.startswith(w + " ")) and len(w) > best_len:
                best, best_len = key, len(w)
    if best is None:
        return None, None
    return best, rest


def split_fields(text):
    """Forwarded form text -> {key: [value lines]} (order kept, blank lines dropped)."""
    fields = {}
    current = None
    for raw in text.splitlines():
        line = BIDI.sub("", raw).strip()
        for rx in FWD_PREFIX:
            line = rx.sub("", line)
        if not line:
            continue
        key, rest = _label_of(line)
        if key:
            current = key
            fields.setdefault(key, [])
            rest = rest.strip()
            if rest:
                fields[key].append(rest)
        elif current:
            fields[current].append(line)
    return fields


def _event(value, age, warnings):
    v = value.strip()
    if v in events.EVENTS:
        return v
    for key, words in EVENT_WORDS:
        if any(w in v for w in words):
            if key != "birthday":
                return key
            kid_words = ("ילד", "ילדה", "גן", "בת ", "בן ")
            if age.isdigit():
                return "kids_birthday" if int(age) < 18 else "adult_birthday"
            if any(w in v for w in kid_words):
                return "kids_birthday"
            warnings.append("לא כתוב גיל; בחרתי יום הולדת למבוגרים. לבדוק.")
            return "adult_birthday"
    for key, label in events.EVENTS.items():
        if label in v:
            return key
    raise OrderError(f"סוג אירוע לא מוכר: {value}")


def _names(lines, event, warnings):
    text = " ".join(lines).strip()
    if not text or text in EMPTY_WORDS:
        return []
    parts = [p.strip() for p in re.split(r"\s*(?:&|\+|/|,|\s-\s)\s*", text) if p.strip()]
    if len(parts) == 1 and event in TWO_NAME_EVENTS:
        m = re.fullmatch(r"(\S+)\s+ו(\S+)", NIQQUD_RE.sub("", text))
        if m:
            words = text.split()
            first, second = words[0], " ".join(words[1:])
            second = re.sub(r"^ו[֑-ׇ]*", "", second)
            parts = [first, second]
            warnings.append(f"פיצלתי את השמות לפי ו׳: {first} & {second}. לבדוק.")
    if len(parts) > 2:
        warnings.append("יותר משני שמות; השארתי את שני הראשונים. לבדוק.")
        parts = parts[:2]
    return parts


def _date(lines, today, warnings):
    text = " ".join(lines)
    m = DATE_NUM.search(text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
    else:
        mo = next((i for i, n in enumerate(hebdate.GREG_MONTHS) if i and n in text), None)
        dm = re.search(r"(\d{1,2})\s+ב?" + (hebdate.GREG_MONTHS[mo] if mo else "@"), text)
        if not (mo and dm):
            raise OrderError(f"לא הבנתי את התאריך: {text}")
        d = int(dm.group(1))
        ym = re.search(r"(20\d\d)", text)
        y = ym.group(1) if ym else None
    try:
        if y is None:
            year = today.year if datetime.date(today.year, mo, d) >= today else today.year + 1
            warnings.append(f"לא נכתבה שנה; בחרתי {year}. לבדוק.")
        else:
            year = int(y) + (2000 if int(y) < 100 else 0)
        day = datetime.date(year, mo, d)
    except ValueError as exc:
        raise OrderError(f"תאריך לא קיים: {text}") from exc
    if day < today:
        warnings.append("התאריך כבר עבר. לבדוק.")
    return day.isoformat()


def _schedule(lines):
    items = []
    for line in lines:
        pieces = re.split(r"\s*[;,|]\s*", line) if len(TIME_IN.findall(line)) > 1 else [line]
        for piece in pieces:
            m = TIME_IN.search(piece)
            if not m:
                if items and piece.strip():
                    sep = ", " if len(pieces) > 1 else " "
                    items[-1]["label"] = tidy(items[-1]["label"] + sep + piece.strip())
                continue
            hh, mm = int(m.group(1)), m.group(2)
            label = (piece[: m.start()] + " " + piece[m.end():]).strip()
            label = re.sub(r"^(בשעה|שעה|ב-)\s*", "", label).strip(" -–:.,")
            label = "" if label == "ב" else label
            label = re.sub(r"\s*(בשעה|שעה)\s*$", "", label).strip(" -–:.,")
            items.append({"time": f"{hh:02d}:{mm}", "label": tidy(label)})
    return items


def _template(value, event, warnings):
    v = value.strip()
    if not v or v in EMPTY_WORDS:
        return None
    tid = None
    num = re.search(r"\d+", v)
    if num and 1 <= int(num.group()) <= len(samples.CATALOG):
        tid = samples.CATALOG[int(num.group()) - 1]
    elif v in templates.T:
        tid = v
    else:
        tid = next((t["id"] for t in templates.T.values() if t["name"] in v or v in t["name"]), None)
    if tid is None:
        warnings.append(f"לא זיהיתי עיצוב '{v}'; נבחר לפי סוג האירוע.")
        return None
    if event not in templates.T[tid]["events"]:
        warnings.append(f"העיצוב {templates.T[tid]['name']} לא מתאים ל{events.EVENTS[event]}; נבחר עיצוב מתאים.")
        return None
    return tid


def _package(value, warnings):
    v = value.replace("₪", "").strip()
    if any(w in v for w in ("הכול", "הכל", "שניהם", "119", "שלוש", "גם וגם")):
        return "both"
    if "סרט" in v or "וידאו" in v or "99" in v:
        return "video"
    if "תמונ" in v or "59" in v:
        return "still"
    warnings.append("לא נבחרה חבילה; רשמתי 'הכול' (119 ₪). לבדוק מול הלקוח.")
    return "both"


def parse(text, today=None):
    """Return (order dict, warnings list, missing list). Never raises on a messy form:
    problems that stop the render are listed in missing."""
    today = today or datetime.date.today()
    f = split_fields(text)
    warnings, missing = [], []
    order = {}

    def one(key):
        return tidy(" ".join(f.get(key, [])))

    age = re.sub(r"[^\d]", "", one("age"))
    try:
        order["event"] = _event(one("event"), age, warnings) if one("event") else None
    except OrderError as exc:
        order["event"] = None
        warnings.append(str(exc))
    if not order["event"]:
        missing.append("סוג האירוע")
        order.pop("event")
    event = order.get("event")
    if age:
        order["age"] = age
    g = one("gender")
    if g:
        if g.startswith("בת") or "נקבה" in g or g.startswith("ילדה"):
            order["gender"] = "f"
        elif g.startswith("בן") or "זכר" in g or g.startswith("ילד"):
            order["gender"] = "m"
        else:
            warnings.append(f"לא הבנתי בן או בת: {g}")
    if event:
        names = _names(f.get("names", []), event, warnings)
        if names:
            order["names"] = names
        elif event not in NO_NAME_EVENTS:
            missing.append("שמות")
    if one("date"):
        try:
            order["date"] = _date(f["date"], today, warnings)
        except OrderError as exc:
            missing.append(str(exc))
    else:
        missing.append("תאריך")
    if f.get("schedule"):
        sched = _schedule(f["schedule"])
        if sched:
            order["schedule"] = sched
        else:
            warnings.append("לא מצאתי שעה בשדה השעות. לבדוק.")
    else:
        warnings.append("לא נכתבה שעה; יופיעו השעות הרגילות לאירוע. לבדוק.")
    for key in ("venue", "address"):
        if one(key) and one(key) not in EMPTY_WORDS:
            order[key] = one(key)
    if "venue" not in order and "address" not in order:
        missing.append("מקום או כתובת")
    hosts = [tidy(h) for line in f.get("hosts", []) for h in line.split(";") if tidy(h)]
    hosts = [h for h in hosts if h not in EMPTY_WORDS]
    if hosts:
        order["hosts"] = hosts[:4]
        if len(hosts) > 4:
            warnings.append("יותר מארבע שורות מזמינים; נשארו ארבע.")
    if "bsd" in f:
        v = one("bsd")
        if v in YES_WORDS or v.startswith("כן"):
            order["bsd"] = "ב״ה"
        elif v in EMPTY_WORDS:
            order["bsd"] = ""
    for key in ("opening", "invite", "closing", "note"):
        if key in f and one(key):
            order[key] = "" if one(key) in EMPTY_WORDS else one(key)
    if event and one("template"):
        tid = _template(one("template"), event, warnings)
        if tid:
            order["template"] = tid
    order["package"] = _package(one("package"), warnings)
    if "rush" in f:
        order["rush"] = one("rush").startswith("כן") or one("rush") in YES_WORDS
    if one("client"):
        order["client"] = {"name": one("client")}
    else:
        warnings.append("חסר שם לקבלה.")
    if not missing:
        try:
            _view, more = build_view(order, today=today)
            warnings.extend(more)
        except (OrderError, ValueError) as exc:
            missing.append(str(exc))
    return order, warnings, missing
