# Alef Bet Steps - Hebrew tracing font family

Code that builds three Hebrew print-letter tracing fonts (Dotted, Dotted Start, Arrows) in OTF
and TTF, plus a printable specimen, two sample worksheets (A4 and US Letter), a free sample
worksheet, six shop images, the listing texts and the download zip.

```
python3 build.py --out DIR          # or set TRACING_FONT_OUT=DIR; DIR must be outside the repository
python3 verify.py --out DIR         # acceptance checks 3a-3o, writes DIR/verify-report.txt, exit 1 on FAIL
python3 -m unittest discover -s tests
```

`build.py --fonts-only` builds the six fonts only. There is no default output folder, and a folder
inside the repository is refused. Two builds of the same code give byte-identical fonts and zip
(fixed font dates, PDF dates and IDs, zip times; `SOURCE_DATE_EPOCH` overrides the font date).

## Layout

| Path | What |
|---|---|
| `tracingfont/construct.py` | The clean-room construction rules for the 27 letters; writes `data/strokes.json` and the log in `data/PROVENANCE.md` (`python3 -m tracingfont.construct --write`). |
| `tracingfont/digits.py` | Digits 0-9, the stroke-number labels and the punctuation strokes. |
| `tracingfont/params.py` | Every drawing size (dots, start circles, arrows, labels, side bearings). |
| `tracingfont/layout.py` | Dots, start circles, arrows and labels for each glyph, as plain shapes. |
| `tracingfont/fontbuild.py` | The six font files (fontTools `FontBuilder`, CFF and glyf). |
| `tracingfont/docs.py`, `texts.py` | Specimen, worksheets, covers, free sample; licence, buyer README, listing texts. The free sample is given away, so it draws its letters as SVG shapes from the glyph layouts and embeds no Alef Bet Steps font (check 3m). |
| `tracingfont/pipeline.py` | The whole build, the zip and the generated part of `build-report.md`. |
| `tracingfont/checks.py`, `verify.py` | Acceptance checks 3a-3o. |
| `tools/render.cjs`, `tools/render_check.cjs` | Headless Chromium: PDF/PNG rendering, and the browser check 3k. |

## Provenance

The centre lines were drawn on a blank 1000-unit grid from written construction rules, without
opening any font file; the per-letter log is in `data/PROVENANCE.md`. No outline point, skeleton,
advance width, kerning value or table of any other font is used. Advance widths come from the stroke
bounding boxes plus fixed side bearings.

The digits are copied from an in-code stroke alphabet elsewhere in this repository that uses no font
file (details in `data/PROVENANCE.md`). The build opens no font file except its own outputs (in
verify and the tests) and DejaVu Sans, which only sets the English text of the documents.

## Stroke-order switches (owner to confirm)

The default stroke order is rule 3 in `construct.RULES`: every stroke starts at the top or at its
right end, most horizontals run right to left and verticals top to bottom, and the top bar comes
first (mem: the left leg first). Where a stroke turns a corner the pen keeps going, so a few parts run
left to right: the short heads of ג ו י נ ן, the top of מ, the round top-right corners of ך כ ס פ ף ק ר,
the bottom of ט, the left halves of the round bottoms of ס and ש, and the feet of the פ ף hooks; the
curl of ט starts upward. `tests/test_texts.py` derives this list from the stroke data and checks that
the buyer README and the rule name every one of these letters, so a switch change that alters it
fails until the texts are updated.

The open questions Q1-Q5 are switches in `VARIANTS` in `tracingfont/construct.py`; an answer is a
setting change, then `python3 -m tracingfont.construct --write` and a rebuild. The tests lay out every alternative
and build the fonts with all of them at once.

| Switch | Default | Alternative |
|---|---|---|
| `q1` top bar and right side (ב ד ה ח כ ך ק ר ת ם) | `split`: bar right to left, then the side down | `continuous`: one stroke, bar left to right and on down |
| `q2` ט ס פ ף ל | `split`: several strokes | `continuous`: one stroke each |
| `q3` א | `diagonal-first` | `arm-first` |
| `q4` arm order of ש ע צ ץ מ | `default` | `reversed` |
| `q5` digits 0 4 9 | `fixed`: start at the top | `as-drawn`: the label digits unchanged |

## Tools and licences

Python 3 standard library plus these open-source tools. Nothing is downloaded at build or test time.

| Tool | Version used | Licence | Use |
|---|---|---|---|
| fontTools | 4.69.1 | MIT | builds and reads the fonts |
| shapely | 2.2.0 | BSD-3-Clause | label shapes, unions, overlap checks |
| numpy | 2.5.3 | BSD-3-Clause | circle fitting in check 3d |
| Pillow (with raqm) | 12.3.0 | MIT-CMU | check 3j, cover size check |
| opentype-sanitizer | 9.2.0 | BSD-style | check 3i (OTS) |
| Playwright + Chromium (Node) | 1.63.0 | Apache-2.0 / BSD-3-Clause | renders the PDFs and PNGs, check 3k |
| poppler-utils (`pdffonts`, `pdfinfo`, `pdftotext`, `pdftoppm`) | 24.02 | GPL-2.0 (run as a tool only) | checks 3l and 3m |
| LibreOffice (headless) | 24.2 | MPL-2.0 | check 3l only |
| DejaVu Sans (system font) | - | DejaVu Fonts licence (free, embedding allowed) | English text in the documents |

The fonts carry their own licence (`LICENSE.txt` in the zip, name IDs 0 and 13): personal and
classroom use, worksheets made with them may be sold, the font files may not be shared or resold.
