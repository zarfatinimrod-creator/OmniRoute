"""Product 2: wedding budget, guest list, vendors and payment schedule."""
import datetime
import random

from . import config as c
from .kit import Kit, as_rate, chart_ref, percent_how, ref

S, GU, V, P, DB, L = "הגדרות", "מוזמנים", "ספקים", "תשלומים", "לוח בקרה", "רשימות"
VENDORS = ["אולם וקייטרינג", "צילום (סטילס ווידאו)", "מגנטים", "DJ / להקה", "איפור ושיער",
           "שמלת כלה", "חליפת חתן", "רב וחופה (רבנות)", "טבעות", "הזמנות", "עיצוב ופרחים",
           "הסעות", "אלכוהול / בר", "ריקודים ותוספות", "אחר"]
LITE_VENDORS = ["אולם וקייטרינג", "צילום (סטילס ווידאו)", "DJ / להקה", "איפור ושיער",
                "שמלת כלה וחליפת חתן", "רב וחופה (רבנות)", "עיצוב ופרחים", "אחר"]
EXTRAS = ["בר / אלכוהול", "עיצוב שולחן ומפיות", "בר מתוקים / קינוחים"]
SIDES = ["חתן", "כלה", "משותף"]
CIRCLES = ["משפחה", "חברים", "עבודה", "צבא", "לימודים", "שכנים", "אחר"]
RSVP = ["כן", "לא", "אולי", "לא ענו"]
GIFT_METHODS = ["צ'ק", "מזומן", "ביט", "פייבוקס", "העברה"]
BY_PERCENT, BY_RSVP = "אחוז הגעה צפוי", "אישורי הגעה בפועל"
PAID_MARK = "V"
VENUE_NOTE = "בלי מחיר - מחושב לפי מנות × עלות לאורח."


def confirmed(answers, arriving, invited):
    """People who said yes. A yes with no number of arrivals counts everyone invited on
    that row, so a buyer who only marks the RSVP is not counted as zero plates."""
    return (f'SUMIFS({arriving},{answers},"{RSVP[0]}")'
            f'+SUMIFS({invited},{answers},"{RSVP[0]}",{arriving},"")')

# ---- layout (tests read these) ---------------------------------------------------
S_DATE, S_BUDGET, S_INVITED, S_PERCENT, S_BASIS, S_MINIMUM, S_PLATE = 4, 6, 7, 8, 9, 10, 11
S_EXTRA, S_EXTRA_COUNT = 14, 6
S_EXTRA_TOTAL, S_PER_GUEST = S_EXTRA + S_EXTRA_COUNT, S_EXTRA + S_EXTRA_COUNT + 1
GU_FIRST, GU_LAST = 6, 605
V_FIRST, V_ROWS = 5, 20
P_FIRST, P_LAST = 6, 205
DB_INVITED, DB_CONFIRMED, DB_EXPECTED, DB_MINIMUM, DB_PLATES, DB_PER_GUEST, DB_VENUE = range(4, 11)
DB_BUDGET, DB_COST, DB_DIFF, DB_PAID, DB_LEFT, DB_NEXT30, DB_LATE = range(13, 20)
DB_GIFTS, DB_GIFT_COUNT, DB_AFTER = 22, 23, 24
# lite: the plate calculator lives on the dashboard
LT_INVITED, LT_PERCENT, LT_MINIMUM, LT_PLATE, LT_EXTRA = 4, 5, 6, 7, 8
LT_EXPECTED, LT_PLATES, LT_PER_GUEST, LT_VENUE = 9, 10, 11, 12
LT_BUDGET, LT_COST, LT_DIFF, LT_PAID, LT_LEFT = 15, 16, 17, 18, 19


def vendor_total_row(lite=False):
    return V_FIRST + (len(LITE_VENDORS) if lite else V_ROWS)


# ---- sheets ----------------------------------------------------------------------
def _settings(kit, wb, data):
    ws = kit.sheet(wb, S, [40, 18, 62], tab="E0A526", view_rows=24)
    kit.title(ws, "הגדרות החתונה", 3)
    kit.hint(ws, "ממלאים פעם אחת. לוח הבקרה והספקים מתעדכנים לבד.", 3)
    s = data["settings"]
    guests = ref(GU, f"$D${GU_FIRST}:$D${GU_LAST}")
    rows = [
        (S_DATE, "תאריך החתונה", ("inp", s.get("date"), c.DATE), None),
        (5, "ימים עד החתונה", ("calc", '=IF(B4="","",MAX(0,B4-TODAY()))', c.COUNT), None),
        (S_BUDGET, "תקציב כולל", ("inp", s.get("budget"), c.MONEY), None),
        (S_INVITED, "מספר המוזמנים", ("calc", f"=SUM({guests})", c.COUNT),
         "מחושב לבד מהגיליון 'מוזמנים'."),
        (S_PERCENT, "אחוז הגעה צפוי", ("inp", s.get("percent"), c.PCT),
         f"ההערכה שלכם, למשל לפי מה שהאולם אומר. אנחנו לא קובעים מספר. {percent_how(80)}"),
        (S_BASIS, "חישוב המנות לפי", ("inp", s.get("basis", BY_PERCENT), None),
         "בהתחלה לפי אחוז צפוי. כשהאישורים מגיעים אפשר לעבור לאישורי הגעה בפועל."),
        (S_MINIMUM, "מינימום מנות בחוזה עם האולם", ("inp", s.get("minimum"), c.COUNT),
         "משלמים על המינימום גם אם מגיעים פחות אורחים."),
        (S_PLATE, "מחיר למנה", ("inp", s.get("plate"), c.MONEY), None),
    ]
    for row, text, (kind, value, fmt), note in rows:
        kit.label(ws, row, 1, text, bold=True)
        (kit.inp if kind == "inp" else kit.calc)(ws, row, 2, value, fmt)
        if note:
            kit.label(ws, row, 3, note, muted=True)
    kit.percent_input(ws, f"B{S_PERCENT}", example=80)
    kit.dropdown(ws, f"B{S_BASIS}", ref(L, "$E$4:$E$5"))
    kit.head(ws, S_EXTRA - 1, ["תוספות לכל אורח (מעבר למנה)", "₪ לאורח"], height=24)
    extras = s.get("extras", [(name, None) for name in EXTRAS])
    for i in range(S_EXTRA_COUNT):
        name, amount = extras[i] if i < len(extras) else (None, None)
        kit.inp(ws, S_EXTRA + i, 1, name, text=True)
        kit.inp(ws, S_EXTRA + i, 2, amount, c.MONEY)
    last = S_EXTRA_TOTAL - 1
    kit.label(ws, S_EXTRA_TOTAL, 1, 'סה"כ תוספות לאורח', bold=True, tint=True)
    kit.calc(ws, S_EXTRA_TOTAL, 2, f"=SUM(B{S_EXTRA}:B{last})", c.MONEY, bold=True, tint=True)
    kit.label(ws, S_PER_GUEST, 1, "עלות לאורח (מנה + תוספות)", bold=True, tint=True)
    kit.calc(ws, S_PER_GUEST, 2, f"=B{S_PLATE}+B{S_EXTRA_TOTAL}", c.MONEY, bold=True, tint=True)


def _guests(kit, wb, data):
    ws = kit.sheet(wb, GU, [26, 10, 12, 10, 12, 10, 9, 13, 12, 10], view_rows=34)
    kit.title(ws, "רשימת מוזמנים", 10)
    kit.hint(ws, "שורה לכל הזמנה (משפחה, זוג או אדם). 'כן' בלי מספר ב'כמה מגיעים' נספר ככל "
                 "מי שהוזמן בשורה. אחרי האירוע רושמים כאן גם את המתנה ומסמנים V כשנשלחה "
                 "תודה.", 10)
    rng = lambda letter: f"{letter}{GU_FIRST}:{letter}{GU_LAST}"  # noqa: E731
    kit.label(ws, 3, 1, 'סה"כ', bold=True, span=3, tint=True)
    kit.calc(ws, 3, 4, f"=SUM({rng('D')})", c.COUNT, bold=True, tint=True)
    kit.label(ws, 3, 5, "מגיעים:", bold=True, tint=True)
    kit.calc(ws, 3, 6, "=" + confirmed(rng("E"), rng("F"), rng("D")), c.COUNT, bold=True,
             tint=True)
    kit.label(ws, 3, 7, "מתנות:", bold=True, tint=True)
    kit.calc(ws, 3, 8, f"=SUM({rng('H')})", c.MONEY, bold=True, tint=True)
    kit.label(ws, 3, 9, None, span=2, tint=True)
    kit.head(ws, 5, ["שם", "צד", "קבוצה", "כמה הוזמנו", "אישור הגעה", "כמה מגיעים", "שולחן",
                     "מתנה", "איך התקבלה", "תודה נשלחה"], height=36)
    guests = data["guests"]
    for i, r in enumerate(range(GU_FIRST, GU_LAST + 1)):
        g = guests[i] if i < len(guests) else (None,) * 10
        kit.inp(ws, r, 1, g[0], text=True)
        for column in (2, 3, 5, 9, 10):
            kit.inp(ws, r, column, g[column - 1])
        for column in (4, 6, 7):
            kit.inp(ws, r, column, g[column - 1], c.COUNT)
        kit.inp(ws, r, 8, g[7], c.MONEY)
    for letter, source in (("B", "$A$4:$A$6"), ("C", "$B$4:$B$11"), ("E", "$C$4:$C$7"),
                           ("I", "$D$4:$D$9"), ("J", "$F$4:$F$4")):
        kit.dropdown(ws, rng(letter), ref(L, source))
    kit.color_if(ws, rng("E"), f'$E{GU_FIRST}="כן"', good=True)
    kit.color_if(ws, rng("E"), f'$E{GU_FIRST}="לא"')
    ws.auto_filter.ref = f"A{GU_FIRST - 1}:J{GU_LAST}"  # filter and sort by side, table, RSVP
    ws.freeze_panes = f"B{GU_FIRST}"


def _vendors(kit, wb, data, lite=False):
    names = LITE_VENDORS if lite else VENDORS
    count = len(names) if lite else V_ROWS
    first, last, total = V_FIRST, V_FIRST + count - 1, vendor_total_row(lite)
    ws = kit.sheet(wb, V, [28, 14, 14, 14, 14, 14, 26, 42], view_rows=28)
    kit.title(ws, "ספקים", 8)
    paid_note = "כמה שולם מקלידים ידנית." if lite else \
        "העמודה 'שולם' מתעדכנת לבד מהגיליון 'תשלומים'."
    kit.hint(ws, "לכל ספק: הצעת המחיר, ואחרי שסוגרים - המחיר שנסגר. " + paid_note, 8)
    kit.head(ws, first - 1, ["ספק", "הצעת מחיר", "מחיר שנסגר", "בתקציב", "שולם",
                             "נותר לתשלום", "איש קשר וטלפון", "הערות"])
    venue = ref(DB, f"$B${LT_VENUE if lite else DB_VENUE}")
    pay_amount = ref(P, f"$D${P_FIRST}:$D${P_LAST}")
    pay_vendor = ref(P, f"$A${P_FIRST}:$A${P_LAST}")
    pay_mark = ref(P, f"$E${P_FIRST}:$E${P_LAST}")
    rows = data["vendors"]
    for i, r in enumerate(range(first, last + 1)):
        v = rows[i] if i < len(rows) else (names[i] if i < len(names) else None,) + (None,) * 5
        kit.inp(ws, r, 1, v[0], text=True)
        kit.inp(ws, r, 2, v[1], c.MONEY)
        kit.inp(ws, r, 3, v[2], c.MONEY)
        fallback = venue if i == 0 else "0"  # the venue row falls back to plates x cost per guest
        kit.calc(ws, r, 4, f'=IF(A{r}="",0,IF(C{r}<>"",C{r},IF(B{r}<>"",B{r},{fallback})))',
                 c.MONEY)
        if lite:
            kit.inp(ws, r, 5, v[3], c.MONEY)
        else:
            kit.calc(ws, r, 5, f'=IF(A{r}="",0,SUMIFS({pay_amount},{pay_vendor},A{r},'
                               f'{pay_mark},"{PAID_MARK}"))', c.MONEY)
        kit.calc(ws, r, 6, f"=D{r}-E{r}", c.MONEY)
        kit.inp(ws, r, 7, v[4], text=True)
        kit.inp(ws, r, 8, v[5] or (VENUE_NOTE if i == 0 else None), text=True)
    kit.label(ws, total, 1, 'סה"כ', bold=True, tint=True)
    for column in range(2, 9):
        if column in (4, 5, 6):
            letter = "DEF"[column - 4]
            kit.calc(ws, total, column, f"=SUM({letter}{first}:{letter}{last})", c.MONEY,
                     bold=True, tint=True)
        else:
            kit.label(ws, total, column, None, tint=True)
    kit.red_if_negative(ws, f"F{first}:F{total}")
    ws.freeze_panes = f"B{first}"
    return ws


def _payments(kit, wb, data):
    ws = kit.sheet(wb, P, [28, 9, 14, 14, 9, 13, 36], view_rows=30)
    kit.title(ws, "לוח תשלומים", 7)
    kit.hint(ws, "שורה לכל תשלום: מקדמה, תשלום שני, יתרה ביום האירוע. מסמנים V כששולם.", 7)
    amount, due, mark = (f"${x}${P_FIRST}:${x}${P_LAST}" for x in "DCE")
    kit.label(ws, 3, 1, "לתשלום ב-30 הימים הקרובים", bold=True, span=3, tint=True)
    kit.calc(ws, 3, 4, f'=SUMIFS({amount},{due},">="&TODAY(),{due},"<="&TODAY()+30,'
                       f'{mark},"<>{PAID_MARK}")', c.MONEY, bold=True, tint=True)
    kit.label(ws, 4, 1, "תשלומים באיחור", bold=True, span=3, tint=True)
    kit.calc(ws, 4, 4, f'=SUMIFS({amount},{due},"<"&TODAY(),{mark},"<>{PAID_MARK}")', c.MONEY,
             bold=True, tint=True)
    kit.color_if(ws, "D4", "$D$4>0")
    kit.head(ws, 5, ["ספק", "תשלום מס'", "תאריך לתשלום", "סכום", "שולם", "מצב", "הערה"])
    rows = data["payments"]
    for i, r in enumerate(range(P_FIRST, P_LAST + 1)):
        p = rows[i] if i < len(rows) else (None,) * 6
        kit.inp(ws, r, 1, p[0], text=True)
        kit.inp(ws, r, 2, p[1], c.COUNT)
        kit.inp(ws, r, 3, p[2], c.DATE)
        kit.inp(ws, r, 4, p[3], c.MONEY)
        kit.inp(ws, r, 5, p[4])
        kit.calc(ws, r, 6, f'=IF(OR(A{r}="",D{r}=""),"",IF(E{r}="{PAID_MARK}","שולם",'
                           f'IF(C{r}="","ללא תאריך",IF(C{r}<TODAY(),"באיחור","בזמן"))))')
        kit.inp(ws, r, 7, p[5], text=True)
    kit.dropdown(ws, f"A{P_FIRST}:A{P_LAST}", ref(V, f"$A${V_FIRST}:$A${V_FIRST + V_ROWS - 1}"))
    kit.dropdown(ws, f"E{P_FIRST}:E{P_LAST}", ref(L, "$F$4:$F$4"))
    kit.color_if(ws, f"F{P_FIRST}:F{P_LAST}", f'$F{P_FIRST}="באיחור"')
    kit.color_if(ws, f"F{P_FIRST}:F{P_LAST}", f'$F{P_FIRST}="שולם"', good=True)
    ws.auto_filter.ref = f"A{P_FIRST - 1}:G{P_LAST}"
    ws.freeze_panes = f"B{P_FIRST}"


def _rows(kit, ws, rows):
    for row, text, formula, fmt in rows:
        kit.label(ws, row, 1, text, bold=True)
        kit.calc(ws, row, 2, formula, fmt, bold=True)


def _dashboard(kit, wb):
    ws = kit.sheet(wb, DB, [38, 16, 3, 24, 14, 3] + [11] * 8, view_rows=27)
    kit.title(ws, "לוח בקרה", 14)
    total = vendor_total_row()
    guest = lambda letter: ref(GU, f"${letter}${GU_FIRST}:${letter}${GU_LAST}")  # noqa: E731
    setting = lambda row: ref(S, f"$B${row}")  # noqa: E731
    kit.band(ws, 3, "אורחים ומנות", 2)
    _rows(kit, ws, [
        (DB_INVITED, "מוזמנים", f"={setting(S_INVITED)}", c.COUNT),
        (DB_CONFIRMED, "אישרו הגעה", "=" + confirmed(guest("E"), guest("F"), guest("D")),
         c.COUNT),
        (DB_EXPECTED, "צפי מגיעים", f'=IF({setting(S_BASIS)}="{BY_RSVP}",B{DB_CONFIRMED},'
                                    f"ROUND(B{DB_INVITED}*{as_rate(setting(S_PERCENT))},0))",
         c.COUNT),
        (DB_MINIMUM, "מינימום מנות בחוזה", f"={setting(S_MINIMUM)}", c.COUNT),
        (DB_PLATES, "מנות לתשלום", f"=MAX(B{DB_MINIMUM},B{DB_EXPECTED})", c.COUNT),
        (DB_PER_GUEST, "עלות לאורח (מנה + תוספות)", f"={setting(S_PER_GUEST)}", c.MONEY),
        (DB_VENUE, "עלות האולם לפי החישוב", f"=B{DB_PLATES}*B{DB_PER_GUEST}", c.MONEY),
    ])
    kit.band(ws, 12, "תקציב ותשלומים", 2)
    _rows(kit, ws, [
        (DB_BUDGET, "תקציב כולל", f"={setting(S_BUDGET)}", c.MONEY),
        (DB_COST, 'סה"כ עלויות (כל הספקים)', f"={ref(V, f'$D${total}')}", c.MONEY),
        (DB_DIFF, "נשאר מהתקציב", f"=B{DB_BUDGET}-B{DB_COST}", c.MONEY),
        (DB_PAID, "שולם עד היום", f"={ref(V, f'$E${total}')}", c.MONEY),
        (DB_LEFT, "נותר לתשלום", f"=B{DB_COST}-B{DB_PAID}", c.MONEY),
        (DB_NEXT30, "לתשלום ב-30 הימים הקרובים", f"={ref(P, '$D$3')}", c.MONEY),
        (DB_LATE, "תשלומים באיחור", f"={ref(P, '$D$4')}", c.MONEY),
    ])
    kit.red_if_negative(ws, f"B{DB_DIFF}")
    kit.color_if(ws, f"B{DB_LATE}", f"$B${DB_LATE}>0")
    kit.band(ws, 21, "מתנות", 2)
    _rows(kit, ws, [
        (DB_GIFTS, 'סה"כ מתנות שנרשמו', f'=SUM({guest("H")})', c.MONEY),
        (DB_GIFT_COUNT, "מספר מתנות שנרשמו", f'=COUNTIF({guest("H")},">0")', c.COUNT),
        (DB_AFTER, "יתרה אחרי האירוע (מתנות פחות עלויות)", f"=B{DB_GIFTS}-B{DB_COST}", c.MONEY),
    ])
    kit.hint(ws, "המספר האחרון הוא חשבון של מה שהקלדתם, לא תחזית.", 2, row=25, height=20)
    # RSVP table (feeds the pie)
    kit.head(ws, 3, ["מוזמנים לפי תשובה", "אנשים"], column=4, height=None)
    for i, status in enumerate(RSVP[:3]):
        kit.label(ws, 4 + i, 4, status)
        kit.calc(ws, 4 + i, 5, f'=SUMIF({guest("E")},"{status}",{guest("D")})', c.COUNT)
    kit.label(ws, 7, 4, RSVP[3])
    kit.calc(ws, 7, 5, f"=B{DB_INVITED}-SUM(E4:E6)", c.COUNT)
    kit.pie_chart(ws, "D9", "אישורי הגעה", chart_ref(ws, 4, 4, max_row=7),
                  chart_ref(ws, 5, 3, max_row=7), 4, width=7.6, height=6.6)
    vendors = wb[V]
    kit.bar_chart(ws, "G3", "התקציב לפי ספק", chart_ref(vendors, 1, V_FIRST, max_row=total - 1),
                  chart_ref(vendors, 4, V_FIRST - 1, max_row=total - 1), width=16, height=9.6)


def _dashboard_lite(kit, wb, data):
    ws = kit.sheet(wb, DB, [38, 16, 3] + [11] * 8, view_rows=24)
    kit.title(ws, "לוח בקרה ומחשבון מנות", 11)
    s = data["settings"]
    total = vendor_total_row(lite=True)
    kit.band(ws, 3, "מחשבון מנות", 2)
    inputs = [(LT_INVITED, "מספר המוזמנים", s.get("invited"), c.COUNT),
              (LT_PERCENT, "אחוז הגעה צפוי (ההערכה שלכם)", s.get("percent"), c.PCT),
              (LT_MINIMUM, "מינימום מנות בחוזה עם האולם", s.get("minimum"), c.COUNT),
              (LT_PLATE, "מחיר למנה", s.get("plate"), c.MONEY),
              (LT_EXTRA, "תוספות לכל אורח (בר, עיצוב...)", s.get("extra"), c.MONEY)]
    for row, text, value, fmt in inputs:
        kit.label(ws, row, 1, text, bold=True)
        kit.inp(ws, row, 2, value, fmt)
    kit.percent_input(ws, f"B{LT_PERCENT}", example=80)
    _rows(kit, ws, [
        (LT_EXPECTED, "צפי מגיעים", f"=ROUND(B{LT_INVITED}*{as_rate(f'B{LT_PERCENT}')},0)",
         c.COUNT),
        (LT_PLATES, "מנות לתשלום", f"=MAX(B{LT_MINIMUM},B{LT_EXPECTED})", c.COUNT),
        (LT_PER_GUEST, "עלות לאורח (מנה + תוספות)", f"=B{LT_PLATE}+B{LT_EXTRA}", c.MONEY),
        (LT_VENUE, "עלות האולם לפי החישוב", f"=B{LT_PLATES}*B{LT_PER_GUEST}", c.MONEY),
    ])
    kit.band(ws, 14, "תקציב ותשלומים", 2)
    kit.label(ws, LT_BUDGET, 1, "תקציב כולל", bold=True)
    kit.inp(ws, LT_BUDGET, 2, s.get("budget"), c.MONEY)
    _rows(kit, ws, [
        (LT_COST, 'סה"כ עלויות (כל הספקים)', f"={ref(V, f'$D${total}')}", c.MONEY),
        (LT_DIFF, "נשאר מהתקציב", f"=B{LT_BUDGET}-B{LT_COST}", c.MONEY),
        (LT_PAID, "שולם עד היום", f"={ref(V, f'$E${total}')}", c.MONEY),
        (LT_LEFT, "נותר לתשלום", f"=B{LT_COST}-B{LT_PAID}", c.MONEY),
    ])
    kit.red_if_negative(ws, f"B{LT_DIFF}")
    vendors = wb[V]
    kit.bar_chart(ws, "D3", "התקציב לפי ספק", chart_ref(vendors, 1, V_FIRST, max_row=total - 1),
                  chart_ref(vendors, 4, V_FIRST - 1, max_row=total - 1), width=16, height=9.2)


def _lists(kit, wb):
    ws = kit.sheet(wb, L, [12, 14, 14, 16, 24, 12], tab=c.MUTED, view_rows=14)
    kit.title(ws, "רשימות", 6)
    kit.hint(ws, "מכאן נלקחות הרשימות הנפתחות. בעמודות הצהובות אפשר לשנות ולהוסיף. "
                 "העמודות האפורות משמשות את הנוסחאות - לא משנים אותן.", 6, height=36)
    kit.head(ws, 3, ["צד", "קבוצה", "אישור הגעה", "איך התקבלה המתנה", "חישוב המנות לפי",
                     "סימון"], height=36)
    editable = {1: (SIDES, 3), 2: (CIRCLES, 8), 4: (GIFT_METHODS, 6)}
    fixed = {3: RSVP, 5: [BY_PERCENT, BY_RSVP], 6: [PAID_MARK]}
    for column, (values, slots) in editable.items():
        for i in range(slots):
            kit.inp(ws, 4 + i, column, values[i] if i < len(values) else None)
    for column, values in fixed.items():
        for i, value in enumerate(values):
            kit.calc(ws, 4 + i, column, value)


# ---- data ------------------------------------------------------------------------
def _example(lite):
    return {
        "settings": {},
        "guests": [(c.EXAMPLE_TAG, "משותף", "משפחה", 2, "כן", 2, 1, 600, "צ'ק", None)],
        "vendors": [],
        "payments": [(VENDORS[0], 1, datetime.date(2027, 3, 1), 5000, None, c.EXAMPLE_TAG)],
    }


def _sample(lite):
    """A couple five days after the wedding: most is paid, gifts are being logged."""
    rnd = random.Random(11)
    first = ["דנה", "יוסי", "מיכל", "אבי", "רותי", "עומר", "נועה", "איתי", "שירה", "גיל", "תמר",
             "רון", "הילה", "אלון", "ליאת", "ניר", "יעל", "עידו", "מאיה", "אורי"]
    last = ["כהן", "לוי", "מזרחי", "פרץ", "ביטון", "אברהם", "פרידמן", "דהן", "אזולאי", "שפירא"]
    guests = []
    for i in range(96):
        people = rnd.choice([1, 2, 2, 2, 3, 4, 5])
        name = ("משפחת " + rnd.choice(last)) if people > 2 \
            else f"{rnd.choice(first)} {rnd.choice(last)}"
        answer = rnd.choice(["כן"] * 16 + ["לא"] * 3 + ["לא ענו"])
        coming = max(1, people - rnd.choice([0, 0, 0, 1])) if answer == "כן" else None
        gift = coming * rnd.choice([350, 400, 450, 500, 600]) if coming and i < 80 else None
        guests.append((name, rnd.choice(SIDES[:2] * 3 + SIDES[2:]), rnd.choice(CIRCLES[:4]),
                       people, answer, coming, (i // 5 + 1) if coming else None, gift,
                       rnd.choice(GIFT_METHODS) if gift else None,
                       PAID_MARK if gift and i < 30 else None))
    quotes = [None, 14500, 3200, 9000, 4200, 8500, 3500, 1800, 5200, 1300, 9500, 3800, 6000,
              2500, 2000]
    closed = [None, 13000, 2900, 8500, 4000, 7900, 3200, 1800, 4800, 1250, 9000, 3600, 5500,
              2200, 1400]
    vendors = [(name, quotes[i], closed[i], None, "שם וטלפון" if i < 4 else None, None)
               for i, name in enumerate(VENDORS)]
    today = datetime.date.today()
    day = lambda offset: today + datetime.timedelta(days=offset)  # noqa: E731
    payments = [
        (VENDORS[0], 1, day(-150), 20000, PAID_MARK, "מקדמה בחתימה"),
        (VENDORS[0], 2, day(-35), 30000, PAID_MARK, None),
        (VENDORS[0], 3, day(2), 45000, None, "יתרה אחרי האירוע"),
        (VENDORS[1], 1, day(-120), 4000, PAID_MARK, "מקדמה"),
        (VENDORS[1], 2, day(-5), 7000, PAID_MARK, None),
        (VENDORS[1], 3, day(25), 2000, None, "עם קבלת האלבום"),
        (VENDORS[3], 1, day(-90), 2500, PAID_MARK, None),
        (VENDORS[3], 2, day(-5), 6000, PAID_MARK, None),
        (VENDORS[5], 1, day(-70), 3000, PAID_MARK, None),
        (VENDORS[5], 2, day(-12), 4900, PAID_MARK, "מדידה אחרונה"),
        (VENDORS[7], 1, day(-60), 1800, PAID_MARK, "פתיחת תיק ברבנות"),
        (VENDORS[8], 1, day(-40), 4800, PAID_MARK, None),
        (VENDORS[9], 1, day(-75), 1250, PAID_MARK, None),
        (VENDORS[10], 1, day(-3), 9000, None, "ממתין לחשבונית"),
        (VENDORS[11], 1, day(8), 3600, None, None),
    ]
    settings = {"date": day(-5), "budget": 190000, "percent": 0.8, "minimum": 180, "plate": 430,
                "basis": BY_RSVP, "extras": [(EXTRAS[0], 35), (EXTRAS[1], 12), (EXTRAS[2], 18)]}
    if lite:
        settings.update({"invited": 250, "extra": 65})
        return {"settings": settings, "vendors": [
            (LITE_VENDORS[0], None, None, 50000, None, None),
            (LITE_VENDORS[1], 14500, 13000, 11000, None, None),
            (LITE_VENDORS[2], 9000, 8500, 8500, None, None),
            (LITE_VENDORS[3], 4200, 4000, 4000, None, None),
            (LITE_VENDORS[4], 12000, 11100, 11100, None, None),
            (LITE_VENDORS[5], 1800, 1800, 1800, None, None),
            (LITE_VENDORS[6], 9500, 9000, None, None, None),
            (LITE_VENDORS[7], 4000, None, None, None, None)]}
    return {"settings": settings, "guests": guests, "vendors": vendors, "payments": payments}


# ---- entry point -------------------------------------------------------------------
STEPS = [
    "בגיליון 'הגדרות' מקלידים תאריך, תקציב כולל, מחיר למנה ומינימום המנות שבחוזה עם האולם.",
    "בגיליון 'מוזמנים' רושמים שורה לכל הזמנה: שם, צד, כמה הוזמנו. אישורי ההגעה מתעדכנים "
    "שם כשהם מגיעים.",
    "בגיליון 'ספקים' מקלידים הצעות מחיר, ואחרי שסוגרים - את המחיר שנסגר.",
    "בגיליון 'תשלומים' רושמים כל תשלום עם תאריך, ומסמנים V כששולם. תשלום שעבר תאריכו "
    "נצבע באדום.",
    "בגיליון 'לוח בקרה' רואים הכול במקום אחד: מנות, עלות לאורח, תקציב מול עלויות, "
    "תשלומים קרובים ומתנות.",
]
LITE_STEPS = [
    "בגיליון 'לוח בקרה' מקלידים כמה מוזמנים, איזה אחוז הגעה אתם מעריכים, ומה המינימום "
    "שבחוזה עם האולם.",
    "מקלידים מחיר למנה ותוספות לאורח. המחשבון מראה על כמה מנות תשלמו וכמה עולה האולם.",
    "מקלידים את התקציב הכולל שלכם.",
    "בגיליון 'ספקים' מקלידים הצעות מחיר, מחיר שנסגר וכמה כבר שולם.",
    "חוזרים ל'לוח בקרה' ורואים תקציב מול עלויות וגרף לפי ספק.",
]
LITE_ADDS = ("בגרסה המלאה: רשימת מוזמנים עם אישורי הגעה ושולחנות, יומן מתנות, 15 סעיפי "
             "ספקים ולוח תשלומים עם תאריכים.")


def build(variant="full", brand=None, sample=False, preview=False):
    lite = variant == "lite"
    kit = Kit("wedding", brand, sample, preview)
    data = _sample(lite) if sample else _example(lite)
    wb = kit.workbook(kit.name)
    if lite:
        kit.start_sheet(wb, "מחשבון תקציב חתונה - גרסה חינמית", LITE_STEPS, LITE_ADDS)
        _vendors(kit, wb, data, lite=True)
        _dashboard_lite(kit, wb, data)
        return wb
    kit.start_sheet(wb, kit.name, STEPS)
    _settings(kit, wb, data)
    _guests(kit, wb, data)
    _vendors(kit, wb, data)
    _payments(kit, wb, data)
    _dashboard(kit, wb)
    _lists(kit, wb)
    return wb
