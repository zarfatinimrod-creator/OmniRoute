# Puzzle Book Interior Generator for KDP Authors

Builds a complete, print-ready puzzle book interior as one PDF for KDP: title page, copyright page,
contents page, a page of rules per puzzle type, numbered puzzles one per page, an answer key, page
numbers, and the KDP interior margins for the final page count. It is a sudoku generator that grades
each puzzle by the hardest solving technique it needs (10 levels), a word search generator that
hides your own word lists, and a nonogram generator that draws its puzzles from your own pictures.
Every puzzle is proven to have exactly one solution before it goes in the book. It also returns the
matching cover template for the final page count at no extra charge. One puzzle per page, drawn as
large as the page allows, black ink only. For a large print book choose 8.5x11: word-search letters
are set at 16 to 23 pt there and 10 to 15 pt on 6x9 (the longer the word list, the smaller), and
nonogram clues at 14.5 to 15 pt there but about 10 pt on a 20 x 20 grid on 6x9. No generative AI
anywhere.

## Who it is for

- KDP authors and low-content publishers who make puzzle books and want a whole interior, not a pile of
  puzzle pages to lay out by hand.
- Publishers of themed books (holidays, hobbies, places) who already have the word lists and the
  pixel pictures and need them turned into checked puzzles with an answer key.
- Scripts and AI agents that build books through the Apify API.

## What you get

In the run's key-value store:

- `interior.pdf`: the whole interior, ready to upload. The page count is even and at least 24
  (76 for a hardcover); notes pages are added if needed. The inside margin is KDP's minimum for the
  final page count plus 2 pt, so no line reaches it. Fonts are embedded, everything is vector and
  black, nothing crosses the safe area.
- `cover-template.pdf` and `cover-template.png`: a full-wrap cover template for this page count,
  trim, paper and binding (guides only, for your own artwork). Off with `coverTemplate`.
- `puzzles.json`: every puzzle with its solution, the same as the dataset.
- `OUTPUT`: a summary: seed, page count, gutter, counts per type, the checks that passed, anything
  rejected and why, the cover numbers, and what was charged.

In the dataset: one row per puzzle (fields under Output).

Page order: title page, copyright page, contents page, rules pages, sudoku (easiest first), word
searches, nonograms, solutions, notes pages if any. Solutions are labelled with the puzzle numbers:
sudoku four to a page, nonograms six, word searches four on 6x9 and six on the 11 in tall trims.
Each puzzle row in the dataset gives the page of its puzzle and of its answer.

## Input

| Field | Type | Default | What it does |
|---|---|---|---|
| `title` | string, required | | Printed on the title page. Up to 80 characters. |
| `subtitle` | string | | Optional, printed under the title. |
| `author` | string, required | | Printed on the title page and in the copyright line. |
| `year` | integer | current year | Year of the copyright line. |
| `binding` | paperback or hardcover | paperback | A KDP hardcover needs at least 76 pages; notes pages are added to reach it. |
| `trim` | 6x9, 8.5x11 or 8.25x11 | 6x9 | 6x9 for either binding, 8.5x11 for paperback, 8.25x11 for hardcover. |
| `paper` | white or cream | white | Changes the spine width of the cover template; the interior is black ink either way. |
| `sudoku` | object | none | `{"count": 40, "minLevel": 1, "maxLevel": 5}`: count 0 to 200, levels 1 to 10. Spread evenly over the levels, printed easiest first. |
| `wordSearches` | array | none | Up to 200 lists, each `{"title": "...", "words": [...]}` with 8 to 24 words of 4 to 15 letters A to Z (spaces, hyphens and apostrophes are left out of the grid). Each list becomes one 15 x 15 grid. |
| `wordSearchDirections` | forward, diagonal or all | all | Across and down only; across, down and diagonal; or all eight directions, backwards too. |
| `nonograms` | array | none | Up to 100 pictures, each `{"name": "...", "rows": ["..##..", ...]}`: `#` filled, `.` empty, square, 10, 15 or 20 squares a side. |
| `seed` | string | random | Same seed and same input give the same PDF, byte for byte. Empty means a new random seed, returned in `OUTPUT`. |
| `includeHowTo` | boolean | true | One page of rules per puzzle type. |
| `coverTemplate` | boolean | true | A cover template for the final page count, at no charge. |

Sudoku levels follow the hardest technique a puzzle needs: 1 single candidate, 2 hidden single,
3 pointing, claiming and pairs, 4 triples, 5 X-wing and Y-wing, 6 skyscraper and two-string kite,
7 swordfish, 8 XYZ-wing and W-wing, 9 simple coloring, 10 XY-chain.

Example input (the sample run):

```json
{
  "title": "Puzzle Book",
  "subtitle": "Sudoku, word search and picture puzzles",
  "author": "Your Name",
  "year": 2026,
  "trim": "6x9",
  "binding": "paperback",
  "paper": "white",
  "seed": "sample-2026-12-06",
  "sudoku": {"count": 40, "minLevel": 1, "maxLevel": 5},
  "wordSearches": [
    {"title": "Fruit", "words": ["apple", "apricot", "banana", "blueberry", "cherry", "grape",
                                 "lemon", "mango", "orange", "papaya", "peach", "pear"]}
  ],
  "nonograms": [
    {"name": "Cup", "rows": ["..........", "..........", "########..", "########..",
                             "##########", "########.#", "##########", "########..",
                             ".######...", "##########"]}
  ]
}
```

The sample run had 20 word lists and 6 pictures; two are shown here.

## Output

`OUTPUT` from the sample run (the `cover` block shortened):

```json
{
  "seed": "sample-2026-12-06",
  "title": "Puzzle Book",
  "author": "Your Name",
  "binding": "paperback",
  "trim": "6x9",
  "paper": "white",
  "pages": 88,
  "gutterIn": 0.375,
  "notesPages": 0,
  "solutionsStartPage": 73,
  "counts": {"sudoku": 40, "wordSearch": 20, "nonogram": 6, "standardPuzzles": 66,
             "expertSudoku": 0},
  "sudokuLevels": {"1": 8, "2": 8, "3": 8, "4": 8, "5": 8},
  "checksPassed": [
    "sudoku: one solution each (backtracking counter) and the stated level (grader)",
    "word search: every word found exactly once, no offensive word outside a listed word",
    "nonogram: finished by the line solver and one solution (independent counter)",
    "no puzzle repeated",
    "interior PDF: 88 pages of 6 x 9 in, fonts embedded, black ink, vector only",
    "inside margin: KDP's minimum gutter of 0.375 in for 88 pages plus 2 pt, so no line reaches it"
  ],
  "rejected": [],
  "files": ["interior.pdf", "puzzles.json", "cover-template.pdf", "cover-template.png"],
  "cover": {"pagesUsed": 88, "spineWidthIn": 0.198176, "coverWidthIn": 12.448176,
            "coverHeightIn": 9.25, "spineTextAllowed": true, "printingCostUsd": 2.3,
            "minListPriceUsd": 4.6},
  "rulesReadOn": "2026-12-06",
  "priceUsd": 0.66,
  "charged": {"puzzle": 66, "expert-sudoku": 0}
}
```

Dataset rows from the same run, one per type (the word search grid cut to three of its 15 rows, and
its solution to two of its 12 words):

```json
{"number": 1, "type": "sudoku", "level": 1, "techniques": ["single candidate"], "page": 7,
 "solutionPage": 73, "fingerprint": "e80e6025ebd9197701a29ff14782cde55ef3343286ae48523dbf6ca5aa38d6bd",
 "title": "Sudoku, level 1",
 "puzzle": "010834000437069050028715030060100300300906004001002080050623840040570293000491060",
 "solution": "615834972437269158928715436864157329372986514591342687759623841146578293283491765"}

{"number": 41, "type": "word-search", "level": null, "techniques": [], "page": 47,
 "solutionPage": 83, "title": "Fruit",
 "puzzle": {"grid": ["LGEPPCBCROMBEOM", "PPAPEAPHNYRLRRE", "ENRNPPBEPEPARGU"],
            "words": ["apple", "apricot", "banana", "blueberry", "cherry", "grape", "lemon",
                      "mango", "orange", "papaya", "peach", "pear"]},
 "solution": [{"word": "APPLE", "row": 5, "column": 9, "direction": "up-right"},
              {"word": "APRICOT", "row": 10, "column": 9, "direction": "left"}]}

{"number": 61, "type": "nonogram", "level": 1, "techniques": [], "page": 67, "solutionPage": 88,
 "title": "Cup",
 "puzzle": {"size": 10, "rowClues": [[], [], [8], [8], [10], [8, 1], [10], [8], [6], [10]],
            "colClues": [[6, 1], [8], [8], [8], [8], [8], [8], [6, 1], [1, 1, 1], [3, 1]]},
 "solution": ["..........", "..........", "########..", "########..", "##########",
              "########.#", "##########", "########..", ".######...", "##########"]}
```

A sudoku is 81 digits read row by row, 0 for an empty square. Word search rows and columns count from
1 at the top left. A nonogram level runs from 1 (10 x 10, simple line logic) to 5 (20 x 20, harder line
logic).

## Pricing

Pay per event, charged only after the PDF and the dataset are saved.

| Event | What it is | Price |
|---|---|---|
| `puzzle` | One verified puzzle with its solution in the PDF: any word search, any nonogram, sudoku level 1 to 6 | $0.01 |
| `expert-sudoku` | One verified sudoku at level 7 to 10 in the PDF | $0.06 |
| `apify-actor-start` | Once per run, set by Apify | $0.00005 |

Worked examples:

- A 100-puzzle book (for example 60 sudoku at levels 1 to 5 and 40 word searches) costs
  100 x $0.01 = $1.00.
- The sample book above, 66 puzzles, cost $0.66.
- 80 standard puzzles and 20 expert sudoku cost 80 x $0.01 + 20 x $0.06 = $2.00.
- Apify's Silver and Gold plans pay less: $0.009 and $0.008 a puzzle, $0.054 and $0.048 an expert
  sudoku.
- The cover template, the title, copyright, rules, solution and notes pages cost nothing.
- Anything rejected (a picture with more than one solution, a word that does not fit) is listed in
  `OUTPUT.rejected` and not charged.

The price of the book is worked out before anything is made. If it is more than the most you allowed
the run to spend, the run stops at once, charges nothing, and its status message names both amounts.
Set the maximum charge at least $0.001 above the book price: Apify's start event uses $0.00005 of it,
so a maximum equal to the price leaves too little for the last puzzle.

Expert sudoku cost more because they take far more computing to find: a level 7 puzzle can take close
to a minute of one processor core, a level 1 puzzle a few milliseconds.

## How the checks work

Before anything is saved, the book is checked again by separate code. If any check fails, the run
fails with a clear message and charges nothing.

- Sudoku: a backtracking counter confirms exactly one solution, and the grader confirms the level.
- Word search: every word of the list is found exactly once in the grid, in any direction. No
  offensive word appears in any direction unless it lies inside one of your words. A word that would
  be found twice (a word inside another word of the list, or a word that reads the same backwards when
  backwards words are on) is rejected before the grid is made, with the reason.
- Nonogram: a picture is used only if line logic alone solves it from its clues, which proves one
  solution; an independent counter confirms it. Others are rejected with the reason.
- No puzzle appears twice in the book, including a sudoku that is a relabelled copy of another or a
  picture that is a turned or mirrored copy.
- The PDF: page count, page size, embedded fonts, black ink only, vector only.
- The inside margin is KDP's minimum gutter for the final page count plus 2 pt. The safe-area check
  measures a line by its path, and half of the widest line (the 2.5 pt sudoku frame) falls outside
  it; the 2 pt keep that ink off KDP's line.

## Limits

- 200 puzzles per run in all, of which at most 30 sudoku at level 7 to 10.
- Trims: 6x9 (paperback or hardcover), 8.5x11 (paperback), 8.25x11 (hardcover).
- Word searches: English letters A to Z only, 15 x 15 grids.
- Nonograms: square pictures of 10, 15 or 20 squares a side, black and white.
- A sudoku slot that cannot be filled within its fixed number of attempts is skipped and reported in
  `OUTPUT.rejected`, not charged. The limits are 1.5 times the 99th percentile measured over 50
  puzzles per level, so this should be rare.
- Some sudoku levels are slow to find. Measured on one core over 50 puzzles per level, the mean time
  per puzzle was 7.5 s at level 4, 16.5 s at level 7 and 15.9 s at level 9, and under 1 s at every
  other level; single puzzles took up to about a minute. A book of many level 4, 7 or 9 sudoku can
  take 30 minutes or more; set the run timeout to at least 3,600 s. A run that times out before the
  book is saved leaves no files and charges no puzzles. The Actor runs with at least 4,096 MB of memory, which is one full
  processor core; with 8,192 MB it uses two cores.
- A small hardcover book gets many notes pages, because KDP's hardcover minimum is 76 pages.
- The interior is black ink on white or cream paper, no colour.
- KDP rules as read on 2026-12-06. This Actor is not affiliated with Amazon or Kindle Direct
  Publishing; check the KDP previewer before you publish.

## FAQ

**Is this AI-generated?** No: deterministic code. The same seed and input give the same PDF, byte for
byte.

**Can I sell books made with it?** Yes, the PDFs and puzzles it generates for you are yours to use,
including in books you sell. The word lists and pictures you give it stay yours.

**Is this affiliated with Amazon?** No. It is not affiliated with Amazon, and KDP's previewer has the
last word on any upload.

**Does it make the cover?** It makes a cover template sized for the book (guides only). The cover art
is yours.

**Why was one of my pictures rejected?** Its clues allow more than one picture, or need guessing to
solve. `OUTPUT.rejected` gives the reason; change a few squares and try again.

**Can I use my own language?** Not in v1: word searches take the letters A to Z only.

## KDP rules read on

2026-12-06: trim sizes, page ranges, the hardcover minimum, interior margins by page count, and the
cover sizes of the matching template.

## Changelog

- 1.0 (2026-12-06): first version.
