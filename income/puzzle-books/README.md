# Puzzle books

A generator for print-ready puzzle books, written for Amazon KDP paperbacks (US marketplace,
English) and for a printable PDF pack. Everything is made by code from a seed: the puzzles, the
interior PDF, the full-wrap cover PDF and the listing text.

Four books are defined:

| Book | What it is | Trim | Pages |
|---|---|---|---|
| `sudoku-ladder` | *The Sudoku Ladder*: 120 large-print sudoku in five rungs, graded by the hardest solving technique each one needs, with a lesson and a worked example before every rung | 8.5 x 11 in | 164 |
| `birdwatcher` | *Birdwatcher's Word Search*: 90 large-print word searches of North American birds, grouped by habitat | 6 x 9 in | 120 |
| `sudoku-ladder-2` | *The Sudoku Ladder, Book 2*: 100 large-print hard sudoku in rungs 6 to 10 (skyscrapers and two-string kites, swordfish, XYZ-wings and W-wings, simple coloring, XY-chains), two lesson pages before every rung | 8.5 x 11 in | 142 |
| `garden-nonograms` | *Garden Nonograms*: 100 large-print picture logic puzzles of garden subjects in five levels from 10 x 10 to 20 x 20, each solvable one line at a time | 8.5 x 11 in | 128 |

`sudoku-ladder-printable` turns the sudoku book into two PDFs for home printing, US Letter and A4.

From a finished paperback folder the generator also makes, without touching it:

- a KDP **hardcover** of each book (case laminate): the same puzzles, an interior for the hardcover
  trim (8.25 x 11 in for the sudoku book, because KDP prints no 8.5 x 11 hardcover; 6 x 9 in for
  the bird book), a cover sized by KDP's hardcover formula (wrap, boards, hinge, spine), and the
  listing with its price;
- **A+ Content** for each book: five modules, the pictures at KDP's pixel sizes (crops of the real
  pages and drawings made with the cover's own code) and the texts, checked against the A+ rules;
- the **series** page text and the **Author Central** biography for the pen name;
- the **list price of every edition in every Amazon marketplace** KDP prints for, with the
  royalty, and whether Expanded Distribution is open and worth turning on;
- the owner's **Hebrew addendum**: every field to fill in KDP, in order, with the values to paste.

## Run

Python 3.10 or newer, `reportlab`, and the Liberation fonts (Debian/Ubuntu package
`fonts-liberation`). `poppler-utils` is optional: with it the build also writes PNG previews and
records what `pdfinfo` and `pdffonts` say.

```
cd income/puzzle-books
python3 build.py --book sudoku-ladder --out OUT --author "PEN NAME" --seed SEED_A
python3 build.py --book birdwatcher   --out OUT --author "PEN NAME" --seed SEED_B
python3 build.py --book sudoku-ladder-printable --out OUT --author "PEN NAME"
python3 build.py --book sudoku-ladder-2  --out OUT --author "PEN NAME" --seed SEED_C
python3 build.py --book garden-nonograms --out OUT --author "PEN NAME" --seed SEED_D --pictures LIBRARY.json
```

- `garden-nonograms` needs the picture library: `--pictures` or the environment variable
  `PUZZLE_PICTURES`. **The library is not in this repository**, for the same reason the seeds
  are not: the puzzles follow directly from the pictures. Its format is
  `{"pictures": [{"name": "Hedgehog", "rows": ["..##..", ...]}, ...]}`, square pictures of
  10, 15 or 20 squares, `#` shaded and `.` empty. The repository holds only
  `books/garden-demo-pictures.json`: the how-to example and the two cover pictures, which are
  never puzzles in the book.
- Build a new book into the folder that already holds the earlier ones (or copy their
  `registry.json` there first): the build then refuses any puzzle another book already has,
  and the sudoku generator skips solution grids that another book uses.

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

The owner's page for the paperbacks (Hebrew, every value read from their files), then the
hardcovers and the extras, from the finished paperbacks in `PB` (read only) into another folder:

```
python3 build.py --handover --out PB
python3 build.py --book all --edition hardcover --from PB --out OUT2 --author "PEN NAME"
python3 build.py --extras --from PB --out OUT2 --author "PEN NAME"
```

- `--handover` writes `PB/handover-he.md` (`--book all` writes it too): for each paperback, the
  KDP form field by field, its price in every marketplace, and the steps to update a book that is
  already on the Bookshelf. File names start at `PB`'s parent folder (`v2/PB/...`), so a rebuilt
  folder is never taken for an earlier one of the same name. `--extras` refuses to run while that
  page is missing or out of date, because the addendum sends the owner to it first.

- `--from` is the folder the paperbacks were built into. The hardcover reads each book's
  `puzzles.json`, checks it against the paperback's `build-info.json` (SHA-256) and `registry.json`
  (puzzle fingerprints), re-proves every puzzle, and refuses to build if anything differs. It writes
  no registry: the puzzles belong to the paperback. Both `--from` and `--out` must be outside the
  repository, and `--out` must not be inside `--from`.
- `--author` must be the paperback's author exactly (KDP links the two editions only when title
  and author match); left out, the paperback's is used. The pen name does not belong in this
  repository: pass it on the command line.
- The series: the two sudoku books form one ordered KDP series, The Sudoku Ladder (`books/series.json`
  names it and lists the books by number and the books that stand alone). A book in it carries
  `"series": {"name": ..., "number": N}` in its JSON: its description (paperback and hardcover)
  ends with "The Sudoku Ladder, Book N." and its A+ module 5 is "Book One of The Sudoku Ladder"
  with the series text. A book outside it stands alone; its `"aplus"."text"` gives its own module 5.
  The comparison chart is made of covers already built, so a book of the series that is not in it
  (Book 2 for Book 1's chart) gets a line in the A+ paste sheet and in the addendum: add it once
  it is live. `--series` is optional: when given it must equal the name in `books/series.json`. The series is
  not printed in the book: the hardcover copyright page says only "Hardcover edition." (a book's
  `"hardcover"."copyright_extra"` lines print it only if one holds `{series}`).
- `--extras` needs both hardcovers in `OUT2` first. Pillow and poppler's `pdftoppm` and
  `pdftotext` are required for it (the A+ pictures are rendered pages).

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
OUT/garden-nonograms/previews/solutions-sheet.png
                                     all 100 solution pictures, numbers only, for the naming
                                     check (someone names each picture without the book)
OUT/sudoku-ladder-printable/         sudoku-ladder-letter.pdf, sudoku-ladder-a4.pdf, listing.md,
                                     three 1200 px preview images
OUT/handover-he.md                   the owner's page for the paperbacks in OUT (--handover)

OUT2/<book>-hardcover/               interior.pdf, cover.pdf, metadata.md, metadata.json,
                                     build-info.json, previews/*.png (cover, copyright page, 4 pages)
OUT2/aplus/<book>/                   m1-overlay-1940x600.png, m1-overlay-alt-1940x600.png (the
                                     same banner with no digits or letters, for a resubmission),
                                     m2-three-{1,2,3}-600x600.png, m3-left-600x600.png,
                                     aplus.json, aplus.md (paste sheet)
OUT2/aplus/compare/                  each front cover, 300 x 600 and 150 x 300, for the comparison chart
OUT2/prices.json, prices.md          4 editions x every marketplace: printing cost, lowest price,
                                     list price, rate, royalty; Expanded Distribution decision
OUT2/series.json, series.md          the ordered series (name, books by number, the books that stand
                                     alone, description), Author Central biography
OUT2/handover-he-addendum.md         the owner's steps in Hebrew, every value read from the files above;
                                     file names are relative to OUT2's parent, because OUT2 is sent
                                     to the owner as a folder or a zip
```

## Tests

```
cd income/puzzle-books && python3 -m unittest discover -s tests
```

The tests use no network. They build small books in a temporary folder and take about a
minute. The PDF tests are skipped when the Liberation fonts are missing, the A+ picture tests
when poppler is missing. `tests/test_hardcover.py` holds SHA-256 hashes of small paperbacks made
before the hardcover work: a change that moves one byte of a paperback fails it.

## How it works

| File | Job |
|---|---|
| `puzzlebooks/sudoku.py` | backtracking solution counter (stops at 2), random full grids, canonical form for the duplicate check, and the generator: it removes mirrored pairs of clues while a technique-limited solver can still finish the puzzle |
| `puzzlebooks/grader.py` | a solver that works like a person: pencil marks and named techniques in ten levels, never a guess. A puzzle's rung is the hardest level it needs; a puzzle the techniques cannot finish is rejected. It stops at level 5 unless asked for more, so Book 1 is graded exactly as before |
| `puzzlebooks/nonogram.py` | clues, the three line rules (B, S, F), the one-line-at-a-time solver with its step record, the grader, an independent solution counter and the fingerprint |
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
| `puzzlebooks/hardcover.py` | the hardcover listing: the paperback's, with the hardcover trim, price, closing lines and series; checks that the editions stay linked |
| `puzzlebooks/aplus.py` | A+ Content: texts, the rule check (caps, banned words, digits under ten, links, capitals), page crops that never cut a word, drawn module pictures, size and colour checks |
| `puzzlebooks/extras.py` | prices for every marketplace, Expanded Distribution, series and biography texts, the comparison chart, and the `--extras` build |
| `puzzlebooks/handover.py` | the owner's Hebrew pages (the paperbacks' page and the addendum), and the checks that they hold every pasted value verbatim |
| `books/series.json` | the one ordered series (name, books by number, the books that stand alone), its description and A+ text, and the biography template (`{author}` and the bird count are filled in at build time) |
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

### The Sudoku Ladder, Book 2: levels 6 to 10

| Level | Techniques (exact rules in `grader.py`) | Quota inside the rung |
|---|---|---|
| 6 | skyscraper; two-string kite | at least 7 puzzles each |
| 7 | swordfish (three rows confined to three columns, or the other way round) | all 20 |
| 8 | XYZ-wing; W-wing | at least 6 each |
| 9 | simple coloring on one digit: the wrap (two cells of one color see each other) and the trap (a cell outside the chain sees both colors) | at least 6 each |
| 10 | XY-chain of four or more cells with two marks each | all 20 |

- Every technique only removes candidates that cannot be right, so the grading rule of Book 1
  holds: the levels below the rung get stuck, the levels up to it finish. Clues are dug down to
  20 at the least while a solver limited to the rung can still finish.
- The worked examples are real steps of real puzzles of the rung. The diagrams show pencil marks
  at 15 pt or larger; a solid line joins two marks of which one must be right (a strong link), a
  dashed line two marks that cannot both be right (a weak link).
- No puzzle of Book 2 uses a solution grid of Book 1 (canonical form, eight turns and digit
  renaming): the generator skips them and the registry refuses them. The puzzle on the back cover
  is generated separately and is not in the book.
- Generation takes about six minutes on four cores; swordfish and wrap puzzles are the rare ones.

### Nonograms: three line rules, five levels

A nonogram is solved one line at a time. `nonogram.py` has three line rules, from the easiest:

- **B, counting from the ends**: push the blocks as far left and as far right as they go,
  respecting the line ends and the squares already crossed off but not the shaded ones; shade
  what one block covers in both positions, cross off what no block reaches. A line whose shaded
  squares already add up to its clue is finished.
- **S, simple**: the same, but both placements must also cover every shaded square already found
  (shaded squares "pull" blocks).
- **F, full**: over all placements that agree with the known squares, a square that is the same in
  every one is decided (dynamic programming).

B decides no more than S, and S no more than F; all three only decide squares that are the same
in every solution of the line, so a finished grid has exactly one solution. `count_solutions`
proves it a second time with its own line test, its own propagation and backtracking, and must
return exactly one solution equal to the picture.

Levels: 1 = 10 x 10, rule B alone finishes; 2 = 15 x 15, B finishes; 3 = 15 x 15, B stalls and
S (or F) is needed; 4 = 20 x 20, B finishes; 5 = 20 x 20, B stalls. A picture the three rules
cannot finish is rejected, and so is one whose clues do not fit beside the grid at 16 pt, and
one with more empty rows and columns than the book allows for its size (`max_empty_lines` in the
book file: 2 at 10 x 10, 3 at 15 x 15 and 20 x 20), since a padded picture plays like a smaller grid.
Why B and not "S alone" for the easy levels: S already uses every shaded square, and on the
pictures drawn for the book it nearly always finishes on its own (5 of the 119 in the current
library need F), so
"S stalls, F finishes" would leave levels 3 and 5 empty. Measured on random lines of up to ten
squares, S decides more than B on about one line in five, F more than S on about one in fifty.

The pictures were drawn for the book as pixel grids (shapes placed in code, then edited square
by square) by an AI assistant: the listing says so (images: yes). No picture is traced or copied,
none shows letters, brands, logos or characters, and no two are the same under the eight turns
and mirrors. The seed picks each level's pictures. A subject never repeats inside a level; a
subject the book already has (a second acorn, drawn bigger) is taken only when the level has run
out of new subjects. `check_nonograms` re-checks both rules on the stored puzzles.

## KDP numbers

All in `puzzlebooks/kdp.py`, with the help-page addresses they came from, as read on 2026-12-06:
trim sizes and margins, cover size (bleed 0.125 in, spine 0.002252 in per page on white paper),
printing cost (flat up to 108 pages, then 1.00 USD + 0.012 or 0.017 USD per page), royalty (60% at
9.99 USD and above, 50% below), minimum list price. They can change: compare `metadata.md` with
the price page in the KDP account on the day of upload.

One reading is ours: KDP's table gives the flat cost for "24-110" pages and the per-page cost
from 110. Page counts are even, so the code uses the flat cost up to 108 pages and the per-page
cost from 110.

The same file holds, with their help-page addresses, as read on 2026-12-06:

- **Every marketplace**: paperback and hardcover printing costs per region (US, UK, EU, PL, SE,
  JP, CA, AU for paperback; US, UK, EU, PL, SE for hardcover), the 50% / 60% price thresholds per
  currency (SEK differs between the formats), the gaps where KDP states no rate (refused), the
  lowest price rule and the maximum list prices. `price_table(book, pages, binding)` gives one
  row per marketplace; the list prices are set in each book definition under `"list_prices"`.
  Hardcovers are not sold on Amazon.co.jp or Amazon.com.au; Amazon.ca gets them through Amazon.com.
- **Hardcover covers**: KDP publishes no formula, so ours is fitted to KDP's public cover
  calculator and reproduces every sample to its three decimals: wrap 15 mm; boards = trim + 5 mm
  by trim + 6 mm; spine = pages x 0.002252 in (white paper) + 4.8 mm; hinge 10 mm. Text keeps
  0.635 in inside every board edge and 0.55 in from each spine fold; the barcode zones (lower
  right of the back board, where KDP prints its barcode, and the mirror corner) stay empty.
- **Expanded Distribution**: not offered for hardcovers; open by trim for the 6 x 9 and 8.5 x 11
  paperbacks, but KDP lists puzzle books among the content it does not accept there, so it stays off.

## Honest limits

- The text (instructions, lessons, the grouping of the bird list, back covers, descriptions)
  was drafted with an AI assistant and edited. Every book also answers images: yes, with its own
  note in `"ai_images"`: the *Garden Nonograms* pictures were designed by an AI assistant, and
  the covers of the other three books were laid out by an AI assistant as drawing code.
  `metadata.md` gives the answer for KDP's AI question: text yes, images as `"ai_images"` says
  (no when a book has none). It names the AI-drafted parts of that one book, taken from
  `"ai_text_parts"` in the book definition; a book without that entry does not build. The
  puzzles, and the diagrams and grids drawn from them, come from ordinary deterministic code.
- "Large print" is our own rule (every text the reader needs is 16 pt or larger). KDP's rule
  for its Large print box was not found; `metadata.md` says what to change if KDP asks for more.
- No claim about memory, brain health or any medical benefit is made anywhere, and none should
  be added.
- Puzzle counts on the cover and in the description are filled in from the real book, and the
  build fails if they disagree.
- Category names in `metadata.md` are suggestions; KDP's picker was not checked.
- Not readable without an account, so assumed and marked in the files: the A+ per-module
  character limits (our caps are far below the reported ones), the position of the overlay text
  box (the left 45% of that picture is kept plain), the series-description limit (we stay under
  1,000), the Author Central biography rules, the CAD price of a hardcover, and the exact names
  of KDP's buttons.
- The A+ comparison-chart pictures are the paperback covers; their small subtitle text cannot
  reach the 28 px we ask of every other A+ picture.

## Licences

| Thing | Licence | How it is used |
|---|---|---|
| Code, book definitions, word list, drawings in this folder | same as the repository | - |
| reportlab 5 (PDF library) | BSD 3-Clause | imported; install with `pip install reportlab` |
| Liberation Sans, Liberation Serif (fonts) | SIL Open Font License 1.1 | embedded as subsets in the PDFs, which the licence allows for documents that are sold; the font files are not distributed |
| poppler-utils (`pdftoppm`, `pdfinfo`, `pdffonts`, `pdftotext`) | GPL | called as separate programs for previews and a second opinion; required for the A+ pictures |
| Pillow 12 (image library) | MIT-CMU (HPND) | imported by the A+ code to crop, resize and save PNG; install with `pip install pillow` |
| AOS Check-list of North and Middle American Birds | published by the American Ornithological Society | consulted to check bird names; not copied into the project |

No image, photo, clip-art, sound or third-party text is used. The cover art is drawn by
`puzzlebooks/art.py`. The nonogram pictures are original pixel grids made for the book (see
above); the full library is kept out of this public repository.

## Adding a book

Write a new `books/<slug>.json` with a different theme, audience or format, give it its own
seed, and build into the same `OUT`: the registry then proves it shares no puzzle with the books
before it. KDP accepts at most two new titles per format a week, and near-identical books risk
the account, so each book must stand on its own.
