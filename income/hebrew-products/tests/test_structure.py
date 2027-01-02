"""What every sold file must be, checked on the files as the builder writes them."""
import datetime
import re
import unittest
import zipfile

from openpyxl import load_workbook

from hebprod import budget, checks, soldier, wedding
from hebprod import config as c
from hebprod.kit import SMALL_RATE, START, ref
from tests import cases

LITE_SHEETS = {
    "budget": [START, budget.LITE_MONTH, budget.Y],
    "wedding": [START, wedding.V, wedding.DB],
    "soldier": [START, soldier.M, soldier.F],
}
PAID_ONLY = {
    "budget": [budget.S, budget.G, budget.D, budget.L, "ינואר"],
    "wedding": [wedding.S, wedding.GU, wedding.P, wedding.L],
    "soldier": [soldier.U, soldier.Y, soldier.G],
}


def load(name):
    return load_workbook(cases.built()[name])


EACH = [(name, variant, suffix, f"{name}-{variant}{suffix}")
        for name, variant in cases.SOLD for suffix in ("", "-sample")]


class EveryFile(unittest.TestCase):
    def each(self):
        return EACH

    def test_plain_xlsx_without_macros_or_links(self):
        for *_, case in self.each():
            self.assertEqual(checks.zip_problems(cases.built()[case]), [], case)

    def test_every_sheet_is_right_to_left_and_protected_without_password(self):
        for *_, case in self.each():
            for ws in load(case).worksheets:
                self.assertIs(ws.sheet_view.rightToLeft, True, ws.title)
                self.assertTrue(ws.protection.sheet, ws.title)
                self.assertFalse(ws.protection.password, ws.title)
                self.assertEqual(ws.sheet_state, "visible", ws.title)

    def test_only_functions_shared_by_excel_and_google_sheets(self):
        for *_, case in self.each():
            wb = load(case)
            self.assertEqual(checks.function_problems(wb), [], case)
            for sheet, cell, formula in checks.formulas(wb):
                self.assertNotIn("[", formula, (sheet, cell))  # no structured or external refs

    def test_the_function_check_catches_what_it_should(self):
        self.assertEqual(checks.functions_used('=IF(A1="XLOOKUP(",SUM(B1:B2),ROUND(C1,0))'),
                         {"IF", "SUM", "ROUND"})
        self.assertFalse(checks.functions_used("=XLOOKUP(A1,B:B,C:C)") <= c.ALLOWED_FUNCS)
        self.assertFalse(checks.functions_used("=ROUNDUP(A1,0)") <= c.ALLOWED_FUNCS)

    def test_number_formats_shekel_and_dates(self):
        for *_, case in self.each():
            for ws in load(case).worksheets:
                for row in ws.iter_rows():
                    for cell in row:
                        where = (ws.title, cell.coordinate)
                        self.assertIn(cell.number_format, checks.FORMATS, where)
                        if isinstance(cell.value, (datetime.date, datetime.datetime)):
                            self.assertEqual(cell.number_format, c.DATE, where)
                        if cell.value is not None:
                            self.assertEqual(cell.font.name, c.FONT, where)

    def test_money_columns_use_the_shekel_sign(self):
        checks = [("budget-full", "מרץ", ["C20", "D20", "E20", "I5", "I3"]),
                  ("budget-full", budget.S, ["C8", "C12", "C15", "C45"]),
                  ("budget-full", budget.Y, ["C4", "O64", "P40", "B12"]),
                  ("budget-full", budget.G, ["B5", "D5", "G5"]),
                  ("budget-full", budget.D, ["B5", "D5", "G5"]),
                  ("budget-lite", budget.LITE_MONTH, ["C20", "D20", "I5"]),
                  ("wedding-full", wedding.GU, ["H6", "H3"]),
                  ("wedding-full", wedding.V, ["B5", "C5", "D5", "E5", "F5"]),
                  ("wedding-full", wedding.P, ["D6", "D3", "D4"]),
                  ("wedding-full", wedding.DB, ["B10", "B13", "B24"]),
                  ("wedding-lite", wedding.DB, ["B7", "B12", "B15"]),
                  ("soldier-full", soldier.M, ["B12", "B13", "B15", "B16"]),
                  ("soldier-full", soldier.F, ["B5", "B13"]),
                  ("soldier-full", soldier.U, ["D3", "D11", "E11", "I11"]),
                  ("soldier-full", soldier.Y, ["B3", "B8", "M30", "N29", "C31"]),
                  ("soldier-lite", soldier.M, ["B13", "B15"])]
        for case, sheet, cells in checks:
            ws = load(case)[sheet]
            for cell in cells:
                self.assertIn("₪", ws[cell].number_format, (case, sheet, cell))

    def test_inputs_are_unlocked_yellow_and_formulas_locked(self):
        # The one formula a buyer may type over: a month's planned amount, which starts as a
        # plain link to the fixed monthly amount in the settings.
        default = re.compile(re.escape("=" + ref(budget.S, "$C$")) + r"\d+")
        for name, variant, _, case in self.each():
            for ws in load(case).worksheets:
                for row in ws.iter_rows():
                    for cell in row:
                        where = (case, ws.title, cell.coordinate)
                        yellow = cell.fill.start_color.rgb == "00" + c.INPUT_FILL
                        self.assertEqual(yellow, not cell.protection.locked, where)
                        if isinstance(cell.value, str) and cell.value.startswith("="):
                            typed_over = (name, variant) == ("budget", "full") \
                                and ws.title in budget.MONTHS and cell.column == 3 \
                                and default.fullmatch(cell.value)
                            self.assertEqual(cell.protection.locked, not typed_over, where)

    def test_every_month_starts_from_the_fixed_plan_in_the_settings(self):
        wb = load("budget-full")
        rows = [(budget.M_INC + i, budget.S_INC + i) for i in range(len(budget.INCOME))] + \
            [(budget.M_CAT + i, budget.S_CAT + i) for i in range(len(budget.CATEGORIES))]
        for month in budget.MONTHS:
            for month_row, settings_row in rows:
                cell = wb[month].cell(month_row, 3)
                self.assertEqual(cell.value, "=" + ref(budget.S, f"$C${settings_row}"), month)
                self.assertFalse(cell.protection.locked)
        for _, settings_row in rows:                                   # empty as sold
            self.assertIsNone(wb[budget.S].cell(settings_row, budget.S_FIXED).value)
        lite = load("budget-lite")[budget.LITE_MONTH]                  # lite: typed in place
        self.assertIsNone(lite.cell(budget.M_CAT, 3).value)

    def test_first_sheet_and_notices(self):
        for _, variant, suffix, case in self.each():
            wb = load(case)
            self.assertEqual(wb.sheetnames[0], START)
            text = " ".join(str(cell.value) for row in wb[START].iter_rows() for cell in row
                            if cell.value)
            self.assertIn(c.DISCLAIMER, text)
            self.assertIn(f"גרסה {c.VERSION}", text)
            self.assertEqual(c.PERSONAL_USE in text, variant == "full")
            steps = [cell.value for cell in wb[START]["A"] if isinstance(cell.value, int)]
            self.assertEqual(steps, [1, 2, 3, 4, 5])
            self.assertEqual(c.SAMPLE_TAG in text, bool(suffix))

    def test_empty_files_carry_one_marked_example_and_no_sample_data(self):
        for name, variant in cases.SOLD:
            wb = load(f"{name}-{variant}")
            text = [str(cell.value) for ws in wb.worksheets for row in ws.iter_rows()
                    for cell in row if cell.value is not None]
            self.assertFalse([t for t in text if c.SAMPLE_TAG in t], name)
            if variant == "full":
                self.assertTrue([t for t in text if c.EXAMPLE_TAG in t], name)

    def test_no_author_metadata_beyond_the_brand(self):
        for *_, case in self.each():
            props = load(case).properties
            self.assertEqual(props.creator, c.BRAND)
            self.assertEqual(props.lastModifiedBy, c.BRAND)
            for field in ("subject", "description", "keywords", "category", "contentStatus"):
                self.assertFalse(getattr(props, field), field)
            xml = zipfile.ZipFile(cases.built()[case]).read("docProps/app.xml").decode()
            self.assertNotIn("Company", xml)

    def test_brand_comes_from_the_caller(self):
        wb = budget.build("lite", brand="Brand X")
        self.assertEqual(wb.properties.creator, "Brand X")
        self.assertIn("Brand X", " ".join(str(c_.value) for c_ in wb[START]["B"]))

    def test_lite_files_hold_only_the_lite_sheets(self):
        for name, sheets in LITE_SHEETS.items():
            names = load(f"{name}-lite").sheetnames
            self.assertEqual(names, sheets)
            for paid in PAID_ONLY[name]:
                self.assertNotIn(paid, names)

    def test_full_files_hold_every_promised_sheet(self):
        b, w = budget, wedding
        self.assertEqual(load("budget-full").sheetnames,
                         [START, b.S, *b.MONTHS, b.Y, b.G, b.D, b.L])
        self.assertEqual(load("wedding-full").sheetnames,
                         [START, w.S, w.GU, w.V, w.P, w.DB, w.L])
        self.assertEqual(load("soldier-full").sheetnames,
                         [START, soldier.M, soldier.U, soldier.Y, soldier.G, soldier.F])
        self.assertEqual(len(budget.CATEGORIES), 31)
        self.assertEqual(len(wedding.VENDORS), 15)
        self.assertEqual(len(soldier.PURPOSES), 6)

    def test_charts_exist_and_read_visible_sheets(self):
        wanted = {"budget-full": 2, "wedding-full": 2, "soldier-full": 1, "budget-lite": 1,
                  "wedding-lite": 1}
        for case, minimum in wanted.items():
            count, sheets = checks.chart_sources(cases.built()[case])
            self.assertGreaterEqual(count, minimum, case)
            self.assertTrue(sheets, case)
            wb = load(case)
            for sheet in sheets:
                self.assertEqual(wb[sheet].sheet_state, "visible", (case, sheet))

    def test_dropdowns_on_category_method_rsvp_and_service_type(self):
        wanted = [("budget-full", "מאי", ["H5", "H304", "J5"]),
                  ("budget-full", budget.S, ["A15"]),
                  ("budget-lite", budget.LITE_MONTH, ["H5", "J5"]),
                  ("wedding-full", wedding.GU, ["B6", "C6", "E6", "E605", "I6", "J6"]),
                  ("wedding-full", wedding.P, ["A6", "E6"]),
                  ("wedding-full", wedding.S, ["B9"]),
                  ("soldier-full", soldier.M, ["B6", "B8"]),
                  ("soldier-full", soldier.U, ["B11", "B30"]),
                  ("soldier-lite", soldier.M, ["B6", "B8"])]
        for case, sheet, cells in wanted:
            ws = load(case)[sheet]
            for cell in cells:
                covering = [dv for dv in ws.data_validations.dataValidation
                            if dv.type == "list" and cell in dv.sqref]
                self.assertTrue(covering, (case, sheet, cell))

    def test_lists_refuse_a_value_that_is_not_on_them(self):
        """A typed "כן " or a check mark instead of V would drop out of every total."""
        strict = [("budget-full", "מאי", ["J5"]),                         # payment method
                  ("budget-full", budget.S, ["A15"]),                     # group
                  ("budget-lite", budget.LITE_MONTH, ["J5"]),
                  ("wedding-full", wedding.GU, ["B6", "C6", "E6", "I6", "J6"]),
                  ("wedding-full", wedding.P, ["A6", "E6", "E205"]),      # vendor, paid (V)
                  ("wedding-full", wedding.S, ["B9"]),
                  ("soldier-full", soldier.M, ["B6", "B8"]),
                  ("soldier-full", soldier.U, ["B11"]),
                  ("soldier-lite", soldier.M, ["B6", "B8"])]
        warned = [("budget-full", "מאי", ["H5", "H304"]),                 # log category
                  ("budget-lite", budget.LITE_MONTH, ["H5"])]
        for wanted, style in ((strict, "stop"), (warned, "warning")):
            for case, sheet, cells in wanted:
                ws = load(case)[sheet]
                for cell in cells:
                    found = [dv for dv in ws.data_validations.dataValidation
                             if dv.type == "list" and cell in dv.sqref]
                    self.assertEqual(len(found), 1, (case, sheet, cell))
                    self.assertTrue(found[0].showErrorMessage, (case, sheet, cell))
                    self.assertEqual(found[0].errorStyle or "stop", style, (case, sheet, cell))
                    self.assertTrue(found[0].error, (case, sheet, cell))
        for *_, case in self.each():                                      # no silent list at all
            for ws in load(case).worksheets:
                for dv in ws.data_validations.dataValidation:
                    self.assertTrue(dv.showErrorMessage, (case, ws.title, str(dv.sqref)))

    def test_percent_inputs_take_12_or_12_percent(self):
        wanted = [("budget-full", budget.D, ["C5", "C14"], "12% או 12"),
                  ("wedding-full", wedding.S, [f"B{wedding.S_PERCENT}"], "80% או 80"),
                  ("wedding-lite", wedding.DB, [f"B{wedding.LT_PERCENT}"], "80% או 80")]
        for case, sheet, cells, example in wanted:
            ws = load(case)[sheet]
            for cell in cells:
                found = [dv for dv in ws.data_validations.dataValidation if cell in dv.sqref]
                self.assertEqual(len(found), 1, (case, sheet, cell))
                dv = found[0]
                self.assertEqual((dv.type, dv.operator, dv.formula1, dv.formula2),
                                 ("decimal", "between", "0", "100"))
                self.assertTrue(dv.showErrorMessage and dv.showInputMessage)
                self.assertIn(example, dv.prompt)
                self.assertIn("%", ws[cell].number_format)
                # only the debt rate can be 1% or less: there the sign is asked for
                for message in (dv.prompt, dv.error):
                    self.assertEqual(SMALL_RATE in message, sheet == budget.D, (case, message))
                self.assertLessEqual(len(dv.prompt), 255)                 # Excel's limits
                self.assertLessEqual(len(dv.error), 225)
        # every formula that reads a percent input reads it through the same guard
        debts = load("budget-full")[budget.D]
        for column in (5, 7, 9):
            self.assertIn("IF(C5>1,C5/100,C5)", debts.cell(5, column).value)
        percent = ref(wedding.S, f"$B${wedding.S_PERCENT}")
        self.assertIn(f"IF({percent}>1,{percent}/100,{percent})",
                      load("wedding-full")[wedding.DB].cell(wedding.DB_EXPECTED, 2).value)
        self.assertIn("IF(B5>1,B5/100,B5)",
                      load("wedding-lite")[wedding.DB].cell(wedding.LT_EXPECTED, 2).value)

    def test_soldier_facts_carry_date_source_and_check_line(self):
        for case in ("soldier-full", "soldier-lite"):
            ws = load(case)[soldier.F]
            text = " ".join(str(cell.value) for row in ws.iter_rows() for cell in row
                            if cell.value)
            self.assertIn(soldier.CHECK_LINE, text)
            rows = list(range(soldier.F_GRANT, soldier.F_GRANT + 6)) + \
                list(range(soldier.F_DEPOSIT, soldier.F_DEPOSIT + 6)) + \
                list(range(soldier.F_RULES, soldier.F_RULES + 6)) + \
                list(range(soldier.F_PURPOSE, soldier.F_PURPOSE + 6))
            for r in rows:
                self.assertTrue(ws.cell(r, 3).value, r)                       # updated to
                self.assertIn("hachvana.mod.gov.il", ws.cell(r, 4).value)     # source
                self.assertEqual(ws.cell(r, 4).hyperlink.target, ws.cell(r, 4).value)
                self.assertEqual(ws.cell(r, 5).value.date(), soldier.READ_ON)  # read on
                self.assertIn(soldier.CHECK, ws.cell(r, 6).value)
            self.assertEqual([ws.cell(soldier.F_GRANT + i, 2).value for i in range(6)],
                             [687.61, 572.60, 457.58, 457.58, 343.80, 228.79])
            self.assertEqual([ws.cell(soldier.F_DEPOSIT + i, 2).value for i in range(6)],
                             [994.41, 828.67, 662.94, 662.94, 497.27, 331.51])
            # the two civilian tracks carry the official page's own names
            self.assertEqual([ws.cell(soldier.F_GRANT + i, 1).value for i in (4, 5)],
                             ["מסלול אזרחי ביניים", "מסלול אזרחי מפוצל"])
            self.assertNotIn("ודאו את שם המסלול", text)
            self.assertIn("תקופות בלתי נמנות", ws.cell(soldier.F_PURPOSE + 7, 1).value)  # A36


if __name__ == "__main__":
    unittest.main()
