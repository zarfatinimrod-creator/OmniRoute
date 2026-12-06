"""One look and one set of rules for every sheet (thin helpers over openpyxl).

Rules that every product shares: right-to-left sheets, Arial by name, yellow unlocked
input cells, grey locked formula cells, protection without a password.
"""
import datetime

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.series import DataPoint
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import CellIsRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.utils import get_column_letter, quote_sheetname
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties

from . import config as c

START = "התחלה כאן"
# The English menu path is the one we are sure of; the Hebrew label is approximate.
UNPROTECT_PATH = "Review > Unprotect Sheet"
UNPROTECT = UNPROTECT_PATH + " (בעברית, בערך: סקירה > ביטול הגנת גיליון)"
_THIN = Side(style="thin", color=c.LINE)
BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)  # numbers, dates
CENTER_RTL = Alignment(horizontal="center", vertical="center", wrap_text=True, readingOrder=2)
LTR = Alignment(horizontal="left", vertical="center", readingOrder=1)


def col(n):
    return get_column_letter(n)


def ref(sheet, cells):
    """Reference to another sheet, always quoted (Hebrew names, spaces)."""
    return f"{quote_sheetname(sheet)}!{cells}"


def fill(hex_color):
    return PatternFill("solid", start_color=hex_color, end_color=hex_color)


class Kit:
    def __init__(self, product, brand=None, sample=False, preview=False):
        p = c.PRODUCTS[product]
        self.accent, self.tint, self.name = p["accent"], p["tint"], p["name"]
        self.brand = brand or c.BRAND
        self.sample, self.preview = sample, preview

    # ---- workbook and sheets -------------------------------------------------
    def workbook(self, title):
        wb = Workbook()
        wb.remove(wb.active)
        stamp = datetime.datetime(2026, 12, 1)
        wb.properties.creator = wb.properties.lastModifiedBy = self.brand
        wb.properties.title = title
        wb.properties.created = wb.properties.modified = stamp
        wb.calculation.fullCalcOnLoad = True  # the file carries no cached values
        return wb

    def sheet(self, wb, name, widths, tab=None, view_rows=45):
        """New right-to-left protected sheet. widths: list of column widths from A."""
        ws = wb.create_sheet(name)
        ws.sheet_view.rightToLeft = True
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = tab or self.accent
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[col(i)].width = w
        ws.protection.sheet = True  # no password: stops accidents, not people
        ws.protection.formatCells = ws.protection.formatColumns = False
        ws.protection.formatRows = ws.protection.autoFilter = ws.protection.sort = False
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = 9  # A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1 if self.preview else 0
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.print_options.horizontalCentered = True
        for side in ("left", "right", "top", "bottom"):
            setattr(ws.page_margins, side, 0.3)
        if self.preview:  # one page per sheet, top of the sheet only
            ws.print_area = f"A1:{col(len(widths))}{view_rows}"
        return ws

    # ---- cells ---------------------------------------------------------------
    def _cell(self, ws, row, column, value, font, align, fill_hex=None, fmt=None,
              border=True, locked=True):
        cell = ws.cell(row=row, column=column, value=value)
        cell.font, cell.alignment = font, align
        if fill_hex:
            cell.fill = fill(fill_hex)
        if fmt:
            cell.number_format = fmt
        if border:
            cell.border = BORDER
        cell.protection = Protection(locked=locked)
        return cell

    def title(self, ws, text, span, row=1):
        """Big accent bar across `span` columns. `text` may be a formula."""
        if self.sample:
            text = (text + f'&" - {c.SAMPLE_TAG}"') if text.startswith("=") \
                else f"{text} - {c.SAMPLE_TAG}"
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=span)
        self._cell(ws, row, 1, text, Font(name=c.FONT, size=16, bold=True, color="FFFFFF"),
                   RIGHT, self.accent, border=False)
        ws.row_dimensions[row].height = 34

    def hint(self, ws, text, span, row=2, column=1, height=30):
        ws.merge_cells(start_row=row, start_column=column, end_row=row,
                       end_column=column + span - 1)
        self._cell(ws, row, column, text, Font(name=c.FONT, size=10, color=c.MUTED), RIGHT,
                   border=False)
        ws.row_dimensions[row].height = height

    def head(self, ws, row, labels, column=1, height=32):
        for i, label in enumerate(labels):
            self._cell(ws, row, column + i, label,
                       Font(name=c.FONT, size=11, bold=True, color="FFFFFF"), CENTER_RTL,
                       self.accent)
        ws.row_dimensions[row].height = height

    def band(self, ws, row, text, span, column=1):
        """Section band: tinted row with a bold label."""
        ws.merge_cells(start_row=row, start_column=column, end_row=row,
                       end_column=column + span - 1)
        for i in range(span):
            self._cell(ws, row, column + i, text if i == 0 else None,
                       Font(name=c.FONT, size=11, bold=True, color=c.INK), RIGHT, self.tint)

    def label(self, ws, row, column, text, bold=False, span=1, tint=False, muted=False):
        if span > 1:
            ws.merge_cells(start_row=row, start_column=column, end_row=row,
                           end_column=column + span - 1)
        font = Font(name=c.FONT, size=10 if muted else 11, bold=bold,
                    color=c.MUTED if muted else c.INK)
        for i in range(span):
            self._cell(ws, row, column + i, text if i == 0 else None, font, RIGHT,
                       self.tint if tint else None, border=not muted)

    def inp(self, ws, row, column, value=None, fmt=None, text=False):
        """Input cell: light yellow and unlocked."""
        return self._cell(ws, row, column, value, Font(name=c.FONT, size=11, color=c.INK),
                          _align(text, fmt), c.INPUT_FILL, fmt, locked=False)

    def calc(self, ws, row, column, formula, fmt=None, bold=False, tint=False, text=False):
        """Formula cell: grey (or tinted for totals) and locked."""
        return self._cell(ws, row, column, formula,
                          Font(name=c.FONT, size=11, bold=bold, color=c.INK),
                          _align(text, fmt), self.tint if tint else c.CALC_FILL, fmt)

    def link(self, ws, row, column, url):
        cell = self._cell(ws, row, column, url,
                          Font(name=c.FONT, size=9, color="1D4ED8", underline="single"), LTR)
        cell.hyperlink = url
        return cell

    # ---- rules ---------------------------------------------------------------
    @staticmethod
    def dropdown(ws, cells, source, strict=True):
        """List validation. source: a range formula or a list of literal strings.

        strict: a value outside the list is refused, because a formula matches the exact
        text (a typed "כן " or a check mark instead of V would silently drop out of every
        total). Not strict: the buyer is warned and may keep the value.
        """
        formula = source if isinstance(source, str) else '"' + ",".join(source) + '"'
        dv = DataValidation(type="list", formula1=formula, allow_blank=True,
                            showErrorMessage=True, errorStyle="stop" if strict else "warning")
        dv.errorTitle, dv.error = "ערך לא מהרשימה", "בחרו מהרשימה הנפתחת."
        ws.add_data_validation(dv)
        dv.add(cells)

    @staticmethod
    def percent_input(ws, cells, example=12, how=None):
        """Percent cells take 12% or 12. Formulas read them through as_rate().

        how: the typing rule shown in the prompt and the error (default: percent_how).
        """
        how = how or percent_how(example)
        dv = DataValidation(type="decimal", operator="between", formula1="0", formula2="100",
                            allow_blank=True, showErrorMessage=True, showInputMessage=True)
        dv.promptTitle, dv.prompt = "אחוזים", how
        dv.errorTitle, dv.error = "אחוז לא תקין", "אחוז בין 0 ל-100. " + how
        ws.add_data_validation(dv)
        dv.add(cells)

    @staticmethod
    def red_if_negative(ws, cells):
        ws.conditional_formatting.add(cells, CellIsRule(
            operator="lessThan", formula=["0"], font=Font(color=c.BAD_INK, bold=True),
            fill=fill(c.BAD_FILL)))

    @staticmethod
    def color_if(ws, cells, formula, good=False):
        ink, bg = (c.GOOD_INK, c.GOOD_FILL) if good else (c.BAD_INK, c.BAD_FILL)
        ws.conditional_formatting.add(cells, FormulaRule(
            formula=[formula], font=Font(color=ink, bold=True), fill=fill(bg)))

    def data_bar(self, ws, cells):
        ws.conditional_formatting.add(cells, DataBarRule(
            start_type="num", start_value=0, end_type="num", end_value=1, color=self.accent))

    # ---- charts (each one is fed from a visible table) -----------------------
    def _place(self, chart, title, anchor, ws, width, height, legend="b"):
        chart.title, chart.width, chart.height, chart.style = title, width, height, 10
        for paragraph in chart.title.tx.rich.p:
            paragraph.pPr = ParagraphProperties(defRPr=_chars(1200, bold=True))
            for run in paragraph.r:
                run.rPr = _chars(1200, bold=True)
        if legend:
            chart.legend.position = legend
            chart.legend.txPr = _text(900)
        else:
            chart.legend = None
        ws.add_chart(chart, anchor)
        return chart

    def _axes(self, chart):
        chart.x_axis.delete = chart.y_axis.delete = False
        chart.x_axis.scaling.orientation = "maxMin"  # first category on the right (RTL)
        chart.y_axis.scaling.min = 0
        chart.y_axis.number_format = "#,##0"
        chart.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill="E5E7EB"))
        chart.x_axis.txPr = chart.y_axis.txPr = _text(900)

    def bar_chart(self, ws, anchor, title, cats, data, width=15, height=7.5, from_rows=False):
        """data: a Reference whose first cell per series is the series title."""
        chart = BarChart()
        chart.type, chart.grouping, chart.gapWidth = "col", "clustered", 60
        chart.add_data(data, titles_from_data=True, from_rows=from_rows)
        chart.set_categories(cats)
        colors = [self.accent] if len(chart.series) == 1 else c.CHART_COLORS
        for series, color in zip(chart.series, colors):
            series.graphicalProperties.solidFill = color
            series.graphicalProperties.line.solidFill = color
        self._axes(chart)
        return self._place(chart, title, anchor, ws, width, height,
                           legend="b" if len(chart.series) > 1 else None)

    def line_chart(self, ws, anchor, title, cats, data, width=24, height=7.5):
        chart = LineChart()
        chart.add_data(data, titles_from_data=True, from_rows=True)
        chart.set_categories(cats)
        line = chart.series[0].graphicalProperties.line
        line.solidFill, line.width = self.accent, 28000
        chart.series[0].smooth = False
        self._axes(chart)
        chart.y_axis.scaling.min = None  # a balance can go below zero
        return self._place(chart, title, anchor, ws, width, height, legend=None)

    def pie_chart(self, ws, anchor, title, cats, data, n, width=11, height=7.5):
        chart = PieChart()
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        for i in range(n):
            point = DataPoint(idx=i)
            point.graphicalProperties.solidFill = c.CHART_COLORS[i % len(c.CHART_COLORS)]
            chart.series[0].dPt.append(point)
        return self._place(chart, title, anchor, ws, width, height, legend="l")

    # ---- the first sheet of every workbook ----------------------------------
    def start_sheet(self, wb, title, steps, lite_adds=None):
        ws = self.sheet(wb, START, [6, 96], tab=c.INK, view_rows=20)
        self.title(ws, title, 2)
        for i, step in enumerate(steps, start=1):
            row = 2 + i
            self._cell(ws, row, 1, i, Font(name=c.FONT, size=14, bold=True, color="FFFFFF"),
                       CENTER, self.accent)
            self._cell(ws, row, 2, step, Font(name=c.FONT, size=12, color=c.INK), RIGHT)
            ws.row_dimensions[row].height = 40
        row = 4 + len(steps)
        self.inp(ws, row, 1)
        self.label(ws, row, 2, "תא צהוב - כאן מקלידים.")
        self.calc(ws, row + 1, 1, None)
        # no-break spaces keep the English path on one line when the cell wraps
        unprotect = UNPROTECT.replace(UNPROTECT_PATH, UNPROTECT_PATH.replace(" ", "\u00a0"))
        self.label(ws, row + 1, 2, "תא אפור - מחושב לבד. הגיליונות מוגנים בלי סיסמה, רק נגד "
                   f"מחיקה בטעות. לביטול ההגנה: {unprotect}.")
        lines = [f"גרסה {c.VERSION} - {c.RELEASE} - {self.brand}", c.DISCLAIMER + "."]
        lines.append(lite_adds if lite_adds else c.PERSONAL_USE + ".")
        for i, line in enumerate(lines):
            self.label(ws, row + 3 + i, 2, line, muted=True)
            ws.row_dimensions[row + 3 + i].height = 30
        ws.sheet_view.selection[0].activeCell = ws.sheet_view.selection[0].sqref = "B3"
        return ws

    # ---- shared block: savings goals -----------------------------------------
    def goals_table(self, ws, first, count, examples):
        """Columns A..H: name, target, date, saved, remaining, months, monthly, done."""
        self.head(ws, first - 1, ["היעד", "סכום היעד", "תאריך היעד", "נחסך עד היום",
                                  "נשאר לחסוך", "חודשים שנותרו", "כמה לשים בצד כל חודש",
                                  "כמה הושלם"], height=36)
        last = first + count - 1
        for i, r in enumerate(range(first, last + 1)):
            ex = examples[i] if i < len(examples) else (None, None, None, None)
            self.inp(ws, r, 1, ex[0], text=True)
            self.inp(ws, r, 2, ex[1], c.MONEY)
            self.inp(ws, r, 3, ex[2], c.DATE)
            self.inp(ws, r, 4, ex[3], c.MONEY)
            self.calc(ws, r, 5, f'=IF(B{r}="","",MAX(0,B{r}-D{r}))', c.MONEY)
            self.calc(ws, r, 6, f'=IF(OR(B{r}="",C{r}=""),"",MAX(0,(YEAR(C{r})-YEAR(TODAY()))*12'
                                f'+MONTH(C{r})-MONTH(TODAY())))', c.COUNT)
            self.calc(ws, r, 7, f'=IF(OR(B{r}="",C{r}=""),"",'
                                f'IFERROR(MAX(0,(B{r}-D{r})/MAX(1,F{r})),0))', c.MONEY)
            self.calc(ws, r, 8, f'=IF(B{r}="","",IFERROR(MIN(1,D{r}/B{r}),0))', c.PCT)
        self.label(ws, last + 1, 1, 'סה"כ', bold=True, tint=True)
        for column in (2, 4, 5, 7):
            letter = col(column)
            self.calc(ws, last + 1, column, f"=SUM({letter}{first}:{letter}{last})", c.MONEY,
                      bold=True, tint=True)
        for column in (3, 6, 8):
            self.label(ws, last + 1, column, None, tint=True)
        self.data_bar(ws, f"H{first}:H{last}")
        return last


def percent_how(example=12):
    """What a buyer may type into a percent cell, in the words every sheet and guide uses."""
    return f"מקלידים {example}% או {example}."


# as_rate() reads 1 or less as a fraction, so in Google Sheets a typed 1 is 100%. Only an
# interest rate can be that small, so the debt sheet asks for the sign there.
SMALL_RATE = "ריבית של 1% או פחות מקלידים עם סימן האחוז, למשל 1% או 0.5%."


def as_rate(cell):
    """A percent input read as a fraction, whether the buyer typed 12% (0.12) or 12.

    Google Sheets turns a typed 12 in a percent cell into 1200%; Excel does so too when
    automatic percent entry is off. Anything above 1 is therefore read as whole percents.
    """
    return f"IF({cell}>1,{cell}/100,{cell})"


def _align(text, fmt):
    """Hebrew text reads right to left; numbers keep the default order (sign, shekel)."""
    return RIGHT if text else (CENTER if fmt else CENTER_RTL)


def _chars(size, bold=False):
    return CharacterProperties(sz=size, b=bold, solidFill=c.INK)


def _text(size):
    """Font size for chart axes and legends."""
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=_chars(size)),
                                 endParaRPr=_chars(size))])


def chart_ref(ws, min_col, min_row, max_col=None, max_row=None):
    return Reference(ws, min_col=min_col, min_row=min_row, max_col=max_col, max_row=max_row)
