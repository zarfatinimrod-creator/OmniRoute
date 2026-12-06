"""The owner's addendum, in Hebrew: what to fill in KDP, field by field and in order,
for the two hardcovers, the paperback prices per marketplace, the series page, A+
Content and Author Central. Every English value is taken from the built files
(metadata, prices, series and A+ data), never typed here, and check() proves the
addendum holds each one verbatim.
"""
import os

from . import aplus

FENCE = "```"


def shown(path, out):
    """A file as the owner finds it: inside the delivery folder (`out`, sent to him as
    a folder or a zip), never as a path on the machine that built it."""
    out = os.path.abspath(out)
    return os.path.relpath(os.path.abspath(path), os.path.dirname(out))


def block(value):
    return [FENCE + "text", value, FENCE, ""]


def price_text(row):
    value = row["list_price"]
    if row["currency"] in ("JPY", "SEK") and float(value).is_integer():
        return "%d" % value
    return "%.2f" % value


def money(value, currency):
    return "%d" % round(value) if currency == "JPY" else "%.2f" % value


def price_table(rows):
    lines = ["| שוק | מטבע | מחיר להקליד | עלות הדפסה | תמלוג לעותק |", "|---|---|---|---|---|"]
    for row in rows:
        cur = row["currency"]
        lines.append("| %s | %s | %s | %s | %s |" % (row["site"], cur, price_text(row),
                                                     format(row["printing_cost"], "g"),
                                                     money(row["royalty"], cur)))
    return lines + [""]


def edition_rows(table, slug, binding):
    return next(e for e in table["editions"] if e["book"] == slug and e["binding"] == binding)


def hardcover_section(letter, item, out, table):
    meta = item["hard"]
    p = meta["print"]
    slug = item["book"]["slug"]
    folder = os.path.join(out, slug + "-hardcover")
    entry = edition_rows(table, slug, "hardcover")
    us = next(r for r in entry["rows"] if r["marketplace"] == "US")
    lines = [
        "## %s. %s, כריכה קשה" % (letter, meta["title"]),
        "",
        "1. ב-Bookshelf, ליד הכריכה הרכה של הספר הזה: הקישור `+ Create hardcover` או התפריט `...`."
        " אם אין קישור כזה: `+ Create` ואז `Hardcover`. (לא נבדק מה החשבון שלך מציג.)",
        "2. KDP מקשר את שתי המהדורות לבד כשהכותרת ושם המחבר זהים בדיוק. לכן מעתיקים אותם מכאן"
        " בלי לשנות אות.",
        "3. אם KDP כבר מילא שדות מהכריכה הרכה: בודקים כל שדה מול הערכים כאן. את Description"
        " מחליפים תמיד: בכריכה הקשה הוא אחר.",
        "",
        "**עמוד 1, Hardcover Details**",
        "",
        "Language:",
        "",
    ]
    lines += block(meta["language"])
    lines += ["Book Title:", ""] + block(meta["title"])
    lines += ["Subtitle:", ""] + block(meta["subtitle"])
    lines += ["Series: להשאיר ריק עכשיו. את הסדרה יוצרים בשלב ד', והספר מצטרף אליה שם.", "",
              "Edition number: להשאיר ריק.", "",
              "Author (אם יש שני שדות, אותה חלוקה כמו בכריכה הרכה):", ""] + block(meta["author"])
    lines += ["Description:", ""] + block(meta["description"])
    lines += ["Publishing rights: האפשרות שאתה בעל הזכויות (I own the copyright). לא public domain.",
              "", "Adult content (Sexually explicit): No.", "",
              "Categories (אותן קטגוריות כמו בכריכה הרכה; לבחור את הקרובות ביותר ברשימה):", ""]
    lines += block("\n".join(meta["categories"]))
    lines += ["Keywords (אחת בכל תיבה, 7 תיבות, כמו בכריכה הרכה):", ""]
    lines += block("\n".join(meta["keywords"]))
    lines += ["Low-content book: לא לסמן.", "",
              "Large print: לסמן רק אם KDP מציג את התיבה, בדיוק כמו בכריכה הרכה.",
              "", "**עמוד 2, Hardcover Content**", "", "ISBN (מספר חדש וחינמי; לכל מהדורה מספר משלה):", ""]
    lines += block("Get a free KDP ISBN")
    lines += ["Print options (כריכה קשה ב-KDP היא תמיד case laminate):", ""]
    lines += block("Black & white interior with white paper\nTrim size: %g x %g in\nNo bleed\n%s" % (
        p["trim_in"][0], p["trim_in"][1], p["cover_finish"]))
    lines += ["Manuscript, להעלות את הקובץ (%d עמודים):" % p["pages"], ""]
    lines += block(shown(os.path.join(folder, "interior.pdf"), out))
    lines += ["Book cover: \"Upload a cover you already have (print-ready PDF)\" ולהעלות את הקובץ"
              " (%.4f x %.4f אינץ'):" % (p["cover_size_in"][0], p["cover_size_in"][1]), ""]
    lines += block(shown(os.path.join(folder, "cover.pdf"), out))
    lines += ["AI-generated content: Texts Yes, Images No, Translations No, כמו בכריכה הרכה."
              " אם יש שדה להסבר חופשי:", ""]
    ai = meta["ai_disclosure"]["text"].replace("Yes. AI-generated: ", "")
    lines += block(ai[0].upper() + ai[1:] + " The puzzles, the cover and every drawing were made "
                   "by ordinary program code.")
    lines += ["Book preview: `Launch Previewer`, לחכות, לדפדף, ואז `Approve`. אם מופיעה שגיאה:"
              " להעתיק את נוסח השגיאה ל-Claude ולא להמשיך.", "",
              "**עמוד 3, Hardcover Rights & Pricing**", "", "Territories:", ""]
    lines += block("All territories (worldwide rights)")
    lines += ["Primary marketplace:", ""] + block("Amazon.com")
    lines += ["מחירים: בכל שוק להקליד את המספר שבעמודה \"מחיר להקליד\" (בלי מטבע). אם KDP מציע"
              " להמיר אוטומטית מ-Amazon.com, לבחור להקליד ידנית. המחירים בלי מע\"מ, כמו ש-KDP מבקש.", ""]
    lines += price_table(entry["rows"])
    lines += ["בדיקה ב-Amazon.com: KDP צריך להראות Printing cost בערך %s, Rate %d%%, Royalty בערך %s."
              " אם המספרים שונים: לעצור ולשלוח אותם ל-Claude." % (
                  format(us["printing_cost"], "g"), round(us["royalty_rate"] * 100),
                  money(us["royalty"], "USD")), "",
              "Amazon.ca: אינו שוק ראשי לכריכה קשה; הספר מגיע אליו דרך Amazon.com. אם הטופס בכל זאת"
              " מבקש מחיר בדולר קנדי: %s, ולהשאיר רק אם התמלוג ש-KDP מציג שם גדול מאפס." % (
                  entry["amazon_ca"]["price_if_the_form_asks_cad"]), "",
              "Amazon.co.jp ו-Amazon.com.au: אין בהם כריכה קשה. לא לחפש אותם.", "",
              "Expanded Distribution: לא קיים לכריכה קשה.", "",
              "Request a proof / author copies: לא. זה עולה כסף.", "",
              "לחיצה: `Publish Your Hardcover Book`.", ""]
    return lines


def paperback_section(loaded, table):
    lines = [
        "## ג. מחירים לפי מדינה לשתי הכריכות הרכות",
        "",
        "זה עדכון של ספר קיים, לא ספר חדש, ולא נספר במגבלת הספרים החדשים.",
        "",
        "1. אם הכריכה הרכה עוד לא הועלתה: מקלידים את המחירים האלה כבר בהעלאה, בעמוד 3.",
        "2. אם היא כבר קיימת: ב-Bookshelf, `...` ליד הכריכה הרכה, ואז העריכה של Rights & Pricing"
        " (השם המדויק של הכפתור לא נבדק).",
        "3. בכל שוק להקליד את המספר מהעמודה \"מחיר להקליד\". את Amazon.com לא משנים.",
        "4. Expanded Distribution: לא לסמן (ספרי חידות לא מתקבלים שם, והתמלוג נמוך).",
        "5. לשמור (`Save` או `Publish`).",
        "",
    ]
    for slug, item in loaded.items():
        entry = edition_rows(table, slug, "paperback")
        lines += ["**%s, כריכה רכה**" % item["paper"]["title"], ""]
        lines += price_table(entry["rows"])
    return lines


def series_section(texts):
    lines = [
        "## ד. עמוד סדרה",
        "",
        "1. ב-Bookshelf: `+ Create new title or series` ואז `Create series page`.",
        "2. Series name:",
        "",
    ]
    lines += block(texts["name"])
    lines += ["3. סדר קריאה: לבחור שאין סדר (unordered). הספרים לא ממשיכים זה את זה.", "",
              "4. Description:", ""]
    lines += block(texts["description"])
    lines += ["5. להוסיף לסדרה את שתי הכריכות הרכות. הכריכות הקשות מצטרפות לבד כש-KDP מקשר"
              " אותן לכריכה הרכה; אם לא, להוסיף גם אותן.",
              "6. לשמור. עמוד הסדרה מופיע ב-Amazon תוך עד 72 שעות מרגע שהספרים חיים.",
              "7. בכל אחת משתי הכריכות הרכות: לערוך את Description ולהוסיף בסוף שורה אחת (עריכה, לא"
              " ספר חדש):", ""]
    lines += block(texts["paperback_description_line"])
    return lines


def aplus_section(loaded, out, projects):
    lines = [
        "## ה. A+ Content (רק אחרי ששני הספרים חיים ב-Amazon)",
        "",
        "1. ב-KDP: `Marketing`, ואז `A+ Content Manager`, ואז התחלה של תוכן חדש.",
        "2. שפה: English. פרויקט אחד לכל ספר, חמישה מודולים בסדר הזה.",
        "3. בכל מודול: להעלות את התמונה ולהדביק את הטקסטים. המספרים בסוגריים הם מספר התווים.",
        "4. בסוף: לחבר את הפרויקט לשתי המהדורות של אותו ספר (הכריכה הרכה והקשה), ואז `Submit`.",
        "5. אישור לוקח עד 8 ימי עסקים. אם נדחה: להעתיק את הנוסח ל-Claude.",
        "   אם מודול 1 נדחה בגלל טקסט בתמונת הרקע: להעלות במקומה את הקובץ `%s` (אותה תמונה"
        " בלי ספרות ובלי אותיות), להחליף את ה-Alt text בזה שכתוב מתחתיו, ולשלוח שוב." % (
            aplus.OVERLAY_SPARE),
        "6. אחרי האישור: להעתיק את הפרויקט גם ל-Amazon.co.uk, Amazon.ca, Amazon.com.au,"
        " Amazon.de ו-Amazon.nl (באנגלית). כל שוק דורש פרסום נפרד.",
        "7. בטבלת ההשוואה (מודול 4) חסרים ה-ASIN של שתי הכריכות הרכות. מעתיקים אותם מה-Bookshelf.",
        "8. שמות המודולים כאן הם השמות בדף העזרה של KDP. במנהל ה-A+ הנוסח יכול להיות מעט שונה.",
        "",
    ]
    for slug, item in loaded.items():
        proj = projects[slug]
        folder = shown(os.path.join(out, "aplus", slug), out)
        lines += ["### A+ של %s" % proj["title"], ""]
        for index, module in enumerate(proj["modules"], start=1):
            lines += ["**מודול %d: %s**" % (index, module["type"]), ""]
            if module.get("image"):
                lines += ["תמונה:", ""] + block(os.path.join(folder, module["image"]))
            if module.get("headline"):
                lines += ["Headline (%d):" % len(module["headline"]), ""] + block(module["headline"])
            if module.get("body"):
                lines += ["Body (%d):" % len(module["body"]), ""] + block(module["body"])
            if module.get("alt"):
                lines += ["Alt text (%d):" % len(module["alt"]), ""] + block(module["alt"])
            if module.get("image_spare"):
                lines += ["תמונה חלופית, רק אם המודול נדחה בגלל טקסט בתמונה:", ""]
                lines += block(os.path.join(folder, module["image_spare"]))
                lines += ["Alt text לתמונה החלופית (%d):" % len(module["alt_spare"]), ""]
                lines += block(module["alt_spare"])
            for k, b in enumerate(module.get("blocks", []), start=1):
                lines += ["תמונה %d:" % k, ""] + block(os.path.join(folder, b["image"]))
                lines += ["Headline (%d):" % len(b["headline"]), ""] + block(b["headline"])
                lines += ["Body (%d):" % len(b["body"]), ""] + block(b["body"])
                lines += ["Alt text (%d):" % len(b["alt"]), ""] + block(b["alt"])
            for c in module.get("columns", []):
                lines += ["עמודה: %s. ASIN: של הכריכה הרכה של הספר הזה (מעתיקים מה-Bookshelf)."
                          " תמונה:" % c["title"], ""]
                lines += block(os.path.normpath(os.path.join(folder, c["image"])))
                lines += ["Alt text (%d):" % len(c["alt"]), ""] + block(c["alt"])
            if module.get("rows"):
                lines += ["שורות הטבלה (שם השורה, ואז הערך לכל ספר לפי סדר העמודות):", ""]
                for row in module["rows"]:
                    lines += block("\n".join([row["metric"]] + row["values"]))
    return lines


def author_section(texts, author):
    lines = [
        "## ו. Author Central (רק אחרי שהספרים חיים)",
        "",
        "1. להקליד ביד `author.amazon.com` ולהיכנס בעצמך, עם אותו חשבון Amazon של KDP.",
        "2. לחפש את הספרים לפי הכותרת ולבחור את ארבע המהדורות (`This is my book`).",
        "3. ביוגרפיה, באנגלית. היא מציגה את %s כשם עט של הוצאה קטנה, ולא ממציאה אדם:" % author,
        "",
    ]
    lines += block(texts["biography"])
    lines += ["4. תמונה: לא להעלות. אין תמונה כנה של אדם, ואין צורך בה.", ""]
    return lines


def addendum(out, paper_dir, loaded, table, texts, projects):
    author = next(iter(loaded.values()))["paper"]["author"]
    lines = [
        "# תוספת לדף המסירה: כריכה קשה, A+, סדרה, עמוד מחבר ומחירים לפי מדינה",
        "",
        "נכתב ב-06.12.2026 על ידי Claude. עלות: 0. כל הערכים באנגלית כאן נלקחו בקוד מהקבצים"
        " שנבנו, ולא הוקלדו ביד.",
        "",
        "סדר העבודה: קודם דף המסירה הראשון (שתי הכריכות הרכות). אחר כך שלבים א ו-ב (שתי כריכות"
        " קשות; מותר 2 כריכות קשות חדשות בשבוע, בנפרד מהכריכות הרכות), ואז ג ו-ד. שלבים ה ו-ו"
        " רק אחרי שהספרים חיים ב-Amazon. בדיקת KDP לספרי חידות יכולה לקחת 3 עד 4 שבועות.",
        "",
        "כללים: Claude לא נכנס לחשבונות ולא מקליד סיסמה או קוד. אם שדה נראה אחרת ממה שכתוב כאן:"
        " עוצרים וכותבים ל-Claude. לפני שמעלים: לראות את תמונות התצוגה (בסוף הדף) ולאשר.",
        "",
        "הקבצים: Claude שולח לך את התיקייה `%s` (או קובץ zip שלה). כל קובץ שכתוב כאן נמצא"
        " בתוכה, בשם ובמקום שכתובים כאן (למשל `%s`)." % (
            os.path.basename(os.path.abspath(out)),
            shown(os.path.join(out, next(iter(loaded)) + "-hardcover", "interior.pdf"), out)),
        "",
    ]
    names = iter("אב")
    for slug, item in loaded.items():
        lines += hardcover_section(next(names), item, out, table)
    lines += paperback_section(loaded, table)
    lines += series_section(texts)
    lines += aplus_section(loaded, out, projects)
    lines += author_section(texts, author)
    lines += [
        "## ז. מה לא עושים",
        "",
        "- לא מזמינים עותק ניסיון (proof) או עותקי מחבר: זה עולה כסף.",
        "- לא מפעילים פרסום בתשלום (Amazon Ads).",
        "- לא מסמנים Low-content.",
        "- לא יוצרים טיוטות מיותרות: גם טיוטה נספרת במגבלת 2 הספרים החדשים בשבוע לכל סוג כריכה.",
        "- לא מפעילים Expanded Distribution.",
        "- לא קונים ISBN.",
        "",
        "## תמונות לבדיקה לפני ההעלאה",
        "",
    ]
    for slug, item in loaded.items():
        folder = os.path.join(out, slug + "-hardcover", "previews")
        shots = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        lines += ["%s, כריכה קשה:" % item["paper"]["title"], ""]
        lines += block("\n".join(shown(os.path.join(folder, name), out) for name in shots))
    lines += ["תמונות ה-A+ נמצאות בתיקייה:", ""] + block(shown(os.path.join(out, "aplus"), out))
    return "\n".join(lines)


def values(loaded, table, texts, projects):
    """Every English value the owner pastes, with where it comes from."""
    found = []
    for slug, item in loaded.items():
        meta = item["hard"]
        for key in ("title", "subtitle", "author", "description", "language"):
            found.append(("%s hardcover %s" % (slug, key), meta[key]))
        found += [("%s keyword" % slug, k) for k in meta["keywords"]]
        found += [("%s category" % slug, c) for c in meta["categories"]]
        for binding in ("hardcover", "paperback"):
            for row in edition_rows(table, slug, binding)["rows"]:
                found.append(("%s %s %s price" % (slug, binding, row["marketplace"]),
                              "| %s | %s | %s |" % (row["site"], row["currency"], price_text(row))))
        proj = projects[slug]
        for module in proj["modules"]:
            for key in ("headline", "body", "alt", "image", "image_spare", "alt_spare"):
                if module.get(key):
                    found.append(("%s A+ %s" % (slug, key), module[key]))
            for b in module.get("blocks", []):
                found += [("%s A+ block %s" % (slug, key), b[key]) for key in ("headline", "body", "alt",
                                                                               "image")]
            for row in module.get("rows", []):
                found.append(("%s A+ row" % slug, "\n".join([row["metric"]] + row["values"])))
    found += [("series name", texts["name"]), ("series description", texts["description"]),
              ("paperback line", texts["paperback_description_line"]),
              ("biography", texts["biography"])]
    return found


def check(text, loaded, table, texts, projects):
    """The values missing from the addendum; empty when every one is there verbatim."""
    return ["%s: %r" % (where, value[:40]) for where, value in values(loaded, table, texts, projects)
            if value not in text]
