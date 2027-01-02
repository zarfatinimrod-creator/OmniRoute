"""Product 1: household budget (12 months, yearly summary, savings goals, debts)."""
import datetime
import random

from . import config as c
from .kit import SMALL_RATE, Kit, as_rate, chart_ref, col, percent_how, ref

S, Y, G, D, L = "הגדרות", "שנתי", "יעדי חיסכון", "חובות", "רשימות"
LITE_MONTH = "חודש"
MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר",
          "אוקטובר", "נובמבר", "דצמבר"]
INCOME = ["משכורת נטו", "הכנסה מעסק", "קצבאות", "עזרה מהמשפחה", "אחר"]
METHODS = ["אשראי", "מזומן", "ביט", "העברה"]
GROUPS = ["דיור", "חשבונות שוטפים", "ביטוחים ובריאות", "רכב ותחבורה", "מזון ובית",
          "ילדים ולימודים", "אישי ופנאי", "אירועים וחגים", "החזרי חובות", "חיסכון", "שונות"]
SAVINGS_GROUP = GROUPS.index("חיסכון")
CATEGORIES = [
    ("דיור", "דיור (שכירות/משכנתא)"), ("דיור", "ארנונה"), ("דיור", "ועד בית"),
    ("חשבונות שוטפים", "חשמל"), ("חשבונות שוטפים", "מים"), ("חשבונות שוטפים", "גז"),
    ("חשבונות שוטפים", "אינטרנט וטלוויזיה"), ("חשבונות שוטפים", "סלולר"),
    ("ביטוחים ובריאות", "ביטוח לאומי ומס בריאות (למי שמשלם בעצמו)"),
    ("ביטוחים ובריאות", "ביטוח בריאות משלים"),
    ("ביטוחים ובריאות", "ביטוחים (דירה, רכב, חיים)"), ("ביטוחים ובריאות", "בריאות"),
    ("רכב ותחבורה", "דלק"), ("רכב ותחבורה", "טסט ורישוי"),
    ("רכב ותחבורה", "טיפולים לרכב"), ("רכב ותחבורה", "חניה"),
    ("רכב ותחבורה", "תחבורה ציבורית (רב-קו)"),
    ("מזון ובית", "סופר ומזון"), ("מזון ובית", "פארם"),
    ("ילדים ולימודים", "ילדים (גן/צהרון/חוגים)"), ("ילדים ולימודים", "לימודים"),
    ("אישי ופנאי", "ביגוד"), ("אישי ופנאי", "מנויים"),
    ("אישי ופנאי", "בילויים ומסעדות"), ("אישי ופנאי", "חיות מחמד"),
    ("אירועים וחגים", "מתנות ואירועים (צ'קים)"), ("אירועים וחגים", "חגים"),
    ("אירועים וחגים", "תרומות"),
    ("החזרי חובות", "החזרי חובות"), ("חיסכון", "חיסכון"), ("שונות", "שונות"),
]
LITE_CATEGORIES = [
    "דיור (שכירות/משכנתא)", "חשבונות (חשמל, מים, גז, ארנונה)", "סלולר ואינטרנט",
    "סופר ומזון", "רכב ותחבורה", "ביטוחים ובריאות", "ילדים ולימודים", "בילויים ומסעדות",
    "ביגוד וקניות", "מתנות ואירועים", "חיסכון", "שונות",
]
NO_COVER = "התשלום לא מכסה את הריבית"
# How an interest rate is typed: the debt sheet's hint, prompt and error, and the guide.
RATE_HOW = f"{percent_how()} {SMALL_RATE}"

# ---- layout (tests read these) ---------------------------------------------------
S_YEAR, S_DAY, S_INC, S_CAT = "$B$4", "$B$5", 8, 15
S_FIXED = 3  # column C: the fixed monthly amount that every month sheet starts from
M_INC, M_INC_TOTAL, M_CAT = 10, 15, 18
LOG_FIRST, LOG_LAST = 5, 304
LOG_DATE, LOG_CAT, LOG_AMOUNT, LOG_METHOD, LOG_NOTE = 7, 8, 9, 10, 11
GOAL_FIRST, GOAL_COUNT = 5, 8
DEBT_FIRST, DEBT_COUNT = 5, 10
Y_INC, Y_LITE_FIRST = 26, 4


def cat_total_row(lite=False):
    return M_CAT + (len(LITE_CATEGORIES) if lite else len(CATEGORIES))


def year_rows():
    """(first income row, income total, first expense row, expense total) on the yearly sheet."""
    first_exp = Y_INC + len(INCOME) + 2
    return Y_INC, Y_INC + len(INCOME), first_exp, first_exp + len(CATEGORIES)


# ---- sheets ----------------------------------------------------------------------
def _settings(kit, wb, year, data):
    ws = kit.sheet(wb, S, [22, 46, 18, 64], tab="E0A526", view_rows=46)
    kit.title(ws, "הגדרות", 4)
    kit.hint(ws, "משנים כאן פעם אחת, וכל הגיליונות מתעדכנים לבד.", 4)
    kit.label(ws, 4, 1, "שנה", bold=True)
    kit.inp(ws, 4, 2, year, "0")
    kit.label(ws, 5, 1, "יום תחילת החודש", bold=True)
    kit.inp(ws, 5, 2, 1, "0")
    kit.label(ws, 5, 4, "1 = חודש קלנדרי. מי שמקבל משכורת ב-10 יכול להקליד 10.", muted=True)
    kit.head(ws, 7, ["סוג", "שם מקור ההכנסה", "הכנסה חודשית קבועה"])
    kit.label(ws, 7, 4, "הסכום הקבוע מופיע לבד בעמודה 'מתוכנן' של כל 12 החודשים. בחודש מסוים "
                        "אפשר להקליד מעליו סכום אחר.", muted=True)
    for i, name in enumerate(INCOME):
        fixed = data["fixed_income"][i] if i < len(data["fixed_income"]) else None
        kit.label(ws, S_INC + i, 1, "הכנסה")
        kit.inp(ws, S_INC + i, 2, name, text=True)
        kit.inp(ws, S_INC + i, S_FIXED, fixed, c.MONEY)
    kit.head(ws, 14, ["קבוצה", "שם הסעיף", "תקציב חודשי קבוע"])
    kit.label(ws, 14, 4, "אפשר לשנות כל שם וכל קבוצה. הקבוצה קובעת את הפילוח בגרף השנתי.",
              muted=True)
    for i, (group, name) in enumerate(CATEGORIES):
        kit.inp(ws, S_CAT + i, 1, group, text=True)
        kit.inp(ws, S_CAT + i, 2, name, text=True)
        kit.inp(ws, S_CAT + i, S_FIXED, data["fixed"][i] if data["fixed"] else None, c.MONEY)
    last = S_CAT + len(CATEGORIES) - 1
    kit.dropdown(ws, f"A{S_CAT}:A{last}", ref(L, f"$B$4:$B${3 + len(GROUPS)}"))
    ws.freeze_panes = "A3"


def _month(kit, wb, name, number, data, lite=False):
    cats = LITE_CATEGORIES if lite else CATEGORIES
    total = cat_total_row(lite)
    first, last = M_CAT, total - 1
    ws = kit.sheet(wb, name, [18, 41, 13, 13, 13, 3, 13, 41, 13, 14, 30], view_rows=34)
    if lite:
        kit.title(ws, "תקציב חודשי", 11)
        kit.label(ws, 2, 1, "החודש", bold=True)
        kit.inp(ws, 2, 2, data.get("month_label"), text=True)
    else:
        kit.title(ws, f'="{name} "&{ref(S, S_YEAR)}', 11)
        kit.label(ws, 2, 1, "מתאריך", bold=True)
        kit.calc(ws, 2, 2, f"=DATE({ref(S, S_YEAR)},{number},{ref(S, S_DAY)})", c.DATE)
        kit.label(ws, 2, 3, "עד תאריך", bold=True)
        kit.calc(ws, 2, 4, "=EDATE(B2,1)-1", c.DATE)
    kit.hint(ws, "יומן הוצאות: כל קנייה או תשלום בשורה נפרדת. בוחרים סעיף מהרשימה, "
                 "והטבלה מימין מתעדכנת לבד.", 5, column=7)
    ws.row_dimensions[2].height = 30
    if not lite:
        kit.hint(ws, "'מתוכנן' מגיע מהגיליון 'הגדרות'. לשינוי בחודש הזה בלבד - מקלידים "
                     "מעליו.", 5, row=3, height=20)

    def plan_cell(typed, settings_row):
        """Lite: typed here. Full: starts from the fixed amount in the settings, in an
        unlocked cell, so the buyer can type over it for this month only."""
        return typed if lite else f"={ref(S, f'${col(S_FIXED)}${settings_row}')}"

    # month summary
    kit.head(ws, 4, ["סיכום החודש", None, "מתוכנן", "בפועל", "הפרש"])
    ws.merge_cells("A4:B4")
    rows = [("הכנסות", f"=C{M_INC_TOTAL}", f"=D{M_INC_TOTAL}", "=D5-C5"),
            ("הוצאות", f"=C{total}", f"=D{total}", "=C6-D6"),
            ("נשאר (הכנסות פחות הוצאות)", "=C5-C6", "=D5-D6", "=D7-C7")]
    for r, (text, planned, actual, diff) in enumerate(rows, start=5):
        kit.label(ws, r, 1, text, bold=True, span=2, tint=True)
        for column, formula in ((3, planned), (4, actual), (5, diff)):
            kit.calc(ws, r, column, formula, c.MONEY, bold=True, tint=True)
    kit.red_if_negative(ws, "C7:E7")
    kit.red_if_negative(ws, "E5:E6")

    # income
    kit.head(ws, M_INC - 1, ["סוג", "מקור ההכנסה", "מתוכנן", "בפועל", "הפרש"], height=None)
    for i in range(len(INCOME)):
        r = M_INC + i
        kit.label(ws, r, 1, "הכנסה")
        if lite:
            kit.inp(ws, r, 2, INCOME[i], text=True)
        else:
            source = ref(S, f"$B${S_INC + i}")
            kit.calc(ws, r, 2, f'=IF({source}="","",{source})', text=True)
        typed, actual = data["income"][i] if i < len(data["income"]) else (None, None)
        kit.inp(ws, r, 3, plan_cell(typed, S_INC + i), c.MONEY)
        kit.inp(ws, r, 4, actual, c.MONEY)
        kit.calc(ws, r, 5, f"=D{r}-C{r}", c.MONEY)
    _total_row(kit, ws, M_INC_TOTAL, 'סה"כ הכנסות', M_INC, M_INC_TOTAL - 1, "=D{r}-C{r}")

    # expenses, fed by the log through SUMIFS
    kit.head(ws, M_CAT - 1, ["מס'" if lite else "קבוצה", "סעיף", "מתוכנן", "בפועל", "נשאר"],
             height=None)
    log_cat = f"$H${LOG_FIRST}:$H${LOG_LAST}"
    log_amount = f"$I${LOG_FIRST}:$I${LOG_LAST}"
    for i, cat in enumerate(cats):
        r = M_CAT + i
        if lite:
            kit.label(ws, r, 1, i + 1)
            kit.inp(ws, r, 2, cat, text=True)
        else:
            for column in (1, 2):
                source = ref(S, f"${col(column)}${S_CAT + i}")
                kit.calc(ws, r, column, f'=IF({source}="","",{source})', text=True)
        kit.inp(ws, r, 3, plan_cell(data["planned"][i] if data["planned"] else None,
                                    S_CAT + i), c.MONEY)
        kit.calc(ws, r, 4, f'=IF(B{r}="",0,SUMIFS({log_amount},{log_cat},B{r}))', c.MONEY)
        kit.calc(ws, r, 5, f"=C{r}-D{r}", c.MONEY)
    _total_row(kit, ws, total, 'סה"כ הוצאות', first, last, "=C{r}-D{r}")
    kit.red_if_negative(ws, f"E{first}:E{total}")

    # the log
    kit.label(ws, 3, 7, 'סה"כ ביומן', bold=True, span=2, tint=True)
    kit.calc(ws, 3, 9, f"=SUM({log_amount})", c.MONEY, bold=True, tint=True)
    kit.label(ws, 3, 10, "בלי סעיף מוכר", bold=True, tint=True)
    kit.calc(ws, 3, 11, f"=I3-D{total}", c.MONEY, bold=True, tint=True)
    kit.color_if(ws, "K3", "$K$3<>0")
    kit.head(ws, 4, ["תאריך", "סעיף", "סכום", "אמצעי תשלום", "הערה"], column=7)
    entries = data["log"].get(number, [])
    for i, r in enumerate(range(LOG_FIRST, LOG_LAST + 1)):
        e = entries[i] if i < len(entries) else (None,) * 5
        kit.inp(ws, r, LOG_DATE, e[0], c.DATE)
        kit.inp(ws, r, LOG_CAT, e[1], text=True)
        kit.inp(ws, r, LOG_AMOUNT, e[2], c.MONEY)
        kit.inp(ws, r, LOG_METHOD, e[3])
        kit.inp(ws, r, LOG_NOTE, e[4], text=True)
    source = f"$B${first}:$B${last}" if lite else ref(S, f"$B${S_CAT}:$B${S_CAT + len(cats) - 1}")
    # A warning, not a refusal: an unknown category still shows in "בלי סעיף מוכר" (K3).
    kit.dropdown(ws, f"H{LOG_FIRST}:H{LOG_LAST}", source, strict=False)
    kit.dropdown(ws, f"J{LOG_FIRST}:J{LOG_LAST}", METHODS if lite else ref(L, "$A$4:$A$9"))
    ws.freeze_panes = "A5"
    return ws


def _total_row(kit, ws, row, text, first, last, diff):
    kit.label(ws, row, 1, text, bold=True, span=2, tint=True)
    for column in (3, 4):
        letter = col(column)
        kit.calc(ws, row, column, f"=SUM({letter}{first}:{letter}{last})", c.MONEY,
                 bold=True, tint=True)
    kit.calc(ws, row, 5, diff.format(r=row), c.MONEY, bold=True, tint=True)


def _yearly(kit, wb):
    inc, inc_total, exp, exp_total = year_rows()
    exp_last, total = exp_total - 1, cat_total_row()
    ws = kit.sheet(wb, Y, [18, 41] + [11] * 12 + [13, 13, 13], view_rows=24)
    kit.title(ws, f'="סיכום שנתי "&{ref(S, S_YEAR)}', 17)
    kit.head(ws, 3, [None, "סיכום לפי חודש"] + MONTHS + ['סה"כ שנתי'])
    summary = [("הכנסות", M_INC_TOTAL), ("הוצאות", total), ("נשאר", None)]
    for r, (text, source_row) in enumerate(summary, start=4):
        kit.label(ws, r, 1, None, tint=True)
        kit.label(ws, r, 2, text, bold=True, tint=True)
        for m, month in enumerate(MONTHS):
            letter = col(3 + m)
            formula = f"={ref(month, f'$D${source_row}')}" if source_row \
                else f"={letter}4-{letter}5"
            kit.calc(ws, r, 3 + m, formula, c.MONEY)
        kit.calc(ws, r, 15, f"=SUM(C{r}:N{r})", c.MONEY, bold=True, tint=True)
    kit.red_if_negative(ws, "C6:O6")
    kit.label(ws, 8, 1, None, tint=True)
    kit.label(ws, 8, 2, "שיעור חיסכון", bold=True, tint=True)
    savings = ref(L, f"$B${4 + SAVINGS_GROUP}")
    kit.calc(ws, 8, 3, f"=IFERROR(SUMIF($A${exp}:$A${exp_last},{savings},$O${exp}:$O${exp_last})"
                       f"/$O$4,0)", c.PCT, bold=True, tint=True)
    kit.hint(ws, "סעיפי הקבוצה 'חיסכון' חלקי ההכנסות בפועל.", 8, row=8, column=4, height=20)

    # spend by group (feeds the pie)
    kit.head(ws, 10, ["קבוצה", "בפועל השנה"], height=24)
    for i in range(len(GROUPS)):
        r = 11 + i
        source = ref(L, f"$B${4 + i}")
        kit.calc(ws, r, 1, f'=IF({source}="","",{source})', text=True)
        kit.calc(ws, r, 2, f"=SUMIF($A${exp}:$A${exp_last},A{r},$O${exp}:$O${exp_last})", c.MONEY)
    last_group = 10 + len(GROUPS)
    kit.label(ws, last_group + 1, 1, 'סה"כ', bold=True, tint=True)
    kit.calc(ws, last_group + 1, 2, f"=SUM(B11:B{last_group})", c.MONEY, bold=True, tint=True)
    kit.bar_chart(ws, "C10", "הכנסות מול הוצאות לפי חודש", chart_ref(ws, 3, 3, 14),
                  chart_ref(ws, 2, 4, 14, 5), width=15.5, height=7.4, from_rows=True)
    kit.pie_chart(ws, "J10", "הוצאות השנה לפי קבוצה", chart_ref(ws, 1, 11, max_row=last_group),
                  chart_ref(ws, 2, 10, max_row=last_group), len(GROUPS), width=14.5, height=7.4)

    # the 12-month table
    kit.head(ws, Y_INC - 1, ["קבוצה", "סעיף"] + MONTHS + ['סה"כ בפועל', "מתוכנן", "הפרש"])
    for i in range(len(INCOME)):
        _year_line(kit, ws, inc + i, M_INC + i, "הכנסה", "=O{r}-P{r}")
    _year_total(kit, ws, inc_total, 'סה"כ הכנסות', inc, inc_total - 1, "=O{r}-P{r}")
    for i in range(len(CATEGORIES)):
        _year_line(kit, ws, exp + i, M_CAT + i, None, "=P{r}-O{r}")
    _year_total(kit, ws, exp_total, 'סה"כ הוצאות', exp, exp_last, "=P{r}-O{r}")
    kit.red_if_negative(ws, f"Q{inc}:Q{exp_total}")
    ws.freeze_panes = "C4"


def _year_line(kit, ws, r, month_row, fixed_group, diff):
    first = MONTHS[0]
    if fixed_group:
        kit.label(ws, r, 1, fixed_group)
    else:
        kit.calc(ws, r, 1, f"={ref(first, f'$A${month_row}')}", text=True)
    kit.calc(ws, r, 2, f"={ref(first, f'$B${month_row}')}", text=True)
    for m, month in enumerate(MONTHS):
        kit.calc(ws, r, 3 + m, f"={ref(month, f'$D${month_row}')}", c.MONEY)
    kit.calc(ws, r, 15, f"=SUM(C{r}:N{r})", c.MONEY, bold=True)
    planned = "+".join(ref(month, f"$C${month_row}") for month in MONTHS)
    kit.calc(ws, r, 16, f"={planned}", c.MONEY)
    kit.calc(ws, r, 17, diff.format(r=r), c.MONEY)


def _year_total(kit, ws, row, text, first, last, diff):
    kit.label(ws, row, 1, text, bold=True, span=2, tint=True)
    for column in range(3, 17):
        letter = col(column)
        kit.calc(ws, row, column, f"=SUM({letter}{first}:{letter}{last})", c.MONEY,
                 bold=True, tint=True)
    kit.calc(ws, row, 17, diff.format(r=row), c.MONEY, bold=True, tint=True)


def _yearly_lite(kit, wb, data):
    ws = kit.sheet(wb, Y, [16, 16, 16, 16], view_rows=34)
    kit.title(ws, "סיכום שנתי", 4)
    kit.hint(ws, "בסוף כל חודש מעתיקים לכאן את ההכנסות וההוצאות מהגיליון 'חודש'.", 4)
    kit.head(ws, 3, ["חודש", "הכנסות", "הוצאות", "נשאר"])
    for i, month in enumerate(MONTHS):
        r = Y_LITE_FIRST + i
        income, spent = data["year"][i] if i < len(data["year"]) else (None, None)
        kit.label(ws, r, 1, month)
        kit.inp(ws, r, 2, income, c.MONEY)
        kit.inp(ws, r, 3, spent, c.MONEY)
        kit.calc(ws, r, 4, f"=B{r}-C{r}", c.MONEY)
    last = Y_LITE_FIRST + 11
    kit.label(ws, last + 1, 1, 'סה"כ', bold=True, tint=True)
    for column in (2, 3, 4):
        letter = col(column)
        kit.calc(ws, last + 1, column, f"=SUM({letter}{Y_LITE_FIRST}:{letter}{last})", c.MONEY,
                 bold=True, tint=True)
    kit.red_if_negative(ws, f"D{Y_LITE_FIRST}:D{last + 1}")
    kit.bar_chart(ws, f"A{last + 3}", "הכנסות מול הוצאות לפי חודש",
                  chart_ref(ws, 1, Y_LITE_FIRST, max_row=last),
                  chart_ref(ws, 2, 3, 3, last), width=12.4, height=7.4)


def _goals(kit, wb, data):
    ws = kit.sheet(wb, G, [28, 14, 14, 14, 14, 12, 18, 12], view_rows=16)
    kit.title(ws, "יעדי חיסכון", 8)
    kit.hint(ws, "לכל יעד: סכום, תאריך וכמה כבר נחסך. הקובץ מחשב כמה לשים בצד כל חודש "
                 "כדי להגיע בזמן.", 8)
    kit.goals_table(ws, GOAL_FIRST, GOAL_COUNT, data["goals"])


def _debts(kit, wb, data):
    first, last = DEBT_FIRST, DEBT_FIRST + DEBT_COUNT - 1
    ws = kit.sheet(wb, D, [28, 14, 12, 14, 24, 14, 14, 12, 12], view_rows=20)
    kit.title(ws, "מעקב חובות", 9)
    kit.hint(ws, "לכל חוב: יתרה, ריבית שנתית והחזר חודשי. הקובץ מחשב בכמה חודשים החוב "
                 f"נגמר וכמה ריבית תשלמו עד אז. ריבית: {RATE_HOW}", 9)
    kit.head(ws, first - 1, ["החוב", "יתרה היום", "ריבית שנתית", "החזר חודשי",
                             "חודשים עד הסיום", "חודש הסיום", "ריבית עד הסיום (הערכה)",
                             "סדר לפי יתרה", "סדר לפי ריבית"], height=48)
    rates = f"$C${first}:$C${last}"
    kit.percent_input(ws, f"C{first}:C{last}", how=RATE_HOW)
    for i, r in enumerate(range(first, last + 1)):
        e = data["debts"][i] if i < len(data["debts"]) else (None,) * 4
        kit.inp(ws, r, 1, e[0], text=True)
        kit.inp(ws, r, 2, e[1], c.MONEY)
        kit.inp(ws, r, 3, e[2], "0.0%")
        kit.inp(ws, r, 4, e[3], c.MONEY)
        empty = f'OR(B{r}="",D{r}="")'
        rate = as_rate(f"C{r}")  # 12% and 12 are the same rate
        nper = f"NPER({rate}/12,-D{r},B{r})"
        kit.calc(ws, r, 5, f'=IF({empty},"",IF(D{r}<=B{r}*{rate}/12,"{NO_COVER}",'
                           f'IF(C{r}=0,ROUND(B{r}/D{r}+0.4999,0),ROUND({nper}+0.4999,0))))',
                 c.COUNT)
        kit.calc(ws, r, 6, f'=IF({empty},"",IFERROR(EDATE(TODAY(),E{r}),""))', c.DATE)
        kit.calc(ws, r, 7, f'=IF({empty},"",IF(D{r}<=B{r}*{rate}/12,"",'
                           f'IF(C{r}=0,0,ROUND({nper}*D{r}-B{r},0))))', c.MONEY)
        kit.calc(ws, r, 8, f'=IF(B{r}="","",1+COUNTIF($B${first}:$B${last},"<"&B{r}))', c.COUNT)
        # Higher rates first; rates typed as fractions and as whole percents are compared alike.
        kit.calc(ws, r, 9, f'=IF(OR(B{r}="",C{r}=""),"",'
                           f'1+COUNTIFS({rates},"<=1",{rates},">"&{rate})'
                           f'+COUNTIFS({rates},">1",{rates},">"&{rate}*100))', c.COUNT)
    kit.label(ws, last + 1, 1, 'סה"כ', bold=True, tint=True)
    for column in range(2, 10):
        if column in (2, 4, 7):
            letter = col(column)
            kit.calc(ws, last + 1, column, f"=SUM({letter}{first}:{letter}{last})", c.MONEY,
                     bold=True, tint=True)
        else:
            kit.label(ws, last + 1, column, None, tint=True)
    kit.color_if(ws, f"E{first}:E{last}", f'$E{first}="{NO_COVER}"')
    kit.hint(ws, "שתי עמודות הסדר הן שתי דרכי מיון להצגה בלבד (מהיתרה הקטנה לגדולה, "
                 "מהריבית הגבוהה לנמוכה) - לא המלצה. החישוב מניח ריבית קבועה והחזר קבוע; "
                 "הסכומים הקובעים הם בלוח הסילוקין של המלווה.", 9, row=last + 3, height=44)


def _lists(kit, wb):
    ws = kit.sheet(wb, L, [20, 24], tab=c.MUTED, view_rows=16)
    kit.title(ws, "רשימות", 2)
    kit.hint(ws, "מכאן נלקחות הרשימות הנפתחות. אפשר לשנות שמות.", 2)
    kit.head(ws, 3, ["אמצעי תשלום", "קבוצות"], height=24)
    for i in range(6):  # two spare rows for the buyer's own payment methods
        kit.inp(ws, 4 + i, 1, METHODS[i] if i < len(METHODS) else None)
    for i, group in enumerate(GROUPS):
        kit.inp(ws, 4 + i, 2, group)


# ---- data ------------------------------------------------------------------------
def _example(year):
    return {
        "month_label": None, "planned": None, "income": [], "year": [],
        "fixed": None, "fixed_income": [],
        "log": {1: [(datetime.date(year, 1, 1), "סופר ומזון", 250, "אשראי", c.EXAMPLE_TAG)]},
        "goals": [(c.EXAMPLE_TAG, 6000, datetime.date(year, 12, 31), 1500)],
        "debts": [(c.EXAMPLE_TAG, 10000, 0.12, 500)],
    }


def _sample(year, lite):
    rnd = random.Random(7)
    if lite:
        planned = [4200, 780, 190, 2600, 650, 420, 0, 700, 350, 300, 1500, 300]
        names = LITE_CATEGORIES
    else:
        planned = [4200, 420, 180, 310, 95, 40, 120, 90, 0, 85, 260, 150, 520, 0, 150, 60, 110,
                   2600, 180, 0, 350, 300, 120, 700, 0, 400, 150, 50, 600, 1500, 200]
        names = [name for _, name in CATEGORIES]
    log = {}
    for month in range(1, 13):
        entries = []
        for name, amount in zip(names, planned):
            if not amount:
                continue
            parts = 4 if amount >= 2000 and "דיור" not in name else (2 if amount >= 500 else 1)
            if "דיור" in name or name in ("חיסכון", "החזרי חובות"):
                parts = 1
            for _ in range(parts):
                value = round(amount / parts * rnd.uniform(0.82, 1.2))
                if parts == 1 and ("דיור" in name or name in ("חיסכון", "החזרי חובות", "ועד בית")):
                    value = amount
                entries.append((datetime.date(year, month, rnd.randint(1, 28)), name, value,
                                rnd.choice(METHODS[:1] * 3 + METHODS), None))
        entries.sort(key=lambda e: e[0])
        log[month] = entries
    income = [(14500, 14500), (0, 0), (350, 350), (0, 0), (600, 450)]
    spent = [sum(e[2] for e in log[m]) for m in range(1, 13)]
    return {
        "month_label": f"ינואר {year}", "planned": planned, "income": income, "log": log,
        "fixed": planned, "fixed_income": [typed for typed, _ in income],
        "year": [(15300, spent[m]) for m in range(12)],
        "goals": [("קרן חירום", 30000, datetime.date(year + 1, 6, 30), 12000),
                  ("חופשה משפחתית", 9000, datetime.date(year, 8, 1), 3500),
                  ("החלפת רכב", 40000, datetime.date(year + 2, 12, 31), 6000)],
        "debts": [("הלוואה מהבנק", 24000, 0.085, 900), ("כרטיס אשראי", 6500, 0.14, 600),
                  ("הלוואה לרכב", 38000, 0.062, 1250)],
    }


# ---- entry point -------------------------------------------------------------------
STEPS = [
    "בגיליון 'הגדרות' מקלידים את השנה, עוברים על שמות הסעיפים, וממלאים פעם אחת כמה "
    "מתכננים להכניס ולהוציא בכל חודש.",
    "התכנון מופיע לבד בעמודה 'מתוכנן' של כל 12 החודשים. בחודש מסוים אפשר להקליד מעליו "
    "סכום אחר.",
    "כל קנייה או תשלום נרשמים ביומן ההוצאות שבאותו גיליון: תאריך, סעיף מהרשימה וסכום.",
    "העמודות 'בפועל' ו'נשאר' מתעדכנות לבד. מספר אדום = חריגה מהתכנון.",
    "בגיליון 'שנתי' רואים את כל השנה בגרפים. 'יעדי חיסכון' ו'חובות' ממלאים פעם אחת "
    "ומעדכנים כשמשהו משתנה.",
]
LITE_STEPS = [
    "בגיליון 'חודש' מקלידים איזה חודש זה ועוברים על שמות הסעיפים. אפשר לשנות כל שם.",
    "ממלאים בעמודה 'מתוכנן' כמה מתכננים להכניס ולהוציא בכל סעיף.",
    "כל קנייה או תשלום נרשמים ביומן ההוצאות: תאריך, סעיף מהרשימה וסכום.",
    "העמודות 'בפועל' ו'נשאר' מתעדכנות לבד. מספר אדום = חריגה מהתכנון.",
    "בסוף החודש מעתיקים את שתי שורות הסיכום לגיליון 'שנתי', ומתחילים חודש חדש "
    "(משכפלים את הגיליון או מוחקים את היומן).",
]
LITE_ADDS = ("בגרסה המלאה: 12 גיליונות חודשיים שמתחברים לבד לסיכום השנתי, כ-30 סעיפים, "
             "יעדי חיסכון ומעקב חובות.")


def build(variant="full", brand=None, sample=False, preview=False, year=2027):
    lite = variant == "lite"
    kit = Kit("budget", brand, sample, preview)
    data = _sample(year, lite) if sample else _example(year)
    wb = kit.workbook(kit.name)
    if lite:
        kit.start_sheet(wb, kit.name + " - גרסה חינמית", LITE_STEPS, LITE_ADDS)
        _month(kit, wb, LITE_MONTH, 1, data, lite=True)
        _yearly_lite(kit, wb, data)
        return wb
    kit.start_sheet(wb, kit.name, STEPS)
    _settings(kit, wb, year, data)
    for number, name in enumerate(MONTHS, start=1):
        _month(kit, wb, name, number, data)
    _yearly(kit, wb)
    _goals(kit, wb, data)
    _debts(kit, wb, data)
    _lists(kit, wb)
    return wb
