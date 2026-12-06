"""Workbooks the tests check: every sold variant, the sample copies, and known-answer cases.

Known-answer cases put hand-picked inputs into a freshly built workbook. Everything is
recalculated in ONE headless LibreOffice run and loaded with the computed values.
"""
import datetime
import functools
import os
import tempfile

from openpyxl import load_workbook

from hebprod import budget, office, soldier, wedding

TODAY = datetime.date.today()
MODULES = {"budget": budget, "wedding": wedding, "soldier": soldier}
SOLD = [(name, variant) for name in MODULES for variant in ("full", "lite")]


def day(offset):
    return TODAY + datetime.timedelta(days=offset)


def put(ws, row, column, values):
    for i, value in enumerate(values):
        ws.cell(row, column + i).value = value


# ---- known-answer inputs -----------------------------------------------------------
LOG = [("סופר ומזון", 312), ("סופר ומזון", 188.5), ("דלק", 240), ("חיסכון", 1000),
       ("ארנונה", 420), ("סופר ומזון", 99.5), ("סעיף שלא קיים", 50)]
DEBTS = [(10000, 0.12, 500), (5000, 0.24, 90), (12000, 0, 1000)]
# The same three debts with the rate typed as whole percents (what Google Sheets stores when
# a buyer types 12 into a percent cell), plus a mix of both ways of typing.
DEBTS_WHOLE = [(10000, 12, 500), (5000, 24, 90), (12000, 0, 1000), (3000, 0.07, 100),
               (3000, 8.5, 100)]
# Rates of 1% or less typed with the sign (1% is 0.01), and the same 1% typed without it:
# a plain 1 is read as 100%, which is why the debt sheet asks for the sign.
DEBTS_SMALL = [(10000, 0.01, 500), (10000, 0.005, 500), (10000, 1, 500)]
GOALS = [(12000, day(310), 2000), (5000, day(-40), 1000), (3000, day(200), 4000)]


def budget_known():
    wb = budget.build("full")
    january, february = wb["ינואר"], wb["פברואר"]
    put(january, budget.LOG_FIRST, budget.LOG_DATE, [None] * 5)  # drop the example row
    for i, (category, amount) in enumerate(LOG):
        put(february, budget.LOG_FIRST + i, budget.LOG_DATE,
            [datetime.date(2027, 2, 3 + i), category, amount, "אשראי"])
    names = [name for _, name in budget.CATEGORIES]
    february.cell(budget.M_CAT + names.index("סופר ומזון"), 3).value = 500
    put(february, budget.M_INC, 3, [9000, 9100])
    for i, debt in enumerate(DEBTS):
        put(wb[budget.D], budget.DEBT_FIRST + i, 1, [f"חוב {i + 1}", *debt])
    for i, goal in enumerate(GOALS):
        put(wb[budget.G], budget.GOAL_FIRST + i, 1, [f"יעד {i + 1}", *goal])
    return wb


def budget_whole_percent():
    wb = budget.build("full")
    for i, debt in enumerate(DEBTS_WHOLE):
        put(wb[budget.D], budget.DEBT_FIRST + i, 1, [f"חוב {i + 1}", *debt])
    return wb


def budget_small_rate():
    wb = budget.build("full")
    for i, debt in enumerate(DEBTS_SMALL):
        put(wb[budget.D], budget.DEBT_FIRST + i, 1, [f"חוב {i + 1}", *debt])
    return wb


def budget_fixed_plan():
    """A fixed monthly plan typed once in the settings; March types over one category."""
    wb = budget.build("full")
    names = [name for _, name in budget.CATEGORIES]
    settings = wb[budget.S]
    settings.cell(budget.S_CAT + names.index("דלק"), budget.S_FIXED).value = 200
    settings.cell(budget.S_INC + 2, budget.S_FIXED).value = 350
    wb["מרץ"].cell(budget.M_CAT + names.index("דלק"), 3).value = 300
    return wb


def budget_lite_known():
    wb = budget.build("lite")
    ws = wb[budget.LITE_MONTH]
    put(ws, budget.LOG_FIRST, budget.LOG_DATE, [day(0), "סופר ומזון", 300, "מזומן"])
    put(ws, budget.LOG_FIRST + 1, budget.LOG_DATE, [day(0), "שונות", 45, "ביט"])
    put(ws, budget.M_INC, 3, [8000, 8200])
    put(wb[budget.Y], budget.Y_LITE_FIRST, 2, [8200, 345])
    return wb


GUESTS = [("א", 2, "כן", 2, 500), ("ב", 4, "כן", 3, 1000), ("ג", 2, "לא", None, None),
          ("ד", 3, "אולי", None, None), ("ה", 1, None, None, None),
          ("ו", 2, "לא ענו", None, None)]
PAYMENTS = [(0, -10, 20000, True), (0, 10, 30000, False), (1, -5, 4000, False),
            (3, 40, 2000, False), (3, None, 700, False)]  # vendor index, due offset, sum, paid


def _wedding(invited_rows, percent, minimum, basis=None, plate=400, extras=(30, 20)):
    wb = wedding.build("full")
    s, guests = wb[wedding.S], wb[wedding.GU]
    put(guests, wedding.GU_FIRST, 1, [None] * 10)             # drop the example rows
    put(wb[wedding.P], wedding.P_FIRST, 1, [None] * 5)
    wb[wedding.P].cell(wedding.P_FIRST, 7).value = None
    s.cell(wedding.S_BUDGET, 2).value = 150000
    s.cell(wedding.S_PERCENT, 2).value = percent
    s.cell(wedding.S_MINIMUM, 2).value = minimum
    s.cell(wedding.S_PLATE, 2).value = plate
    if basis:
        s.cell(wedding.S_BASIS, 2).value = basis
    for i, extra in enumerate(extras):
        s.cell(wedding.S_EXTRA + i, 2).value = extra
    for i, (name, invited, answer, coming, gift) in enumerate(invited_rows):
        r = wedding.GU_FIRST + i
        put(guests, r, 1, [name, "חתן", "משפחה", invited, answer, coming, None, gift,
                           "ביט" if gift else None])
    return wb


def wedding_known():
    wb = _wedding(GUESTS, 0.8, 200)
    vendors, payments = wb[wedding.V], wb[wedding.P]
    put(vendors, wedding.V_FIRST + 1, 2, [14000, 13000])
    put(vendors, wedding.V_FIRST + 3, 2, [9000])
    for i, (vendor, offset, amount, paid) in enumerate(PAYMENTS):
        put(payments, wedding.P_FIRST + i, 1,
            [wedding.VENDORS[vendor], i + 1, day(offset) if offset is not None else None,
             amount, wedding.PAID_MARK if paid else None])
    return wb


def wedding_lite_known(percent=0.8):
    wb = wedding.build("lite")
    ws = wb[wedding.DB]
    for row, value in ((wedding.LT_INVITED, 300), (wedding.LT_PERCENT, percent),
                       (wedding.LT_MINIMUM, 200), (wedding.LT_PLATE, 400),
                       (wedding.LT_EXTRA, 50), (wedding.LT_BUDGET, 150000)):
        ws.cell(row, 2).value = value
    put(wb[wedding.V], wedding.V_FIRST, 5, [20000])       # venue: paid
    put(wb[wedding.V], wedding.V_FIRST + 1, 2, [14000, 13000])
    put(wb[wedding.V], wedding.V_FIRST + 1, 5, [4000])
    return wb


def _soldier(variant, date, kind, months, gender):
    wb = soldier.build(variant)
    ws = wb[soldier.M]
    for row, value in ((soldier.M_DATE, date), (soldier.M_TYPE, soldier.RATES[kind][0]),
                       (soldier.M_MONTHS, months), (soldier.M_GENDER, gender)):
        ws.cell(row, 2).value = value
    return wb


DISCHARGE = datetime.date(2026, 11, 1)


def soldier_known():
    wb = _soldier("full", DISCHARGE, 0, 32, "גבר")
    uses, year = wb[soldier.U], wb[soldier.Y]
    uses.cell(soldier.U_ACTUAL_BALANCE, 4).value = 30000
    put(uses, soldier.U_FIRST, 1, [day(30), soldier.PURPOSES[3], "רישיון", 6000, 5500])
    put(uses, soldier.U_FIRST + 1, 1, [day(200), soldier.PURPOSES[0], "שכר לימוד", 13000])
    year.cell(soldier.Y_OPENING, 2).value = 1000
    year.cell(soldier.Y_INCOME[0], 3).value = 22004          # the grant, in month 2
    put(year, soldier.Y_INCOME[0] + 1, 2, [5000] * 12)        # salary
    put(year, soldier.Y_FIXED[0], 2, [800] * 12)
    put(year, soldier.Y_VARIABLE[0], 2, [1000] * 12)
    year.cell(soldier.Y_SAVING, 4).value = 2000               # savings, in month 3
    return wb


CASES = {
    **{f"{name}-{variant}": (lambda m=MODULES[name], v=variant: m.build(v))
       for name, variant in SOLD},
    **{f"{name}-{variant}-sample": (lambda m=MODULES[name], v=variant: m.build(v, sample=True))
       for name, variant in SOLD},
    "budget-known": budget_known,
    "budget-whole-percent": budget_whole_percent,
    "budget-small-rate": budget_small_rate,
    "budget-fixed-plan": budget_fixed_plan,
    "budget-lite-known": budget_lite_known,
    "wedding-known": wedding_known,
    "wedding-lite-known": wedding_lite_known,
    "wedding-lite-whole-percent": lambda: wedding_lite_known(80),
    "plates-1": lambda: _wedding([("א", 300, None, None, None)], 0.8, 200),
    "plates-2": lambda: _wedding([("א", 300, None, None, None)], 0.8, 250),
    "plates-3": lambda: _wedding([("א", 185, None, None, None)], 0.75, 100),
    "plates-3-whole-percent": lambda: _wedding([("א", 185, None, None, None)], 75, 100),
    "plates-rsvp": lambda: _wedding([("א", 300, "כן", 150, None)], 0.8, 120, wedding.BY_RSVP),
    # yes with a number, yes with no number (counts the 40 invited), yes with a typed zero
    "plates-rsvp-blank": lambda: _wedding(
        [("א", 300, "כן", 150, None), ("ב", 40, "כן", None, None), ("ג", 10, "כן", 0, None),
         ("ד", 25, "לא", None, None)], 0.8, 120, wedding.BY_RSVP),
    "soldier-known": soldier_known,
    "soldier-female": lambda: _soldier("full", DISCHARGE, 0, 30, "אישה"),
    "soldier-short": lambda: _soldier("lite", DISCHARGE, 2, 8, "גבר"),
    "soldier-rear": lambda: _soldier("lite", DISCHARGE, 2, 24, "גבר"),
}


@functools.lru_cache(maxsize=None)
def built():
    """{case name: path of the xlsx as written by the builder} (no LibreOffice)."""
    folder = tempfile.mkdtemp(prefix="hebprod-tests-")
    paths = {}
    for name, make in CASES.items():
        paths[name] = os.path.join(folder, name + ".xlsx")
        make().save(paths[name])
    return paths


@functools.lru_cache(maxsize=None)
def _recalculated():
    paths = built()
    out = office.recalc(paths.values(), os.path.join(os.path.dirname(next(iter(paths.values()))),
                                                     "recalc"))
    return dict(zip(paths, out))


@functools.lru_cache(maxsize=None)
def values(name):
    """The case's workbook with the values LibreOffice computed."""
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # openpyxl: unsupported data-bar extension
        return load_workbook(_recalculated()[name], data_only=True)


def recalculated_path(name):
    return _recalculated()[name]
