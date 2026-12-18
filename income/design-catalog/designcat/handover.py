"""The owner's step list, in Hebrew, with the English values he pastes. Written by the
build into the output folder (handover-he.md).

This file is public, so it holds no detail of the owner. His name, country, tax form, payout
method, money in his currency and tax notes come at build time from an owner-notes JSON file
kept outside the repository (build.py --owner-notes FILE, or the DESIGNCAT_OWNER_NOTES
variable). Every key is optional; a missing key falls back to the generic text in GENERIC.

Keys (strings unless noted):
- "title": the page heading;
- "payout_step": step 1, from its name on (the payout account both sites pay into);
- "teepublic_payout": step 2 line 2, the TeePublic payout setting;
- "account", "tax_form", "payout": step 4 lines 2-4 (Adobe account, tax form, payout);
- "money" (list): the lines of section 4, replacing the generic lines;
- "open_items" (list): extra lines for section 5, after the TeePublic line;
- "tax_note": section 6;
- "private_words" (list): words that must never appear in the public code (the hygiene
  test and verify B3 read them); never written into the handover.

Everything else (counts, types, batch lists, the TeePublic texts) is computed from the
registry and the listings, so a build reproduces the handover byte for byte.
"""
import json
import os

from .listings import DARK_GARMENTS, LISTINGS, products_for
from .registry import STOCK_SETS

GENERIC = {
    "title": "דף העברה: עיצובים וקטוריים ל-Adobe Stock ול-TeePublic",
    "payout_step": (
        "אמצעי תשלום (רק אם אין לך, 10 דקות)\n\n"
        "אותו אמצעי תשלום יכול לקבל את הכסף משני האתרים.\n"
        "1. בדוק בהגדרות התשלום של שני האתרים איזה אמצעי תשלום שניהם מציעים, ופתח בו חשבון אישי חינמי.\n"
        "2. חבר אליו את חשבון הבנק שלך."
    ),
    "teepublic_payout": "בהגדרות התשלום (payout) בחר את אמצעי התשלום משלב 1.",
    "account": "השם באנגלית בדיוק כמו בתעודה, והמדינה שבה אתה גר.",
    "tax_form": "בתוך הפורטל מלא את טופס המס שהפורטל מבקש. בלי הטופס Adobe מעכבת חלק גדול יותר מהתשלום.",
    "payout": "בהגדרות התשלום חבר את אמצעי התשלום משלב 1.",
    "money": [
        "הוצאות: אפס. אין דמי הרשמה, אין פרסום, אין כלי בתשלום.",
        "Adobe משלמת 33% ממחיר הרישיון נטו. בדוגמה של Adobe: מנוי של 29.99 דולר ל-10 רישיונות נותן 0.99 דולר לקובץ. במנויים גדולים לפחות 0.33 דולר לקובץ (למי שיש לו פחות מ-1,000 רישיונות).",
        "תשלום מ-Adobe יוצא רק כשהיתרה מגיעה ל-25 דולר, ורק 45 יום אחרי המכירה הראשונה. 25 דולר הם בין 26 ל-76 רישיונות.",
        "עם {stock} קבצים בלבד: תכנן 0 עד 5 דולר בחודש בחודשים הראשונים. הערכות של 0 עד 50 דולר בחודש הן לקטלוג של 500 עד 1,000 קבצים, ומבוססות על עדויות לא רשמיות.",
        "TeePublic: לפי בלוגים, לא מקור רשמי, בערך 4 דולר לחולצה במחיר מלא ו-2 דולר במבצע, והמבצעים רצים רוב הזמן. עם {pod} עיצובים ובלי קהל: תכנן 0 עד 3 מכירות בשלושת החודשים הראשונים (0 עד 12 דולר). התשלום פעם בחודש, ב-15.",
        "הכסף הראשון, הכי מוקדם: ב-15 בחודש שאחרי המכירה הראשונה ב-TeePublic (סף מינימום או תקופת המתנה לא אומתו). מ-Adobe: לא לפני 45 יום ו-25 דולר גם במקרה הכי טוב. סביר יותר שהתשלום הראשון מ-Adobe ייקח יותר מחצי שנה, אלא אם הקטלוג יגדל.",
        "זו הערכה, לא הבטחה. ההכנסה לא נבדקה בפועל.",
        "בשורה אחת: התחלה קטנה בלי עלות, לא משכורת.",
    ],
    "open_items": [],
    "tax_note": "בדוק מה נדרש ממך על הכנסה צדדית קבועה לפני המכירה הראשונה; Claude יזכיר לך בנקודה הזאת.",
}
LIST_KEYS = ("money", "open_items")
# read from the notes, never written into the handover
PRIVATE_KEY = "private_words"

CATEGORY_NAMES = {8: "Graphic resources", 9: "Hobbies and leisure"}
# what the scene or subject files of a set are, for the accepted-types line
SCENE_NOUN = {"PP": "הפאזלים", "GR": "הקישוטים", "CF": "הנופים"}


def load_notes(path):
    """The owner notes as a dict (empty when no file is given)."""
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("owner notes must be a JSON object")
    unknown = set(data) - set(GENERIC) - {PRIVATE_KEY}
    if unknown:
        raise ValueError("unknown owner-note keys: %s" % ", ".join(sorted(unknown)))
    out = {}
    for k, v in data.items():
        if k in LIST_KEYS or k == PRIVATE_KEY:
            if not isinstance(v, list):
                raise ValueError("owner-note key %s must be a list" % k)
            out[k] = [str(x) for x in v]
        else:
            out[k] = str(v)
    return out


def private_words(notes_path=None):
    """Words that must never appear in the public code: the comma-separated
    DESIGNCAT_PRIVATE_WORDS variable plus the "private_words" list of the owner-notes file.
    Lower case, without duplicates; empty when neither is set."""
    words = [w for w in os.environ.get("DESIGNCAT_PRIVATE_WORDS", "").split(",")]
    if notes_path:
        words += load_notes(notes_path).get(PRIVATE_KEY, [])
    out = []
    for w in words:
        w = w.strip().lower()
        if w and w not in out:
            out.append(w)
    return out


def join_he(items):
    """a, b ו-c (the Hebrew "and" is joined to the last item, with a hyphen before Latin)."""
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    last = items[-1]
    joiner = "ו" if "֐" <= last[0] <= "׿" else "ו-"
    return ", ".join(items[:-1]) + " " + joiner + last


def id_runs(specs):
    """The ids of `specs` set by set, consecutive numbers as one run: qg01 עד qg04."""
    parts = []
    for s in STOCK_SETS:
        nums = sorted(int(sp.fid[2:]) for sp in specs if sp.set == s)
        i = 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            ids = ["%s%02d" % (s.lower(), n) for n in nums[i:j + 1]]
            parts += ["%s עד %s" % (ids[0], ids[-1])] if len(ids) >= 3 else ids
            i = j + 1
    return parts


def type_lines(stock):
    """The type counts, which files are patterns and which are scenes or subjects."""
    patterns = [sp for sp in stock if sp.stock_type == "seamless pattern"]
    scenes = [sp for sp in stock if sp.stock_type == "scene or subject"]
    icons = [sp for sp in stock if sp.stock_type == "icon"]
    present = [s for s in STOCK_SETS if any(sp.set == s for sp in stock)]
    whole = [s for s in present if all(sp.tiled for sp in stock if sp.set == s)]
    part = [sp for sp in patterns if sp.set not in whole]
    pat = []
    if whole:
        pat.append("כל הקבצים %s %s" % ("בסדרה" if len(whole) == 1 else "בסדרות", join_he(s.lower() for s in whole)))
    if part:
        pat.append(("וגם " if whole else "") + join_he(id_runs(part)))
    scene_parts = []
    for s in STOCK_SETS:
        in_set = [sp for sp in stock if sp.set == s]
        mine = [sp for sp in scenes if sp.set == s]
        if not mine:
            continue
        noun = SCENE_NOUN.get(s, "הקבצים")
        if len(mine) == len(in_set):
            scene_parts.append("%s (%s)" % (noun, s.lower()))
        elif len(mine) <= 3:
            scene_parts.append("%s %s" % (noun, join_he(id_runs(mine))))
        else:
            others = [sp for sp in in_set if sp not in mine]
            scene_parts.append("%s (%s חוץ מ-%s)" % (noun, s.lower(), join_he(id_runs(others))))
    counts = ["%d דוגמאות שחוזרות בלי תפר" % len(patterns), "%d סצנות ונושאים" % len(scenes)]
    if icons:
        counts.append("%d אייקונים" % len(icons))
    return {
        "counts": join_he(counts),
        "patterns": len(patterns),
        "pattern_list": ", ".join(pat),
        "scenes": len(scenes),
        "scene_list": join_he(scene_parts),
        "part_list": join_he(id_runs(part)) if part else "",
        "gr_subjects": any(sp.set == "GR" for sp in scenes),
    }


def listing_blocks(pod, strokes):
    """The TeePublic texts to paste, one block per design, and the products line."""
    products = {sp.fid: products_for(sp.fid, strokes.get(sp.fid)) for sp in pod}
    same = len(set(products.values())) <= 1
    blocks = []
    for i, sp in enumerate(pod, 1):
        title, main, tags, desc, _colours, _products = LISTINGS[sp.fid]
        lines = ["**%d. `%s`**" % (i, sp.filename), "", "Title: `%s`" % title, "", "Main tag: `%s`" % main, ""]
        if not same:
            lines += ["Products: `%s`" % products[sp.fid], ""]
        lines += ["Tags:", "```", ", ".join(tags), "```", "Description:", "```", desc, "```"]
        blocks.append("\n".join(lines))
    if same:
        listed = ", ".join("`%s`" % p.strip() for p in next(iter(products.values()), "").split(","))
        if any("sticker" in p for p in products.values()):
            line = "מוצרים: השאר רק %s. בלי סיכות (pins): הקווים דקים מדי בגודל כזה." % listed
        else:
            line = "מוצרים: השאר רק %s. בלי מדבקות ובלי סיכות (pins): הקווים דקים מדי בגודל קטן." % listed
    else:
        line = "מוצרים: רק מה שכתוב בשורת Products של אותו קובץ. מדבקה רק איפה שכתוב sticker; סיכות (pins) אף פעם."
    return "\n\n".join(blocks), line


def handover_text(batches, pod, notes=None, strokes=None):
    """batches: [(csv file name, [stock specs])] in week order; pod: the print specs;
    notes: the owner notes (load_notes); strokes: {print id: thinnest line in px}."""
    n = dict(GENERIC)
    n.update({k: v for k, v in (notes or {}).items() if k != PRIVATE_KEY})
    stock = [sp for _name, group in batches for sp in group]
    sets = sorted({sp.set for sp in stock}, key=STOCK_SETS.index)
    per_set = max((sum(1 for sp in stock if sp.set == s) for s in sets), default=0)
    sizes = sorted({len(g) for _name, g in batches})
    t = type_lines(stock)
    week_lines = "\n".join(
        "- שבוע %d: `%s` עם %s." % (i + 1, name, ", ".join(id_runs(group))) for i, (name, group) in enumerate(batches)
    )
    cats = {}
    for sp in stock:
        cats.setdefault(sp.category, []).append(sp.set)
    main_cat = max(cats, key=lambda c: len(cats[c])) if cats else 8
    other_cats = "".join(
        " (בקובצי %s: %s)" % (join_he(sorted({s.lower() for s in cats[c]})), CATEGORY_NAMES.get(c, str(c)))
        for c in sorted(cats) if c != main_cat
    )
    blocks, products_line = listing_blocks(pod, strokes or {})
    money = "\n".join("- " + line.replace("{stock}", str(len(stock))).replace("{pod}", str(len(pod))) for line in n["money"])
    open_items = [
        "סוגי הקבצים ב-Adobe: כיוון שמסמנים את תיבת ה-AI, Adobe מקבלת רק סצנות ונושאים מקוריים, צורות פשוטות על רקע שקוף כאייקונים, ודוגמאות שחוזרות בלי תפר. "
        "זה לפי שני תקצירים של מנוע חיפוש, כי הדף עצמו חסם קריאה אוטומטית. "
        "לכן %d קבצים הם דוגמאות שחוזרות בלי תפר: %s. %d הם סצנות ונושאים: %s. אף קובץ לא מוצע כרקע."
        % (t["patterns"], t["pattern_list"], t["scenes"], t["scene_list"])
        + (" לא אומת: ש-Adobe רואה בקישוטים של gr נושא. אם יגיעו דחיות עליהם, Claude מטפל בהן (סעיף 3)." if t["gr_subjects"] else ""),
        "מספרי הקטגוריות (8 ו-9) הוסקו מסדר הרשימה של Adobe ולא נקראו בטופס עצמו. לכן הבדיקה בשלב 5, סעיף 3.",
        "ל-Adobe יש מגבלת העלאה שבועית, והמספר לא מפורסם. לפי פוסטים בקהילה כ-50 לתורם חדש (לא אומת). לכן %s בשבוע." % "/".join(str(k) for k in sizes),
        "דמיון בין קבצים: הקוד מוודא שכל שני קבצים שונים זה מזה, אבל בכמה זוגות המרווח צר, ובדיקת הדמיון של Adobe היא בדיקה אחרת. ייתכנו דחיות בגלל דמיון או בגלל פשטות.",
        "TeePublic: דפי העזרה חסמו קריאה אוטומטית. מה שכתוב כאן עליהם (הגודל 5000x5500 לכל המוצרים, תשלום ב-15 לחודש, אימות Stripe רק לאמנים מארה\"ב, בריטניה, האיחוד האירופי וקנדה אחרי 25 הזמנות) לקוח מתקצירי חיפוש. "
        "סכומי התמלוגים ומגבלה של 15 תגיות לקוחים מבלוגים. לא אומת: אם יש סף מינימום לתשלום.",
    ] + list(n["open_items"]) + [
        "העיצובים ל-TeePublic נבדקו רק על רקע בהיר. לכן הצבעים הכהים כבויים.",
        "שמות התפריטים כאן לקוחים מהתיעוד ויכולים להיות שונים מעט על המסך.",
    ]
    open_text = "\n".join("%d. %s" % (i, line) for i, line in enumerate(open_items, 1))
    tiled_note = ""
    if t["part_list"]:
        tiled_note = (
            "דוגמאות שחוזרות בלי תפר: %s. רוצה לראות איך הן חוזרות? בתיקייה `contact-sheets/` כל דף שנגמר ב-`-tiled-sheet.png` "
            "מראה כל דוגמה ארבע פעמים, צמודות.\n\n" % t["pattern_list"]
        )
    return f"""# {n["title"]}

כל הנתיבים כאן הם בתוך התיקייה `design-catalog` שמקבלים מ-Claude.

## 1. מה מוכן

1. {len(stock)} עיצובים וקטוריים (SVG) ל-Adobe Stock, ב-{len(sets)} סדרות של {per_set}, עם כותרת, מילות מפתח וקטגוריה לכל קובץ ב-{len(batches)} קובצי CSV של {"/".join(str(k) for k in sizes)} (אחד לכל שבוע).
2. {len(pod)} עיצובים שקופים (PNG בגודל 5000x5500) ל-TeePublic, לחולצות, ספלים, תיקי בד ופוסטרים, עם הטקסט להדבקה (בסוף סעיף 2).
3. כל הקבצים נבדקו בקוד (התוצאה ב-`verify-report.txt`), בלי כלי בתשלום, בלי גופן ובלי תמונה מבחוץ. כל אחד מ-{len(stock)} הקבצים ל-Adobe הוא אחד משלושת הסוגים ש-Adobe מקבלת מקבצים שנוצרו ב-AI: {t["counts"]} (סעיף 5).

## 2. מה רק אתה עושה

כללים לכל השלבים:
- כתובות מקלידים ביד בדפדפן. לא לוחצים על קישור מהודעה או ממייל.
- אין תשלום בשום שלב. אם מסך מבקש כרטיס אשראי, דמי הרשמה או תוכנית בתשלום: עוצרים וכותבים ל-Claude.
- סיסמה או קוד אימות לא שולחים לאף אחד, גם לא ל-Claude.
- אם כפתור או תפריט נראה אחרת מכאן: צלם מסך בלי פרטים אישיים ושלח ל-Claude.
- עדיף לעבוד מהמחשב: מעלים קבצים גדולים.
- רוצה לראות את העיצובים לפני? הם בתיקייה `contact-sheets/`.

### שלב 1. {n["payout_step"]}

### שלב 2. TeePublic: חשבון (10 דקות)

1. הקלד בדפדפן: `teepublic.com`. פתח חשבון אמן חינמי, עם השם שלך באנגלית.
2. {n["teepublic_payout"]}
3. כתוב ל-Claude את שם המשתמש שלך ב-TeePublic (בלי סיסמה), כדי ש-Claude יבדוק את הדפים הציבוריים אחרי הפרסום.

### שלב 3. TeePublic: {len(pod)} העיצובים (בערך 5 דקות לעיצוב)

לכל קובץ בתיקייה `teepublic/`, לפי הסדר ברשימה בסוף הסעיף:
1. העלה את קובץ ה-PNG.
2. הדבק כמו שהם את Title, Main tag, Tags ו-Description של אותו קובץ.
3. צבעים: כבה את {DARK_GARMENTS}. צבע ברירת מחדל: White. הקווים כהים ונעלמים על בגד כהה.
4. {products_line}
5. Mature content: כבוי. לחץ Publish.

### שלב 4. Adobe Stock: חשבון, מס ותשלום (20 דקות, פעם אחת)

1. הקלד בדפדפן: `contributor.stock.adobe.com`. היכנס עם ה-Adobe ID שלך (חינם; אם אין לך, פתח אותו שם בעצמך).
2. {n["account"]}
3. {n["tax_form"]}
4. {n["payout"]}

### שלב 5. Adobe Stock: קבוצה אחת בשבוע (20 דקות בשבוע, {len(batches)} שבועות)

{tiled_note}הקבצים של כל שבוע הם עמודת Filename בקובץ ה-CSV של אותו שבוע. אם Claude שולח CSV מעודכן, הוא קובע. כרגע:
{week_lines}

בכל שבוע:
1. גרור את קובצי ה-SVG של השבוע מהתיקייה `adobe-stock/` אל Uploaded Files.
2. בלשונית New בחר Upload CSV, בחר את קובץ ה-CSV של השבוע ורענן את הדף. הכותרות ומילות המפתח נכנסות לבד.
3. פתח קובץ אחד ובדוק את הקטגוריה: {CATEGORY_NAMES.get(main_cat, str(main_cat))}{other_cats}. אם כתוב שם אחר: אל תשלח, כתוב ל-Claude.
4. בכל קובץ (אם המסך מאפשר לבחור כמה קבצים יחד, אפשר בבת אחת):
   - Content type: `Vectors`
   - סמן `Created using generative AI tools` בכל {len(stock)} הקבצים. הסיבה: את הקוד שמצייר את העיצובים כתב Claude, כלי AI, לפי מפרט טקסט.
   - אל תסמן `People and Property are fictional`: אין בעיצובים אנשים או נכסים.
   - אל תסמן illustrative (שימוש עריכתי בלבד).
   - בלי releases.
5. לחץ Submit.

לא מעלים את `adobe-stock-all.csv`, את `adobe-stock/previews/` ואת `contact-sheets/`: הם לבדיקה בלבד.

### שלב 6. שוטף (רק כשמגיעה הודעה)

1. דחייה מ-Adobe או מייל מ-TeePublic: העבר ל-Claude כמו שהוא, בלי לשנות.
2. אם TeePublic מבקשים אימות דרך Stripe, תעודה או פרטי מס: עצור וכתוב ל-Claude לפני שאתה ממלא משהו.

### טקסטים להדבקה ב-TeePublic

{blocks}

## 3. מה Claude עושה בלעדיך

1. אחרי שפרסמת ב-TeePublic: עובר על הדפים הציבוריים ובודק תמונה, טקסט וצבעים.
2. על כל דחייה: קורא את הסיבה, מתקן או מחליף את הקובץ ומכין תחליף לשבוע הבא.
3. אחרי תוצאות הבדיקה של שני השבועות הראשונים ב-Adobe: מחליט לפי שיעור הדחיות אם לבנות עוד סדרות באותו קוד. רק קטלוג גדול יותר יכול להזיז את המספרים בסעיף 4.
4. Shutterstock לא עכשיו: הוא דורש קובצי EPS, ומ-1 בינואר 2027 התמלוג שם 15%.
5. מזכיר לך את נושא המס (סעיף 6).

## 4. כסף, בכנות

{money}

## 5. מה עוד פתוח או לא אומת

{open_text}

## 6. מס

{n["tax_note"]}

זה לא ייעוץ מס.
"""
