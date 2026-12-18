# Hebrew spreadsheet products

Builds three Hebrew spreadsheet products for the Israeli market, each as a plain `.xlsx`
(right-to-left sheets, shekel formats, formulas and charts, no macros), with a free lite
version, a cover, a thumbnail, two preview images, a short PDF guide, the listing text and a
group post.

| Slug      | Product                                              |
| --------- | ---------------------------------------------------- |
| `budget`  | Household budget: 12 months, yearly summary, savings goals, debts |
| `wedding` | Wedding budget, guest list, vendors, payment schedule |
| `soldier` | Money planner for a discharged soldier: grant, deposit, first year |

Nothing here is financial, legal or tax advice, and the files say so.

## Run

```bash
cd income/hebrew-products
python3 -m unittest discover -s tests          # tests; no network
python3 build.py --out /path/to/out            # build all three (or: --only budget)
python3 verify.py /path/to/out                 # acceptance checks on the real output
```

- `--out` (or the `HEBPROD_OUT` environment variable) must be a folder outside this
  repository. A build writes nothing inside the repository. (The test run leaves Python's
  own `__pycache__` folders, which are git-ignored; `PYTHONDONTWRITEBYTECODE=1` avoids them.)
- `--brand "name"` (or `HEBPROD_BRAND`) sets the neutral brand name written into the files.
  It is the only author metadata in them.
- `HEBPROD_SHEETS_CHECKED=1` is set only after the owner has opened the paid files in Google
  Sheets and the screenshots were checked. Without it no title, cover, tag or post names
  Google Sheets, and each paid `listing.md` opens with a stop note for the owner.
- The first build downloads the Heebo font into `OUT/.fonts` (the only network access). The
  download is pinned to one commit of google/fonts and each file is checked against a
  SHA-256 (`media.FONT_FILES`); a mismatch stops the build. Static weights are then cut from
  the variable font with fontTools, so the PDF guides embed TrueType outlines, not Type 3.

Output per product, in `OUT/<slug>/`:
`<slug>.xlsx`, `<slug>-lite.xlsx`, `<slug>-guide.pdf`, `<slug>-guide-lite.pdf` (the free
file's own, shorter guide), `cover.png` and `cover-lite.png` (1280x720), `thumb.png`
(600x600), `preview-1.png`, `preview-2.png`, `listing.md`, `listing-lite.md`, `post.md`.
Working files (sample-filled copies, sheet renders, HTML) are in `OUT/.work`.

## How it is put together

| File | What it does |
| ---- | ------------ |
| `hebprod/config.py` | brand, version, number formats, palette, the allowed function list |
| `hebprod/kit.py` | one look for every sheet: RTL, yellow unlocked inputs, locked formulas, charts |
| `hebprod/budget.py`, `wedding.py`, `soldier.py` | the three workbooks (full, lite, sample-filled) |
| `hebprod/office.py` | LibreOffice headless: recalculate a workbook, render it to PNG |
| `hebprod/media.py` | cover, thumbnail, previews and guide as HTML, rendered by `render.cjs` |
| `hebprod/texts.py` | guide text, listing text, group posts |
| `hebprod/checks.py` | checks shared by the tests and `verify.py` |
| `tests/` | structure checks and known-answer formula checks |

Rules the code keeps (and the tests enforce):

- Only functions that exist in Excel 2016+ and in Google Sheets (`config.ALLOWED_FUNCS`).
- Every sheet is right-to-left and protected without a password; input cells are light
  yellow and unlocked, formula cells are locked. The one exception: a month's "planned"
  cell in the budget starts as a link to the fixed monthly amount in the settings and stays
  unlocked, so the buyer can type over it for that month.
- Every dropdown refuses a value that is not on its list (the budget's log category only
  warns). A percent input takes `12%` or `12`: every formula reads it through
  `kit.as_rate()`, because Google Sheets stores a typed 12 in a percent cell as 1200%.
- Money cells use `#,##0 "₪"`, dates `dd/mm/yyyy`.
- Every chart reads from a visible table. There are no hidden sheets.
- The soldier figures sit on a visible, editable sheet, each with its "updated to" date,
  its source link and the date it was read. The product gives no advice.

## How the formulas are proven

`tests/cases.py` builds every sold file, the sample-filled copies and a set of known-answer
cases with hand-picked inputs. One headless LibreOffice run recalculates all of them, and
`tests/test_formulas.py` compares the results with numbers worked out by hand or by plain
Python (for example a month-by-month loop for the debt payoff). The preview images are real
renders of the sample-filled workbook, never a mock.

## Tools and licences

| Tool | Licence | Role |
| ---- | ------- | ---- |
| Python 3 standard library | PSF | everything else |
| openpyxl | MIT | writes the `.xlsx` files |
| fontTools | MIT | cuts static weights from the variable Heebo font at build time |
| Pillow | MIT-CMU (HPND) | trims page margins from sheet renders, reads PNG sizes |
| Playwright + Chromium | Apache-2.0 / BSD | renders HTML to PNG and PDF (`render.cjs`) |
| LibreOffice | MPL-2.0 | checker and renderer only; never part of a sold file |
| poppler-utils (`pdftoppm`, `pdfinfo`, `pdffonts`, `pdftotext`) | GPL-2.0-or-later | checker and renderer only |
| Heebo font | SIL OFL 1.1 | cover, previews, PDF guide; downloaded at build time, not committed |
| Arial | not distributed | referenced by name inside the xlsx only |

All shapes and icons are drawn in code (SVG/CSS). No stock images, no scraped images.
