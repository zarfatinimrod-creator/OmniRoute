# KDP Cover Template & Spine Width Calculator

Give it a trim size, a page count, a paper and a binding, and it returns the exact KDP cover size
for that book: the spine width calculator result, the full wrap cover width and height with bleed,
the safe areas, a keep-clear barcode zone, the black-ink print cost, the lowest list price and, if
you give a list price, the royalty. Unless you ask for numbers only, it also draws a KDP cover
template for the book: a vector PDF at the exact book cover size and a 300 DPI PNG with every guide
on it. Paperbacks and KDP hardcover covers (case laminate) are both covered. One dataset row per book,
up to 100 books per run.

KDP's own site has a free cover calculator and free templates, one book at a time. This Actor is
for the other cases: a batch of books in one run, a script or automation that needs the numbers as
JSON, or an AI agent that calls it through the Apify API. It also puts the print cost and the royalty
calculator figures in the same row as the cover size, which KDP's calculator does not.

## Who it is for

- Self-publishers and low-content publishers who make many books in the same trim and need a new
  cover size every time the page count changes.
- Cover designers who want a template sized to the client's final page count before they start.
- Scripts, schedules and AI agents that check a book's numbers before an upload.

## What you get

For each book:

- One dataset row with the numbers (fields listed under Output).
- Unless `numbersOnly` is on, two files in the run's key-value store:
  - `001-<label>-template.pdf`: one page at the full cover size, vector, with the guides.
  - `001-<label>-template.png`: the same guides at `pngDpi` (300 by default), transparent background.
- `OUTPUT` in the key-value store: all rows as one JSON list.

The template is a guide layer only. It holds no title, no text of yours and no artwork: trim lines,
the bleed band, the spine edges, the spine text area (or "no spine text under 79 pages"), the text
safe areas 0.125 in inside the trim, and the barcode zone labelled "keep clear (barcode)". Labels sit
outside the trim or in thin type, in colours that cannot be taken for artwork, and the slug area says
to hide or delete the layer before you export the cover for upload. A hardcover template adds the
wrap round the boards and the hinges.

## Input

| Field | Type | Default | What it does |
|---|---|---|---|
| `books` | array of objects, required | one 6x9 sample | Up to 100 books. Each book has `trim`, `pages`, `paper`, `binding`, and optionally `label` and `listPriceUsd` (see below). |
| `numbersOnly` | boolean | false | Return the numbers without template files. Charged as `print-quote` instead of `cover-template`. |
| `pngDpi` | "300" or "150" | "300" | Resolution of the PNG template in DPI. The PDF is vector and has no resolution. |
| `marketplaces` | array of strings | ["US"] | Marketplace codes for the print cost and lowest list price in local currency: US, UK, DE, FR, ES, IT, NL, IE, BE, PL, SE, JP, CA, AU. |

Each book:

| Key | Values |
|---|---|
| `trim` | Paperback: 5x8, 5.06x7.81, 5.25x8, 5.5x8.5, 6x9, 6.14x9.21, 6.69x9.61, 7x10, 7.44x9.69, 7.5x9.25, 8x10, 8.25x6, 8.25x8.25, 8.5x8.5, 8.5x11, 8.27x11.69. Hardcover: 5.5x8.5, 6x9, 6.14x9.21, 7x10, 8.25x11. |
| `pages` | Whole number. An odd count is rounded up to the next even number and the row says so. |
| `paper` | white, cream, standard-color or premium-color. Hardcover: white or cream. Default white. |
| `binding` | paperback or hardcover. Default paperback. |
| `label` | Optional text up to 80 characters. Used in the file names, never drawn on the template. |
| `listPriceUsd` | Optional list price on Amazon.com, to get the royalty. |

Example input:

```json
{
  "books": [
    {"label": "Sample 6x9 paperback", "trim": "6x9", "pages": 120, "paper": "white",
     "binding": "paperback", "listPriceUsd": 9.99},
    {"label": "Sample 6x9 hardcover", "trim": "6x9", "pages": 200, "paper": "white",
     "binding": "hardcover", "listPriceUsd": 24.99}
  ],
  "marketplaces": ["US", "UK", "DE"]
}
```

## Output

One row per book. This is the first row of the sample run above, with the UK and DE marketplace
entries left out:

```json
{
  "index": 1,
  "label": "Sample 6x9 paperback",
  "binding": "paperback",
  "trim": "6x9",
  "paper": "white",
  "pages": 120,
  "error": null,
  "notes": [],
  "rulesReadOn": "2026-12-06",
  "pagesUsed": 120,
  "spineWidthIn": 0.27024,
  "spineWidthMm": 6.864,
  "bleedIn": 0.125,
  "spineTextAllowed": true,
  "coverWidthIn": 12.52024,
  "coverHeightIn": 9.25,
  "coverWidthPx": 3756,
  "coverHeightPx": 2775,
  "pngDpi": 300,
  "insideMarginMinIn": 0.375,
  "outsideMarginMinIn": 0.25,
  "outsideMarginMinWithBleedIn": 0.375,
  "interiorPageWithBleedIn": [6.125, 9.25],
  "printingCostUsd": 2.44,
  "minListPriceUsd": 4.88,
  "listPriceUsd": 9.99,
  "royaltyUsd": 3.55,
  "royaltyRate": 0.6,
  "marketplaces": [
    {"marketplace": "US", "site": "Amazon.com", "currency": "USD", "printingCost": 2.44,
     "minListPrice": 4.88, "note": null}
  ],
  "templatePdfKey": "001-sample-6x9-paperback-template.pdf",
  "templatePngKey": "001-sample-6x9-paperback-template.png"
}
```

A hardcover row has `bleedIn` null and adds `boardWidthIn`, `boardHeightIn`, `wrapIn` and `hingeIn`.
The sample 6x9 hardcover of 200 white pages gives a spine of 0.639376 in and a file of 14.21418 x
10.417323 in.

What the fields mean:

- `spineWidthIn`, `spineWidthMm`: pages x the paper's thickness per page (white 0.002252 in, cream
  0.0025, standard colour 0.002252, premium colour 0.002347); for a hardcover, KDP's board spine.
- `coverWidthIn`, `coverHeightIn`: bleed + back + spine + front + bleed, and bleed + trim + bleed, with
  a 0.125 in bleed. `coverWidthPx` and `coverHeightPx` are the same at `pngDpi`.
- `spineTextAllowed`: false under 79 pages, where KDP allows no spine text.
- `insideMarginMinIn`, `outsideMarginMinIn`, `outsideMarginMinWithBleedIn`, `interiorPageWithBleedIn`:
  the interior margins and page size KDP asks for at that page count, for the interior file.
- `printingCostUsd`, `minListPriceUsd`: black ink on Amazon.com; null for colour paper.
- `royaltyUsd`, `royaltyRate`: KDP's rate for that list price on Amazon.com (60%, or 50% for a low
  list price) x the list price, minus the print cost. Before tax, without expanded distribution.
- `error`: why a book could not be used, or null. A row with an error has no files and is not charged.
- `notes`: anything you should know, such as "121 pages rounded up to 122: KDP prints an even page
  count" or "no spine text under 79 pages".

## Pricing

Pay per event. You pay only for books that give a result; a row with an `error` is free.

| Event | When it is charged | Price |
|---|---|---|
| `cover-template` | One book with its numbers and its PDF and PNG template | $0.02 |
| `print-quote` | One book with its numbers only (`numbersOnly` on) | $0.002 |
| `apify-actor-start` | Once per run, set by Apify | $0.00005 |

Worked examples:

- A cover template costs $0.02. A run of 10 books with templates costs 10 x $0.02 = $0.20, plus the
  start event.
- 100 books with numbers only cost 100 x $0.002 = $0.20, plus the start event.
- Apify's Silver and Gold plans pay less for a template: $0.018 and $0.016.

If the run reaches the most you allowed it to spend, it stops before the next book, keeps what it has
made, and says so in the status message.

## How the checks work

- The trims, page ranges, paper thickness and margins are KDP's published tables, read on
  2026-12-06 and kept as tables in the code. Each row carries that date in `rulesReadOn`.
- A page count outside the trim's range, an unknown trim, or a paper KDP does not offer for that
  binding gives a row with `error` and no charge. The other books in the run go on.
- The tests check the sizes against KDP's formula, for example a 6x9 paperback of 120 white pages
  is 12.52024 x 9.25 in and an 8.5x11 paperback of 164 white pages is 17.619328 x 11.25 in, and check
  that each PDF page and each PNG has exactly the size in its row.
- Files are saved before the charge, so you never pay for a template that was not stored.

## Limits

- 100 books per run.
- Print cost, lowest list price and royalty are for black ink only; colour paper gives null there.
- The barcode zone is a conservative 2.5 x 1.6 in box, 0.25 in from the bottom trim and from the
  spine, on the back cover. On a hardcover the zone is 2.5 x 2.21 in, from the bottom edge of the
  board up, beside the hinge (0.394 in from the spine fold), so it reaches below the text safe area.
  KDP's page gives no exact size, so leave this box clear and check the KDP previewer before you
  publish.
- The template is laid out for left-to-right books: back cover on the left, front cover on the right.
  For a right-to-left book, flip it horizontally; the barcode zone is then a guess you should check in
  the KDP previewer.
- KDP rules as read on 2026-12-06. KDP can change them; the date is in every row.
- This Actor is not affiliated with Amazon or Kindle Direct Publishing.

## FAQ

**Is this AI-generated?** No: deterministic code. The same input always gives the same numbers and
the same files.

**Can I sell books made with it?** Yes, the PDFs and numbers it generates for you are yours to use,
including for books you sell.

**Is this affiliated with Amazon?** No. It is not affiliated with Amazon, and KDP's previewer has the
last word on any upload.

**Why is KDP's free calculator not enough?** For one book it is enough. This Actor is for many books
at once, for numbers you need as data, and for print cost and royalty in the same place.

**Does it make the cover art?** No. It makes the guide layer you put over your own artwork.

## KDP rules read on

2026-12-06: paperback and hardcover trim sizes and page ranges, spine thickness per page, cover size
with bleed, interior margins, print cost and royalty rates.

## Changelog

- 1.0 (2026-12-06): first version.
