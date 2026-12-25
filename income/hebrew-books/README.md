# Hebrew-learner books

Code that builds two KDP paperbacks, English text, read left to right. All the Hebrew in
them is set by this code.

| Book | Trim | Pages | Price | Folder in the output |
| --- | --- | --- | --- | --- |
| Biblical Hebrew Word Search: 44 Large Print Puzzles of the Most Frequent Words in the Hebrew Bible, with Vowel Points, Transliteration and English Meanings | 6 x 9 in | 134 | 10.99 USD | `biblical-word-search/` |
| Alef-Bet Step by Step: A Hebrew Letter Tracing and Activity Workbook for Ages 4-7, with Stroke Arrows, Picture Words, Final Letters and Games | 8.5 x 11 in | 120 | 11.99 USD | `alef-bet/` |

**Book 1** has 44 word searches built from the most frequent words of the Hebrew Bible: 24
core puzzles in frequency order, then 20 themed puzzles. Each grid uses unpointed letters,
keeps the final letter forms, and reads from right to left. The word list beside each grid
gives the pointed form, a transliteration, a short gloss quoted from Strong's dictionary,
and the number of times the word occurs. The book also has two pages of short words, a
reference list of the core words, and solutions printed two per page.

**Book 2** covers the 22 print letters with three pages each and the 5 final letters with
two pages each. It also has review pages, connect-the-dots, small word searches, a
certificate and an answers section. The stroke arrows come from data in
`data/strokes.json`, and that data is checked against the font outlines.

The products are written outside this folder. `build.py` refuses an output folder or data
folder that is inside it.

## Run

```bash
pip install uharfbuzz fonttools skia-pathops   # the rest is listed under Software below
python3 build.py --book all --out OUT_DIR --author "PEN NAME" --data-dir DATA_DIR --seed N
python3 verify.py OUT_DIR --data-dir DATA_DIR          # acceptance checks, PASS/FAIL per line
python3 -m unittest discover -s tests                   # from this folder; never uses the network
HEBBOOKS_DATA=DATA_DIR python3 -m unittest discover -s tests   # adds the font/data-backed tests
```

**Build options.**

- `--book biblical|alefbet|all` picks the book to build.
- `--seed N` is the random seed, a whole number, or set the `HEBBOOKS_SEED` environment
  variable. It has no default. The same seed gives the same books, so the seed of a
  published book is kept outside this repository. A seed below 2**64 is refused: the
  generator and a printed grid are public, so a short seed could be found by trying every
  value. Make one with `python3 -c "import secrets; print(secrets.randbits(128))"`.
- `--no-fetch` makes the build fail instead of downloading missing files.
- `--hardcover` does not build anything yet. The Book 1 hardcover follows approval of the paperback.

**Data folder.** `DATA_DIR`, or the `HEBBOOKS_DATA` environment variable, is the cache for
the pinned downloads. The first build fetches them from raw.githubusercontent.com at fixed
commits and checks each file against `data/pins.tsv`. A file whose SHA-256 differs stops
the build.

**Pen name.** The author name is passed with `--author` and never stored here.

**Verify options.**

- `--registry PATH` (repeatable) names word-search registries of earlier puzzle books, so
  that no grid repeats. Without it, verify reads `OUT_DIR/../*/registry.json`.
- `--no-chromium` skips the browser cross-render.

**Output layout:**

- `OUT_DIR/biblical-word-search/` and `OUT_DIR/alef-bet/`, each with:
  - `interior.pdf` and `cover.pdf`
  - `preview.png`, the front of the cover
  - `metadata.md`, the KDP values to paste
  - `cover.json`
  - logs that verify reads
  - review sheets: `owner-check-40.pdf` for Book 1 (40 words); `letters-contact-sheet.pdf` for
    Book 2 (the 27 letters, six sample pages and the covers)
- `OUT_DIR/sources/`, with the licence files, `pins.tsv` and `CREDITS.md`.

## Layout

- `build.py` builds the books. `verify.py` runs the acceptance checks on a built output folder.
- `hebbooks/data.py` downloads the pinned files, parses morphhb and Strong's, and counts lemmas.
- `hebbooks/vocab.py` holds the word choice for Book 1: eligibility, the core list, themes, the gloss rule and transliteration checks.
- `hebbooks/hebgrid.py` builds Hebrew word-search grids and holds the fairness rule: each word is found exactly once, and no other book word or divine form appears by accident.
- `hebbooks/hebtext.py` does HarfBuzz shaping. Hebrew is drawn as glyph outlines, never as PDF text.
- `hebbooks/hebrew.py`, `translit.py` and `strokes.py` hold the letters and marks, rule-based transliteration, and the stroke checks.
- `hebbooks/book1.py`, `book2.py`, `covers.py` and `meta.py` lay out the interiors, covers and KDP metadata.
- `hebbooks/pictures.py` draws every picture and dot picture with code.
- `hebbooks/pdfdoc.py` is a thin wrapper around reportlab.
- `hebbooks/crossrender.py` and `tools/crossrender.cjs` render Hebrew runs in headless Chromium (Playwright) and compare them with this code's own outlines. Only verify uses them.
- `hebbooks/pb.py` imports KDP sizes, costs, cover geometry and PDF checks from the sibling `../puzzle-books` folder, or from `$HEBBOOKS_PUZZLEBOOKS`. It is read-only. `tests/test_pb_pins.py` pins the values used.
- `data/` holds the tables:
  - `letters.tsv`: the 27 letter rows of Book 2, with picture words and look-alikes.
  - `strokes.json`: stroke paths in font units. Not hand-made from scratch: the points were placed
    on centre lines computed from the Noto Sans Hebrew 700 outlines (SIL OFL 1.1, named in the
    file's `font` field), then adjusted by hand. That is fine for the workbook PDF, which is a
    document made with the font. Do not reuse this table to build or sell a font: the separate
    tracing font in `../tracing-font` uses its own clean-room strokes.
  - `glosses.tsv`: one gloss per listed word, using only words from its Strong's entry.
  - `themes.tsv`: curated theme lists.
  - `headwords.tsv`: printed forms that differ from Strong's headword, each with a reason. A row
    must spell the headword's consonants, a spelling the entry lists, or the majority written form
    in the pinned morphhb text.
  - `translit_overrides.tsv`: transliterations that overrule the rules, each with a reason.
  - Every printed spelling except a verb's must be the text's own in at least 20% of the lemma's
    dictionary-form tokens (absolute state, no suffix; names in every form). A token counts when
    its stem is the printed letters, or the printed letters with others in front; a stem with
    letters after them (לילה for ליל) is another spelling. Verbs keep the dictionary's citation
    form. The build and verify check 25 enforce this.
  - `exclude.tsv`: excluded lemmas, each with a reason.
  - `pins.tsv`: the pinned downloads.

## Licences and credits

**Data, Book 1 only.**

- Open Scriptures Hebrew Bible ([morphhb](https://github.com/openscriptures/morphhb)): the
  Westminster Leningrad Codex text, which is public domain, with lemma and morphology data
  under CC BY 4.0.
- Open Scriptures [HebrewLexicon](https://github.com/openscriptures/HebrewLexicon):
  Strong's Hebrew dictionary as XML. Strong's text is public domain and the XML is CC BY 4.0.

Credits are printed on the Book 1 copyright page and in the description.

**Fonts.**

- Noto Sans Hebrew and Noto Serif Hebrew, under the SIL OFL 1.1, from google/fonts at a pinned commit.
- Liberation Sans and Liberation Serif 2.1.5, under the SIL OFL 1.1, read from the system
  package `fonts-liberation2` or `fonts-liberation`.

All fonts are embedded in the PDFs.

**Pictures.** Every picture, arrow, dot picture and grid is drawn by this code. No image
files, stock art or third-party drawings are used.

**Software.**

| Package | Licence | Used by |
| --- | --- | --- |
| uharfbuzz | Apache-2.0 | build |
| fontTools | MIT | build |
| skia-pathops | BSD-3-Clause | build: merges the overlapping contours of the Hebrew glyphs, so an outlined tracing letter shows no inner seams |
| reportlab | BSD | build |
| Pillow | MIT-CMU | build and verify |
| numpy | BSD-3-Clause | build and verify |
| pypdf | BSD-3-Clause | verify only |
| pdfplumber | MIT | verify only |
| poppler `pdftoppm` / `pdftotext` | GPL | both; run as separate programs |
| Node with Playwright and Chromium | Apache-2.0 | verify only (`npm` package already installed; `playwright install` is never run) |

`uharfbuzz` and `skia-pathops` were installed with pip for this project.
