# design-catalog

Code that draws an original catalogue of vector artwork from one seed:

- 60 SVG files for Adobe Stock in six sets of ten: QG Quiet Geometry (seamless geometric
  patterns), PG Pressed Garden (seamless botanical patterns), CF Contour Fields (eight seamless
  abstract patterns and two landscapes), PP Pencil and Paper (puzzle graphics), GR Guilloche and Rosettes (ornaments), SS Soft Shapes
  (seamless playful patterns), with the Adobe Stock CSV files (three weekly batches of 20 and
  one file with all 60).
- 20 transparent PNG files at 5000 x 5500 for TeePublic, with listing text.
- Previews, contact sheets, `manifest.json`, `puzzles.json` and the owner's step list in Hebrew
  (`handover-he.md`).

Every shape is computed: periodic constructions, curves, scatter on a torus, contour fields,
puzzle generators. No font, image, stock asset or traced shape is used. Digits in the puzzle
art come from a stroke alphabet drawn in `designcat/glyphs.py`.

## Run

Python 3.11 or later, Node with Playwright and its Chromium already installed.

```
pip install shapely pillow numpy
cd income/design-catalog
python3 -m unittest discover -s tests
python3 build.py --out OUT --seed SEED
python3 verify.py --out OUT
```

`OUT` must be a folder outside this one (the build refuses otherwise). The same seed gives the
same SVG, CSV and JSON bytes and the same PNG pixels; `verify.py` rebuilds into a temporary
folder to prove it (`--skip-determinism` skips that part).

Build options:

- `--only stock` or `--only pod`: one half of the catalogue.
- `--batch 1|2|3`: one weekly batch of 20 stock files and its CSV.
- `--svg-only`: vector files, CSV and JSON only, no rendering.
- `--workers N`: parallel Chromium processes for rendering (default 3).
- `--owner-notes FILE`: a JSON file kept outside the repository with the owner's account,
  tax-form, payout and tax lines for `handover-he.md` (keys `account`, `tax_form`, `payout`,
  `teepublic_payout`, `tax_note`; all optional). Default: the `DESIGNCAT_OWNER_NOTES`
  environment variable. Without it the handover uses generic lines. This keeps every personal
  detail out of the public code; pass the same file to `verify.py --owner-notes` so the
  rebuild check gets the same handover.

`verify.py` writes `OUT/verify-report.txt` with one line per check (S1-S17 stock files, P1-P6
print files, Q1-Q8 puzzles, B1-B3 build) and exits with status 1 if any line fails. Among them:
S17 holds every stock file to one of the three types Adobe Stock accepts for generative-AI
vectors (a seamless pattern, a scene or subject, or a simple icon; the type of each file is in
`manifest.json` as `stock_type`), so nothing is offered as an abstract background;
S15 caps every stock file at 40 000 path anchors, S16 keeps every object in a puzzle scene 3 %
of the artboard from the edge, Q2 renders each maze's walls alone and checks the open space
(one region), the walls (one piece per opening) and the solution line (touches no wall), and
Q8 compares the strokes of every numbered path with the number its id names. B3 scans
every file for local paths; extra words that must never appear (for example a name) can be
passed in the environment variable `DESIGNCAT_PRIVATE_WORDS`, comma separated.

## Layout

```
build.py            the build (CLI)
verify.py           every check, on a finished output folder
render.cjs          SVG to PNG through headless Chromium (Playwright)
designcat/
  registry.py       ids, file names, sizes, categories; a generator may serve at most 2 files
  svg.py            the SVG writer: flat #rrggbb fills and strokes, one group per layer
  curves.py         fits cubic Beziers to the dense outlines before they are written
  geom.py           shapes, curves, seamless wrap, torus scatter, contour fields
  layers.py         per-layer geometry, wrapped onto the torus for seamless patterns
  sets/             one module per set (qg, pg, cf, pp, gr, ss, tp)
  puzzles.py        sudoku, mazes, crossword grids, magic squares, tangram, nonograms
  objects.py        pencil, eraser, sharpener, graph paper
  glyphs.py         the stroke alphabet
  metadata.py       titles, keywords, banned-term scan
  listings.py       TeePublic listing text
  maskhash.py       near-duplicate detection
  drawncheck.py     checks on what puzzle files draw: numbers, maze walls, solution line
  sheets.py         contact sheets
  handover.py       the owner's steps in Hebrew (personal lines come from --owner-notes)
tests/              unittest; no network
```

The sudoku generator, the nonogram line solver and the offensive-word list are imported
read-only from `../puzzle-books`.

## How two hard rules are met

Accepted types. The files are marked "Created using generative AI tools", and Adobe Stock takes
such vectors only as editable scenes and subjects, simple shapes on transparent backgrounds
used as icons, or patterns that tile seamlessly. `registry.STOCK_TYPES` names the three types,
each design's kind maps to one of them, and the CSV checker allows "seamless" only on a seamless
pattern (which must say it) and never "background" in a title or "abstract background" as a
keyword.

Seamless patterns. Every QG, PG and SS file and eight of the ten CF files are one tile of an
infinite periodic construction, cut at the artboard. The CF fields repeat by construction:
sums of bumps repeated every tile, sine waves with whole-number frequencies, distances measured
around the torus, lattices whose period divides the tile, streamlines traced on the torus, and
fields sampled over one tile then padded by wrap-around, so their contours repeat exactly. The tile is then shifted (with wrap-around) so that its edges fall where
the fewest outlines run along them: a shape edge lying exactly on the cut is drawn harder by
renderers than the same edge inside the tile, which shows as a faint line when the tile repeats.
The verify check compares the first and last pixel column and row with all interior neighbours,
and `tests/test_fixes.py` checks the CF tiles geometrically: each layer must meet the left edge
where it meets the right edge, and the top where it meets the bottom.

Distinct files. `maskhash.py` renders each file at 256 px, marks ink against the background,
averages it over 32 x 32 blocks and keeps one bit per block: more ink than the mean of its
5 x 5 block neighbourhood. Two files must differ in at least 21 % of the bits (216 of 1024) under every
rotation, mirror image and (for patterns) shift in steps of 1/8 of the tile.
`tests/test_maskhash.py` renders a recolour, a mirror image, a quarter turn and a quarter-tile
shift of sample files through Chromium and requires each to score below the threshold.

Light files. The geometry is computed as dense polylines (Shapely needs them), which would
cost a hundred thousand anchors in some files. `curves.py` writes every smooth run between
corners as the fewest cubic Bezier segments that stay within 0.3 px of the computed outline
(least-squares fit with Newton reparametrisation; corners sharper than 35 degrees and straight
segments longer than 40 px stay exact). A fitted segment must keep its control points inside
the artboard, so outlines cut at the edge never bulge past it (verify S8). No library was
added for it.

## Licences

| Component | Use | Licence |
|-----------|-----|---------|
| Shapely 2.2 (pip) | polygon geometry | BSD-3-Clause |
| NumPy 2.5 (pip) | contour fields, image checks | BSD-3-Clause |
| Pillow 12.3 (pip) | PNG files, contact sheets | MIT-CMU (HPND style) |
| Playwright 1.63 (Node, already installed) | drives Chromium to render SVG | Apache-2.0 |
| Chromium (bundled with Playwright) | SVG renderer | BSD-3-Clause |

No font files, images, sounds or third-party artwork are used. The artwork the code produces is
original to this project.
