"""Known-answer checks: LibreOffice recalculates each file headless, and the results are
compared with numbers worked out by hand or by plain Python here."""
import datetime
import unittest

from hebprod import budget, office, soldier, wedding
from tests import cases
from tests.cases import TODAY


def months_between(target):
    return max(0, (target.year - TODAY.year) * 12 + target.month - TODAY.month)


def add_months(date, months):
    index = date.month - 1 + months
    return date.replace(year=date.year + index // 12, month=index % 12 + 1)


def payoff_by_loop(balance, yearly_rate, payment):
    """Months until the balance reaches zero, and the interest paid on the way."""
    months, interest = 0, 0.0
    while balance > 0.005:
        charge = balance * yearly_rate / 12
        interest += charge
        balance = balance + charge - min(payment, balance + charge)
        months += 1
    return months, interest


@unittest.skipUnless(office.available(), "LibreOffice (soffice) is not installed")
class Recalculated(unittest.TestCase):
    def cell(self, case, sheet, ref):
        return cases.values(case)[sheet][ref].value

    def test_no_error_values_anywhere(self):
        for case in cases.CASES:
            with self.subTest(case):
                self.assertEqual(office.error_cells(cases.recalculated_path(case)), [])

    # ---- budget --------------------------------------------------------------------
    def test_budget_month_totals_equal_the_log(self):
        ws = cases.values("budget-known")["פברואר"]
        names = [name for _, name in budget.CATEGORIES]
        row = lambda name: budget.M_CAT + names.index(name)  # noqa: E731
        self.assertEqual(ws.cell(row("סופר ומזון"), 4).value, 600)       # 312 + 188.5 + 99.5
        self.assertEqual(ws.cell(row("דלק"), 4).value, 240)
        self.assertEqual(ws.cell(row("חיסכון"), 4).value, 1000)
        self.assertEqual(ws.cell(row("ארנונה"), 4).value, 420)
        self.assertEqual(ws.cell(row("סופר ומזון"), 5).value, -100)      # planned 500 - 600
        total = budget.cat_total_row()
        known = sum(amount for name, amount in cases.LOG if name in names)
        self.assertEqual(known, 2260)
        self.assertEqual(ws.cell(total, 4).value, 2260)
        self.assertEqual(ws["I3"].value, sum(amount for _, amount in cases.LOG))  # 2310
        self.assertEqual(ws["K3"].value, 50)                              # the unknown category
        self.assertEqual([ws.cell(5, col).value for col in (3, 4, 5)], [9000, 9100, 100])
        self.assertEqual([ws.cell(6, col).value for col in (3, 4, 5)], [500, 2260, -1760])
        self.assertEqual([ws.cell(7, col).value for col in (3, 4, 5)], [8500, 6840, -1660])
        self.assertEqual(ws["B2"].value.date(), datetime.date(2027, 2, 1))
        self.assertEqual(ws["D2"].value.date(), datetime.date(2027, 2, 28))

    def test_budget_month_names_follow_the_settings(self):
        ws = cases.values("budget-known")["יוני"]
        self.assertEqual(ws["A1"].value, "יוני 2027")
        self.assertEqual([ws.cell(budget.M_CAT + i, 2).value for i in range(31)],
                         [name for _, name in budget.CATEGORIES])
        self.assertEqual([ws.cell(budget.M_INC + i, 2).value for i in range(5)], budget.INCOME)

    def test_budget_year_sheet(self):
        ws = cases.values("budget-known")[budget.Y]
        self.assertEqual([ws.cell(4, col).value for col in (3, 4, 5, 15)], [0, 9100, 0, 9100])
        self.assertEqual([ws.cell(5, col).value for col in (3, 4, 5, 15)], [0, 2260, 0, 2260])
        self.assertEqual(ws.cell(6, 15).value, 6840)
        self.assertAlmostEqual(ws["C8"].value, 1000 / 9100)               # savings rate
        groups = {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(11, 22)}
        self.assertEqual(list(groups), budget.GROUPS)
        self.assertEqual(groups["מזון ובית"], 600)
        self.assertEqual(groups["רכב ותחבורה"], 240)
        self.assertEqual(groups["דיור"], 420)
        self.assertEqual(groups["חיסכון"], 1000)
        self.assertEqual(ws["B22"].value, 2260)
        inc, inc_total, exp, exp_total = budget.year_rows()
        self.assertEqual(ws.cell(inc, 15).value, 9100)
        self.assertEqual(ws.cell(inc, 16).value, 9000)                    # planned
        self.assertEqual(ws.cell(inc_total, 17).value, 100)
        self.assertEqual(ws.cell(exp_total, 15).value, 2260)
        self.assertEqual(ws.cell(exp_total, 16).value, 500)
        self.assertEqual(ws.cell(exp_total, 17).value, -1760)
        names = [name for _, name in budget.CATEGORIES]
        food = exp + names.index("סופר ומזון")
        self.assertEqual([ws.cell(food, col).value for col in (2, 3, 4, 15)],
                         ["סופר ומזון", 0, 600, 600])

    def test_budget_debts(self):
        ws = cases.values("budget-known")[budget.D]
        r = budget.DEBT_FIRST
        months, interest = payoff_by_loop(10000, 0.12, 500)
        self.assertEqual(months, 23)
        self.assertEqual(ws.cell(r, 5).value, 23)
        self.assertAlmostEqual(ws.cell(r, 7).value, interest, delta=5)    # about 1,213
        self.assertEqual(ws.cell(r, 6).value.date(), add_months(TODAY, 23))
        self.assertEqual(ws.cell(r + 1, 5).value, budget.NO_COVER)       # 90 < 5000*24%/12
        self.assertIn(ws.cell(r + 1, 6).value, ("", None))
        self.assertIn(ws.cell(r + 1, 7).value, ("", None))
        self.assertEqual(ws.cell(r + 2, 5).value, 12)                     # no interest
        self.assertEqual(ws.cell(r + 2, 7).value, 0)
        self.assertEqual([ws.cell(r + i, 8).value for i in range(3)], [2, 1, 3])  # by balance
        self.assertEqual([ws.cell(r + i, 9).value for i in range(3)], [2, 1, 3])  # by interest
        self.assertIn(ws.cell(r + 3, 5).value, ("", None))                # empty row stays empty
        total = budget.DEBT_FIRST + budget.DEBT_COUNT
        self.assertEqual(ws.cell(total, 2).value, 27000)
        self.assertEqual(ws.cell(total, 4).value, 1590)

    def test_a_rate_typed_as_12_or_as_12_percent_gives_the_same_debt_answers(self):
        fraction = cases.values("budget-known")[budget.D]
        whole = cases.values("budget-whole-percent")[budget.D]
        r = budget.DEBT_FIRST
        self.assertEqual(whole.cell(r, 3).value, 12)                      # as the buyer typed it
        self.assertEqual(whole.cell(r, 5).value, 23)                      # 12 = 12%: 23 months
        for i in range(3):                                                # months, interest
            for column in (5, 7):
                self.assertEqual(whole.cell(r + i, column).value,
                                 fraction.cell(r + i, column).value, (i, column))
        self.assertEqual(whole.cell(r + 1, 5).value, budget.NO_COVER)     # 24 = 24%
        for i, (balance, rate) in ((3, (3000, 0.07)), (4, (3000, 0.085))):
            months, interest = payoff_by_loop(balance, rate, 100)
            self.assertEqual(whole.cell(r + i, 5).value, months)
            self.assertAlmostEqual(whole.cell(r + i, 7).value, interest, delta=5)
        # highest rate first, fractions and whole percents ranked together: 24, 12, 8.5, 7, 0
        self.assertEqual([whole.cell(r + i, 9).value for i in range(5)], [2, 1, 5, 4, 3])

    def test_a_rate_of_1_percent_typed_with_the_sign_gives_the_expected_payoff(self):
        ws = cases.values("budget-small-rate")[budget.D]
        r = budget.DEBT_FIRST
        self.assertEqual(payoff_by_loop(10000, 0.01, 500)[0], 21)        # 0% would be 20
        for i, (balance, rate, payment) in enumerate(cases.DEBTS_SMALL[:2]):  # 1%, 0.5%
            months, interest = payoff_by_loop(balance, rate, payment)
            self.assertEqual(ws.cell(r + i, 5).value, months, rate)
            self.assertAlmostEqual(ws.cell(r + i, 7).value, interest, delta=5)
        self.assertEqual(ws.cell(r, 5).value, 21)                         # 1% = 0.01
        self.assertEqual(ws.cell(r, 6).value.date(), add_months(TODAY, 21))
        # a plain 1 is 100% (833 a month of interest on 10,000): hence "type it with the sign"
        self.assertEqual(ws.cell(r + 2, 5).value, budget.NO_COVER)

    def test_fixed_monthly_plan_fills_every_month_and_can_be_typed_over(self):
        wb = cases.values("budget-fixed-plan")
        names = [name for _, name in budget.CATEGORIES]
        fuel = budget.M_CAT + names.index("דלק")
        self.assertEqual(wb["ינואר"].cell(fuel, 3).value, 200)            # from the settings
        self.assertEqual(wb["דצמבר"].cell(fuel, 3).value, 200)
        self.assertEqual(wb["מרץ"].cell(fuel, 3).value, 300)              # typed over
        self.assertEqual(wb["ינואר"].cell(fuel + 1, 3).value, 0)          # nothing fixed
        self.assertEqual(wb["יוני"].cell(budget.M_INC + 2, 3).value, 350)
        self.assertEqual([wb["יוני"].cell(5, col).value for col in (3, 4, 5)], [350, 0, -350])
        self.assertEqual([wb["יוני"].cell(6, col).value for col in (3, 4, 5)], [200, 0, 200])
        year = wb[budget.Y]
        inc, inc_total, exp, exp_total = budget.year_rows()
        self.assertEqual(year.cell(exp + names.index("דלק"), 16).value, 2500)  # 11 x 200 + 300
        self.assertEqual(year.cell(exp_total, 16).value, 2500)
        self.assertEqual(year.cell(inc + 2, 16).value, 4200)              # 12 x 350
        self.assertEqual(year.cell(inc_total, 16).value, 4200)

    def test_more_debt_cases_against_the_loop(self):
        ws = cases.values("budget-full-sample")[budget.D]
        for i in range(3):
            r = budget.DEBT_FIRST + i
            balance, rate, payment = (ws.cell(r, col).value for col in (2, 3, 4))
            months, interest = payoff_by_loop(balance, rate, payment)
            self.assertEqual(ws.cell(r, 5).value, months)
            self.assertAlmostEqual(ws.cell(r, 7).value, interest, delta=interest * 0.01 + 2)

    def test_goals(self):
        for case, sheet, first in (("budget-known", budget.G, budget.GOAL_FIRST),):
            ws = cases.values(case)[sheet]
            left = months_between(cases.GOALS[0][1])
            self.assertEqual(ws.cell(first, 5).value, 10000)
            self.assertEqual(ws.cell(first, 6).value, left)
            self.assertAlmostEqual(ws.cell(first, 7).value, 10000 / max(1, left))
            self.assertAlmostEqual(ws.cell(first, 8).value, 2000 / 12000)
            # the target date has passed: everything that is left is needed now
            self.assertEqual(ws.cell(first + 1, 6).value, 0)
            self.assertEqual(ws.cell(first + 1, 7).value, 4000)
            # saved more than the target: nothing needed, never negative, capped at 100%
            self.assertEqual(ws.cell(first + 2, 5).value, 0)
            self.assertEqual(ws.cell(first + 2, 7).value, 0)
            self.assertEqual(ws.cell(first + 2, 8).value, 1)
            self.assertIn(ws.cell(first + 3, 7).value, ("", None))

    def test_budget_lite(self):
        ws = cases.values("budget-lite-known")[budget.LITE_MONTH]
        total = budget.cat_total_row(lite=True)
        self.assertEqual(ws.cell(total, 4).value, 345)
        self.assertEqual(ws.cell(budget.M_CAT + 3, 4).value, 300)         # סופר ומזון
        self.assertEqual([ws.cell(7, col).value for col in (3, 4)], [8000, 8200 - 345])
        year = cases.values("budget-lite-known")[budget.Y]
        self.assertEqual(year.cell(budget.Y_LITE_FIRST, 4).value, 7855)
        self.assertEqual(year.cell(budget.Y_LITE_FIRST + 12, 4).value, 7855)

    # ---- wedding -------------------------------------------------------------------
    def test_plates_are_the_larger_of_minimum_and_expected(self):
        expected = {"plates-1": (240, 240), "plates-2": (240, 250), "plates-3": (139, 139),
                    "plates-3-whole-percent": (139, 139),                 # 75 = 75%
                    "plates-rsvp": (150, 150),
                    "plates-rsvp-blank": (190, 190)}                      # 150 + 40 + 0
        for case, (coming, plates) in expected.items():
            ws = cases.values(case)[wedding.DB]
            self.assertEqual(ws.cell(wedding.DB_EXPECTED, 2).value, coming, case)
            self.assertEqual(ws.cell(wedding.DB_PLATES, 2).value, plates, case)
            self.assertEqual(ws.cell(wedding.DB_VENUE, 2).value, plates * 450, case)

    def test_a_yes_without_a_number_counts_everyone_invited_on_the_row(self):
        wb = cases.values("plates-rsvp-blank")
        self.assertEqual(wb[wedding.DB].cell(wedding.DB_CONFIRMED, 2).value, 190)
        self.assertEqual(wb[wedding.GU]["F3"].value, 190)
        self.assertEqual(wb[wedding.DB].cell(wedding.DB_INVITED, 2).value, 375)

    def test_wedding_dashboard(self):
        ws = cases.values("wedding-known")[wedding.DB]
        get = lambda row: ws.cell(row, 2).value  # noqa: E731
        self.assertEqual(get(wedding.DB_INVITED), 14)
        self.assertEqual(get(wedding.DB_CONFIRMED), 5)
        self.assertEqual(get(wedding.DB_EXPECTED), 11)                    # round(14 * 0.8)
        self.assertEqual(get(wedding.DB_PLATES), 200)
        self.assertEqual(get(wedding.DB_PER_GUEST), 450)                  # 400 + 30 + 20
        self.assertEqual(get(wedding.DB_VENUE), 90000)
        self.assertEqual(get(wedding.DB_BUDGET), 150000)
        self.assertEqual(get(wedding.DB_COST), 112000)                    # 90,000 + 13,000 + 9,000
        self.assertEqual(get(wedding.DB_DIFF), 38000)
        self.assertEqual(get(wedding.DB_PAID), 20000)
        self.assertEqual(get(wedding.DB_LEFT), 92000)
        self.assertEqual(get(wedding.DB_NEXT30), 30000)
        self.assertEqual(get(wedding.DB_LATE), 4000)
        self.assertEqual(get(wedding.DB_GIFTS), 1500)
        self.assertEqual(get(wedding.DB_GIFT_COUNT), 2)
        self.assertEqual(get(wedding.DB_AFTER), 1500 - 112000)
        self.assertEqual([ws.cell(r, 5).value for r in range(4, 8)], [6, 2, 3, 3])  # RSVP

    def test_wedding_vendors_and_payments(self):
        wb = cases.values("wedding-known")
        vendors, payments, settings = wb[wedding.V], wb[wedding.P], wb[wedding.S]
        first = wedding.V_FIRST
        self.assertEqual([vendors.cell(first, col).value for col in (4, 5, 6)],
                         [90000, 20000, 70000])                           # venue: no price typed
        self.assertEqual([vendors.cell(first + 1, col).value for col in (4, 5, 6)],
                         [13000, 0, 13000])                               # closed beats the quote
        self.assertEqual(vendors.cell(first + 3, 4).value, 9000)          # quote only
        self.assertEqual([payments.cell(wedding.P_FIRST + i, 6).value for i in range(6)],
                         ["שולם", "בזמן", "באיחור", "בזמן", "ללא תאריך", None])
        self.assertEqual(settings.cell(wedding.S_INVITED, 2).value, 14)
        self.assertEqual(settings.cell(wedding.S_PER_GUEST, 2).value, 450)
        guests = wb[wedding.GU]
        self.assertEqual([guests[ref].value for ref in ("D3", "F3", "H3")], [14, 5, 1500])

    def test_wedding_lite(self):
        wb = cases.values("wedding-lite-known")
        ws = wb[wedding.DB]
        get = lambda row: ws.cell(row, 2).value  # noqa: E731
        self.assertEqual(get(wedding.LT_EXPECTED), 240)
        self.assertEqual(get(wedding.LT_PLATES), 240)
        self.assertEqual(get(wedding.LT_VENUE), 240 * 450)
        self.assertEqual(get(wedding.LT_COST), 108000 + 13000)
        self.assertEqual(get(wedding.LT_DIFF), 150000 - 121000)
        self.assertEqual(get(wedding.LT_PAID), 24000)
        self.assertEqual(get(wedding.LT_LEFT), 97000)
        whole = cases.values("wedding-lite-whole-percent")[wedding.DB]    # 80 = 80%
        self.assertEqual(whole.cell(wedding.LT_EXPECTED, 2).value, 240)
        self.assertEqual(whole.cell(wedding.LT_PLATES, 2).value, 240)

    # ---- soldier -------------------------------------------------------------------
    def test_soldier_combat_32_months(self):
        ws = cases.values("soldier-known")[soldier.M]
        get = lambda row: ws.cell(row, 2).value  # noqa: E731
        self.assertEqual(get(soldier.M_COUNTED), 32)
        self.assertEqual(get(soldier.M_GRANT), 22004)                     # 687.61 * 32
        self.assertEqual(get(soldier.M_DEPOSIT), 31821)                   # 994.41 * 32
        self.assertEqual(get(soldier.M_TOTAL), 53825)
        self.assertEqual(get(soldier.M_GRANT_BY).date(), datetime.date(2026, 12, 31))
        self.assertEqual(get(soldier.M_USABLE).date(), datetime.date(2026, 11, 15))
        self.assertEqual(get(soldier.M_DEADLINE).date(), datetime.date(2031, 11, 1))
        self.assertEqual(get(soldier.M_DAYS), (datetime.date(2031, 11, 1) - TODAY).days)
        self.assertIn(ws["A18"].value, ("", None))

    def test_soldier_caps_and_other_service_types(self):
        ws = cases.values("soldier-female")[soldier.M]
        self.assertEqual(ws.cell(soldier.M_COUNTED, 2).value, 24)         # 30 served, cap 24
        self.assertEqual(ws.cell(soldier.M_GRANT, 2).value, 16503)        # 687.61 * 24
        self.assertEqual(ws.cell(soldier.M_DEPOSIT, 2).value, 23866)      # 994.41 * 24
        ws = cases.values("soldier-rear")[soldier.M]
        self.assertEqual(ws.cell(soldier.M_GRANT, 2).value, 10982)        # 457.58 * 24
        self.assertEqual(ws.cell(soldier.M_DEPOSIT, 2).value, 15911)      # 662.94 * 24
        ws = cases.values("soldier-short")[soldier.M]
        self.assertEqual(ws.cell(soldier.M_GRANT, 2).value, 3661)         # 457.58 * 8
        self.assertIn(soldier.CHECK, ws["A18"].value)                     # under 12 months

    def test_soldier_deposit_uses(self):
        ws = cases.values("soldier-known")[soldier.U]
        get = lambda row: ws.cell(row, 4).value  # noqa: E731
        self.assertEqual(get(soldier.U_BASE), 30000)                      # typed balance wins
        self.assertEqual(get(soldier.U_WITHDRAWN), 5500)
        self.assertEqual(get(soldier.U_LEFT), 24500)
        self.assertEqual(get(soldier.U_LEFT_PLAN), 11000)                 # 30,000 - 19,000
        self.assertEqual(get(soldier.U_DAYS), (datetime.date(2031, 11, 1) - TODAY).days)
        by_purpose = {ws.cell(r, 8).value: (ws.cell(r, 9).value, ws.cell(r, 10).value)
                      for r in range(soldier.U_FIRST, soldier.U_FIRST + 6)}
        self.assertEqual(list(by_purpose), soldier.PURPOSES)
        self.assertEqual(by_purpose[soldier.PURPOSES[3]], (6000, 5500))
        self.assertEqual(by_purpose[soldier.PURPOSES[0]], (13000, 0))
        estimate = cases.values("soldier-full-sample")[soldier.U]
        self.assertEqual(estimate.cell(soldier.U_BASE, 4).value, 31821)   # no balance typed

    def test_soldier_first_year(self):
        ws = cases.values("soldier-known")[soldier.Y]
        balance, expected = 1000, []
        for month in range(12):
            net = 5000 - 800 - 1000 + (22004 if month == 1 else 0) - (2000 if month == 2 else 0)
            balance += net
            expected.append(balance)
        self.assertEqual(expected[-1], 59404)
        self.assertEqual([ws.cell(soldier.Y_BALANCE, 2 + m).value for m in range(12)], expected)
        self.assertEqual(ws.cell(soldier.Y_NET, 14).value, 58404)
        self.assertEqual([ws.cell(soldier.Y_SAVED, 2 + m).value for m in range(12)],
                         [0, 0] + [2000] * 10)
        self.assertEqual(ws.cell(6, 2).value.date(), datetime.date(2026, 11, 1))
        self.assertEqual(ws.cell(6, 13).value.date(), datetime.date(2027, 10, 1))
        self.assertEqual(ws.cell(soldier.Y_OPENING, 6).value, 22004)


if __name__ == "__main__":
    unittest.main()
