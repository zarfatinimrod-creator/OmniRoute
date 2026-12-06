"""Event types, their Hebrew labels and the default invitation wording for each.

Every text field here is only a default: an order may replace it, or set it to "" to hide it.
"""

EVENTS = {
    "wedding": "חתונה",
    "engagement": "אירוסין",
    "henna": "חינה",
    "bar_mitzvah": "בר מצווה",
    "bat_mitzvah": "בת מצווה",
    "brit": "ברית מילה",
    "kids_birthday": "יום הולדת לילד או לילדה",
    "adult_birthday": "יום הולדת",
    "sheva_brachot": "שבע ברכות",
    "housewarming": "חנוכת בית",
    "graduation": "מסיבת סיום",
}

MAIN_EVENTS = [
    "wedding",
    "engagement",
    "henna",
    "bar_mitzvah",
    "bat_mitzvah",
    "brit",
    "kids_birthday",
    "adult_birthday",
    "sheva_brachot",
]
GENERIC_EVENTS = ["housewarming", "graduation"]

TEXT_FIELDS = [
    "bsd",
    "opening",
    "invite",
    "title",
    "subtitle",
    "date_intro",
    "closing",
    "note",
]


def _sched(*pairs):
    return [{"time": t, "label": label} for t, label in pairs]


def defaults(event, gender=None, age=None):
    """Default wording for one event. gender is 'm' or 'f' (the person celebrating)."""
    female = gender == "f"
    age_txt = str(age).strip() if age not in (None, "") else ""
    d = {
        "bsd": "",
        "opening": "",
        "invite": "",
        "title": "",
        "subtitle": "",
        "date_intro": "",
        "closing": "נשמח לראותכם",
        "note": "",
        "schedule": _sched(("19:30", "קבלת פנים")),
    }
    if event == "wedding":
        d.update(
            opening="בשעה טובה ומוצלחת",
            invite="אנו שמחים להזמינכם לחגוג עמנו את יום נישואינו",
            schedule=_sched(("19:30", "קבלת פנים"), ("20:30", "חופה וקידושין")),
        )
    elif event == "engagement":
        d.update(
            opening="בשעה טובה ומוצלחת",
            invite="אנו שמחים להזמינכם לחגוג עמנו את אירוסינו",
            schedule=_sched(("20:00", "")),
        )
    elif event == "henna":
        d.update(
            opening="בשעה טובה ומוצלחת",
            invite="אנו שמחים להזמינכם לחגוג עמנו את טקס החינה של",
            title="חינה",
            schedule=_sched(("20:00", "קבלת פנים"), ("21:00", "טקס החינה")),
            closing="בואו לשמוח איתנו",
        )
    elif event == "bar_mitzvah":
        d.update(
            bsd="ב״ה",
            opening="בשבח והודיה לבורא עולם",
            invite="אנו שמחים להזמינכם לשמחת בר המצווה של בננו",
            title="בר מצווה",
        )
    elif event == "bat_mitzvah":
        d.update(
            opening="בשעה טובה ומוצלחת",
            invite="אנו שמחים להזמינכם לחגוג עמנו את בת המצווה של בתנו",
            title="בת מצווה",
        )
    elif event == "brit":
        d.update(
            bsd="ב״ה",
            opening="בשבח והודיה לבורא עולם",
            invite="אנו שמחים להזמינכם לברית המילה של בננו",
            title="ברית מילה",
            date_intro="ברית המילה תתקיים בעזרת השם",
            schedule=_sched(("07:30", "תפילת שחרית"), ("08:15", "ברית המילה וסעודת מצווה")),
        )
    elif event == "kids_birthday":
        d.update(
            opening="בואו לחגוג איתנו",
            invite="את יום ההולדת של",
            subtitle=(("חוגגת " if female else "חוגג ") + age_txt) if age_txt else "",
            schedule=_sched(("17:00", "")),
            closing="מחכים לכם",
        )
    elif event == "adult_birthday":
        d.update(
            invite="מוזמנים לחגוג עם",
            subtitle=f"יום הולדת {age_txt}" if age_txt else "",
            schedule=_sched(("20:30", "")),
        )
    elif event == "sheva_brachot":
        d.update(
            bsd="ב״ה",
            opening="בשעה טובה ומוצלחת",
            invite="אנו שמחים להזמינכם לסעודת שבע ברכות לכבוד החתן והכלה",
            title="שבע ברכות",
            schedule=_sched(("19:30", "")),
        )
    elif event == "housewarming":
        d.update(
            opening="בשעה טובה",
            invite="אנו שמחים להזמינכם לחנוכת הבית שלנו",
            title="חנוכת בית",
            schedule=_sched(("19:00", "")),
        )
    elif event == "graduation":
        d.update(
            invite="מוזמנים לחגוג איתנו את סיום הלימודים",
            title="מסיבת סיום",
            schedule=_sched(("21:00", "")),
            closing="נתראה שם",
        )
    else:
        raise ValueError(f"unknown event {event!r}; use one of: {', '.join(EVENTS)}")
    return d


def default_gender(event):
    return {"bar_mitzvah": "m", "brit": "m", "bat_mitzvah": "f"}.get(event)


def default_big_number(event, age):
    """The big decorative number some templates draw (age, or 13 / 12 for bar / bat mitzvah)."""
    if age not in (None, ""):
        return str(age).strip()
    return {"bar_mitzvah": "13", "bat_mitzvah": "12"}.get(event, "")
