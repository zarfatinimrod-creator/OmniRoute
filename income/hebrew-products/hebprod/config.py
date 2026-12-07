"""Shared constants: brand, version, cell formats, palette, function lists."""
import os

BRAND = os.environ.get("HEBPROD_BRAND", "קובץ מסודר")
# "1" only after the owner opened the paid files in Google Sheets and his screenshots were
# checked. Until then no title, cover, tag or post names Google Sheets (see texts.py).
SHEETS_CHECKED = os.environ.get("HEBPROD_SHEETS_CHECKED") == "1"
VERSION = "1.0"
RELEASE = "12/2026"

FONT = "Arial"  # referenced by name only; never embedded in the xlsx
MONEY = '#,##0 "₪";-#,##0 "₪";"-"'
MONEY2 = '#,##0.00 "₪"'
DATE = "dd/mm/yyyy"
PCT = "0%"
COUNT = "#,##0"

DISCLAIMER = "הקובץ הוא כלי לתכנון אישי ואינו ייעוץ פיננסי"
PERSONAL_USE = "לשימוש אישי"
SAMPLE_TAG = "נתוני דוגמה"
EXAMPLE_TAG = "דוגמה - מחקו"

# Only functions that exist in Excel 2016+ and in Google Sheets (spec section 2).
ALLOWED_FUNCS = frozenset(
    "SUM SUMIF SUMIFS COUNTIF COUNTIFS IF IFERROR AND OR MIN MAX ROUND INDEX MATCH "
    "VLOOKUP DATE EDATE EOMONTH TODAY YEAR MONTH NPER ABS".split()
)
FORBIDDEN_FUNCS = frozenset("XLOOKUP LET LAMBDA FILTER SORT UNIQUE SORTBY SEQUENCE".split())

# Shared neutrals + one accent per product (accent, light tint, chart palette).
INK = "1F2937"
MUTED = "6B7280"
LINE = "D5DBE3"
INPUT_FILL = "FFF4C2"
CALC_FILL = "F1F4F8"
BAD_FILL = "FBD5D5"
BAD_INK = "B42318"
GOOD_FILL = "D7F2E0"
GOOD_INK = "1B7A43"

PRODUCTS = {
    "budget": {
        "name": "תקציב הבית בעברית",
        "accent": "0F766E",
        "tint": "DDF1EE",
        "price": 39,
    },
    "wedding": {
        "name": "תקציב חתונה ורשימת מוזמנים",
        "accent": "9F2D55",
        "tint": "F8E3EA",
        "price": 49,
    },
    "soldier": {
        "name": "מתכנן כסף לחיילים משוחררים",
        "accent": "3C5A99",
        "tint": "E1E8F6",
        "price": 29,
    },
}
CHART_COLORS = [
    "0F766E", "E0A526", "3C5A99", "C2410C", "7C3AED", "9F2D55",
    "0891B2", "65A30D", "B45309", "64748B", "DB2777", "1D4ED8",
]
