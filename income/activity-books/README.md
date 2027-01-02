# activity-books

Two KDP paperback activity books for children aged 4 to 8, built entirely in code:

- **Passover**: *Find the Afikoman*: seder-plate mazes, find-the-afikoman hidden pictures,
  easy word searches, dot-to-dot, the seder in order, ten-plagues counting, matching,
  drawing and coloring pages.
- **Purim**: *Masks, Groggers and Hamantaschen*: hamantasch and mask mazes, find-the-grogger
  hidden pictures, word searches (four on themes from the story), dot-to-dot, the
  story in order, counting, mishloach manot matching, design pages and coloring pages.

Each book: 112 black-and-white pages, 8.5 x 11 in, no bleed, English with a few Hebrew
words (pointed Hebrew, drawn as outlines), a full-colour wraparound cover sized by KDP's
formula, and the KDP listing. No year, month or weekday is printed anywhere, so the books
suit any year. Every maze, word search, hidden-picture page and dot-to-dot has its answer
at the back.

## Run

```
cd income/activity-books
python3 build.py --book all --out <folder outside the repository> --author "<pen name>" \
    --seed <any text> [--registry-seed <other books' registry.json>] [--hebrew-approved]
```

| Option | Meaning |
|---|---|
| `--book passover\|purim\|all` | which book (`all` also writes `handover-he.md`) |
| `--out DIR` | output folder; refused when inside the repository |
| `--author NAME` | the name printed on the books; never stored in this folder |
| `--seed S` | random seed; or the environment variable `ACTIVITY_SEED` |
| `--font-dir DIR` | the pinned fonts (default `<out>/.fonts`; missing files are downloaded and checked by SHA-256) |
| `--hebrew-approved` | the owner has checked `hebrew-proof.png`: write `interior.pdf` |
| `--puzzle-books DIR` | the sibling `puzzle-books` folder (default `../puzzle-books`, or `PUZZLE_BOOKS_DIR`) |
| `--registry-seed FILE` | a `registry.json` of other books; their mazes and grids may not repeat here |

Without `--hebrew-approved` the interior is `interior-proof.pdf` with the line "PROOF -
Hebrew not yet checked" at the top of every page, and no `interior.pdf` exists.

Output per book in `<out>/<book>/`: `interior.pdf` or `interior-proof.pdf`, `cover.pdf`,
`metadata.md` and `metadata.json` (every KDP field, AI-content answers, money),
`prices.md`, `puzzles.json` (maze walls and solutions, grids and placements, dot
coordinates, hidden-target boxes, answers), `hebrew-proof.png`, `previews/` (cover and six
pages at 150 dpi), `contact-sheet.png` (all pages) and `build-info.json` (seed, versions,
font and file hashes, counts, the result of every check). `<out>/registry.json` collects
the maze and grid fingerprints of every book built there.

The build runs the acceptance checks on its own output (page count and size, fonts, no
images, no RGB, safe area, empty barcode box, no dates, blocklist, English share, Hebrew
spelling, every puzzle against its rules and its answer page, coloring pages (spaces of
at least 0.15 sq in, at most 8% ink, no space filled in black), hidden pictures (every
drawn thing of a target's kind counted, decor included; targets kept off the furniture),
counting pages (things to count inside the frame, the "Count these:" picture outside),
answer badges readable, listing rules, money, a second render with identical SHA-256,
registry) and exits with status 1 when one fails.

## Tests

```
cd income/activity-books && python3 -m unittest discover -s tests
```

No test touches the network. The Hebrew shaping test runs only when `ACTIVITY_FONT_DIR`
points at a folder with the pinned fonts; otherwise it is skipped with a message.

## Layout

| Path | What |
|---|---|
| `build.py` | the command line |
| `abooks/reuse.py` | the only importer of `../puzzle-books` (KDP money and geometry, word-search maker, PDF check, registry); `tests/test_reuse.py` checks every name it uses |
| `abooks/fonts.py` | pinned font files, downloaded at build time, SHA-256 checked |
| `abooks/hebrew.py` | HarfBuzz shaping (right to left, Hebrew script) to glyph outlines, drawn as filled paths |
| `abooks/maze.py`, `dots.py`, `hidden.py`, `words.py` | puzzle generators and their checkers |
| `abooks/art.py`, `art_purim.py`, `library.py`, `shapes.py` | the drawings, as vector shapes in code |
| `abooks/plan.py` | everything a book holds and the page order, from the seed |
| `abooks/interior.py`, `cover.py` | the PDFs |
| `abooks/metadata.py`, `handover.py`, `proof.py`, `checks.py` | listing, owner sheet, Hebrew cross-check, acceptance checks |
| `books/*.json` | all text, word lists, Hebrew strings and page plan |
| `tools/hebrew_proof.cjs` | renders the same Hebrew strings in headless Chromium (`dir=rtl`) for the cross-check |

## Licences

Every picture, puzzle and page is made by this code. No stock image, clip art, scraped
picture, sound or third-party text is used.

| Thing | Licence | Use |
|---|---|---|
| Andika Regular and Bold (SIL International), google/fonts commit `4662aa00aa3cbe69de11428b65ead922c2ab9683`, `ofl/andika/` | SIL Open Font License 1.1 | embedded subsets for all English text |
| Noto Sans Hebrew, variable (The Noto Project Authors), same commit, `ofl/notosanshebrew/` | SIL Open Font License 1.1 | Hebrew glyph outlines (not embedded as a font) |
| uharfbuzz 0.57.0 (pip) | Apache-2.0 | Hebrew shaping |
| reportlab 5 | BSD 3-Clause | PDF writing |
| shapely 2.2 | BSD 3-Clause | geometry of the drawings and checks |
| numpy 2 | BSD 3-Clause | raster checks |
| fontTools 4.69 | MIT | font access |
| Pillow 12 | MIT-CMU (HPND) | previews, contact sheet, proof sheet |
| pdfminer.six 20260107 (pip) | MIT | the trim-distance check reads every glyph and path box |
| Playwright 1.63 with headless Chromium (already installed) | Apache-2.0 / BSD | Hebrew cross-check renders only |
| poppler-utils (`pdfinfo`, `pdffonts`, `pdfimages`, `pdftoppm`, `pdftotext`) | GPL-2.0, run as separate programs | checks and pictures |
| `../puzzle-books` | as this repository | imported, never edited |

The font files and their licence texts are downloaded into the font folder at build time
and never committed.
