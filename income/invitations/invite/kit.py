"""Sales kit texts (Hebrew, plain, short) and the price-sheet page.

Prices live in invite/order.py (PACKAGES, RUSH_EXTRA); every text below is built from them so a
price change happens in one place.
"""

import json

from . import fonts, ornaments, page
from .intake import form_text
from .order import PACKAGES, RUSH_EXTRA

EXTRA_ROUND = 20  # price of a revision round beyond the one included
RUSH_CUTOFF = "14:00"  # same-day work only when the full form arrives by this hour

P_STILL, P_VIDEO, P_BOTH = PACKAGES["still"], PACKAGES["video"], PACKAGES["both"]


def price_text():
    return f"""הזמנות דיגיטליות בהתאמה אישית

תמונה להזמנה: {P_STILL} ₪
שני גדלים: לסטטוס בוואטסאפ ולשליחה בצ׳אט.

סרטון הזמנה מונפש: {P_VIDEO} ₪
סרטון של 18 שניות לסטטוס. בלי מוזיקה, אלא אם תשלחו מוזיקה שמותר לכם להשתמש בה.

הכול יחד: {P_BOTH} ₪
תמונה בשני הגדלים, סרטון, וקובץ PDF להדפסה בגודל 5x7 אינץ׳ (בערך 13x18 ס״מ).

הכנה באותו יום: תוספת {RUSH_EXTRA} ₪.

בכל חבילה:
- טיוטה לאישור לפני התשלום.
- סבב תיקונים אחד.

תשלום בביט אחרי שאישרתם את הטיוטה. על כל תשלום מקבלים קבלה.
"""


REPLIES = [
    (
        "מישהו שואל כמה זה עולה",
        f"""היי, תודה ששאלת.
תמונה להזמנה: {P_STILL} ₪.
סרטון מונפש לסטטוס: {P_VIDEO} ₪.
הכול יחד, כולל קובץ להדפסה: {P_BOTH} ₪.
אם רוצים את זה באותו יום: עוד {RUSH_EXTRA} ₪.
רוצה שאשלח טופס קצר עם הפרטים שאני צריך?""",
    ),
    (
        "מה כלול",
        f"""בכל חבילה יש:
1. הזמנה בעיצוב שבחרתם מהקטלוג, עם השמות, התאריך העברי והלועזי, השעות והמקום.
2. טיוטה לאישור לפני שמשלמים.
3. סבב תיקונים אחד.
בתמונה ({P_STILL} ₪) מקבלים שני גדלים: לסטטוס ולצ׳אט.
בסרטון ({P_VIDEO} ₪) מקבלים סרטון של 18 שניות לסטטוס.
בחבילה המלאה ({P_BOTH} ₪) מקבלים את שניהם ועוד קובץ PDF להדפסה.""",
    ),
    (
        "קיבלתי את הטופס",
        """תודה, קיבלתי.
אשלח טיוטה תוך שעה בערך.
בטיוטה יהיה כתוב "טיוטה לאישור". זה יורד בקבצים הסופיים.""",
    ),
    (
        "שליחת הטיוטה",
        """הנה הטיוטה.
בדקו כל פרט: שמות, תאריך, שעה ומקום.
אם הכול נכון, כתבו "מאושר".
אם צריך לשנות משהו, כתבו את כל השינויים בהודעה אחת.""",
    ),
    (
        "תשלום (רק אחרי \"מאושר\")",
        """תודה על האישור.
הסכום: ___ ₪.
אפשר לשלם בביט למספר הזה.
אחרי התשלום אשלח קבלה ואת הקבצים הסופיים.""",
    ),
    (
        "בקשה לתיקון",
        f"""בטח. סבב תיקונים אחד כלול במחיר.
כתבו לי את כל השינויים בהודעה אחת, ואשלח טיוטה מתוקנת.
טעות שלי מתוקנת תמיד בחינם. סבב תיקונים נוסף עולה {EXTRA_ROUND} ₪.""",
    ),
    (
        "רוצים באותו יום",
        f"""אפשר, בתוספת {RUSH_EXTRA} ₪.
התנאי: הטופס המלא אצלי עד {RUSH_CUTOFF}.
אז הטיוטה מגיעה תוך שעה בערך, והקבצים הסופיים מגיעים באותו יום אחרי האישור והתשלום.""",
    ),
    (
        "הזמנה מאוחרת מדי (סירוב)",
        """תודה שפנית.
בזמן שנשאר אני לא אספיק להכין הזמנה שאני סומך עליה, עם בדיקה של כל השמות והפרטים.
לכן הפעם אני לא לוקח את ההזמנה.
אשמח לעזור באירוע הבא.""",
    ),
]


def replies_text():
    out = ["תשובות מוכנות. מעתיקים, משנים אם צריך, ושולחים רק למי שפנה אליך.", ""]
    for i, (title, body) in enumerate(REPLIES, 1):
        out += [f"{i}. {title}", "", body, "", "---", ""]
    return "\n".join(out)


def receipt_text():
    return f"""נוסח לקבלה ב-Slate
(את האפליקציה פותחים לבד. כותבים בדפדפן: slate.co.il)

סוג המסמך: קבלה.
שם הלקוח: השם מהשדה "שם לקבלה" בטופס.
אמצעי תשלום: ביט.
תאריך: היום שבו הכסף נכנס.

תיאור השורה, לפי מה שהלקוח קנה:
- הכנת הזמנה דיגיטלית - תמונה: {P_STILL} ₪
- הכנת הזמנה דיגיטלית - סרטון מונפש: {P_VIDEO} ₪
- הכנת הזמנה דיגיטלית - תמונה, סרטון וקובץ להדפסה: {P_BOTH} ₪
- תוספת הכנה באותו יום: {RUSH_EXTRA} ₪
- סבב תיקונים נוסף: {EXTRA_ROUND} ₪

אחרי שהקבלה נוצרת, שולחים אותה ללקוח יחד עם הקבצים הסופיים.
זה לא ייעוץ מס. שאלות על עוסק פטור: kolzchut.org.il או רשות המסים.
"""


def policy_text():
    return f"""תיקונים והחזרים

1. לפני כל תשלום מקבלים טיוטה עם הכיתוב "טיוטה לאישור".
2. בודקים בטיוטה כל פרט: שמות, תאריך, שעה ומקום.
3. סבב תיקונים אחד כלול במחיר. סבב הוא רשימת שינויים אחת, בהודעה אחת.
4. טעות שלי, כלומר משהו שונה ממה שכתבתם בטופס, מתוקנת בחינם. גם אחרי האישור.
5. סבב תיקונים נוסף עולה {EXTRA_ROUND} ₪.
6. שינוי פרטים אחרי האישור, למשל שעה חדשה, נחשב סבב תיקונים נוסף.
7. משלמים רק אחרי שכותבים "מאושר". לכן אין תשלום מראש.
8. מי שמחליט לא להמשיך לפני האישור לא משלם כלום.
9. אם בקובץ הסופי יש טעות שלי ואני לא מצליח לתקן אותה, אני מחזיר את הכסף.
"""


AI_NOTE = "ההזמנות מעוצבות בעזרת תוכנה ובינה מלאכותית, ואני בודק כל הזמנה לפני שהיא נשלחת."


def spam_text():
    return """איפה מותר להציע את ההזמנות, ואיפה אסור

מותר:
1. בסטטוס שלך בוואטסאפ.
2. בפרופיל שלך באינסטגרם ובפייסבוק.
3. לספר לאנשים שאתה מכיר, פנים אל פנים או בשיחה קולית.
4. לענות למי שפנה אליך ושאל.
5. לענות לפוסט שבו מישהו מבקש במפורש מישהו שיכין לו הזמנה, בקבוצה שהכללים שלה מרשים את זה.

אסור:
1. רשימת תפוצה בוואטסאפ.
2. פוסט פרסומי בקבוצות.
3. הודעה למי שלא ביקש. גם לא לזרים, וגם לא לאנשי קשר ישנים.
4. פרסום ב-SMS או במייל למי שלא ביקש.

למה:
סעיף 30א בחוק התקשורת (בזק ושידורים). בית משפט יכול לחייב עד 1,000 ₪ על כל הודעת פרסומת שנשלחה בלי הסכמה, גם בלי הוכחת נזק.
הכלל הבטוח: לא שולחים פרסום למי שלא ביקש, בשום אפליקציה.

מקור: תיקון 40 לחוק, ספר החוקים 2153, 1.6.2008, באתר הכנסת. הנוסח המעודכן של היום לא נבדק. זה לא ייעוץ משפטי.
"""


STATUS_CAPTIONS = [
    "דוגמה להזמנה שאני מכין. לפרטים, שלחו לי הודעה.",
    "מכין הזמנות דיגיטליות לסטטוס, לצ׳אט ולהדפסה. השמות בדוגמה בדויים.",
]


def captions_text():
    return "כיתובים לסטטוס שלך (רק בסטטוס ובפרופיל שלך):\n\n" + "\n\n".join(STATUS_CAPTIONS) + "\n"


def index_text(samples_list):
    rows = "\n".join(f"- samples/{name}" for name in samples_list)
    return f"""ערכת מכירה - הזמנות דיגיטליות

1. price-sheet.png - מחירון לסטטוס.
2. price-sheet.txt - אותו מחירון כטקסט.
3. order-form.txt - טופס הזמנה. שולחים ללקוח שביקש.
4. reply-scripts.txt - תשובות מוכנות.
5. receipt-wording.txt - מה לכתוב בקבלה ב-Slate.
6. policy.txt - תיקונים והחזרים.
7. ai-note.txt - שורה על השימוש בבינה מלאכותית.
8. spam-rule.txt - איפה מותר להציע, ואיפה אסור. לקרוא לפני הכול.
9. status-captions.txt - כיתובים לסטטוס.
10. samples - תמונות דוגמה וסרטון דוגמה. על כולן כתוב "דוגמה", והשמות בדויים.
11. catalog - כל העיצובים עם מספרים. הלקוח כותב בטופס את מספר העיצוב.

{rows}
"""


BIT_FREE_PER_YEAR = "25,000"  # Bit terms (Bank Hapoalim, conditions_bit_291025): no fee up to this, 0.6% above
FINALS_WITHIN_HOURS = 24


def runbook_text():
    """The owner's step-by-step guide (written to OUT/runbook-he.md by make_kit.py)."""
    return f"""# הזמנות דיגיטליות: איך זה עובד

כל הקבצים שצריך לשלוח נמצאים בתיקייה sales-kit.

## פעם אחת, לפני הכול

1. קרא את spam-rule.txt. זה הכלל הכי חשוב כאן.
2. ודא שיש לך עוסק פטור וחשבון ב-Slate לקבלות. את האתר כותבים בדפדפן: slate.co.il. נרשמים לבד. Claude לא נרשם במקומך.
3. בביט מעדכנים שהשימוש הוא גם למטרה עסקית. כך דורשים תנאי השימוש של ביט, סעיף 2.3: לתת רק פרטים נכונים, ולעדכן את הבנק בכל שינוי. באיזה מסך באפליקציה עושים את זה, לא נבדק. אם לא מוצאים, שואלים את שירות הלקוחות של ביט. קבלת כסף בביט היא בלי עמלה עד {BIT_FREE_PER_YEAR} ₪ בשנה.
4. העלה לסטטוס שלך 2-3 תמונות מהתיקייה samples, ואת price-sheet.png. אפשר גם את הסרטון sample-reel-wedding.mp4.
5. כיתוב לסטטוס: ב-status-captions.txt.
6. פעם בשבוע אפשר להעלות דוגמה חדשה.

## כל הזמנה, צעד אחרי צעד

1. מישהו שואל על הזמנה. עונים רק למי שפנה. התשובות מוכנות ב-reply-scripts.txt (תשובה 1 או 2).
2. רוצים להזמין: שולחים להם את order-form.txt.
3. אם רוצים לבחור עיצוב: שולחים את התמונות מהתיקייה catalog. הלקוח כותב בטופס את מספר העיצוב.
4. הטופס חוזר מלא: מעבירים את כל הטקסט ל-Claude, בשיחה הרגילה, וכותבים "הזמנה חדשה".
5. אם חסר פרט, Claude כותב לך שאלה קצרה. שולחים אותה ללקוח ומעבירים את התשובה ל-Claude.
6. תוך שעה בערך Claude שולח לך:
   - תמונות טיוטה, ועליהן הכיתוב "טיוטה לאישור";
   - סרטון טיוטה, אם הוא בחבילה;
   - טקסט אישור.
7. בודקים בעצמך: שמות, תאריך, שעה, מקום.
8. שולחים ללקוח את הטיוטה ואת טקסט האישור (תשובה 4).
9. מחכים ל"מאושר" בכתב. בלי זה לא ממשיכים.
10. רוצים שינוי: מעבירים ל-Claude את הבקשה. סבב אחד כלול במחיר (תשובה 6).
11. אחרי "מאושר": מבקשים תשלום בביט, עם הסכום המדויק מהטבלה למטה (תשובה 5).
12. הכסף נכנס: פותחים את Slate ומוציאים קבלה. מה לכתוב: receipt-wording.txt.
13. כותבים ל-Claude: "שולם, להכין סופיים". Claude שולח קבצים בלי הכיתוב "טיוטה", ועוד הודעה קצרה ללקוח.
14. שולחים ללקוח את הקבצים הסופיים, את ההודעה ואת הקבלה.

## כמה לגבות

| מה הלקוח קנה | מחיר |
| --- | --- |
| תמונה (שני גדלים) | {P_STILL} ₪ |
| סרטון מונפש | {P_VIDEO} ₪ |
| תמונה + סרטון + PDF להדפסה | {P_BOTH} ₪ |
| הכנה באותו יום | תוספת {RUSH_EXTRA} ₪ |
| סבב תיקונים נוסף | {EXTRA_ROUND} ₪ |

## מה הלקוח מקבל בסוף

- תמונה: תמונה לסטטוס ותמונה לצ׳אט.
- סרטון: סרטון של 18 שניות לסטטוס, בלי מוזיקה.
- הכול: שתי התמונות, הסרטון וקובץ PDF להדפסה בגודל 5x7 אינץ׳.

## זמנים

1. טיוטה תוך שעה בערך, כש-Claude זמין.
2. קבצים סופיים עד {FINALS_WITHIN_HOURS} שעות אחרי התשלום.
3. אותו יום: רק אם הטופס המלא הגיע עד {RUSH_CUTOFF}, בתוספת {RUSH_EXTRA} ₪. אז גם הקבצים הסופיים מגיעים באותו יום.
4. אם אין זמן לבדוק כמו שצריך, למשל האירוע היום בערב והטופס הגיע מאוחר, מסרבים בנימוס (תשובה 8).

## מה אף פעם לא עושים

1. לא שולחים פרסום למי שלא ביקש: לא רשימת תפוצה, לא פוסט בקבוצות, לא הודעות לזרים.
2. לא לוקחים כסף לפני "מאושר" בכתב.
3. לא משנים שם או איות בלי לשאול את הלקוח.
4. לא שמים שיר בסרטון בלי רשות. סרטון בלי מוזיקה הוא ברירת המחדל.
5. לא כותבים ל-Claude מספר תעודת זהות, פרטי בנק או סיסמאות.

## אם שואלים איך זה נעשה

עונים בשורה מ-ai-note.txt. זה נכון וזה מספיק.

## תיקונים והחזרים

הכללים כתובים ב-policy.txt. אפשר לשלוח אותו ללקוח אם שואלים.
"""


def text_files(sample_names):
    return {
        "price-sheet.txt": price_text(),
        "order-form.txt": form_text(),
        "reply-scripts.txt": replies_text(),
        "receipt-wording.txt": receipt_text(),
        "policy.txt": policy_text(),
        "ai-note.txt": AI_NOTE + "\n",
        "spam-rule.txt": spam_text(),
        "status-captions.txt": captions_text(),
        "index.txt": index_text(sample_names),
    }


PRICE_CSS = """
.ps-kicker { font-size: calc(var(--u) * 34 * var(--k)); letter-spacing: .14em; color: var(--accent); }
.ps-title { font-size: calc(var(--u) * 104 * var(--k)); line-height: 1.15; color: var(--hero); font-weight: 500; }
.ps-sub { font-size: calc(var(--u) * 38 * var(--k)); color: var(--muted); margin-top: calc(var(--u) * 10 * var(--k)); }
.b-rows { display: flex; flex-direction: column; width: 100%; }
.ps-row { display: flex; align-items: center; justify-content: space-between; gap: calc(var(--u) * 24);
  padding: calc(var(--u) * 30 * var(--k)) calc(var(--u) * 10); border-top: calc(var(--u) * 1.6) solid rgba(156,122,69,.38); }
.ps-row:last-child { border-bottom: calc(var(--u) * 1.6) solid rgba(156,122,69,.38); }
.ps-l { flex: 1 1 auto; min-width: 0; }
.ps-l .t { text-align: right; }
.ps-name { font-size: calc(var(--u) * 50 * var(--k)); color: var(--ink); font-weight: 500; }
.ps-desc { font-size: calc(var(--u) * 31 * var(--k)); color: var(--muted); }
.ps-price { width: auto; white-space: nowrap; font-size: calc(var(--u) * 96 * var(--k)); line-height: 1.1; color: var(--hero); font-weight: 500; }
.ps-price .sh { font-size: .52em; margin-inline-start: .12em; }
.ps-line { font-size: calc(var(--u) * 36 * var(--k)); color: var(--ink); }
.ps-line + .ps-line { margin-top: calc(var(--u) * 10 * var(--k)); }
.ps-foot { font-size: calc(var(--u) * 34 * var(--k)); color: var(--accent); font-weight: 500; }
"""


def price_sheet_html():
    """1080x1920 price sheet in the classic-gold look, checked by the same fit script."""
    g = page.geometry("status")
    f = page.FORMATS["status"]
    esc = page.esc
    rows = [
        ("תמונה להזמנה", "שני גדלים: לסטטוס ולצ׳אט", P_STILL),
        ("סרטון מונפש", "18 שניות, לסטטוס", P_VIDEO),
        ("הכול יחד", "תמונה, סרטון וקובץ להדפסה", P_BOTH),
    ]
    row_html = "".join(
        f'<div class="ps-row"><div class="ps-l"><div class="t r-display ps-name">{esc(n)}</div>'
        f'<div class="t r-text ps-desc">{esc(d)}</div></div>'
        f'<div class="t r-display ps-price"><bdi dir="ltr">{p}</bdi><span class="sh">₪</span></div></div>'
        for n, d, p in rows
    )
    blocks = [
        f'<div class="blk"><div class="t r-label ps-kicker">{esc("הזמנות דיגיטליות")}</div></div>',
        f'<div class="blk"><div class="t r-display ps-title">{esc("הזמנה בהתאמה אישית")}</div>'
        f'<div class="t r-text ps-sub">{esc("לסטטוס, לצ׳אט ולהדפסה")}</div></div>',
        f'<div class="blk b-div">{ornaments.divider("classic-gold")}</div>',
        f'<div class="blk b-rows">{row_html}</div>',
        f'<div class="blk"><div class="t r-text ps-line">הכנה באותו יום: תוספת <bdi dir="ltr">{RUSH_EXTRA}</bdi> ₪</div>'
        f'<div class="t r-text ps-line">{esc("בכל חבילה: טיוטה לאישור וסבב תיקונים אחד")}</div>'
        f'<div class="t r-text ps-line">{esc("תשלום בביט אחרי אישור הטיוטה, וקבלה על כל תשלום")}</div></div>',
        f'<div class="blk"><div class="t r-label ps-foot">{esc("לפרטים: שלחו לי הודעה")}</div></div>',
    ]
    gaps = [1, 2, 2, 2, 2]
    parts = []
    for i, b in enumerate(blocks):
        parts.append(b.replace('class="blk', f'style="--i:{i}" class="blk', 1))
        if i < len(gaps):
            parts.append(f'<i class="sp" style="--g:{gaps[i]}"></i>')
    orn = ornaments.layers("classic-gold", g, {})
    plan = {"display": "frankruhllibre", "text": "frankruhllibre", "label": "heebo"}
    st, ss, sb, sl = f["safe"]
    vars_css = (
        f":root{{--W:{g['W']}px;--H:{g['H']}px;--bleed:0px;--tw:{g['tw']}px;--th:{g['th']}px;"
        f"--u:{g['u']:.5f}px;--k:1;--fsT:{st}px;--fsS:{ss}px;--fsB:{sb}px;--pT:170;--pS:120;--pB:170;"
        + "".join(f"--f-{r}:'{fonts.css_family(k)}';" for r, k in plan.items())
        + "}"
    )
    cfg = {
        "k": 1.0,
        "kMax": 1.2,
        "minSpace": 0.12,
        "kMin": 0.7,
        "minPx": f["min_px"],
        "formatSafe": {"left": sl, "top": st, "right": g["tw"] - ss, "bottom": g["th"] - sb},
    }
    return (
        '<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><title>מחירון</title>'
        f"<style>{fonts.font_face_css(sorted(set(plan.values())))}</style>"
        f"<style>{vars_css}\n{page.css_text('classic-gold')}\n{PRICE_CSS}</style></head>"
        '<body class="fmt-status tpl-classic-gold"><div class="page"><div class="trim">'
        f'<div class="bg" aria-hidden="true">{orn["bg"]}</div>'
        f'<div class="deco" aria-hidden="true">{orn["deco"]}</div>'
        f'<main class="safe"><div class="col">{"".join(parts)}</div></main>'
        "</div></div>"
        f"<script>window.__INV={json.dumps(cfg)};</script></body></html>"
    )
