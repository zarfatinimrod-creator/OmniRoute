"""The owner's step lists in Hebrew, written by the build next to the files
(OUT/spreadshirt/owner-steps-he.md and OUT/displate/owner-steps-he.md).

This file is public, so it holds no detail of the owner: no name, designer name, country,
tax form name, payout service or business file type. Those come at build time from an
owner-notes JSON file kept outside the repository (make_kits.py --owner-notes FILE, or the
POD_EXPORTS_OWNER_NOTES variable). Every key is optional; a missing key falls back to the
generic text in GENERIC.

Keys (strings unless noted):
- "designer_name": the designer name he already uses on TeePublic;
- "country_line": Spreadshirt step, checking the sign-up form lists his country;
- "ss_payout": Spreadshirt payout method line;
- "ss_tax" (list): Spreadshirt tax form lines;
- "dp_gate": the Displate first step (the business file that must be open first);
- "dp_tax" (list): Displate tax data lines;
- "dp_payout": the Displate payout line;
- "money" (list): extra lines for the money section of both pages;
- "private_words" (list): words that must never appear in the public code (the hygiene test
  reads them); never written into a page.

Rules for the text: short sentences, numbered steps, no exclamation marks, no links (official
addresses are root domains he types by hand), Claude never types his passwords or numbers."""
import json
import os

GENERIC = {
    "designer_name": "",
    "country_line": "בטופס ההרשמה בדוק שהמדינה שבה אתה גר מופיעה ברשימה. אם היא לא שם, עצור ותגיד ל-Claude.",
    "ss_payout": "בחר את אמצעי התשלום שהאתר מציע למי שגר מחוץ לארה\"ב, והקלד בעצמך את פרטי החשבון. בדוק כל אות.",
    "ss_tax": [
        "מלא את הטופס של מי שאינו אזרח או תושב ארה\"ב.",
        "מספר מס (TIN) נדרש אם המדינה שלך מנפיקה מספר כזה. את מספר הזהות או מספר המס שלך אתה מקליד בעצמך.",
        "אם יש אמנת מס בין המדינה שלך לארה\"ב, האתר מציג לבד את שיעור הניכוי. השיעור לא אומת.",
    ],
    "dp_gate": "Displate משלמת על מכירות. לכן מתחילים רק אחרי שפתחת את התיק העסקי שנדרש ממך להכנסה כזאת. עד אז לא פותחים חנות ולא מעלים.",
    "dp_tax": [
        "מה בדיוק Displate שואלת לא אומת. כל פרט אישי ומספר מזהה אתה מקליד בעצמך.",
    ],
    "dp_payout": "לפי דף העזרה, Displate משלמת רק דרך שירות תשלום אחד. בדוק שם שהוא זמין במדינה שלך, והקלד בעצמך את המייל של החשבון שלך בו. בדוק כל אות.",
    "money": [],
}
LIST_KEYS = ("ss_tax", "dp_tax", "money")
PRIVATE_KEY = "private_words"
NOTES_VAR = "POD_EXPORTS_OWNER_NOTES"
WORDS_VAR = "POD_EXPORTS_PRIVATE_WORDS"


def load_notes(path=None):
    """The owner notes as a dict merged over GENERIC (path, else the POD_EXPORTS_OWNER_NOTES
    variable, else GENERIC alone)."""
    path = path or os.environ.get(NOTES_VAR)
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in GENERIC.items()}
    if not path:
        return out
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("owner notes must be a JSON object")
    unknown = set(data) - set(GENERIC) - {PRIVATE_KEY}
    if unknown:
        raise ValueError("unknown owner-note keys: %s" % ", ".join(sorted(unknown)))
    for k, v in data.items():
        if k == PRIVATE_KEY:
            continue
        if k in LIST_KEYS:
            if not isinstance(v, list):
                raise ValueError("owner-note key %s must be a list" % k)
            out[k] = [str(x) for x in v]
        else:
            out[k] = str(v)
    return out


def private_words(path=None):
    """Words that must never appear in the public code: the comma-separated
    POD_EXPORTS_PRIVATE_WORDS variable plus the notes' "private_words" list. Lower case."""
    words = os.environ.get(WORDS_VAR, "").split(",")
    path = path or os.environ.get(NOTES_VAR)
    if path:
        with open(path, encoding="utf-8") as fh:
            words += [str(w) for w in json.load(fh).get(PRIVATE_KEY, [])]
    out = []
    for w in words:
        w = w.strip().lower()
        if w and w not in out:
            out.append(w)
    return out


def _numbered(steps):
    """Steps as '1. text'; a step given as (text, [sub lines]) gets indented sub lines."""
    out = []
    for n, step in enumerate(steps, 1):
        text, subs = step if isinstance(step, tuple) else (step, [])
        out.append("%d. %s" % (n, text))
        out += ["   - %s" % s for s in subs]
    return out


def _money(notes, payout_line):
    return [
        "## כסף",
        "",
        "- הוצאות: אפס. אף צעד כאן לא עולה כסף. אם אתר מבקש תשלום, עצור ותגיד ל-Claude.",
        "- %s" % payout_line,
        "- כמה תרוויח: לא ידוע. אין לך עדיין קהל, ולא נבדקו מכירות בפועל. זו לא הבטחה להכנסה.",
    ] + ["- %s" % m for m in notes["money"]] + [""]


def spreadshirt_steps(entries, notes=None):
    """The Spreadshirt page. entries: the manifest entries of the 10 files, in upload order."""
    n = notes or load_notes()
    name = n["designer_name"].strip()
    name_line = ("שם המעצב: `%s`. זה אותו שם שיש לך ב-TeePublic. הקלד אותו באותו כתיב בדיוק, כדי שהבודקים יוכלו לקשר את העיצובים אליך." % name
                 if name else
                 "שם המעצב: אותו שם שיש לך ב-TeePublic, באותו כתיב בדיוק, כדי שהבודקים יוכלו לקשר את העיצובים אליך.")
    files = [e["file"] for e in entries]
    steps = [
        "פתח את `contact-sheet.png` ובדוק את %d העיצובים. אם משהו לא נראה לך, תגיד ל-Claude. לא מעלים כלום לפני שאישרת." % len(files),
        "ב-TeePublic, בלוח הבקרה שלך, בדוק שהעיצובים שם לא בבלעדיות (exclusive). אם כתוב שהם בלעדיים, עצור ותגיד ל-Claude.",
        "הקלד בדפדפן: `spreadshirt.com`. זה האתר של צפון אמריקה.",
        "פתח בעצמך חשבון מעצב (Partner). Claude לא פותח חשבונות ולא מקליד סיסמאות.",
        n["country_line"],
        name_line,
        ("תשלום: בלשונית Payment info לחץ \"+ Add Payout Method\".", [n["ss_payout"]]),
        ("טופס מס: לחץ \"Submit a Tax Form\", בחר \"I am not a U.S. Person\" ואז \"I am an Individual\".",
         n["ss_tax"] + ["Claude לא מקליד מספרי זהות.", "לפי דף העזרה, אישור הטופס יכול לקחת עד שבועיים."]),
        ("העלה את הקבצים אחד אחד, לפי הסדר ב-`paste-sheet.md`:", files),
        "לכל קובץ הדבק מ-`paste-sheet.md` את הכותרת, התיאור והתגיות. אל תמחק את המשפט האחרון בתיאור: הוא אומר איך הציור נעשה.",
        "אם האתר מציע כלי AI שממלא כותרת ותגיות, אל תשתמש בו. הטקסטים בדף ההדבקה כבר נבדקו מול הציור, ותגיות שלא מתאימות לציור הן סיבה לדחייה.",
        ("צבעי מוצר: הציורים כהים על רקע שקוף, אז הם מתאימים למוצרים בהירים.",
         ["אם האתר מציע תבנית מוכנה לעיצוב כהה (template), בחר בה.",
          "אחר כך כבה את הצבעים שברשימה של כל עיצוב ב-`paste-sheet.md`.",
          "השמות שם כלליים. באתר השמות משתנים לפי מוצר: כבה כל צבע שדומה לצבע ברשימה.",
          "הצעדים המדויקים בתבנית לא אומתו."]),
        "פרסם ל-Marketplace.",
        "חשבון חדש (Starter) מפרסם עד 10 עיצובים, ו-Spreadshirt בודקת אותו לקידום. בדרגה הבאה (Pilot) מותר 50 עיצובים. כשתקבל קידום, תגיד ל-Claude, והוא יכין את העשרה הבאים.",
        "אם עיצוב נדחה, שלח ל-Claude את הסיבה לפני שאתה מעלה עוד. לפי דף העזרה, מעל 10% דחיות החשבון עובר למצב Lost in Space.",
    ]
    lines = [
        "# Spreadshirt: %d עיצובים לחולצות" % len(files),
        "",
        "כמה זמן: בערך שעה וחצי, בפעם אחת.",
        "",
        "## מה יש בתיקייה",
        "",
        "- %d קבצי PNG שקופים, 3636 על 4000 פיקסלים. כל קובץ מתחת ל-10 MB, בלי שקיפות חלקית." % len(files),
        "- `contact-sheet.png`: כל העיצובים בדף אחד, לאישור שלך.",
        "- `paste-sheet.md`: לכל עיצוב כותרת, תיאור, תגיות וצבעים לכיבוי. מעתיקים משם.",
        "- `listings.csv`: אותו מידע כטבלה.",
        "",
        "## הצעדים",
        "",
    ] + _numbered(steps) + [""] + _money(n, "לפי דף העזרה, Spreadshirt משלמת פעם בחודש, אחרי שהיתרה עוברת סכום מינימום. הסכום תלוי במטבע ולא אומת.") + [
        "## לא אומת",
        "",
        "- שהמדינה שלך מופיעה בטופס ההרשמה (הטופס נבנה ב-JavaScript, אז רק אתה רואה אותו).",
        "- הצעדים בתבנית הצבעים ושמות הצבעים לכל מוצר.",
        "- סכום המינימום לתשלום.",
        "- מגבלות אורך לכותרת ולתגיות. לכן הכותרות קצרות מ-35 תווים, כמו שדף העזרה ממליץ, ולכל עיצוב 10 תגיות.",
        "",
    ]
    return "\n".join(lines)


def displate_steps(entries, weeks, notes=None):
    """The Displate page. entries: the manifest entries of the 12 files; weeks: the upload
    batches as lists of file names."""
    n = notes or load_notes()
    by_file = {e["file"]: e for e in entries}
    week_lines = []
    for k, batch in enumerate(weeks, 1):
        week_lines.append("שבוע %d: %s" % (k, ", ".join("`%s`" % f for f in batch)))
    portrait = sum(1 for e in entries if e["orientation"] == "portrait")
    steps = [
        n["dp_gate"],
        "פתח את `contact-sheet.png` ובדוק את כל %d התמונות. לא מעלים כלום לפני שאישרת." % len(entries),
        "הקלד בדפדפן: `displate.com`. פתח בעצמך חשבון. Claude לא פותח חשבונות ולא מקליד סיסמאות.",
        "ב-\"My Profile\" לחץ \"Open your Displate Shop\".",
        ("מלא את פרטי המס בחשבון. לפי דף העזרה, האישור לוקח עד 72 שעות, ובלי אישור אי אפשר לבקש תשלום.", n["dp_tax"]),
        ("ב-\"My Artist Profile\" לחץ \"Upload Artwork\". העלה 3 עד 4 תמונות בשבוע, בסדר הזה:", week_lines),
        "לכל תמונה הדבק מ-`listings.csv` את הכותרת, התגיות והתיאור. אל תמחק את המשפט האחרון בתיאור: הוא אומר איך הציור נעשה.",
        "בשלב \"Adjust your artwork\" לחץ \"Download\" ובדוק שהצבעים נראים כמו בדף האישור. לפי דף העזרה, ב-PNG הצבעים באתר יכולים להשתנות. אם משהו נראה אחרת, תגיד ל-Claude.",
        "גודל: לפי דף העזרה רק תמונה לאורך מודפסת בגודל XL. תמונה לרוחב מגיעה לכל היותר ל-L. כאן %d תמונות לאורך ו-%d לרוחב. בטבלה כתוב לכל תמונה מה הגודל הכי גדול." % (portrait, len(entries) - portrait),
        "Displate מחליטה אילו תמונות עולות לאוויר, ולפעמים יש תור. אם תמונה נדחית, שלח ל-Claude את הסיבה לפני שאתה מעלה עוד.",
        ("כשהיתרה מגיעה ל-50 דולר: למעלה מימין לחץ \"My Earnings\" ואז \"Request Payment\".",
         [n["dp_payout"], "את הסיסמה של Displate אתה מקליד בעצמך.", "לפי דף העזרה, התשלום יוצא עד 45 יום אחרי הבקשה."]),
    ]
    sizes = sorted({(e["width"], e["height"]) for e in entries})
    lines = [
        "# Displate: %d תמונות קיר" % len(entries),
        "",
        "כמה זמן: בערך שעה וחצי, על פני כמה שבועות.",
        "",
        "## מה יש בתיקייה",
        "",
        "- %d קבצי PNG, %s פיקסלים, 300 DPI. כל קובץ מתחת ל-30 MB." % (
            len(entries), " או ".join("%d על %d" % s for s in sizes)),
        "- `contact-sheet.png`: למעלה כל התמונות. למטה תצוגת חיתוך: הקו האדום הוא קצה ההדפסה, והקו המקווקו נמצא 200 פיקסלים פנימה. שום חלק של ציור לא עובר את הקו המקווקו.",
        "- `listings.csv`: כותרת, תגיות ותיאור לכל תמונה.",
        "- `src`: קבצי המקור. לא מעלים אותם.",
        "",
        "## הצעדים",
        "",
    ] + _numbered(steps) + [""] + _money(n, "לפי דף העזרה, אפשר לבקש תשלום רק מ-50 דולר, והוא מגיע עד 45 יום אחרי הבקשה.") + [
        "## לא אומת",
        "",
        "- מה בדיוק Displate שואלת בפרטי המס.",
        "- כמה מהתמונות Displate תאשר.",
        "",
    ]
    assert all(f in by_file for batch in weeks for f in batch)
    return "\n".join(lines)
