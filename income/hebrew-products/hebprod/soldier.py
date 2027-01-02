"""Product 3: money planner for a discharged soldier (grant, deposit, first year).

Every official figure sits on the visible facts sheet with its date and source, in
editable cells. Figures come from the spec's two pages read on 06/12/2026; nothing else.
"""
import datetime

from . import config as c
from .kit import Kit, chart_ref, col, ref

M, U, Y, G, F = "הנתונים שלי", "שימושים בפיקדון", "שנה ראשונה", "יעדים", "נתונים רשמיים"
GRANT_URL = "https://www.hachvana.mod.gov.il/GrantAndDeposit/Pages/Grant.aspx"
DEPOSIT_URL = "https://www.hachvana.mod.gov.il/GrantAndDeposit/DepositUpTo5"
READ_ON = datetime.date(2026, 12, 6)
UPDATED_TO = "אוקטובר 2026"
CHECK = "בדקו בעמוד הרשמי"
CHECK_LINE = "בדקו בעמוד הרשמי לפני כל החלטה"
ESTIMATE_LINE = "הערכה בלבד - הסכום הקובע מופיע באזור האישי באתר ההכוונה"
NOT_OFFICIAL = 'הקובץ אינו קשור למשרד הביטחון או לצה"ל ואינו ייעוץ.'
GENDERS = ["גבר", "אישה"]
# (service type, grant per month, deposit per month, note)
RATES = [
    ("לוחם/ת", 687.61, 994.41, None),
    ("תומך/ת לחימה", 572.60, 828.67, None),
    ("עורפי/ת (שירות אחר)", 457.58, 662.94, "במענק: 'בתפקיד אחר'. בפיקדון: 'עורפי'."),
    ("שירות לאומי-אזרחי", 457.58, 662.94,
     "במענק נכלל ב'בתפקיד אחר כולל מסיימי שירות לאומי-אזרחי'."),
    ("מסלול אזרחי ביניים", 343.80, 497.27, None),
    ("מסלול אזרחי מפוצל", 228.79, 331.51, None),
]
NOT_COUNTED = "החודשים לחישוב אינם כוללים תקופות בלתי נמנות (לפי העמוד הרשמי)."
# (rule, value, source, note)
RULES = [
    ("מקסימום חודשים לחישוב - גברים", 32, GRANT_URL, None),
    ("מקסימום חודשים לחישוב - נשים", 24, GRANT_URL, None),
    ("מינימום חודשי שירות למענק", 12, GRANT_URL, "פחות מזה - למי ששוחרר/ה מטעמי בריאות."),
    ("המענק משולם בתוך (ימים מסיום השירות)", 60, GRANT_URL, None),
    ("הפיקדון זמין לשימוש החל מהיום ה-", 14, DEPOSIT_URL, None),
    ("תקופת השימוש בפיקדון (חודשים)", 60, DEPOSIT_URL,
     "5 שנים. אחריהן היתרה שלא נוצלה עוברת אוטומטית לחשבון הבנק."),
]
PURPOSES = ["לימודים אקדמיים ופסיכומטרי", "קורסים והכשרה מקצועית", "מימון עסק עצמאי",
            "שיעורי נהיגה", "נישואין", "רכישת דירה / בית / מגרש"]

# ---- layout (tests read these) ---------------------------------------------------
F_GRANT, F_DEPOSIT, F_RULES, F_PURPOSE = 5, 13, 21, 29
F_CAP_MEN, F_CAP_WOMEN, F_MIN, F_GRANT_DAYS, F_DEPOSIT_DAY, F_DEPOSIT_MONTHS = range(21, 27)
M_DATE, M_TYPE, M_MONTHS, M_GENDER = 5, 6, 7, 8
M_COUNTED, M_GRANT_RATE, M_GRANT, M_DEPOSIT_RATE, M_DEPOSIT, M_TOTAL = range(11, 17)
M_GRANT_BY, M_USABLE, M_DEADLINE, M_DAYS = 21, 22, 23, 24
U_ACTUAL_BALANCE, U_BASE, U_WITHDRAWN, U_LEFT, U_LEFT_PLAN, U_DAYS = range(3, 9)
U_FIRST, U_LAST = 11, 30
Y_OPENING = 3
Y_INCOME = (8, 10)
Y_FIXED = (13, 17)
Y_VARIABLE = (20, 24)
Y_SAVING, Y_NET, Y_BALANCE, Y_SAVED = 27, 29, 30, 31
GOAL_FIRST, GOAL_COUNT = 5, 6


# ---- sheets ----------------------------------------------------------------------
def _facts(kit, wb):
    ws = kit.sheet(wb, F, [36, 14, 16, 62, 13, 44], tab="E0A526", view_rows=38)
    kit.title(ws, "נתונים רשמיים", 6)
    kit.band(ws, 2, CHECK_LINE + ". הסכומים והכללים מתעדכנים; את התאים הצהובים אפשר לעדכן.", 6)
    ws.row_dimensions[2].height = 24
    head = ["₪ לחודש שירות", "מעודכן ל", "מקור", "נקרא ב", "הערה"]

    def source(row, updated, url, note):
        kit.inp(ws, row, 3, updated)
        kit.link(ws, row, 4, url)
        kit.inp(ws, row, 5, READ_ON, c.DATE)
        kit.label(ws, row, 6, CHECK + ". " + note if note else CHECK + ".")

    kit.head(ws, F_GRANT - 1, ["מענק שחרור - לפי סוג שירות"] + head, height=24)
    kit.head(ws, F_DEPOSIT - 1, ["פיקדון אישי - לפי סוג שירות"] + head, height=24)
    for i, (name, grant, deposit, note) in enumerate(RATES):
        kit.inp(ws, F_GRANT + i, 1, name, text=True)
        kit.inp(ws, F_GRANT + i, 2, grant, c.MONEY2)
        source(F_GRANT + i, UPDATED_TO, GRANT_URL, note)
        kit.calc(ws, F_DEPOSIT + i, 1, f"=A{F_GRANT + i}", text=True)
        kit.inp(ws, F_DEPOSIT + i, 2, deposit, c.MONEY2)
        source(F_DEPOSIT + i, UPDATED_TO, DEPOSIT_URL, note)
    kit.head(ws, F_RULES - 1, ["כללים"] + ["ערך"] + head[1:], height=24)
    for i, (name, value, url, note) in enumerate(RULES):
        kit.label(ws, F_RULES + i, 1, name)
        kit.inp(ws, F_RULES + i, 2, value, c.COUNT)
        source(F_RULES + i, "כפי שהופיע בעמוד", url, note)
    kit.head(ws, F_PURPOSE - 1, ["המטרות המותרות לשימוש בפיקדון", None] + head[1:], height=24)
    for i, name in enumerate(PURPOSES):
        kit.label(ws, F_PURPOSE + i, 1, name, span=2)
        source(F_PURPOSE + i, "כפי שהופיע בעמוד", DEPOSIT_URL, None)
    last = F_PURPOSE + len(PURPOSES)
    kit.hint(ws, NOT_COUNTED + " חודשי הכשרה עשויים להיות מסווגים בתעריף נמוך יותר (לפי "
                 "העמוד הרשמי). הקובץ אינו מחשב זאת. " + NOT_OFFICIAL, 6, row=last + 1,
             height=30)
    ws.freeze_panes = "B3"


def _mine(kit, wb, data):
    ws = kit.sheet(wb, M, [44, 20, 60], view_rows=26)
    kit.title(ws, "הנתונים שלי", 3)
    kit.hint(ws, "ארבעה נתונים, והקובץ מעריך את המענק ואת הפיקדון ומראה את התאריכים החשובים.",
             3)
    fact = lambda row: ref(F, f"$B${row}")  # noqa: E731
    d = data["mine"]
    kit.band(ws, 4, "מה מקלידים", 3)
    for row, text, value, fmt, note in [
            (M_DATE, "תאריך השחרור", d.get("date"), c.DATE, None),
            (M_TYPE, "סוג השירות", d.get("type"), None, "בוחרים מהרשימה."),
            (M_MONTHS, "חודשי שירות", d.get("months"), c.COUNT,
             "בלי תקופות בלתי נמנות (לפי העמוד הרשמי)."),
            (M_GENDER, "מגדר", d.get("gender"), None,
             "קובע את תקרת החודשים לחישוב. אם ריק - לפי התקרה של גברים.")]:
        kit.label(ws, row, 1, text, bold=True)
        kit.inp(ws, row, 2, value, fmt)
        if note:
            kit.label(ws, row, 3, note, muted=True)
    kit.dropdown(ws, f"B{M_TYPE}", ref(F, f"$A${F_GRANT}:$A${F_GRANT + len(RATES) - 1}"))
    kit.dropdown(ws, f"B{M_GENDER}", GENDERS)

    kit.band(ws, 10, "הערכה בלבד", 3)
    cap = f'IF(B{M_GENDER}="{GENDERS[1]}",{fact(F_CAP_WOMEN)},{fact(F_CAP_MEN)})'
    rate = lambda first: (f"=IFERROR(VLOOKUP(B{M_TYPE},"  # noqa: E731
                          f"{ref(F, f'$A${first}:$B${first + len(RATES) - 1}')},2,0),0)")
    for row, text, formula, fmt in [
            (M_COUNTED, "חודשים שנכנסים לחישוב", f'=IF(B{M_MONTHS}="",0,MIN(B{M_MONTHS},{cap}))',
             c.COUNT),
            (M_GRANT_RATE, "מענק לכל חודש שירות", rate(F_GRANT), c.MONEY2),
            (M_GRANT, "הערכת מענק השחרור", f"=ROUND(B{M_GRANT_RATE}*B{M_COUNTED},0)", c.MONEY),
            (M_DEPOSIT_RATE, "פיקדון לכל חודש שירות", rate(F_DEPOSIT), c.MONEY2),
            (M_DEPOSIT, "הערכת הפיקדון האישי", f"=ROUND(B{M_DEPOSIT_RATE}*B{M_COUNTED},0)",
             c.MONEY),
            (M_TOTAL, 'סה"כ הערכה', f"=B{M_GRANT}+B{M_DEPOSIT}", c.MONEY)]:
        kit.label(ws, row, 1, text, bold=True)
        kit.calc(ws, row, 2, formula, fmt, bold=True)
    kit.label(ws, M_GRANT_RATE, 3, "מהגיליון 'נתונים רשמיים'.", muted=True)
    kit.label(ws, M_DEPOSIT_RATE, 3, "מהגיליון 'נתונים רשמיים'.", muted=True)
    kit.label(ws, 17, 1, ESTIMATE_LINE + ".", bold=True, span=3, tint=True)
    short = f"שירות קצר מהמינימום למענק: הזכאות תלויה בנסיבות השחרור - {CHECK}."
    kit.label(ws, 18, 1, f'=IF(B{M_MONTHS}="","",IF(B{M_MONTHS}<{fact(F_MIN)},"{short}",""))',
              span=3, muted=True)

    kit.band(ws, 20, "תאריכים", 3)
    empty = f'B{M_DATE}=""'
    for row, text, formula, fmt, note in [
            (M_GRANT_BY, "המענק אמור להשתלם עד", f'=IF({empty},"",B{M_DATE}+{fact(F_GRANT_DAYS)})',
             c.DATE, "לפי העמוד הרשמי: בתוך 60 יום מסיום השירות."),
            (M_USABLE, "הפיקדון זמין לשימוש החל מ-",
             f'=IF({empty},"",B{M_DATE}+{fact(F_DEPOSIT_DAY)})', c.DATE,
             "לפי העמוד הרשמי: החל מהיום ה-14."),
            (M_DEADLINE, "מועד אחרון לשימוש בפיקדון",
             f'=IF({empty},"",EDATE(B{M_DATE},{fact(F_DEPOSIT_MONTHS)}))', c.DATE,
             "5 שנים מהשחרור. אחריהן היתרה עוברת אוטומטית לחשבון הבנק."),
            (M_DAYS, "ימים שנותרו עד המועד האחרון",
             f'=IF({empty},"",MAX(0,B{M_DEADLINE}-TODAY()))', c.COUNT, None)]:
        kit.label(ws, row, 1, text, bold=True)
        kit.calc(ws, row, 2, formula, fmt, bold=True)
        if note:
            kit.label(ws, row, 3, note, muted=True)
    kit.hint(ws, CHECK_LINE + ". " + NOT_OFFICIAL, 3, row=26, height=20)


def _uses(kit, wb, data):
    ws = kit.sheet(wb, U, [13, 30, 28, 14, 14, 36, 3, 30, 14, 14], view_rows=32)
    kit.title(ws, "שימושים בפיקדון", 10)
    kit.hint(ws, "רישום ותכנון בלבד. אילו מסמכים נדרשים ומה מאושר - קובעים אגף ההכוונה והבנק. "
                 + CHECK + ".", 10)
    planned, actual = f"$D${U_FIRST}:$D${U_LAST}", f"$E${U_FIRST}:$E${U_LAST}"
    kit.label(ws, U_ACTUAL_BALANCE, 1, "יתרת הפיקדון לפי האזור האישי (אם ריק - לפי ההערכה)",
              bold=True, span=3)
    kit.inp(ws, U_ACTUAL_BALANCE, 4, data.get("balance"), c.MONEY)
    for row, text, formula, fmt in [
            (U_BASE, "הפיקדון לחישוב", f'=IF(D{U_ACTUAL_BALANCE}<>"",D{U_ACTUAL_BALANCE},'
                                       f"{ref(M, f'$B${M_DEPOSIT}')})", c.MONEY),
            (U_WITHDRAWN, "נמשך בפועל", f"=SUM({actual})", c.MONEY),
            (U_LEFT, "יתרה בפועל", f"=D{U_BASE}-D{U_WITHDRAWN}", c.MONEY),
            (U_LEFT_PLAN, "יתרה אם כל התכנון יתבצע", f"=D{U_BASE}-SUM({planned})", c.MONEY),
            (U_DAYS, "ימים שנותרו עד המועד האחרון", f"={ref(M, f'$B${M_DAYS}')}", c.COUNT)]:
        kit.label(ws, row, 1, text, bold=True, span=3)
        kit.calc(ws, row, 4, formula, fmt, bold=True)
    kit.red_if_negative(ws, f"D{U_LEFT}:D{U_LEFT_PLAN}")
    kit.head(ws, U_FIRST - 1, ["תאריך", "מטרה", "פירוט", "מתוכנן", "בפועל", "מסמכים להכין"])
    rows = data["uses"]
    for i, r in enumerate(range(U_FIRST, U_LAST + 1)):
        u = rows[i] if i < len(rows) else (None,) * 6
        kit.inp(ws, r, 1, u[0], c.DATE)
        kit.inp(ws, r, 2, u[1], text=True)
        kit.inp(ws, r, 3, u[2], text=True)
        kit.inp(ws, r, 4, u[3], c.MONEY)
        kit.inp(ws, r, 5, u[4], c.MONEY)
        kit.inp(ws, r, 6, u[5], text=True)
    purposes = ref(F, f"$A${F_PURPOSE}:$A${F_PURPOSE + len(PURPOSES) - 1}")
    kit.dropdown(ws, f"B{U_FIRST}:B{U_LAST}", purposes)
    # by purpose
    kit.head(ws, U_FIRST - 1, ["לפי מטרה", "מתוכנן", "בפועל"], column=8)
    for i in range(len(PURPOSES)):
        r = U_FIRST + i
        kit.calc(ws, r, 8, f"={ref(F, f'$A${F_PURPOSE + i}')}", text=True)
        for column, amounts in ((9, planned), (10, actual)):
            kit.calc(ws, r, column, f"=SUMIF($B${U_FIRST}:$B${U_LAST},H{r},{amounts})", c.MONEY)
    ws.freeze_panes = f"A{U_FIRST}"


def _first_year(kit, wb, data):
    ws = kit.sheet(wb, Y, [32] + [12] * 12 + [13], view_rows=47)
    kit.title(ws, "השנה הראשונה אחרי השחרור", 14)
    kit.hint(ws, "12 חודשים מחודש השחרור. את המענק מקלידים בחודש שבו הוא צפוי להיכנס. "
                 "הפיקדון אינו כסף חופשי ולכן אינו בטבלה.", 14)
    kit.label(ws, Y_OPENING, 1, "כמה יש בחשבון ביום השחרור", bold=True)
    kit.inp(ws, Y_OPENING, 2, data.get("opening"), c.MONEY)
    kit.label(ws, Y_OPENING, 4, "הערכת המענק:", bold=True, span=2)
    kit.calc(ws, Y_OPENING, 6, f"={ref(M, f'$B${M_GRANT}')}", c.MONEY, bold=True)
    discharge = ref(M, f"$B${M_DATE}")
    kit.head(ws, 5, ["חודש"] + list(range(1, 13)) + ['סה"כ'], height=None)
    kit.label(ws, 6, 1, "מתחיל ב-", bold=True, tint=True)
    for m in range(12):
        kit.calc(ws, 6, 2 + m, f'=IF({discharge}="","",EDATE(DATE(YEAR({discharge}),'
                               f"MONTH({discharge}),1),{m}))", c.DATE, tint=True)
    kit.label(ws, 6, 14, None, tint=True)
    values = data["year"]

    def block(title, band_row, span, names):
        kit.band(ws, band_row, title, 14)
        first, last = span
        for i, r in enumerate(range(first, last + 1)):
            kit.inp(ws, r, 1, names[i], text=True)
            for m in range(12):
                row = values.get(r)
                kit.inp(ws, r, 2 + m, row[m] if row else None, c.MONEY)
            kit.calc(ws, r, 14, f"=SUM(B{r}:M{r})", c.MONEY, bold=True)
        total_line(last + 1, 'סה"כ ' + title, lambda x: f"=SUM({x}{first}:{x}{last})")

    def total_line(row, text, formula):
        kit.label(ws, row, 1, text, bold=True, tint=True)
        for column in range(2, 15):
            kit.calc(ws, row, column, formula(col(column)), c.MONEY, bold=True, tint=True)

    block("הכנסות", 7, Y_INCOME, ["מענק שחרור", "משכורת נטו", "הכנסה אחרת"])
    block("הוצאות קבועות", 12, Y_FIXED, ["שכר דירה / השתתפות בבית", "חשבונות (חשמל, מים, ארנונה)",
                                         "סלולר ואינטרנט", "תחבורה (רב-קו / רכב)",
                                         "ביטוחים ומנויים"])
    block("הוצאות משתנות", 19, Y_VARIABLE, ["אוכל וסופר", "בילויים ומסעדות", "קניות וביגוד",
                                            "טיול / חופשה", "אחר"])
    kit.band(ws, 26, "חיסכון", 14)
    kit.inp(ws, Y_SAVING, 1, "הפקדה לחיסכון", text=True)
    for m in range(12):
        row = values.get(Y_SAVING)
        kit.inp(ws, Y_SAVING, 2 + m, row[m] if row else None, c.MONEY)
    kit.calc(ws, Y_SAVING, 14, f"=SUM(B{Y_SAVING}:M{Y_SAVING})", c.MONEY, bold=True)
    kit.band(ws, 28, "שורה תחתונה", 14)
    income, fixed, variable = Y_INCOME[1] + 1, Y_FIXED[1] + 1, Y_VARIABLE[1] + 1
    total_line(Y_NET, "נשאר מהחודש",
               lambda x: f"={x}{income}-{x}{fixed}-{x}{variable}-{x}{Y_SAVING}")
    kit.label(ws, Y_BALANCE, 1, "יתרה בחשבון בסוף החודש", bold=True, tint=True)
    kit.label(ws, Y_SAVED, 1, "נצבר בחיסכון", bold=True, tint=True)
    for m in range(12):
        x, prev = col(2 + m), col(1 + m)
        opening = f"$B${Y_OPENING}" if m == 0 else f"{prev}{Y_BALANCE}"
        kit.calc(ws, Y_BALANCE, 2 + m, f"={opening}+{x}{Y_NET}", c.MONEY, bold=True, tint=True)
        saved = "" if m == 0 else f"{prev}{Y_SAVED}+"
        kit.calc(ws, Y_SAVED, 2 + m, f"={saved}{x}{Y_SAVING}", c.MONEY, bold=True, tint=True)
    kit.label(ws, Y_BALANCE, 14, None, tint=True)
    kit.label(ws, Y_SAVED, 14, None, tint=True)
    kit.red_if_negative(ws, f"B{Y_NET}:N{Y_BALANCE}")
    kit.line_chart(ws, f"A{Y_SAVED + 2}", "יתרה בחשבון בסוף כל חודש", chart_ref(ws, 2, 5, 13),
                   chart_ref(ws, 1, Y_BALANCE, 13), width=24, height=7)
    ws.freeze_panes = "B7"


def _goals(kit, wb, data):
    ws = kit.sheet(wb, G, [28, 14, 14, 14, 14, 12, 18, 12], view_rows=14)
    kit.title(ws, "יעדים", 8)
    kit.hint(ws, "לכל יעד: סכום, תאריך וכמה כבר נחסך. הקובץ מחשב כמה לשים בצד כל חודש "
                 "כדי להגיע בזמן.", 8)
    kit.goals_table(ws, GOAL_FIRST, GOAL_COUNT, data["goals"])


# ---- data ------------------------------------------------------------------------
def _example():
    return {
        "mine": {}, "uses": [(None, PURPOSES[3], c.EXAMPLE_TAG, 6000, None, None)], "year": {},
        "goals": [(c.EXAMPLE_TAG, 8000, datetime.date(2027, 12, 31), 2000)],
    }


def _sample():
    today = datetime.date.today()
    discharge = today - datetime.timedelta(days=20)
    salary = [0, 0, 4200, 6800, 6800, 6800, 6800, 6800, 6800, 3400, 3400, 3400]
    return {
        "mine": {"date": discharge, "type": RATES[0][0], "months": 32, "gender": GENDERS[0]},
        "balance": None, "opening": 3500,
        "uses": [
            (today + datetime.timedelta(days=40), PURPOSES[3], "רישיון לרכב פרטי", 6500, None,
             "אישור מבית הספר לנהיגה"),
            (today + datetime.timedelta(days=150), PURPOSES[0], "קורס פסיכומטרי", 5200, None,
             "אישור הרשמה וקבלה"),
            (today + datetime.timedelta(days=330), PURPOSES[0], "שכר לימוד - שנה א'", 13000, None,
             "אישור לימודים ושובר תשלום"),
        ],
        "year": {
            8: [0, 22004] + [0] * 10, 9: salary, 10: [600, 0, 0, 0, 300, 0, 0, 0, 0, 0, 500, 0],
            13: [800] * 12, 14: [150] * 12, 15: [60] * 12, 16: [220] * 12, 17: [90] * 12,
            20: [900] * 12, 21: [600, 700, 500, 500, 500, 500, 600, 500, 500, 400, 400, 400],
            22: [300, 800, 200, 200, 300, 200, 200, 200, 200, 150, 150, 150],
            23: [0, 0, 0, 0, 0, 0, 0, 0, 9000, 0, 0, 0],
            24: [100] * 12,
            27: [0, 8000, 500, 1500, 1500, 1500, 1500, 1500, 0, 0, 0, 0],
        },
        "goals": [("רישיון נהיגה", 6500, today + datetime.timedelta(days=60), 6500),
                  ("טיול אחרי צבא", 18000, today + datetime.timedelta(days=270), 5000),
                  ("שנה ראשונה בלימודים", 25000, today + datetime.timedelta(days=640), 3000)],
    }


# ---- entry point -------------------------------------------------------------------
STEPS = [
    "בגיליון 'הנתונים שלי' מקלידים תאריך שחרור, סוג שירות, חודשי שירות ומגדר.",
    "הקובץ מעריך את המענק ואת הפיקדון ומראה ממתי הפיקדון זמין ועד מתי אפשר להשתמש בו. "
    "זו הערכה - הסכום הקובע מופיע באזור האישי באתר ההכוונה.",
    "בגיליון 'שימושים בפיקדון' מתכננים על מה הפיקדון יוצא, ורושמים כל משיכה.",
    "בגיליון 'שנה ראשונה' ממלאים הכנסות והוצאות ל-12 החודשים הראשונים ורואים את היתרה "
    "בכל חודש.",
    "בגיליון 'נתונים רשמיים' נמצאים התעריפים עם תאריך העדכון וקישור למקור. " + CHECK_LINE + ".",
]
LITE_STEPS = [
    "בגיליון 'הנתונים שלי' מקלידים תאריך שחרור, סוג שירות, חודשי שירות ומגדר.",
    "הקובץ מעריך את המענק ואת הפיקדון לפי התעריפים שבגיליון 'נתונים רשמיים'.",
    "באותו גיליון רואים ממתי הפיקדון זמין ועד מתי אפשר להשתמש בו.",
    "זו הערכה בלבד - הסכום הקובע מופיע באזור האישי באתר ההכוונה.",
    "בגיליון 'נתונים רשמיים' נמצאים התעריפים עם תאריך העדכון וקישור למקור. " + CHECK_LINE + ".",
]
LITE_ADDS = ("בגרסה המלאה: מעקב שימושים בפיקדון לפי 6 המטרות, תקציב ל-12 החודשים הראשונים "
             "עם גרף יתרה, ויעדים.")


def build(variant="full", brand=None, sample=False, preview=False):
    lite = variant == "lite"
    kit = Kit("soldier", brand, sample, preview)
    data = _sample() if sample else _example()
    wb = kit.workbook(kit.name)
    if lite:
        kit.start_sheet(wb, "הערכת מענק ופיקדון לחיילים משוחררים - גרסה חינמית", LITE_STEPS,
                        LITE_ADDS)
        _mine(kit, wb, data)
        _facts(kit, wb)
        return wb
    kit.start_sheet(wb, kit.name, STEPS)
    _mine(kit, wb, data)
    _uses(kit, wb, data)
    _first_year(kit, wb, data)
    _goals(kit, wb, data)
    _facts(kit, wb)
    return wb
