# digital-paper

Eight digital-paper packs for Creative Fabrica, drawn with the generators of
[`../design-catalog`](../design-catalog) (imported read-only, never changed): each pack is one
motif in six colourways, sold as one ZIP of 6 square JPG papers (3600 x 3600 px, 12 x 12 in at
300 DPI, sRGB) plus 6 seamless PNG tiles. The build also writes four preview images per pack,
the listing text, a contact sheet for approval, the store application kit (logo, banner,
application text, ownership line) and the owner's steps in Hebrew.

## Run

Python 3.11 or later with Pillow and NumPy, and design-catalog's own needs (Shapely, Node with
Playwright and its Chromium already installed).

```sh
python3 build.py --out OUT --seed SEED --adobe ADOBE_OUT --spoonflower SPOONFLOWER_OUT \
    --store-name "STORE NAME" --workers 4
python3 verify.py --out OUT --adobe ADOBE_OUT --spoonflower SPOONFLOWER_OUT
python3 -m unittest discover -s tests
```

- `OUT`: the output folder. It must lie outside the repository; the build refuses otherwise.
- `SEED`: any new text. It is written to `OUT/seed.txt` and never into this folder. It must differ
  from the seeds of the Adobe and Spoonflower builds (the build checks).
- `ADOBE_OUT`: design-catalog's output folder; its `manifest.json` holds the mask hash and the
  colours of every Adobe Stock file.
- `SPOONFLOWER_OUT`: the Spoonflower output folder; its `manifest.json` holds the mask hash and
  the colours of every Spoonflower design.
- `STORE NAME`: written only into `OUT/application/`. Default: a placeholder.
- The options can come from the environment instead: `DIGITALPAPER_SEED`,
  `DIGITALPAPER_ADOBE_DIR`, `DIGITALPAPER_SPOONFLOWER_DIR`, `DIGITALPAPER_STORE_NAME`;
  `DIGITALPAPER_DESIGN_CATALOG` points to another design-catalog folder.
- `--only p1,p3` builds some packs (for trials); `--keep-work` keeps the intermediate renders.
- `DIGITALPAPER_PRIVATE_WORDS` (comma separated) adds words the code-folder scan must never find.

The tests need no network and no browser. A full build takes about 15 minutes with 4 workers.

## What the build does

1. For each pack, draws its generator with `random.Random("dp:<seed>:<pack>:<attempt>")`,
   recolours every `<g id>` layer to the six colourways (`dpaper/colour.py`; a layer the pack
   does not name is an error), and renders a 256 px mask hash of every colourway exactly as
   design-catalog does. The first attempt whose six papers are all at least
   `designcat.maskhash.min_bits()` (216 of 1024) bits from every Adobe Stock file, every
   Spoonflower design and every paper of the packs before it is kept.
2. Renders the 3600 px sheet (one tile for the square generators; 2 x 3 tiles for the 4800 x 3200
   contour generator) and the PNG tile, both through design-catalog's Chromium renderer.
3. Saves the JPG (quality 93, no chroma subsampling, 300 DPI, sRGB profile) and the PNG tile
   (300 DPI, sRGB), checks every join, writes the flat ZIP with fixed dates, the previews, the
   listings, the contact sheets and the kit.

`verify.py` re-checks everything from the files (sizes, DPI, profile, seams on the decoded JPG
and on a real 2 x 2 of it, the tile against its sheet, the mask hashes re-rendered from the
source SVGs, ZIP contents and names, preview sizes, listing rules, kit sizes, owner-step
rules, code-folder hygiene) and writes `OUT/verify-report.txt`.

## Files

```
build.py            the build
verify.py           the acceptance checks
dpaper/packs.py     the eight packs: generator, layer roles, six colourways, tags, motif
dpaper/colour.py    colour maths (WCAG contrast, CIE76 delta E) and the group recolour
dpaper/tiles.py     sheets, render calls, the seam rule, JPG/PNG finish
dpaper/previews.py  the four preview images (grid, 2 x 2 repeat, scrapbook mock-up, swatch)
dpaper/listings.py  name, tags, description, CSV and paste sheet; Creative Fabrica's text rules
dpaper/kit.py       logo, banner, application text, ownership line, owner steps in Hebrew
tests/              unittest, no network
```

## Departures

- The seam rule is design-catalog's S9 check (`verify.py`, `render_checks`), which design-catalog
  keeps inline rather than as a function; `dpaper/tiles.py::seam_stats` restates it and adds the
  joins inside a sheet made of several tiles.
- The mask hash proves a paper is not a copy of an Adobe or Spoonflower file. It cannot tell that
  a paper uses the same drawing method as an Adobe file with another seed; the twin sheet
  (`OUT/checks/twins.jpg`) shows each pack beside its Adobe file for a look by eye.

## Licences

| Component | Use | Licence |
|-----------|-----|---------|
| design-catalog (this repository) | generators, renderer, mask hash, stroke-glyph labels | this repository |
| Pillow 12.3 (pip) | JPG and PNG files, previews, kit images; its LittleCMS builds the sRGB profile | MIT-CMU |
| NumPy 2.5 (pip) | seam and image checks | BSD-3-Clause (bundled parts MIT, 0BSD, Zlib, CC0-1.0) |
| Shapely 2.2 (pip, used by design-catalog) | polygon geometry | BSD-3-Clause |
| Playwright 1.63 (Node, already installed) | drives Chromium to render SVG | Apache-2.0 |
| Chromium (bundled with Playwright) | SVG renderer | BSD-3-Clause |

No font files, photos, stock images, sounds or third-party artwork are used. Every paper,
preview, logo and banner is drawn by this code; contact-sheet labels use design-catalog's own
stroke alphabet.
