"""Short Hebrew confirmation text that spells back every detail for the client to approve."""

import re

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


def text(view, proof=True):
    L = []
    if proof:
        L.append("טיוטה לאישור")
    hello = f"שלום {view['client_name']}," if view.get("client_name") else "שלום,"
    L.append(hello)
    L.append("זו טיוטת ההזמנה. בדקו כל פרט, ובמיוחד שמות, תאריך, שעה ומקום.")
    L.append("")
    L.append(f"סוג האירוע: {view['event_label']}")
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
    L.append("התאריך העברי חושב אוטומטית לפי היום הלועזי. אם האירוע אחרי השקיעה ותרצו נוסח של ערב (אור ל...), כתבו.")
    L.append('אם הכול נכון, כתבו "מאושר". אם צריך שינוי, כתבו מה לשנות. סבב תיקונים אחד כלול במחיר.')
    return "\n".join(L) + "\n"
