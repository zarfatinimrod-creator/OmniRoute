#!/usr/bin/env python3
"""Acceptance run on the real output of build.py (spec section 7, checks 1-13).

    python3 verify.py /path/to/out

Prints one line per check and exits 1 if any check fails.
"""
import datetime
import os
import re
import subprocess
import sys
import warnings

from openpyxl import load_workbook

sys.dont_write_bytecode = True  # a check writes nothing inside the code folder

from hebprod import budget, checks, media, office, soldier, texts, wedding  # noqa: E402
from hebprod import config as c  # noqa: E402
from hebprod.kit import START  # noqa: E402

CODE = os.path.dirname(os.path.abspath(__file__))
SLUGS = ("budget", "wedding", "soldier")
LITE_SHEETS = {"budget": [START, budget.LITE_MONTH, budget.Y],
               "wedding": [START, wedding.V, wedding.DB],
               "soldier": [START, soldier.M, soldier.F]}
MIN_CHARTS = {"budget": 2, "wedding": 2, "soldier": 1}
DROPDOWNS = {"budget": [("מאי", "H5"), ("מאי", "J5")],
             "wedding": [(wedding.GU, "E6"), (wedding.GU, "I6"), (wedding.P, "A6")],
             "soldier": [(soldier.M, "B6"), (soldier.U, "B11")]}
IMAGES = {"cover.png": (1280, 720), "cover-lite.png": (1280, 720), "thumb.png": (600, 600),
          "preview-1.png": (1280, 720), "preview-2.png": (1280, 720)}


class Report:
    def __init__(self):
        self.failed = 0

    def check(self, number, name, problems):
        problems = list(problems)
        self.failed += bool(problems)
        print(f"{'FAIL' if problems else 'PASS'}  {number:>2}. {name}")
        for problem in problems[:8]:
            print(f"          {problem}")


def loaded(path, **options):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return load_workbook(path, **options)


def run(command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


def payoff_by_loop(balance, yearly_rate, payment):
    months = 0
    while balance > 0.005:
        balance = balance * (1 + yearly_rate / 12) - min(payment, balance * (1 + yearly_rate / 12))
        months += 1
    return months


def known_answers(recalc):
    """Spot checks on the sample-filled copies, against plain Python."""
    problems = []
    month = loaded(recalc["budget-sample"], data_only=True)["ינואר"]
    names = [month.cell(r, 2).value for r in range(budget.M_CAT, budget.cat_total_row())]
    log = [(month.cell(r, budget.LOG_CAT).value, month.cell(r, budget.LOG_AMOUNT).value)
           for r in range(budget.LOG_FIRST, budget.LOG_LAST + 1)]
    expected = sum(amount for name, amount in log if name in names and amount)
    if month.cell(budget.cat_total_row(), 4).value != expected:
        problems.append("budget: month total differs from the sum of the log rows")
    debts = loaded(recalc["budget-sample"], data_only=True)[budget.D]
    for r in range(budget.DEBT_FIRST, budget.DEBT_FIRST + 3):
        balance, rate, payment, months = (debts.cell(r, col).value for col in (2, 3, 4, 5))
        if months != payoff_by_loop(balance, rate, payment):
            problems.append(f"budget: debt row {r} months {months}")
    board = loaded(recalc["wedding-sample"], data_only=True)[wedding.DB]
    get = lambda row: board.cell(row, 2).value  # noqa: E731
    if get(wedding.DB_PLATES) != max(get(wedding.DB_MINIMUM), get(wedding.DB_EXPECTED)):
        problems.append("wedding: plates are not MAX(minimum, expected)")
    mine = loaded(recalc["soldier-sample"], data_only=True)[soldier.M]
    got = [mine.cell(row, 2).value for row in (soldier.M_GRANT, soldier.M_DEPOSIT)]
    if got != [22004, 31821]:
        problems.append(f"soldier: 32 months combat gives {got}")
    start, end = (mine.cell(row, 2).value for row in (soldier.M_DATE, soldier.M_DEADLINE))
    if (end.year, end.month, end.day) != (start.year + 5, start.month, start.day):
        problems.append("soldier: deadline is not the discharge date + 60 months")
    return problems


def main(out):
    report = Report()
    sold = {f"{slug}{suffix}": os.path.join(out, slug, f"{slug}{suffix}.xlsx")
            for slug in SLUGS for suffix in ("", "-lite")}
    samples = {f"{slug}{suffix}-sample": os.path.join(out, ".work", f"{slug}{suffix}-sample.xlsx")
               for slug in SLUGS for suffix in ("", "-lite")}
    books = {name: loaded(path) for name, path in {**sold, **samples}.items()}

    report.check(1, "six xlsx files open; no macros, no external links",
                 [(name, checks.zip_problems(path)) for name, path in sold.items()
                  if not path.endswith(".xlsx") or checks.zip_problems(path)])
    report.check(2, "every sheet is right-to-left",
                 [(name, ws.title) for name, wb in books.items() for ws in wb.worksheets
                  if ws.sheet_view.rightToLeft is not True])
    report.check(3, "only functions shared by Excel 2016+ and Google Sheets",
                 [(name, bad) for name, wb in books.items()
                  for bad in checks.function_problems(wb)])

    recalc_dir = os.path.join(out, ".work", "verify-recalc")
    paths = {**sold, **samples}
    recalc = dict(zip(paths, office.recalc(paths.values(), recalc_dir)))
    report.check(4, "LibreOffice recalculation: no error values (empty and sample-filled)",
                 [(name, office.error_cells(path)[:3]) for name, path in recalc.items()
                  if office.error_cells(path)])
    report.check(5, "known answers on the sample copies", known_answers(recalc))

    bad_formats = []
    for name, wb in books.items():
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    is_date = isinstance(cell.value, (datetime.date, datetime.datetime))
                    if cell.number_format not in checks.FORMATS or \
                            (is_date and cell.number_format != c.DATE):
                        bad_formats.append((name, ws.title, cell.coordinate, cell.number_format))
    for name, path in recalc.items():  # dates that formulas produce
        for ws in loaded(path, data_only=True).worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if isinstance(cell.value, datetime.datetime) and \
                            cell.number_format.lower() != c.DATE:
                        bad_formats.append((name, ws.title, cell.coordinate, cell.number_format))
    report.check(6, "money cells use the shekel format, date cells dd/mm/yyyy", bad_formats)

    chart_problems = []
    for slug in SLUGS:
        count, sheets = checks.chart_sources(sold[slug])
        hidden = [s for s in sheets if books[slug][s].sheet_state != "visible"]
        if count < MIN_CHARTS[slug] or hidden:
            chart_problems.append((slug, count, hidden))
    report.check(7, "charts: budget >= 2, wedding >= 2, soldier >= 1, all on visible sheets",
                 chart_problems)
    report.check(8, "lite files hold only the lite sheets",
                 [(slug, books[f"{slug}-lite"].sheetnames) for slug in SLUGS
                  if books[f"{slug}-lite"].sheetnames != LITE_SHEETS[slug]])
    report.check(9, "dropdowns on category, method, RSVP and service-type columns; every "
                    "validation shows its error message",
                 [(slug, sheet, cell) for slug, wanted in DROPDOWNS.items()
                  for sheet, cell in wanted
                  if not [dv for dv in books[slug][sheet].data_validations.dataValidation
                          if dv.type == "list" and cell in dv.sqref]]
                 + [(name, ws.title, str(dv.sqref)) for name, wb in books.items()
                    for ws in wb.worksheets for dv in ws.data_validations.dataValidation
                    if not dv.showErrorMessage])

    image_problems = []
    for slug in SLUGS:
        for name, size in IMAGES.items():
            path = os.path.join(out, slug, name)
            if not re.fullmatch(r"[a-z0-9-]+\.png", name) or not os.path.exists(path) \
                    or media.png_size(path) != size:
                image_problems.append((slug, name))
    report.check(10, "PNG sizes: covers and previews 1280x720, thumb 600x600", image_problems)

    pdf_problems = []
    for slug in SLUGS:
        for name, fewest in ((f"{slug}-guide.pdf", 4), (f"{slug}-guide-lite.pdf", 2)):
            path = os.path.join(out, slug, name)
            pages = int(re.search(r"Pages:\s+(\d+)", run(["pdfinfo", path])).group(1))
            fonts = [line for line in run(["pdffonts", path]).splitlines()[2:] if line.strip()]
            # embedded Heebo as TrueType outlines; a Type 3 font is blurry in some readers
            embedded = fonts and all("Heebo" in line and "TrueType" in line and " yes " in line
                                     for line in fonts)
            text = " ".join(run(["pdftotext", path, "-"]).split())
            text = re.sub(r"[‎‏‪-‮]", "", text)
            if not fewest <= pages <= 8 or not embedded or c.DISCLAIMER not in text:
                pdf_problems.append((name, pages, bool(embedded), c.DISCLAIMER in text))
    report.check(11, "guide PDFs: 4-8 pages (lite: 2-8), Heebo embedded as TrueType (no "
                     "Type 3), disclaimer in the text", pdf_problems)

    listing_problems = []
    for slug in SLUGS:
        folder = os.path.join(out, slug)
        text = open(os.path.join(folder, "listing.md"), encoding="utf-8").read()
        listing_problems += [(slug, p) for p in checks.listing_problems(
            text, texts.PRODUCTS[slug]["title"], c.PRODUCTS[slug]["price"])]
        if texts.CONTACT not in text:
            listing_problems.append((slug, "listing.md does not say how to reach the seller"))
        for name in ("listing-lite.md", "post.md"):
            other = open(os.path.join(folder, name), encoding="utf-8").read()
            listing_problems += [(slug, name, word) for word in texts.BANNED if word in other]
            if name == "listing-lite.md" and f"`{slug}-guide-lite.pdf`" not in other:
                listing_problems.append((slug, "the free listing does not attach its own guide"))
        if checks.word_count(texts.post_text(slug)) >= 90:
            listing_problems.append((slug, "post is 90 words or longer"))
    report.check(12, "listings: title, price, inside, for whom, refund, contact; no banned "
                     "words", listing_problems)
    report.check(13, "code folder: no secrets, no scratch paths, no built files",
                 checks.repo_problems(CODE))

    creators = [(name, wb.properties.creator) for name, wb in books.items()
                if wb.properties.creator != wb.properties.lastModifiedBy
                or not wb.properties.creator]
    report.check(14, "workbook metadata: creator is the brand name only", creators)
    print(f"\n{'FAILED: ' + str(report.failed) + ' check(s)' if report.failed else 'ALL PASS'}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(os.path.abspath(sys.argv[1])))
