# Easy Hebrew Stories

Builds and checks the Kindle eBook *Easy Hebrew Stories for Beginners (Level A1)*: twelve
short modern-Hebrew stories with full vowel points, each followed by a glossary with
transliteration, comprehension questions and an English translation.

The story texts, word lists and translations are the product, so they are **not** in this
folder. Every command takes the source folder, the output folder and the font cache as
arguments (or environment variables), and refuses any of them inside this repository.

## Commands

```sh
# build: two EPUBs, cover, metadata, review files for the owner
python3 build.py --source SRC --out OUT --data-dir DATA --author "PEN NAME"
#   an empty author or "Pen Name" is refused; --draft allows it for a checking build,
#   and verify.py then fails A16 so draft files are never taken for upload files
#   --checked          add "checked by a native Hebrew speaker" (only after that check)
#   --he-line-height 1.5   if vowel points collide in the Kindle previewer
#   --skip-pdf         skip the Chromium PDFs; --png-dir DIR also renders preview pages

# acceptance checks A1-A19 (prints PASS/FAIL per line, writes OUT/verify.txt)
python3 verify.py OUT --source SRC --data-dir DATA --epubcheck path/to/epubcheck.jar

# unit tests (offline; set EHS_DATA to the font cache to also run the font test)
python3 -m unittest discover -s tests
```

`SRC` may come from `$EHS_SOURCE`, `DATA` from `$EHS_DATA`. The shared listing limits are
read from the sibling folder `../puzzle-books` (or `$EHS_PUZZLEBOOKS`), read-only.

## Source folder format (UTF-8, NFC, fully pointed)

| File | Columns |
| --- | --- |
| `stories.json` | list of `{id, title_he, title_en, sentences: [{he, en}], glossary: [{form, en}], questions: [{q, a, sentence_index}]}` |
| `forms.tsv` | `form` `lemma` (prefix parts joined by ` + `) `pos` `en` `note` (`translit=X; reason` overrides the rules for that form) |
| `lemmas.tsv` | `lemma` `en` `translit_override` `reason` |
| `names.tsv` | `form` `name` `en` (fictional first names, prefixed forms too) |
| `review-questions.json` (optional) | list of `{story, sentence, now, question}`: points a native speaker must decide; printed at the top of `review-sentences.pdf` and `metadata.md`; the load stops if `now` is no longer in that sentence |

The build stops when the vocabulary checker (`ehs/vocab.py`) reports an error: every Hebrew
token must be a row of `forms.tsv` or `names.tsv`, each glossary word must occur in its story,
and the per-story limits in `vocab.LIMITS` must hold.

## Layout

- `ehs/text.py` tokens and niqqud hygiene; `ehs/vocab.py` the checker; `ehs/source.py` the loader
- `ehs/translit.py` transliteration, vendored from `income/hebrew-books` (blob hashes in its header)
- `ehs/xhtml.py` pages, stylesheet, navigation, direction check; `ehs/epub.py` deterministic EPUB 3
- `ehs/fonts.py` pinned Noto Serif Hebrew and the static subset instances
- `ehs/cover.py` the code-drawn cover; `ehs/preview.py` the owner's PDFs and word list
- `ehs/meta.py` KDP listing values; `ehs/pipeline.py` steps shared by build and verify
- `tools/render.cjs` Chromium (Playwright) for the PDFs and the cover cross-check
- `data/pins.tsv` URLs and SHA-256 of the font files (copied from `income/hebrew-books`)

## Licences of what this uses

| Item | Licence | How it is used |
| --- | --- | --- |
| Noto Serif Hebrew v2.004 | SIL OFL 1.1 | subset, embedded in the font build; OFL.txt inside the EPUB |
| Liberation Serif / Sans (fonts-liberation2) | SIL OFL 1.1 | Latin text on the cover |
| Pillow | MIT-CMU (HPND) | cover drawing and JPEG |
| fontTools | MIT | font instances and subsets, glyph outlines |
| uharfbuzz | Apache-2.0 | shaping the Hebrew phrase on the cover |
| numpy | BSD-3-Clause | cover rasteriser |
| Playwright + Chromium | Apache-2.0 / BSD | PDFs and the cover cross-check (no `playwright install`) |
| EPUBCheck 5.4.0 | BSD-3-Clause | validation, run as a separate program |
| poppler-utils (pdfinfo, pdffonts, pdftotext, pdftoppm) | GPL-2.0 | checks, run as separate programs |
| hspell | AGPL-3.0 | optional spelling warnings, run as a separate program |

EbookLib is **not** used (AGPL-3.0); the EPUB is written with the standard library `zipfile`.
No stock, scraped or third-party images: the cover is drawn by `ehs/cover.py`.
