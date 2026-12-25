"""The owner's pages, in Hebrew: what to fill in KDP, field by field and in order.

- paperback_page(): the paperbacks built into one folder (upload, or update a book that
  is already on the Bookshelf), written beside them as handover-he.md;
- addendum(): the two hardcovers, the paperback prices per marketplace, the series
  page, A+ Content and Author Central.

Every English value is taken from the built files (metadata, prices, series and A+
data), never typed here, and paperback_check() / check() prove a page holds each one
verbatim.
"""
import json
import os
import re

from . import aplus, books, kdp

FENCE = "```"
PAGE = "handover-he.md"
PAPERBACKS = ("sudoku-ladder", "birdwatcher")
PRINTABLE = "sudoku-ladder-printable"


def shown(path, out):
    """A file as the owner finds it: inside the delivery folder (`out`, sent to him as
    a folder or a zip), never as a path on the machine that built it."""
    out = os.path.abspath(out)
    return os.path.relpath(os.path.abspath(path), os.path.dirname(out))


def beside(path, folder):
    """A file named from the folder that holds `folder`: the delivery folder's own
    parent is part of the name, so a rebuilt folder is never taken for an earlier one of
    the same name (puzzle-books-v2/puzzle-books/..., not puzzle-books/...)."""
    folder = os.path.abspath(folder)
    return os.path.relpath(os.path.abspath(path), os.path.dirname(os.path.dirname(folder)))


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


def series_field(meta):
    """What to put in the Series field of a hardcover form."""
    series = meta.get("series")
    if isinstance(series, dict):
        return ("Series: %s, מספר %d. אם KDP כבר מילא את זה מהכריכה הרכה: להשאיר. אם הסדרה"
                " עוד לא קיימת: להשאיר ריק ולהוסיף את הספר בשלב ד'." % (series["name"],
                                                                     series["number"]))
    if meta.get("series_name"):
        return "Series: להשאיר ריק עכשיו. את הסדרה יוצרים בשלב ד', והספר מצטרף אליה שם."
    return "Series: להשאיר ריק. הספר הזה עומד לבד, בלי סדרה."


def ai_note(meta):
    """The free-text answer to the AI question: the AI text parts, then the pictures."""
    ai = meta["ai_disclosure"]
    text = ai["text"].replace("Yes. AI-generated: ", "")
    text = text[0].upper() + text[1:]
    if ai["images"].startswith("Yes"):
        pictures = ai["images"].replace("Yes. AI-generated: ", "")
        return text + " " + pictures[0].upper() + pictures[1:]
    return text + " The puzzles, the cover and every drawing were made by ordinary program code."


def hardcover_section(letter, item, out, table):
    meta = item["hard"]
    p = meta["print"]
    slug = item["book"]["slug"]
    folder = os.path.join(out, slug + "-hardcover")
    entry = edition_rows(table, slug, "hardcover")
    us = next(r for r in entry["rows"] if r["marketplace"] == "US")
    interior = beside(os.path.join(folder, "interior.pdf"), out)
    cover = beside(os.path.join(folder, "cover.pdf"), out)
    images = "Yes" if meta["ai_disclosure"]["images"].startswith("Yes") else "No"
    lines = [
        "## %s. %s, כריכה קשה" % (letter, meta["title"]),
        "",
        "אם הכריכה הקשה של הספר הזה כבר ב-Bookshelf (טיוטה, בבדיקה או חי): לא יוצרים ספר חדש."
        " עושים רק את \"עדכון של ספר קיים\" בסוף הסעיף הזה.",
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
    lines += [series_field(meta), "",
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
    lines += block(interior)
    lines += ["Book cover: \"Upload a cover you already have (print-ready PDF)\" ולהעלות את הקובץ"
              " (%.4f x %.4f אינץ'):" % (p["cover_size_in"][0], p["cover_size_in"][1]), ""]
    lines += block(cover)
    lines += ["AI-generated content: Texts Yes, Images %s, Translations No, כמו בכריכה הרכה."
              " אם יש שדה להסבר חופשי:" % images, ""]
    lines += block(ai_note(meta))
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
    return lines + hardcover_update(meta, interior, cover, images)


def update_series(meta):
    """The Series field when a hardcover already on the Bookshelf is updated."""
    series = meta.get("series")
    if isinstance(series, dict):
        return ("Series: %s, מספר %d (לבחור את הסדרה ולהקליד %d; אם היא עוד לא קיימת: להשאיר"
                " ריק ולהוסיף את הספר בשלב ד'). אם בשדה כבר סדרה אחרת מדף קודם: להחליף אותה בזו,"
                " או להסיר אותה אם זו עוד לא קיימת." % (series["name"], series["number"],
                                                        series["number"]))
    if meta.get("series_name"):
        return "Series: כמו בעמוד 1 למעלה."
    return ("Series: ריק, הספר עומד לבד. אם הוא כבר משויך לסדרה (למשל מדף קודם): להסיר אותו"
            " ממנה.")


def hardcover_update(meta, interior, cover, images):
    """For a hardcover already on the Bookshelf: new files, the AI answer, the details."""
    last_line = meta["description"].strip().split("\n")[-1]
    lines = ["**עדכון של ספר קיים** (רק אם הכריכה הקשה הזו כבר ב-Bookshelf, למשל לפי דף קודם."
             " זה עדכון, לא ספר חדש, ולא נספר במגבלת הספרים החדשים. KDP בודק את הספר שוב."
             " השמות המדויקים של הכפתורים לא נבדקו.)",
             "",
             "1. ב-Bookshelf: `...` ליד הכריכה הקשה של הספר הזה.",
             "2. `Edit hardcover content`. ב-Manuscript להעלות את הקובץ:", ""]
    lines += block(interior) + ["ב-Book cover להעלות את הקובץ:", ""] + block(cover)
    lines += ["גם אם הקבצים שהעלית קודם נראים אותו דבר. בשאלת ה-AI: Texts Yes, Images %s,"
              " Translations No, ובשדה ההסבר את הטקסט מעמוד 2 למעלה. `Launch Previewer`, ואז"
              " `Approve`, ואז `Save`." % images, "",
              "3. `Edit hardcover details`: למחוק את כל הטקסט שב-Description ולהדביק את"
              " ה-Description מעמוד 1 למעלה. %s `Save`. השורה האחרונה של ה-Description החדש:"
              % update_series(meta), ""] + block(last_line)
    lines += ["4. `Edit hardcover rights & pricing`: המחירים מהטבלה למעלה, ואז `Publish Your"
              " Hardcover Book`. בלי הלחיצה הזו השינויים נשארים טיוטה.", ""]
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


def series_section(texts, page=None):
    """Step ד. `page`: the paperbacks' page, named so the owner knows which descriptions
    already end with the series line."""
    if texts.get("ordered"):
        return ordered_series_section(texts, page)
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


def ordered_series_section(texts, page=None):
    lines = [
        "## ד. עמוד סדרה: %s" % texts["name"],
        "",
        "סדרה אחת עם סדר. רק ספרי הסודוקו בתוכה. שאר הספרים עומדים לבד.",
        "",
        "1. ב-Bookshelf: `+ Create new title or series` ואז `Create series page`. (אם יצרת כבר את"
        " הסדרה מתוך טופס הכריכה הרכה, בשדה Series: לפתוח אותה ולבדוק את השדות כאן.)",
        "2. Series name:",
        "",
    ]
    lines += block(texts["name"])
    lines += ["3. סדר קריאה: לבחור שיש סדר (ordered). ספר 2 ממשיך את ספר 1.", "",
              "4. Description:", ""]
    lines += block(texts["description"])
    lines += ["5. להוסיף לסדרה את הספרים, כל אחד במספר שלו:", ""]
    for book in texts["books"]:
        lines += ["- מספר %d:" % book["number"], ""] + block(book["title"])
    lines += ["   הכריכה הקשה מצטרפת לבד באותו מספר כש-KDP מקשר אותה לכריכה הרכה; אם לא, להוסיף"
              " גם אותה באותו מספר.", "",
              "6. אם יצרת לפי דף קודם עמוד סדרה אחר (בלי סדר, עם שני הספרים): להוציא ממנו את כל"
              " הספרים. את העמוד הריק אפשר למחוק.",
              "7. לא להוסיף לשום סדרה: %s. בטופס שלהם Series נשאר ריק." % ", ".join(
                  b["title"] for b in texts["standalone"]),
              "8. לשמור. עמוד הסדרה מופיע ב-Amazon תוך עד 72 שעות מרגע שהספרים חיים.",
              "9. לא עורכים כאן שום תיאור: התיאור של כל ספר בסדרה כבר מסתיים בשם הסדרה ובמספר שלו"
              "%s." % ((", בתנאי שהכריכה הרכה הועלתה או עודכנה לפי `%s`" % page) if page else ""), ""]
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
        folder = beside(os.path.join(out, "aplus", slug), out)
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
            for title in module.get("add_after_live", []):
                lines += ["אחרי ש-%s חי ב-Amazon: לשלוח ל-Claude את ה-ASIN של הכריכה הרכה שלו."
                          " Claude מוסיף אותו לטבלה הזו כעמודה (תמונה וערכים), ואז מעדכנים את"
                          " המודול הזה בפרויקט ושולחים שוב." % title, ""]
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
    page = beside(os.path.join(paper_dir, PAGE), out)
    name = os.path.basename(os.path.abspath(out))
    lines = [
        "# תוספת לדף המסירה: כריכה קשה, A+, סדרה, עמוד מחבר ומחירים לפי מדינה",
        "",
        "נכתב ב-06.12.2026 על ידי Claude. עלות: 0. כל הערכים באנגלית כאן נלקחו בקוד מהקבצים"
        " שנבנו, ולא הוקלדו ביד.",
        "",
        "התוספת הזו מחליפה את דף המסירה ואת התוספת הקודמים של הכריכות הקשות: התיקייה `%s`"
        " שקיבלת קודם לבד, לא בתוך `%s` (מהקובץ `%s.zip`). לא מעלים ממנה שום קובץ ולא מעתיקים"
        " ממנה שום ערך: הקבצים והתשובות שם ישנים." % (
            name, os.path.basename(os.path.dirname(os.path.abspath(out))), name),
        "",
        "סדר העבודה: קודם דף המסירה של הכריכות הרכות, `%s` (בתיקייה של הכריכות הרכות, ש-Claude"
        " שולח לך יחד עם זו). הוא מחליף כל דף קודם שלהן, ואם כריכה רכה כבר ב-Bookshelf יש בו"
        " \"עדכון של ספר קיים\". אחר כך שלבים א ו-ב (שתי כריכות"
        " קשות, או עדכון שלהן אם הן כבר ב-Bookshelf; מותר 2 כריכות קשות חדשות בשבוע, בנפרד מהכריכות הרכות), ואז ג ו-ד. שלבים ה ו-ו"
        " רק אחרי שהספרים חיים ב-Amazon. בדיקת KDP לספרי חידות יכולה לקחת 3 עד 4 שבועות." % page,
        "",
        "כללים: Claude לא נכנס לחשבונות ולא מקליד סיסמה או קוד. אם שדה נראה אחרת ממה שכתוב כאן:"
        " עוצרים וכותבים ל-Claude. לפני שמעלים: לראות את תמונות התצוגה (בסוף הדף) ולאשר.",
        "",
        "הקבצים: Claude שולח לך את התיקייה `%s` (או קובץ zip שלה). כל קובץ כאן כתוב עם שם"
        " התיקייה שמעליה, כדי שלא יתבלבל עם התיקייה הישנה באותו שם (למשל `%s`)." % (
            beside(out, out),
            beside(os.path.join(out, next(iter(loaded)) + "-hardcover", "interior.pdf"), out)),
        "",
    ]
    names = iter("אב")
    for slug, item in loaded.items():
        lines += hardcover_section(next(names), item, out, table)
    lines += paperback_section(loaded, table)
    lines += series_section(texts, page)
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
        lines += block("\n".join(beside(os.path.join(folder, shot), out) for shot in shots))
    lines += ["תמונות ה-A+ נמצאות בתיקייה:", ""] + block(beside(os.path.join(out, "aplus"), out))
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
              ("biography", texts["biography"])]
    if "paperback_description_line" in texts:
        found.append(("paperback line", texts["paperback_description_line"]))
    for book in texts.get("books", []):
        if isinstance(book, dict):
            found.append(("series book %d" % book["number"], book["title"]))
    return found


def bare_paths(text, out):
    """The lines of `text` that name a file of `out` without the folder above it: an earlier
    delivery folder of the same name holds old files (puzzle-books-hardcover/... in place of
    puzzle-books-v2/puzzle-books-hardcover/...)."""
    out = os.path.abspath(out)
    full = beside(out, out) + "/"
    bare = re.compile(r"(?<![\w.-])%s/" % re.escape(os.path.basename(out)))
    return [line for line in text.splitlines() if bare.search(line.replace(full, ""))]


def check(text, loaded, table, texts, projects, out=None):
    """The values missing from the addendum; empty when every one is there verbatim.
    With `out` (the delivery folder), a path without the folder above it is a fault too."""
    found = ["%s: %r" % (where, value[:40]) for where, value in values(loaded, table, texts, projects)
             if value not in text]
    if out is not None:
        found += ["a path without %s/ before it: %r" % (
            os.path.basename(os.path.dirname(os.path.abspath(out))), line[:60])
            for line in bare_paths(text, out)]
    return found


# ------------------------------------------------------------------ the paperbacks' page


def load_paperbacks(paper_dir, slugs=PAPERBACKS):
    """The metadata.json of each of `slugs` built into `paper_dir`, in that order."""
    found = {}
    for slug in slugs:
        path = os.path.join(paper_dir, slug, "metadata.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                found[slug] = json.load(handle)
    return found


def paperback_series(meta):
    """What to put in the Series field of a paperback form."""
    series = meta.get("series")
    edition = ["Edition number: להשאיר ריק.", ""]
    if not isinstance(series, dict):
        return ["Series: להשאיר ריק. הספר הזה עומד לבד, בלי סדרה. אם הוא כבר משויך לסדרה מדף"
                " קודם: להסיר אותו ממנה.", ""] + edition
    return (["Series: הסדרה הזו, מספר %d. אם הסדרה כבר קיימת בחשבון: לבחור אותה ולהקליד %d. אם"
             " לא: ליצור אותה מכאן בשם הזה, או להשאיר ריק עכשיו ולצרף את הספר אחר כך (Edit"
             " paperback details, או עמוד הסדרה ב-Bookshelf):" % (series["number"], series["number"]),
             ""] + block(series["name"]) + edition)


def paperback_rows(slug, meta):
    """The paperback's list price in every marketplace, from the same table as the
    addendum; the Amazon.com price must be the one the paperback was built with."""
    rows = kdp.price_table(books.load_book(slug), meta["print"]["pages"], kdp.PAPERBACK)
    us = next(r for r in rows if r["marketplace"] == "US")
    if abs(us["list_price"] - meta["price"]["list_price_usd"]) > 1e-9:
        raise ValueError("%s: the book's price is %s, the paperback was built at %s; rebuild it"
                         % (slug, us["list_price"], meta["price"]["list_price_usd"]))
    return rows


def paperback_upload_section(number, letter, slug, meta, paper_dir):
    p = meta["print"]
    price = meta["price"]
    folder = os.path.join(paper_dir, slug)
    interior = beside(os.path.join(folder, meta["files"]["interior"]), paper_dir)
    cover = beside(os.path.join(folder, meta["files"]["cover"]), paper_dir)
    names = meta["author"].split()
    images = "Yes" if meta["ai_disclosure"]["images"].startswith("Yes") else "No"
    last_line = meta["description"].strip().split("\n")[-1]
    lines = [
        "## %d. ספר %s': %s, כריכה רכה" % (number, letter, meta["title"]),
        "",
        "אם הספר הזה כבר ב-Bookshelf (טיוטה, בבדיקה או חי): לא יוצרים ספר חדש. עושים רק את"
        " \"עדכון של ספר קיים\" בסוף הסעיף הזה.",
        "",
        "ב-KDP (מקלידים ביד `kdp.amazon.com`): `+ Create`, ואז `Paperback`. מותר 2 ספרים חדשים"
        " בכריכה רכה בשבוע, וגם טיוטה נספרת.",
        "",
        "**עמוד 1, Paperback Details**",
        "",
        "Language:",
        "",
    ]
    lines += block(meta["language"])
    lines += ["Book Title:", ""] + block(meta["title"])
    lines += ["Subtitle:", ""] + block(meta["subtitle"])
    lines += paperback_series(meta)
    lines += ["Author (אם יש שני שדות: First name = %s, Last name = %s):" % (
        " ".join(names[:-1]), names[-1]), ""] + block(meta["author"])
    lines += ["Description:", ""] + block(meta["description"])
    lines += ["Publishing rights: האפשרות שאתה בעל הזכויות (I own the copyright). לא public domain.",
              "", "Adult content (Sexually explicit): No.", "",
              "Categories (לבחור את הקרובות ביותר ברשימה; השמות המדויקים לא נבדקו):", ""]
    lines += block("\n".join(meta["categories"]))
    lines += ["Keywords (אחת בכל תיבה, 7 תיבות):", ""] + block("\n".join(meta["keywords"]))
    lines += ["Low-content book: לא לסמן. ספר חידות אינו low-content.", ""]
    if p["large_print"] == "Yes":
        lines += ["Large print: לסמן רק אם KDP מציג תיבה כזו. אם ליד התיבה כתובה דרישה לגודל אות"
                  " מעל 16 pt: לא לסמן, לעצור ולכתוב ל-Claude.", ""]
    else:
        lines += ["Large print: לא לסמן.", ""]
    lines += ["**עמוד 2, Paperback Content**", "", "ISBN:", ""] + block(p["isbn"])
    lines += ["Print options:", ""]
    lines += block("%s\nTrim size: %g x %g in\n%s\n%s" % (
        p["ink_and_paper"], p["trim_in"][0], p["trim_in"][1], p["bleed"], p["cover_finish"]))
    lines += ["Manuscript, להעלות את הקובץ (%d עמודים):" % p["pages"], ""] + block(interior)
    lines += ["Book cover: \"Upload a cover you already have (print-ready PDF)\" ולהעלות את הקובץ"
              " (%.4f x %.4f אינץ'):" % (p["cover_size_in"][0], p["cover_size_in"][1]), ""]
    lines += block(cover)
    lines += ["AI-generated content: Yes. Texts: Yes. Images: %s. Translations: No. אם יש דרגות:"
              " הקרובה ביותר ל-\"some sections, with editing\". אם שואלים באיזה כלי: Claude. אם יש"
              " שדה להסבר חופשי:" % images, ""] + block(ai_note(meta))
    lines += ["Book preview: `Launch Previewer`, לחכות, לדפדף, ואז `Approve`. אם מופיעה שגיאה:"
              " להעתיק את נוסח השגיאה ל-Claude ולא להמשיך.", "",
              "**עמוד 3, Paperback Rights & Pricing**", "", "Territories:", ""]
    lines += block("All territories (worldwide rights)")
    lines += ["Primary marketplace:", ""] + block("Amazon.com")
    lines += ["List price ב-Amazon.com:", ""] + block("%.2f" % price["list_price_usd"])
    lines += ["בדיקה: KDP צריך להראות Printing cost בערך %.2f, Rate %d%%, Royalty בערך %.2f. אם"
              " המספרים שונים: לעצור ולשלוח אותם ל-Claude." % (
                  price["printing_cost_usd"], round(price["royalty_rate"] * 100),
                  price["royalty_per_copy_usd"]), "",
              "בשאר השווקים: להקליד את המספר מהעמודה \"מחיר להקליד\" (בלי מטבע). אם KDP מציע להמיר"
              " אוטומטית מ-Amazon.com: לבחור להקליד ידנית. המחירים בלי מע\"מ, כמו ש-KDP מבקש.", ""]
    lines += price_table(paperback_rows(slug, meta))
    lines += ["Expanded Distribution: לא לסמן (ספרי חידות לא מתקבלים שם, והתמלוג נמוך).", "",
              "Request a proof / author copies: לא. זה עולה כסף.", "",
              "לחיצה: `Publish Your Paperback Book`.", "",
              "**עדכון של ספר קיים** (רק אם הספר הזה כבר ב-Bookshelf. זה עדכון, לא ספר חדש, ולא"
              " נספר במגבלת הספרים החדשים. KDP בודק את הספר שוב. השמות המדויקים של הכפתורים לא"
              " נבדקו.)",
              "",
              "1. ב-Bookshelf: `...` ליד הכריכה הרכה של הספר הזה.",
              "2. `Edit paperback content`. ב-Manuscript להעלות את הקובץ:", ""]
    lines += block(interior) + ["ב-Book cover להעלות את הקובץ:", ""] + block(cover)
    lines += ["גם אם הקבצים שהעלית קודם נראים אותו דבר. בשאלת ה-AI: Texts Yes, Images %s,"
              " Translations No, ובשדה ההסבר את הטקסט מעמוד 2 למעלה. `Launch Previewer`, ואז"
              " `Approve`, ואז `Save`." % images, "",
              "3. `Edit paperback details`: למחוק את כל הטקסט שב-Description ולהדביק את"
              " ה-Description מעמוד 1 למעלה. Series: כמו בעמוד 1 למעלה. `Save`. השורה האחרונה של"
              " ה-Description החדש:", ""] + block(last_line)
    lines += ["4. `Edit paperback rights & pricing`: המחירים מהטבלה למעלה, ואז `Publish Your"
              " Paperback Book`. בלי הלחיצה הזו השינויים נשארים טיוטה.",
              ""]
    return lines


def printable_section(number, paper_dir):
    """The optional printable pack, if it was built into the same folder."""
    folder = os.path.join(paper_dir, PRINTABLE)
    info_path = os.path.join(folder, "build-info.json")
    if not os.path.exists(info_path):
        return []
    with open(info_path, encoding="utf-8") as handle:
        info = json.load(handle)
    files = sorted(info["files"]) + list(info["previews"])
    return [
        "## %d. חבילת ה-PDF להדפסה (רשות, לא עכשיו)" % number,
        "",
        "בלי תנועה לחנות החבילה לא נמכרת, לכן הצעד הזה מחכה. כשמגיעים אליו: להקליד ביד"
        " `itch.io` (או `payhip.com`), לפתוח חנות ולחבר תשלום בעצמך. אם כבר העלית חבילה קודמת"
        " לחנות: להחליף בה את שני קובצי ה-PDF בקבצים מכאן ולעדכן את תשובת ה-AI.",
        "",
        "הקבצים להעלאה (שני קובצי PDF ושלוש תמונות):",
        "",
    ] + block("\n".join(beside(os.path.join(folder, name), paper_dir) for name in files)) + [
        "השם, הטקסט, המחיר (%.2f דולר) ותשובת ה-AI כתובים באנגלית בקובץ:" % info["price_usd"],
        "",
    ] + block(beside(os.path.join(folder, "listing.md"), paper_dir))


def paperback_page(paper_dir, metas=None):
    """The owner's page for the paperbacks built into `paper_dir`, in Hebrew: what to
    check, then each book's KDP form field by field, with the path to update a book that
    is already on the Bookshelf. Every English value comes from the books' metadata.json."""
    metas = load_paperbacks(paper_dir) if metas is None else metas
    if not metas:
        raise ValueError("no paperback metadata.json in %s" % paper_dir)
    titles = [meta["title"] for meta in metas.values()]
    author = next(iter(metas.values()))["author"]
    lines = [
        "# דף מסירה: הכריכות הרכות של %s" % " ו-".join(titles),
        "",
        "נכתב על ידי Claude. עלות: 0. כל ערך באנגלית כאן נלקח בקוד מהקבצים שנבנו (metadata.json"
        " של כל ספר) ומטבלת המחירים של KDP, ולא הוקלד ביד.",
        "",
        "הדף הזה מחליף כל דף מסירה קודם של הכריכות הרכות האלה. לא מעלים קובץ מדף קודם ולא"
        " מעתיקים ממנו ערך: הקבצים והתשובות שם ישנים. רק צעד החשבון, שאלון המס ופרטי הבנק"
        " בדף קודם, אם יש, עדיין נכון.",
        "",
        "הקבצים: Claude שולח לך את התיקייה `%s` (או קובץ zip שלה). כל קובץ כאן כתוב עם שם"
        " התיקייה שמעליה, כדי שלא יתבלבל עם תיקייה ישנה באותו שם." % beside(paper_dir, paper_dir),
        "",
        "כללים:",
        "",
        "- כתובת של אתר מקלידים ביד בשורת הכתובת. לא לוחצים על קישור מהודעה או ממייל.",
        "- Claude לא נכנס לחשבונות ולא מקליד סיסמה או קוד. את אלה מקליד רק אתה.",
        "- אם שדה באתר נראה אחרת ממה שכתוב כאן: עוצרים וכותבים ל-Claude.",
        "- הכריכות הקשות, עמוד הסדרה, A+ ו-Author Central: בדף התוספת (handover-he-addendum.md),"
        " אחרי הדף הזה.",
        "",
        "## 1. לראות ולאשר (5 דקות)",
        "",
        "1. לפתוח את תמונות התצוגה:",
        "",
    ]
    shots = []
    for slug in metas:
        folder = os.path.join(paper_dir, slug, "previews")
        if os.path.isdir(folder):
            shots += [beside(os.path.join(folder, name), paper_dir) for name in sorted(os.listdir(folder))]
    lines += block("\n".join(shots))
    lines += ["2. לכתוב ל-Claude \"מאושר\", או מה לשנות.",
              "3. שם המחבר בקבצים: %s. הוא חייב להיות זהה לשם שמקלידים ב-KDP. אם בחרת שם אחר:"
              " לכתוב ל-Claude לפני ההעלאה, והוא בונה מחדש." % author,
              ""]
    letters = iter("אבגדהוזחט")
    number = 2
    for slug, meta in metas.items():
        lines += paperback_upload_section(number, next(letters), slug, meta, paper_dir)
        number += 1
    printable = printable_section(number, paper_dir)
    if printable:
        lines += printable
        number += 1
    lines += [
        "## %d. לעדכן את Claude" % number,
        "",
        "1. לכתוב ל-Claude \"פורסם\" (או \"עודכן\") אחרי כל ספר.",
        "2. כשמגיע מייל מ-KDP (אושר או נדחה): להדביק ל-Claude את נוסח המייל, בלי סיסמאות ובלי קודים.",
        "3. הבדיקה של KDP: בדרך כלל עד 72 שעות. לספרי חידות היא יכולה להימשך 3 עד 4 שבועות.",
        "",
        "## %d. מה לא עושים" % (number + 1),
        "",
        "- לא מזמינים עותק ניסיון (proof) או עותקי מחבר: זה עולה כסף.",
        "- לא מפעילים פרסום בתשלום (Amazon Ads).",
        "- לא מסמנים Low-content.",
        "- לא יוצרים טיוטות מיותרות, ולא יוצרים ספר חדש לספר שכבר ב-Bookshelf.",
        "- לא מפעילים Expanded Distribution.",
        "- לא קונים ISBN.",
        "",
    ]
    return "\n".join(lines)


def paperback_values(paper_dir, metas):
    """Every English value of the paperbacks' page, with where it comes from."""
    found = []
    for slug, meta in metas.items():
        for key in ("title", "subtitle", "author", "description", "language"):
            found.append(("%s paperback %s" % (slug, key), meta[key]))
        found += [("%s keyword" % slug, k) for k in meta["keywords"]]
        found += [("%s category" % slug, c) for c in meta["categories"]]
        found.append(("%s AI note" % slug, ai_note(meta)))
        for key in ("interior", "cover"):
            found.append(("%s %s" % (slug, key),
                          beside(os.path.join(paper_dir, slug, meta["files"][key]), paper_dir)))
        if isinstance(meta.get("series"), dict):
            found.append(("%s series" % slug, "```text\n%s\n```" % meta["series"]["name"]))
        found.append(("%s Amazon.com price" % slug, "```text\n%.2f\n```" % (
            meta["price"]["list_price_usd"])))
        for row in paperback_rows(slug, meta):
            found.append(("%s paperback %s price" % (slug, row["marketplace"]),
                          "| %s | %s | %s |" % (row["site"], row["currency"], price_text(row))))
    return found


def paperback_check(text, paper_dir, metas=None):
    """The values missing from the paperbacks' page; empty when every one is there."""
    metas = load_paperbacks(paper_dir) if metas is None else metas
    return ["%s: %r" % (where, value[:40]) for where, value in paperback_values(paper_dir, metas)
            if value not in text]


def page_problem(paper_dir):
    """Why the paperbacks' page in `paper_dir` cannot be pointed to (missing, or not the
    page the current files give); None when it is current."""
    path = os.path.join(paper_dir, PAGE)
    if not os.path.exists(path):
        return "%s has no %s" % (paper_dir, PAGE)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    if text != paperback_page(paper_dir):
        return "%s is out of date" % path
    return None


def write_paperback_page(paper_dir):
    """Write handover-he.md beside the paperbacks; returns its path."""
    text = paperback_page(paper_dir)
    missing = paperback_check(text, paper_dir)
    if missing:
        raise ValueError("the paperbacks' page lost values: %s" % "; ".join(missing[:5]))
    path = os.path.join(paper_dir, PAGE)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path
