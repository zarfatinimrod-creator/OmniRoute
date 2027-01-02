# Spoonflower patterns

Seamless pattern designs for a Spoonflower shop (fabric, wallpaper, home decor). The shapes come
from the design-catalog generators in `../design-catalog`; this folder draws them with new seeds
and new colour families, so no file is a copy of an Adobe Stock file from that catalogue.

**design-catalog is read-only.** This code imports it (`designcat.registry`, `render`,
`maskhash`, `palettes`, `sheets`, `glyphs`) and never writes into it;
`git status --porcelain income/design-catalog` stays empty.

## What a build makes

24 designs in 8 collections of 3 colourways, written to an output folder outside the repository:

- `tiles/` 24 upload files: 8-bit sRGB PNG, 150 DPI, 1800 x 1800 px (12 x 12 in), the contour
  set 1800 x 1200 px (12 x 8 in). Every tile repeats without a seam (Basic repeat).
- `svg/` the recoloured vector sources (never uploaded).
- `previews/` each tile as a 2 x 2 repeat (seam check) and a 3 x 3 repeat (shop preview).
- `sheets/` one contact sheet per collection, each collection beside its Adobe twin, the
  5-design application sheet, and one sheet per colour family (prints that coordinate).
- `listings.csv` / `listings.json` title, tags and description per design. Every description
  ends with: "Drawn by original code written with an AI coding assistant; no image-generation
  model."
- `upload-plan.csv` and `owner-steps-he.md` (the owner's steps, in Hebrew, numbered from 0): the
  5 application designs first, then uploads of at most 10 files and at most 45 designs set for
  sale a week (Spoonflower's limit is 50).
- `paste-cards.md`: one card per design in upload order, its Title, Description and Tags each in
  its own fenced block, so one tap copies a field.
- `handoff/spoonflower-part-N-of-M.zip`: each upload split into zips of at most 5 designs (tiles,
  3 x 3 previews and the four text files), each under 10 MB, the largest file the Google Drive
  connector uploads. Fixed dates and sorted entries, so a rebuild gives the same bytes.
- `handoff/index.html`: the hand-off page (Hebrew, phone first) for a private claude.ai Artifact
  with `tiles/` beside it: a copy button for every field and a save button for every tile (the
  Artifact `downloads` capability). An Artifact cannot serve .zip files, so the page links to the
  folder that holds the zips.
- `manifest.json` (hashes, colour maps, attempts, distances) and `seed.txt`.

## Run

Python 3 with numpy, shapely and Pillow, and Node.js with Playwright's installed Chromium (the
same tools design-catalog uses). Nothing goes to the network.

```bash
cd income/spoonflower
export SPOONFLOWER_SEED='<a seed of your own, not the Adobe build seed>'
export SPOONFLOWER_ADOBE_MANIFEST='<design-catalog output>/manifest.json'
python3 build.py --out '<folder outside the repository>'          # about 3 minutes
python3 verify.py --out '<same folder>'                             # about 4 minutes
python3 verify.py --out '<same folder>' --skip-determinism          # about 1 minute
python3 -m unittest discover -s tests                               # about 3 seconds
```

- The seed is never stored here: it comes from `--seed` or `SPOONFLOWER_SEED` and is written
  only to `seed.txt` in the output folder. The same seed gives the same bytes in every file.
- `build.py` refuses an output folder inside the repository and a seed equal to the Adobe
  build's seed.
- `verify.py` writes `verify-report.txt` into the output folder (one PASS / FAIL / INFO line per
  check) and exits with status 1 on any FAIL. `SPOONFLOWER_PRIVATE_WORDS` (comma separated)
  adds words that must appear in no listing and no file of this folder.
- `--design-catalog` (or `SPOONFLOWER_DESIGN_CATALOG`) points at another copy of design-catalog.
- `--handoff-url` (or `SPOONFLOWER_HANDOFF_URL`) is the folder the owner downloads the zips from,
  and `--kit-url` (or `SPOONFLOWER_KIT_URL`) the hand-off page. Both go only into the output
  folder (step 0 of `owner-steps-he.md`, and the page's folder link, shown only for an https://
  address); without them step 0 points to "the link Claude sent you".

## How a design is chosen

For each collection the generator draws a geometry from `random.Random("sf:<seed>:<cid>:<n>")`,
n = 0..19. Its three colourways are mapped by luminance rank into one of five 8-colour families,
with the ground moved toward the light, middle or dark end so a collection offers three looks.
The first geometry whose colourways pass every check is kept:

- no colour from any design-catalog palette, the ground at least 15 delta E from the Adobe
  twin's ground, colours at least 8 delta E apart, ink-to-ground contrast at least 2.5;
- no seam on the delivered file;
- mask-hash distance at least 216 bits from every Adobe file and from every other collection;
- for a collection drawn by a variant (below), no two motifs touch.

Two collections use a Spoonflower variant of their generator (`sfpatterns/generators.py`), built
from design-catalog's own pieces:

- Fern Fronds (`fern_fronds_apart`, PG03): PG03 lets fronds cross and their leaflets knot (4 to 17
  touching pairs per tile on 100 seeds, never 0). Each frond keeps its Poisson point but is
  re-drawn, up to 60 times, until it stays 28 units clear of every frond already placed, on the
  torus. `build.py` still rejects any attempt with a touching pair.
- Dandelion Clocks (`dandelion_clocks_backed`, PG05): a disc of the ground colour sits between
  each stem and its seed head, so the stem no longer shows through the rays.

## Libraries, fonts and assets

| What | Licence | Use |
| --- | --- | --- |
| numpy | BSD-3-Clause | pixel checks |
| shapely | BSD-3-Clause | geometry inside the design-catalog generators |
| Pillow | MIT-CMU | PNG files, previews, sheets; its ImageCms makes the sRGB profile |
| LittleCMS (inside Pillow) | MIT | the sRGB ICC profile, generated, not copied |
| Node.js | MIT | runs design-catalog's renderer |
| Playwright | Apache-2.0 | drives the renderer |
| Chromium (installed with Playwright) | BSD-3-Clause and others | renders SVG to PNG |
| ruff (formatting only, not needed to run) | MIT | code layout |

No new pip install. No font, image, stock asset, scraped picture or other seller's work is
used: sheet labels are drawn with design-catalog's own stroke alphabet (`designcat.glyphs`).
`playwright install` is never run.

## Where this differs from the build spec

- Colourways: the spec maps colours by luminance rank, inverted when the source ground is
  light. That gave 17 of 24 near-black grounds. Each colourway now has a mood (light, mid or
  dark ground) and the ground may move up to three ranks toward it; every design met its mood.
- Colour check: no colour of any design-catalog palette is reused (the spec only bars equal
  palettes).
- Tags: four base tags that repeated a title word were replaced (petals, cartography,
  geography, wavy). A base tag that names a colour under 5 % of a print is dropped. Tags that fit
  only some colourways (greenery, neutral, pastel) are `family_tags`, added to those colourways
  only. Fern Fronds uses "herbarium" in place of "fern leaf", which repeats the title word.
- Titles and descriptions use US spelling for buyers ("color", "Multicolor", "harbor blue",
  "warm gray"). When even the main ink covers under 5 % of a print (the terrazzo speckle, one
  ditsy colourway), the title reads "<Motif> - Multicolor on <Ground> <Style>" instead of naming
  an ink that hardly shows; over 75 characters the style words go.
- Application set: Looping Arc Paths (QG03) replaced Nested Arches (QG08), whose variant is the
  same nested-arch grid as the Adobe file; c6 is uploaded first.
- Looping Arc Paths (QG03): design-catalog leaves a sliver wedge at every arc join and a gap
  under one unit between neighbouring pieces; both print as hairlines across the bands.
  `recolour.close_joins` (drop the wedge points, then a 2-unit stroke in each shape's own colour)
  closes them, for this collection only. The Adobe QG03 file still has them.
- Opaque-ground check: every pixel is compared with the SVG render, not only the four corners.
- The sRGB profile carries a fixed creation date, so a rebuild gives the same bytes.
- Extra output: one coordinate sheet per colour family.
