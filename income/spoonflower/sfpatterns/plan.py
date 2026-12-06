"""The upload plan and the owner's steps in Hebrew.

Spoonflower limits (support articles read 2026-12-06): at most 10 files per upload; at most
50 designs set for sale per artist per week (resets Monday 00:00 PT). The plan keeps 5 of the
50 spare, so no week sets more than 45 designs for sale."""
import csv
import io

PER_UPLOAD = 10
PER_WEEK = 45
COLUMNS = ["week", "batch", "action", "files"]
UPLOAD_APPLICATION = "upload for the Artist Application (not for sale)"
SET_FOR_SALE = "set for sale (already uploaded)"
UPLOAD_AND_SELL = "upload, proof and set for sale"


def upload_plan(application_files, other_files, per_upload=PER_UPLOAD, per_week=PER_WEEK):
    """Rows (week, batch, action, [files]). Batch 0 is the application upload (week 0, before
    approval). Week 1 is the week the approval arrives: the application designs go on sale
    first, then the other files in uploads of at most per_upload, a new week whenever the
    next upload would take the week past per_week designs set for sale."""
    if len(application_files) > per_upload:
        raise ValueError("the application upload is over %d files" % per_upload)
    rows = [(0, 0, UPLOAD_APPLICATION, list(application_files))]
    week, on_sale = 1, len(application_files)
    rows.append((1, 1, SET_FOR_SALE, list(application_files)))
    for batch, i in enumerate(range(0, len(other_files), per_upload), start=1):
        chunk = list(other_files[i:i + per_upload])
        if on_sale + len(chunk) > per_week:
            week, on_sale = week + 1, 0
        rows.append((week, batch, UPLOAD_AND_SELL, chunk))
        on_sale += len(chunk)
    return rows


def plan_problems(rows, all_files, application_files, per_upload=PER_UPLOAD, per_week=PER_WEEK):
    out = []
    first = rows[0] if rows else None
    if not first or first[1] != 0 or sorted(first[3]) != sorted(application_files):
        out.append("batch 0 is not the application files")
    uploads, sales, week_sales = {}, {}, {}
    for week, batch, action, files in rows:
        if action in (UPLOAD_APPLICATION, UPLOAD_AND_SELL):
            if len(files) > per_upload:
                out.append("an upload of %d files" % len(files))
            for f in files:
                uploads[f] = uploads.get(f, 0) + 1
        if action in (SET_FOR_SALE, UPLOAD_AND_SELL):
            week_sales[week] = week_sales.get(week, 0) + len(files)
            for f in files:
                sales[f] = sales.get(f, 0) + 1
    for w, n in sorted(week_sales.items()):
        if n > per_week:
            out.append("week %d sets %d designs for sale" % (w, n))
    for f in all_files:
        if uploads.get(f) != 1:
            out.append("%s uploaded %d times" % (f, uploads.get(f, 0)))
        if sales.get(f) != 1:
            out.append("%s set for sale %d times" % (f, sales.get(f, 0)))
    extra = sorted((set(uploads) | set(sales)) - set(all_files))
    if extra:
        out.append("files not in the listings: " + ", ".join(extra))
    return out


def plan_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for week, batch, action, files in rows:
        w.writerow([week, batch, action, ";".join(files)])
    return buf.getvalue()


def read_plan(text):
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        out.append((int(r["week"]), int(r["batch"]), r["action"], [f for f in r["files"].split(";") if f]))
    return out


def owner_steps_he(rows):
    """The owner's steps (spec section 7) in Hebrew, one action per line, button names in
    English as the site shows them. No personal data."""

    def files_of(batch, action):
        out = []
        for _, b, a, files in rows:
            if b == batch and a == action:
                out.extend(files)
        return out

    app = files_of(0, UPLOAD_APPLICATION)
    later = [(w, b, files) for w, b, a, files in rows if a == UPLOAD_AND_SELL]
    lines = [
        "# Spoonflower: הצעדים שלך",
        "",
        "כל הקבצים מוכנים בתיקייה `tiles/`. את הכותרת, התיאור והתגיות מעתיקים מ-`listings.csv`, בדיוק כמו שהם כתובים.",
        "אין שום תשלום בשום שלב. אם מופיע מחיר, עוצרים ומספרים ל-Claude.",
        "",
        "## לפני הבקשה",
        "",
        "1. מאמצע דצמבר 2026 פותחים בדפדפן שלך את עמוד Artist Application של Spoonflower.",
        "2. אם כתוב שהבקשות עדיין בהפסקה (paused), מחכים. Claude בודק שוב כל שבוע.",
        "3. פותחים את https://www.spoonflower.com/terms ואת כל הסכם שמוצג בזמן הבקשה.",
        "4. מחפשים בעמוד (Ctrl+F) את המילים AI, artificial, generat, computer.",
        "5. אם יש שורה שאוסרת עיצובים שנעשו בעזרת AI או במחשב, עוצרים ולא מגישים (סירוב הוא סופי).",
        "6. אם טופס שואל אם השתמשת ב-AI, עונים כן, באמת: העיצובים צוירו בקוד שנכתב בעזרת עוזר תכנות AI.",
        "",
        "## הבקשה (צעד 0)",
        "",
        "7. נכנסים ל-Spoonflower או פותחים חשבון חינמי בעצמך. לא מכניסים פרטי כרטיס אשראי.",
        "8. נכנסים ל-Account Settings ואז ללשונית Apply To Be An Artist.",
        "9. בוחרים שם לחנות (הבחירה שלך).",
        "10. ממלאים את טופס המס W-8BEN כאדם פרטי: מדינה Israel, מספר מזהה זר = מספר תעודת הזהות שלך.",
        "11. בטופס: מדינת אמנה Israel, סעיף 14(1), שיעור 10%, סוג הכנסה royalties (copyright).",
        "12. אם הטופס מציע סעיף או שיעור אחר לישראל, משתמשים בערך של הטופס ומספרים ל-Claude.",
        "13. מעלים בהעלאה אחת את 5 הקבצים האלה מ-`tiles/`:",
    ]
    lines += ["    - `%s`" % f for f in app]
    lines += [
        "14. לכל עיצוב: מדביקים Title, Description ו-Tags מ-`listings.csv`.",
        "15. משאירים חזרה Basic וקנה מידה 100%, ולוחצים Save.",
        "16. לוחצים Not Proofed, מזיזים ומגדילים את התצוגה.",
        "17. לוחצים Looks Good רק אם לא רואים שום תפר בחזרה.",
        "18. כשכל השלבים מסומנים, לוחצים Submit Application.",
        "",
        "## אחרי התשובה",
        "",
        "19. התשובה מגיעה בדרך כלל תוך 3-5 ימי עסקים.",
        "20. אם אושר: נכנסים ל-Edit Your Shop והופכים את החנות לציבורית.",
        "21. מחברים PayPal לקבלת תשלומים.",
        "22. אם נדחה: מספרים ל-Claude ולא מנסים להגיש שוב.",
        "",
        "## שבוע 1 (השבוע שבו הגיע האישור)",
        "",
        "23. את 5 עיצובי הבקשה מעמידים למכירה: For Sale, בוחרים קטגוריה שמכסה בד, טפט ועיצוב הבית, מסמנים את האישור, Save.",
    ]
    n = 24
    for week, batch, files in later:
        lines.append("%d. שבוע %d, צעד %d: מעלים בהעלאה אחת את %d הקבצים האלה מ-`tiles/`:" % (n, week, batch, len(files)))
        lines += ["    - `%s`" % f for f in files]
        n += 1
    lines += [
        "%d. לכל עיצוב שהועלה: מדביקים את שלושת השדות, Save, בדיקה דיגיטלית (Not Proofed ואז Looks Good)." % n,
        "%d. ואז For Sale, אותה קטגוריה, מסמנים את האישור, Save. אחרי זה אי אפשר לשנות כלום." % (n + 1),
        "",
        "## תמיד",
        "",
        "%d. לא מזמינים אף פעם הוכחה מודפסת או מוצר." % (n + 2),
        "%d. מעבר ל-45 עיצובים למכירה בשבוע לא עושים (המגבלה של האתר היא 50)." % (n + 3),
        "%d. תשלומי PayPal מגיעים לבד כל 14 יום כשהיתרה עוברת 10 דולר; מושכים לבנק בישראל דרך PayPal." % (n + 4),
        "",
    ]
    return "\n".join(lines)
