"""Short Hebrew confirmation text that spells back every detail for the client to approve."""

import re

from . import hebdate

NIQQUD = re.compile("[֑-ׇ]")
PACKAGE_HE = {
    "still": "תמונה להזמנה",
    "video": "סרטון הזמנה מונפש",
    "both": "תמונה + סרטון מונפש + קובץ PDF להדפסה",
}


def spell(name):
    """'אֲבִיגַיִל־שׁוֹשַׁנָּה' -> 'א-ב-י-ג-י-ל (מקף) ש-ו-ש-נ-ה': letters only, niqqud dropped,
    spaces and hyphens named so the client sees exactly how the name is written."""
    out = []
    for word in [w for w in name.split(" ") if w]:
        parts = re.split("[\u05be\\-]", word)
        spelt = [("-".join(NIQQUD.sub("", p))) for p in parts]
        out.append(" (מקף) ".join(x for x in spelt if x))
    return " (רווח) ".join(out)


FILES_HE = {
    "still": "תמונה לסטטוס ותמונה לצ׳אט",
    "video": "סרטון לסטטוס",
    "both": "תמונה לסטטוס, תמונה לצ׳אט, סרטון וקובץ PDF להדפסה",
}
CLIENT_EVENT_LABEL = {"kids_birthday": "יום הולדת"}  # the form's option wording reads oddly back to a client


def after_sunset(view):
    """True when some time on the invitation is at or after sunset that day (central Israel)."""
    day = hebdate.parse_iso(view["date_iso"])
    sunset = hebdate.sunset_minutes(day)
    times = [hebdate.to_minutes(i["time"]) for i in view["schedule"] if i["time"]]
    return any(t is not None and t >= sunset for t in times)


def delivery_text(view):
    """The short note that goes with the final files."""
    hello = f"שלום {view['client_name']}," if view.get("client_name") else "שלום,"
    L = [hello, f"הקבצים הסופיים מצורפים: {FILES_HE[view['package']]}.", "אין עליהם סימן טיוטה."]
    if view["package"] == "both":
        L.append("את קובץ ה-PDF שולחים לדפוס כמו שהוא: 5x7 אינץ׳, עם שוליים של 3 מ״מ לחיתוך.")
    L.append("תודה, ומזל טוב.")
    return "\n".join(L) + "\n"


def text(view, proof=True):
    """Proof: the full spell-back for approval. Final (proof=False): the short delivery note."""
    if not proof:
        return delivery_text(view)
    L = ["טיוטה לאישור"]
    hello = f"שלום {view['client_name']}," if view.get("client_name") else "שלום,"
    L.append(hello)
    L.append("זו טיוטת ההזמנה. בדקו כל פרט, ובמיוחד שמות, תאריך, שעה ומקום.")
    L.append("")
    L.append(f"סוג האירוע: {CLIENT_EVENT_LABEL.get(view['event'], view['event_label'])}")
    if view["names"]:
        joined = " ו".join(view["names"]) if view["name_joiner"] == "ו" else " & ".join(view["names"])
        L.append(f"שמות: {joined}")
        L.append("איות השמות, אות אחר אות: " + " | ".join(spell(n) for n in view["names"]))
    if view["title"]:
        L.append(f"כותרת: {view['title']}")
    if view["subtitle"]:
        L.append(f"שורת משנה: {view['subtitle']}")
    L.append(f"תאריך: {view['weekday']}, {view['date_num']} ({view['date_long']})")
    if view["hebrew_date"]:
        L.append(f"תאריך עברי: {view['hebrew_date']}")
    if view["schedule"]:
        L.append("שעות:")
        for it in view["schedule"]:
            line = f"{it['time']} {it['label']}".strip() if it["time"] else it["label"]
            if it["place"]:
                line += f" ({it['place']})"
            L.append(f"- {line}")
    place = ", ".join(x for x in (view["venue"], view["address"]) if x)
    if place:
        L.append(f"מקום: {place}")
    if view["hosts"]:
        L.append("מזמינים:")
        for h in view["hosts"]:
            L.append(f"- {h}")
    wording = [x for x in (view["bsd"], view["opening"], view["invite"]) if x]
    if wording:
        L.append("נוסח הפתיחה: " + " / ".join(wording))
    if view["date_intro"]:
        L.append(f"לפני התאריך: {view['date_intro']}")
    if view["closing"]:
        L.append(f"שורת סיום: {view['closing']}")
    if view["note"]:
        L.append(f"הערה בתחתית: {view['note']}")
    L.append("")
    pkg = PACKAGE_HE[view["package"]]
    price = f"{view['price']} ₪" + (" (כולל תוספת דחוף)" if view["rush"] else "")
    L.append(f"החבילה: {pkg}. מחיר: {price}.")
    if after_sunset(view) and view["hebrew_date"] == view["hebrew_date_computed"] and not view["hebrew_date"].startswith("אור ל"):
        L.append("התאריך העברי חושב לפי היום הלועזי. האירוע אחרי השקיעה, ויש שכותבים אז את התאריך של הערב "
                 "(אור ל...). אם תרצו את זה, כתבו.")
    L.append('אם הכול נכון, כתבו "מאושר". אם צריך שינוי, כתבו מה לשנות. סבב תיקונים אחד כלול במחיר.')
    return "\n".join(L) + "\n"
