"""The upload plan and the owner's steps in Hebrew.

Spoonflower limits (support articles read 2026-12-06): at most 10 files per upload; at most
50 designs set for sale per artist per week (resets Monday 00:00 PT). The plan keeps 5 of the
50 spare, so no week sets more than 45 designs for sale."""

import csv
import io

PER_UPLOAD = 10
PER_WEEK = 45
PER_ZIP = 5  # designs per hand-off zip: 5 tiles with previews are about 7.5 MB, under the 10 MB the Drive connector takes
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
        chunk = list(other_files[i : i + per_upload])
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


def zip_parts(rows, per_zip=PER_ZIP):
    """The hand-off zips in upload order: [(name, upload number, files)]. An upload is split into
    zips of at most per_zip designs; each zip holds its tiles with their 3 x 3 previews and the
    text files (handoff.py)."""
    uploads = [files for _, _, a, files in rows if a in (UPLOAD_APPLICATION, UPLOAD_AND_SELL)]
    chunks = [
        (u, list(files[k : k + per_zip]))
        for u, files in enumerate(uploads, start=1)
        for k in range(0, len(files), per_zip)
    ]
    n = len(chunks)
    return [
        ("spoonflower-part-%d-of-%d.zip" % (i, n), u, files) for i, (u, files) in enumerate(chunks, start=1)
    ]


def zip_names(parts, upload):
    """The zip names of one upload, for the owner's steps."""
    return ", ".join("`%s`" % name for name, u, _ in parts if u == upload)


def owner_steps_he(rows, handoff_url=None, kit_url=None):
    """The owner's steps (spec section 7) in Hebrew, numbered from 0, one action per line,
    button names in English as the site shows them. handoff_url is where the zips are (from
    build.py --handoff-url or SPOONFLOWER_HANDOFF_URL, never stored in this folder); without
    it step 0 points to the link Claude sends. kit_url (--kit-url or SPOONFLOWER_KIT_URL) is the
    hand-off page with a copy button for every field. No personal data."""
    app = [f for _, b, a, files in rows if b == 0 and a == UPLOAD_APPLICATION for f in files]
    later = [(w, b, files) for w, b, a, files in rows if a == UPLOAD_AND_SELL]
    parts = zip_parts(rows)
    where = handoff_url or "הקישור ש-Claude שלח לך"
    steps = []  # (text, [sub-lines]) or a heading string

    def step(text, sub=()):
        steps.append((text, list(sub)))

    def heading(text):
        steps.append(text)

    heading("## הקבצים (צעד 0)")
    step(
        "מורידים את %d קובצי ה-zip מ-%s ופותחים כל אחד (בטלפון: Files, לחיצה על הקובץ, Extract):"
        % (len(parts), where),
        ["`%s`: %d קבצים להעלאה מספר %d" % (name, len(files), u) for name, u, files in parts]
        + (
            ["את השם, התיאור והתגיות אפשר להעתיק גם מהעמוד %s (כפתור העתקה לכל שדה)." % kit_url]
            if kit_url
            else []
        ),
    )
    heading("## לפני הבקשה")
    step("מאמצע דצמבר 2026 פותחים בדפדפן שלך את עמוד Artist Application של Spoonflower.")
    step("אם כתוב שהבקשות עדיין בהפסקה (paused), מחכים. Claude בודק שוב כל שבוע.")
    step("פותחים את https://www.spoonflower.com/terms ואת כל הסכם שמוצג בזמן הבקשה.")
    step("מחפשים בעמוד (Ctrl+F) את המילים AI, artificial, generat, computer.")
    step("אם יש שורה שאוסרת עיצובים שנעשו בעזרת AI או במחשב, עוצרים ולא מגישים (סירוב הוא סופי).")
    step("אם טופס שואל אם השתמשת ב-AI, עונים כן, באמת: העיצובים צוירו בקוד שנכתב בעזרת עוזר תכנות AI.")
    heading("## הבקשה")
    step("נכנסים ל-Spoonflower או פותחים חשבון חינמי בעצמך. לא מכניסים פרטי כרטיס אשראי.")
    step("נכנסים ל-Account Settings ואז ללשונית Apply To Be An Artist.")
    step("בוחרים שם לחנות (הבחירה שלך).")
    step("ממלאים את טופס המס W-8BEN כאדם פרטי: מדינה Israel, מספר מזהה זר = מספר תעודת הזהות שלך.")
    step(
        "בטופס (Part II): מדינת אמנה Israel, סעיף 14, פסקה 1(b), שיעור 10%, סוג הכנסה copyright royalties."
        " (Claude בדק את נוסח האמנה באתר ה-IRS: פסקה 1(b) קובעת 10% לתמלוגי זכויות יוצרים.)"
    )
    step("אם הטופס מציע סעיף או שיעור אחר לישראל, משתמשים בערך של הטופס ומספרים ל-Claude.")
    step(
        "מעלים בהעלאה אחת את 5 הקבצים האלה מ-`tiles/` (מ-%s):" % zip_names(parts, 1),
        ["`%s`" % f for f in app],
    )
    step("לכל עיצוב: מעתיקים Title, Description ו-Tags מ-`paste-cards.md`, לפי שם הקובץ, בדיוק כמו שכתוב.")
    step("אם תיבת Tags מקבלת תגית אחת בכל פעם, מקלידים כל תגית ולוחצים Enter.")
    step("משאירים חזרה Basic וקנה מידה 100%, ולוחצים Save.")
    step("לוחצים Not Proofed, מזיזים ומגדילים את התצוגה.")
    step("לוחצים Looks Good רק אם לא רואים שום תפר בחזרה.")
    step("כשכל השלבים מסומנים, לוחצים Submit Application.")
    heading("## אחרי התשובה")
    step("התשובה מגיעה בדרך כלל תוך 3-5 ימי עסקים.")
    step("אם אושר: נכנסים ל-Edit Your Shop והופכים את החנות לציבורית.")
    step("מחברים PayPal לקבלת תשלומים.")
    step("אם נדחה: מספרים ל-Claude ולא מנסים להגיש שוב.")
    heading("## שבוע 1 (השבוע שבו הגיע האישור)")
    step(
        "את 5 עיצובי הבקשה מעמידים למכירה: For Sale, בוחרים קטגוריה שמכסה בד, טפט ועיצוב הבית, מסמנים את האישור, Save."
    )
    for u, (week, batch, files) in enumerate(later, start=2):
        step(
            "שבוע %d, צעד %d: מעלים בהעלאה אחת את %d הקבצים האלה מ-`tiles/` (מ-%s):"
            % (week, batch, len(files), zip_names(parts, u)),
            ["`%s`" % f for f in files],
        )
    step(
        "לכל עיצוב שהועלה: מעתיקים את שלושת השדות מ-`paste-cards.md` לפי שם הקובץ (Tags כמו בצעד הקודם), Save,"
        " בדיקה דיגיטלית (Not Proofed ואז Looks Good)."
    )
    step("ואז For Sale, אותה קטגוריה, מסמנים את האישור, Save. אחרי זה אי אפשר לשנות כלום.")
    heading("## תמיד")
    step("לא מזמינים אף פעם הוכחה מודפסת או מוצר.")
    step("מעבר ל-45 עיצובים למכירה בשבוע לא עושים (המגבלה של האתר היא 50).")
    step("תשלומי PayPal מגיעים לבד כל 14 יום כשהיתרה עוברת 10 דולר; מושכים לבנק בישראל דרך PayPal.")

    lines = [
        "# Spoonflower: הצעדים שלך",
        "",
        "הקבצים נמצאים בקובצי ה-zip (צעד 0). אחרי הפתיחה: קובצי ההעלאה בתיקייה `tiles/`,"
        " ואת הכותרת, התיאור והתגיות של כל עיצוב מעתיקים מ-`paste-cards.md`, בדיוק כמו שהם כתובים.",
        "אין שום תשלום בשום שלב. אם מופיע מחיר, עוצרים ומספרים ל-Claude.",
    ]
    n = 0
    for item in steps:
        if isinstance(item, str):
            lines += ["", item, ""]
            continue
        text, sub = item
        lines.append("%d. %s" % (n, text))
        lines += ["    - %s" % x for x in sub]
        n += 1
    return "\n".join(lines) + "\n"
