# Puzzle books

A generator for print-ready puzzle books, written for Amazon KDP paperbacks (US marketplace,
English) and for a printable PDF pack. Everything is made by code from a seed: the puzzles, the
interior PDF, the full-wrap cover PDF and the listing text.

Two books are defined:

| Book | What it is | Trim | Pages |
|---|---|---|---|
| `sudoku-ladder` | *The Sudoku Ladder*: 120 large-print sudoku in five rungs, graded by the hardest solving technique each one needs, with a lesson and a worked example before every rung | 8.5 x 11 in | 164 |
| `birdwatcher` | *Birdwatcher's Word Search*: 90 large-print word searches of North American birds, grouped by habitat | 6 x 9 in | 120 |

`sudoku-ladder-printable` turns the sudoku book into two PDFs for home printing, US Letter and A4.

## Run

Python 3.10 or newer, `reportlab`, and the Liberation fonts (Debian/Ubuntu package
`fonts-liberation`). `poppler-utils` is optional: with it the build also writes PNG previews and
records what `pdfinfo` and `pdffonts` say.

```
cd income/puzzle-books
python3 build.py --book sudoku-ladder --out OUT --author "PEN NAME" --seed SEED_A
python3 build.py --book birdwatcher   --out OUT --author "PEN NAME" --seed SEED_B
python3 build.py --book sudoku-ladder-printable --out OUT --author "PEN NAME"
```

- `OUT` is any folder outside this project. The build refuses a folder inside it: finished books
  are products, not source.
- The seed can also come from the environment variable `PUZZLE_SEED`. The same seed rebuilds the
  same book, byte for byte, whatever `--jobs` is. **Do not commit real seeds**: this repository is
  public, and a seed is all anyone needs to rebuild a book. The seed used is written only to
  `OUT/<book>/build-info.json`.
- `--author` is printed on the title page, the copyright page, the cover and the spine. It must be
  the same name that goes into KDP's author field.
- `--year` sets the copyright year (default: this year). `--font-dir` points at the fonts if they
  are not in a system font folder. `--jobs` sets the worker processes for sudoku generation.
- The sudoku book takes one to three minutes on four cores, the bird book about half a minute.

What a build writes:

```
OUT/registry.json                    fingerprints of every puzzle ever built into OUT
OUT/<book>/interior.pdf              the manuscript to upload
OUT/<book>/cover.pdf                 back + spine + front, sized for the real page count
OUT/<book>/metadata.md               paste-ready listing: title, description, 7 keywords,
                                     categories, print settings, price arithmetic, AI answers
OUT/<book>/metadata.json             the same for programs
OUT/<book>/puzzles.json              every puzzle with its solution
OUT/<book>/build-info.json           seed, versions, file sizes and hashes, checks passed
OUT/<book>/previews/*.png            cover and four pages, to look at before uploading
OUT/sudoku-ladder-printable/         sudoku-ladder-letter.pdf, sudoku-ladder-a4.pdf, listing.md,
                                     three 1200 px preview images
```

## Tests

```
cd income/puzzle-books && python3 -m unittest discover -s tests
```

The tests use no network. They build small books in a temporary folder and take well under a
minute. The PDF tests are skipped when the Liberation fonts are missing.

## How it works

| File | Job |
|---|---|
| `puzzlebooks/sudoku.py` | backtracking solution counter (stops at 2), random full grids, canonical form for the duplicate check, and the generator: it removes mirrored pairs of clues while a technique-limited solver can still finish the puzzle |
| `puzzlebooks/grader.py` | a solver that works like a person: pencil marks and ten named techniques in five levels, never a guess. A puzzle's rung is the hardest level it needs; a puzzle the techniques cannot finish is rejected |
| `puzzlebooks/wordsearch.py` | word placement by a small backtracking search, filler letters, and the fairness checks |
| `puzzlebooks/books.py` | turns a book definition and a seed into the book's puzzles; picks worked examples and hints |
| `puzzlebooks/kdp.py` | KDP arithmetic: printing cost, royalty, minimum price, spine width, cover size, gutter |
| `puzzlebooks/layout.py` | reportlab plumbing; every page records what is drawn and refuses anything outside the safe area |
| `puzzlebooks/pdf_interior.py` | the interiors |
| `puzzlebooks/pdf_cover.py` | the covers; refuses text near the trim or in the barcode zones; keeps the birds on the word-search cover off the circled sample words |
| `puzzlebooks/art.py` | the drawings (a ladder of sudoku cells, swallows from Bezier curves, letter grids) and the rule that finds each bird of a flock a free spot |
| `puzzlebooks/metadata.py` | the listing and its rule checks |
| `puzzlebooks/pdfcheck.py` | reads the finished PDFs back: page count, page sizes, embedded fonts, no images, no RGB |
| `puzzlebooks/registry.py` | refuses a puzzle that already belongs to another book |
| `books/*.json` | the book definitions and all their text; `books/birds.json` is the bird list |
| `tools/verify_birds.py` | compares the bird list with an official checklist file you download |

### Sudoku: uniqueness and difficulty

- Uniqueness is proved twice. The generator only keeps a clue removal if the rule-based solver
  still finishes the puzzle, and that solver only makes forced deductions. Then an independent
  depth-first counter confirms exactly one solution. The build re-proves all puzzles from the
  stored strings before it writes a PDF.
- Difficulty is a plain rule, not a feeling. Levels: 1 naked single; 2 hidden single; 3 pointing,
  claiming, naked pair, hidden pair; 4 naked triple, hidden triple; 5 X-wing, Y-wing. The solver
  always tries the easiest technique first. Because every technique only removes candidates that
  cannot be right, the techniques up to a level reach the same end state in any order, so "needs
  level N" means exactly: the levels below N get stuck and the levels up to N finish. Inside a
  rung, puzzles are sorted by score, the sum of the step weights in `grader.WEIGHT`.
- Givens are removed in pairs with half-turn symmetry. Rung 1 keeps 38-42 clues, rung 2 keeps
  32-36; the higher rungs are dug until the allowed techniques no longer finish the puzzle.
- No two puzzles share a solution grid, even after turning the page or renaming the digits.

### Word search: fairness

- Every listed name is in its grid exactly once (all eight directions are scanned).
- No other name from the book's list appears by accident, and no word from the offensive-word
  list appears unless it lies wholly inside a listed name (a real bird is called Dickcissel).
  The list is `puzzlebooks/blocklist.rot13.txt`, ROT13-encoded so the words are not shown in clear.
- Puzzles 1-30 run across and down. Puzzles 31-60 add diagonals, 61-90 add backwards words. Bird
  names are long (12 letters on average) and fill two thirds of a 15 x 15 grid, so the builder
  works to a wish list and eases it when a set of names cannot be laid out: four names on the
  rarer of the two axes in puzzles 1-30 (a few short names stand in a corner so the long ones
  keep whole lines), three diagonal names from puzzle 31, four backward names from puzzle 61.
  `build-info.json` records the fewest of each that the book really has.
- Two parallel names never show the same letters side by side (COMMON under COMMON).
- Names are dealt like a shuffled deck per habitat: no bird returns before all the others have
  appeared, never twice in one puzzle or in two puzzles in a row.
- The book says in print that every bird turns up in two or three puzzles. The definition
  carries that as `"uses_per_bird": [2, 3]`, and the build refuses section sizes that break it.
  This is why the habitat sections cannot all be the same size: the shore list has 94 birds and
  the prairie list 33. With 10, 10, 14, 18, 8, 10, 10 and 10 puzzles every bird is used two or
  three times; ten or twelve puzzles in every section would show 34 shore birds once and the
  prairie birds four times.
- The puzzles are easy for a practised solver, and the description says so: a 15-letter name
  fills a whole line of a 15 x 15 grid. An idea for a later edition, not built: a 16 x 16 grid
  with 0.30 in cells and 16 pt letters is as wide (4.8 in) and adds 31 filler cells.

### The word-search cover

The front shows a small solved grid with swallows on it. A bird may only take the place of
filler letters: `art.place_flock` moves each bird to the nearest spot where its bounding box
touches no cell and no loop of a circled word (and no other bird), draws it smaller when there
is no such spot within four cells, and leaves it out if nothing fits. Filler letters under a
bird are not drawn, so no letter is cut in two.

### The bird list

`books/birds.json` holds 415 English names of birds of the United States and Canada, written by
hand and grouped by habitat. Every name was compared with the species list of the American
Ornithological Society's Check-list of North and Middle American Birds as downloaded on
2026-12-06: all were found, none is marked accidental, extinct or Hawaii-only. The checklist file
is not part of this project. To repeat the comparison, download the species CSV from
checklist.americanornithology.org and run `python3 tools/verify_birds.py FILE.csv`. Names change
(Great Egret became American Egret, the Willet was split): re-run it before each new edition.

## KDP numbers

All in `puzzlebooks/kdp.py`, with the help-page addresses they came from, as read on 2026-12-06:
trim sizes and margins, cover size (bleed 0.125 in, spine 0.002252 in per page on white paper),
printing cost (flat up to 108 pages, then 1.00 USD + 0.012 or 0.017 USD per page), royalty (60% at
9.99 USD and above, 50% below), minimum list price. They can change: compare `metadata.md` with
the price page in the KDP account on the day of upload.

One reading is ours: KDP's table gives the flat cost for "24-110" pages and the per-page cost
from 110. Page counts are even, so the code uses the flat cost up to 108 pages and the per-page
cost from 110.

## Honest limits

- The text (instructions, lessons, the grouping of the bird list, back covers, descriptions)
  was drafted with an AI assistant and edited. `metadata.md` gives the answer for KDP's AI
  question: text yes, images no. It names the AI-drafted parts of that one book, taken from
  `"ai_text_parts"` in the book definition; a book without that entry does not build. The
  puzzles and all drawings come from ordinary deterministic code.
- "Large print" is our own rule (every text the reader needs is 16 pt or larger). KDP's rule
  for its Large print box was not found; `metadata.md` says what to change if KDP asks for more.
- No claim about memory, brain health or any medical benefit is made anywhere, and none should
  be added.
- Puzzle counts on the cover and in the description are filled in from the real book, and the
  build fails if they disagree.
- Category names in `metadata.md` are suggestions; KDP's picker was not checked.

## Licences

| Thing | Licence | How it is used |
|---|---|---|
| Code, book definitions, word list, drawings in this folder | same as the repository | - |
| reportlab 5 (PDF library) | BSD 3-Clause | imported; install with `pip install reportlab` |
| Liberation Sans, Liberation Serif (fonts) | SIL Open Font License 1.1 | embedded as subsets in the PDFs, which the licence allows for documents that are sold; the font files are not distributed |
| poppler-utils (`pdftoppm`, `pdfinfo`, `pdffonts`) | GPL | optional, called as separate programs for previews and a second opinion |
| AOS Check-list of North and Middle American Birds | published by the American Ornithological Society | consulted to check bird names; not copied into the project |

No image, photo, clip-art, sound or third-party text is used. The cover art is drawn by
`puzzlebooks/art.py`.

## Adding a book

Write a new `books/<slug>.json` with a different theme, audience or format, give it its own
seed, and build into the same `OUT`: the registry then proves it shares no puzzle with the books
before it. KDP accepts at most two new titles per format a week, and near-identical books risk
the account, so each book must stand on its own.
