"""OUT/handover-he.md: the owner's sheet, in Hebrew. What to check, what to paste into
KDP for each book, and the money. Written from the built books' own metadata.
"""
import os

CATEGORY_NOTE = "הקרובה ביותר שמופיעה בבורר"


def _book_section(slug, meta, info):
    m = meta["money"]
    proof_name = "interior.pdf" if info["approved"] else "interior-proof.pdf"
    rows = [
        ("Language", meta["language"]),
        ("Book Title", meta["title"]),
        ("Subtitle", meta["subtitle"]),
        ("Series", "להשאיר ריק"),
        ("Author (Primary Author or Contributor)", meta["author"]),
        ("Description", "להעתיק מ-`%s/metadata.md`, פרק Description" % slug),
        ("Publishing Rights", "I own the copyright and I hold the necessary publishing rights"),
        ("Sexually explicit images or title", "No"),
        ("Reading age", "4 עד 8"),
        ("Keywords", " / ".join(meta["keywords"])),
        ("Categories (%s)" % CATEGORY_NOTE, " ; ".join(meta["categories"])),
        ("Low-content book", "No"),
        ("Large-print book", "No"),
        ("ISBN", "Get a free KDP ISBN"),
        ("Print Options", "Black & white interior, White paper; Trim 8.5 x 11 in; No Bleed; Glossy"),
        ("Manuscript", "`%s/interior.pdf` (ייווצר אחרי האישור שלך; כרגע יש רק `%s`)" % (
            slug, proof_name) if not info["approved"] else "`%s/interior.pdf`" % slug),
        ("Book Cover", "Upload a cover you already have: `%s/cover.pdf`" % slug),
        ("AI-Generated Content", "Yes. Text: Entire work, minimal or no editing. Images: Entire "
                                 "work. Translations: Some sections (התוויות הכי קרובות שהטופס מציע)"),
        ("Book Previewer", "לפתוח, לעבור על כל עמוד, לאשר"),
        ("Territories", "All territories"),
        ("Primary marketplace / Price", "Amazon.com %.2f USD, 60%%; שאר השווקים מ-`%s/prices.md`"
         % (m["list_price_usd"], slug)),
        ("Expanded Distribution", "Off"),
        ("Proof / author copies", "לא להזמין (אפס הוצאות)"),
    ]
    out = ["### %s (`%s/`)" % (meta["title"], slug), "",
           "| שדה ב-KDP | מה לכתוב |", "|---|---|"]
    out += ["| %s | %s |" % (k, v.replace("|", "/")) for k, v in rows]
    out += ["",
            "כסף לעותק ב-Amazon.com (%d עמודים, %.2f USD): עלות הדפסה %.2f USD, תמלוג %.2f USD, "
            "אחרי ניכוי מס 10%% בארה\"ב %.2f USD. מחיר מינימום של KDP: %.2f USD." % (
                meta["pages"], m["list_price_usd"], m["printing_cost_usd"], m["royalty_usd"],
                m["after_10pct_withholding_usd"], m["min_list_price_usd"]),
            "",
            "בספר: %(mazes)d מבוכים, %(hidden)d עמודי \"מצא את החפץ\", %(wordsearch)d תפזורות "
            "מילים, %(dots)d ציורי חיבור נקודות, %(coloring)d דפי צביעה." % meta["counts"],
            ""]
    low = [r for r in info["hebrew_rows"] if r["iou"] < 0.85 or r["spelling"]]
    out += ["בדיקת העברית במחשב: %d מחרוזות, החפיפה הנמוכה ביותר מול Chromium %.2f (סף 0.85)%s." % (
        len(info["hebrew_rows"]), min(r["iou"] for r in info["hebrew_rows"]),
        "" if not low else "; %d שורות מסומנות CHECK" % len(low)), ""]
    return out


def write(out_dir, books, rebuild_cmd):
    """books: [(slug, meta, info)] where info = {"approved", "hebrew_rows"}."""
    approved = all(info["approved"] for _, _, info in books)
    lines = ["# ספרי פעילות לפסח ולפורים: מה נשאר לך לעשות", ""]
    if not approved:
        lines += [
            "## 1. לפני ההעלאה: שתי בדיקות שרק אתה יכול לעשות", "",
            "**עצור כאן.** עד שתבדוק את העברית אין מה להעלות: לעולם לא להעלות את "
            "`interior-proof.pdf` ל-KDP, ו-`metadata.md` כתוב בראשו \"NOT YET CHECKED - do not "
            "submit\". השלב הזה הוא הראשון ואין לדלג עליו.", "",
            "**א. העברית.** לכל ספר פתח את `<ספר>/hebrew-proof.png`. בכל שורה: משמאל המילה כפי "
            "שהספר מצייר אותה, לידה אותה מילה כפי ש-Chromium מצייר אותה, ואז האנגלית והתעתיק. בדוק "
            "שכל מילה נכונה, עם ניקוד נכון ואותיות סופיות במקום. בפסח בדוק גם את סדר 15 שלבי הסדר "
            "ואת סדר עשר המכות (העמודים \"The Fifteen Steps of the Seder\" ו-\"The Ten Plagues\" "
            "בספר). בפורים בדוק את סדר שש כרטיסיות הסיפור ואת ארבע המצוות.", "",
            "**ב. המראה.** פתח לכל ספר את `<ספר>/previews/` (הכריכה ו-6 עמודים) ואת "
            "`<ספר>/contact-sheet.png` (כל 112 העמודים). אשר שהכול נראה טוב לילדים בני 4-8.", "",
            "**התשובה שלך:** \"OK\" לכל ספר, או רשימת תיקונים. עד אז הקבצים הם הגהה: על כל עמוד "
            "כתוב בראש העמוד \"PROOF - Hebrew not yet checked\" ואין `interior.pdf`. אחרי ה-OK "
            "Claude בונה מחדש עם `--hebrew-approved` ונוצר `interior.pdf` נקי (פקודה בסוף הדף).", ""]
    else:
        lines += ["## 1. העברית והמראה אושרו", "",
                  "הקבצים נבנו עם `--hebrew-approved`: `interior.pdf` נקי, בלי שורת ההגהה.", ""]
    lines += [
        "## 2. ההעלאה", "",
        "שני הספרים באותו שבוע, מיום ראשון 20.12.2026, ובלי ספר כריכה רכה אחר באותו שבוע. "
        "ב-KDP: Bookshelf, Create, Paperback. לכל ספר השדות לפי הסדר:", ""]
    for slug, meta, info in books:
        lines += _book_section(slug, meta, info)
    lines += [
        "## 3. אחרי הפרסום", "",
        "אין שום דבר קבוע. אפשרות חינמית: להוסיף את שני הספרים לדף הסופר ב-Author Central. "
        "לא לקנות פרסום.", "",
        "## 4. כסף, בכנות", "",
        "- הביקוש עונתי: כמעט כל המכירות בשבועות שלפני פורים ולפני ליל הסדר; מאי עד ינואר כמעט "
        "אפס.",
        "- אין נתוני מכירות של מתחרים. אלה תרחישים, לא תחזית (שני הספרים יחד, אחרי ניכוי המס): "
        "0 עותקים = 0; 10 עותקים = %.2f USD; 40 עותקים = %.2f USD." % (
            10 * books[0][1]["money"]["after_10pct_withholding_usd"],
            40 * books[0][1]["money"]["after_10pct_withholding_usd"]),
        "- KDP משלם כחודשיים אחרי סוף החודש: מכירות פברואר מגיעות בערך בסוף אפריל.",
        "- סיכונים: הבדיקה של KDP יכולה לקחת עד 4 שבועות; בלי עותק הגהה מודפס (אפס הוצאות) "
        "תקלות הדפסה ייראו רק ב-Previewer; טעות בעברית מביאה החזרות.", "",
        "## 5. לבנייה מחדש (בשביל Claude, לא בשבילך)", "",
        "```", rebuild_cmd, "```", "",
        "ה-seed נמצא ב-`<ספר>/build-info.json`. אותו seed ואותם גופנים נותנים את אותם קבצים "
        "בדיוק (SHA-256 זהה).", ""]
    path = os.path.join(out_dir, "handover-he.md")
    with open(path, "w", encoding="utf-8") as h:
        h.write("\n".join(lines))
    return path
