# Book stores

Takes the finished KDP paperbacks made by `../puzzle-books` and prepares them for more stores
beside Amazon, without changing a single puzzle:

| Output folder | What it is | Where it goes |
|---|---|---|
| `lulu/<book>/` | `interior.pdf` and `cover.pdf` at Lulu's specifications, `listing.md` with every value to paste, previews | Lulu Bookstore only (no ISBN, no retail distribution, no proof copy) |
| `printables/<book>/` | home-print editions, US Letter and A4 | itch.io, Gumroad, Payhip |
| `printables/sampler/` | a free 13-page sampler from both books, with solutions | the same three stores, free |
| `stores/<store>/<product>/` | `page.md` (paste values, settings, files), the pictures at the store's pixel sizes | itch.io, Gumroad, Payhip |
| `prices.md`, `where.md`, `handover-he.md` | prices with the arithmetic, which edition goes where and why (with sources), the owner's Hebrew step list | the owner |

The owner opens the accounts, pastes, uploads and publishes; this code never touches a store.

## Run

Python 3.10 or newer with `reportlab`, `pypdf`, `pdfplumber`, `Pillow` and `fontTools`; poppler's
command-line tools (`pdftoppm`, `pdftotext`, `pdfinfo`, `pdffonts`); the Liberation fonts. The
generator in `../puzzle-books` is imported read-only, and no bytecode is written into it
(`--pkg` points at another copy of it: such a build is a dry run, and its verify step fails;
see below).

```
cd income/book-stores
python3 build.py --pb PAPERBACKS --out OUT --author "PEN NAME" --seller-country "COUNTRY" \
  --owner-notes NOTES.txt
python3 build.py --pb PAPERBACKS --pb2 BATCH2 --out OUT --author "PEN NAME" --wave 2 --garden-named
python3 build.py --verify OUT
python3 build.py --bird-names AOS_CHECKLIST.csv --pb PAPERBACKS
python3 -m unittest discover -s tests
```

- `PAPERBACKS` is the folder the KDP paperbacks were built into (`<book>/interior.pdf`,
  `cover.pdf`, `puzzles.json`, `build-info.json`, `metadata.json`, plus `registry.json` and the
  `sudoku-ladder-printable/` folder). It is only read.
- When `../puzzle-books` publishes the paperbacks into a new folder, rebuild with `--pb` pointing
  at that folder, then run `--verify`: verify never looks for a newer folder by itself.
- `OUT` must be outside this repository; the build refuses a folder inside it.
- `--author` must equal the paperbacks' author exactly; it is never stored in this folder.
- `--seller-country` (or the environment variable `BOOKSTORES_SELLER_COUNTRY`) names the seller's
  country in the store rules that depend on it (Payhip's business PayPal, IngramSpark's ISBN,
  Barnes & Noble Press). Without it `where.md` and the handover use general wording. It is never
  stored in this folder, and the verify step greps this folder for it.
- `--owner-notes` names a text file outside this repository with the owner's own notes, one per
  line (registration, permits: whatever applies to him). The build shows them, verbatim, as gate 0
  of the Hebrew handover; without the file the handover has no gate 0. Nothing about the owner's
  own situation is written in this folder, and the verify step greps it for such words.
- `--bird-names` compares the bird names printed in Birdwatcher's Word Search with the American
  Ornithological Society checklist CSV (download it from checklist.americanornithology.org,
  "Checklist CSV Export"). Run it before the store descriptions call them the AOS names; the
  code never downloads anything.
- Wave 2 adds *The Sudoku Ladder, Book 2*, *Garden Nonograms* (only with `--garden-named`, after the
  owner's naming check of its solutions) and the four-book bundle.

A build ends by running the verify step, which prints PASS or FAIL for every check and writes
`OUT/verify.json`; the exit code is 0 only if everything passed.

## What the build proves before it writes

- Every `puzzles.json`, interior and cover has the SHA-256 its `build-info.json` records; every
  puzzle is solved again by the generator and its fingerprint equals the paperback registry's.
- The generator still lays out each KDP interior byte for byte. A Lulu interior therefore
  differs from the paperback only by the margins asked for: the build checks the page count and
  that the reader text stays at 16 pt or more, and the verify step compares the text of every
  page with the KDP file (`pdftotext -raw`) and reads every puzzle back from the page
  (`pdfplumber`) against `puzzles.json`.
- Every text that sells a book whose paperback answers Yes to KDP's AI image question names the
  AI-made pictures in its AI line, and its itch.io page declares text and images
  (`config.AI_IMAGES`); otherwise the build stops.
- `build-info.json` records which generator made the folder: its path, whether it is this
  repository's `../puzzle-books`, the files the build ran on (the `puzzlebooks` modules it
  loaded, the package's data files, `books/`) and their SHA-256.

The verify step then also fails, and the folder must be rebuilt before upload, when:

- the folder was made by a copy of the generator (a dry run: only the repository's generator is
  kept, so only its build can be made again), or by none on record;
- a file the build ran on has changed since (an edit to a module the build never loads, such as
  the KDP handover, does not count);
- a paperback's `interior.pdf`, `cover.pdf`, `puzzles.json` or `metadata.json`, or the copied
  printable edition, has changed in the folder the build read (a paperback changed in its own
  folder). A paperback that `../puzzle-books` publishes into a new folder (`puzzle-books-v3`) is
  not looked for: the check reads only the folder on record, and its PASS line names it.

## Lulu rules used

From Lulu's Book Creation Guide (assets.lulu.com/media/guides/en/lulu-book-creation-guide.pdf)
and its revenue guide:

- Paperback spine = pages / 444 + 0.06 in; 0.125 in bleed; cover = 2 x trim width + spine + 0.25 in
  by trim height + 0.25 in.
- 0.5 in safety margin on the cover (the spine folds included). Spine text at least 0.125 in from
  each spine edge, none at 80 pages or fewer. No barcode area: it is optional off retail.
- Interior: no bleed, page size = trim, inside margin at least 0.5 in safety + 0.2 in gutter,
  recommended 0.625 in total at 61-150 pages and 1 in at 151-400 pages. The interiors here use
  1.00 in (The Sudoku Ladder, 164 pages) and 0.70 in (Birdwatcher's Word Search, 120 pages: 0.75 in
  would push the name lists below 16 pt), 0.5 in outside and bottom, and 0.55 in at the top so
  that every character box (pdfplumber measures the font box, not the ink) stays inside 0.5 in.
- Revenue = 0.80 x (list price - print cost); the list price must be at least twice the print
  cost. The print cost in `money.py` is an estimate fitted to Lulu's published examples; Lulu
  shows the real one before publishing, and `listing.md` says what to do if it is higher.

## Home-print editions

The Sudoku Ladder already has a printable edition made by the generator: it is copied byte for
byte. Other books are imposed: page 1 is the paperback's front design drawn again by the
generator's own code at the sheet size, with PRINTABLE EDITION on it and without any subtitle
clause that is true only of the paperback (the bird book's "in a Travel-Friendly Size"); page 2 a
page about printing, page numbers and the personal licence (for the bird book it also says that
page 3, the paperback's own title page, names the printed book's size); then every book page once, in order,
cut to its safe area and centred on the sheet at one scale for the whole file (never below 1.00,
never above 1.30). The pages stay vector (pypdf: a transformation and a clipping rectangle around
the page's own drawing). The free sampler's first page shows both printable covers, merged in as
vector drawings.

## Store pictures

Made only from renders of our own PDFs (`pdftoppm`) composed with Pillow; the text on them is
Liberation Sans. Sizes: itch.io cover 630 x 500 and screenshots 1200 px wide; Gumroad cover
1280 x 720 and thumbnail 600 x 600; Payhip 1200 x 1200. The four-book bundle's pictures are the
four printable covers side by side or 2 x 2, and its screenshots the four covers. Each store page
records the source pages of each picture, and the verify step checks that every picture a page
names is in its folder.

## Licences

| Used | Licence |
|---|---|
| reportlab | BSD 3-Clause |
| pypdf | BSD 3-Clause |
| pdfplumber (and pdfminer.six under it) | MIT |
| Pillow | MIT-CMU (HPND) |
| fontTools | MIT |
| poppler-utils (`pdftoppm`, `pdftotext`, `pdfinfo`, `pdffonts`), run as separate programs | GPL-2.0 or GPL-3.0 |
| Liberation Sans and Liberation Serif fonts, embedded in the PDFs and used on the pictures | SIL Open Font License 1.1 |

No stock pictures, no scraped images, nothing taken from another seller: every picture is drawn by
the generator's code or rendered from these PDFs.

## Layout

```
build.py              command line
bookstores/config.py  books, products, prices, fixed texts, store image sizes
bookstores/money.py   Lulu spine, cover, cost estimate, revenue; net per sale on each store
bookstores/pkg.py     loads the generator read-only and re-proves each paperback
bookstores/lulu.py    Lulu interior (margins) and cover (geometry, spine text)
bookstores/impose.py  book pages on US Letter / A4 sheets
bookstores/pages.py   the printable cover, the readme page, the sampler's first and last pages
bookstores/images.py  store pictures
bookstores/texts.py   store page texts, Lulu listing, wording rules
bookstores/birdnames.py  printed bird names against the AOS checklist CSV
bookstores/docs.py    prices.md, where.md, handover-he.md
bookstores/run.py     the build
bookstores/verify.py  the checks on a finished OUT folder
tests/                unit tests (no network)
```
