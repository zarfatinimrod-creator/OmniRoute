# POD exports: Spreadshirt and Displate

Print files for two print-on-demand sites, drawn by the design-catalog generators in
`../design-catalog`:

- **Spreadshirt Marketplace**: 10 of the catalogue's 20 t-shirt designs, redrawn from the same
  SVGs at Spreadshirt's size.
- **Displate**: 12 wall-art pieces drawn with new seeds and new palettes, so none is a copy of an
  Adobe Stock file from the catalogue.

**design-catalog is read-only.** This code imports it (`build.generate`, `designcat.registry`,
`render`, `maskhash`, `glyphs`, `listings`, `sets.gr`) and never writes into it.

## What a build makes

Written to an output folder outside the repository.

`spreadshirt/`

- 10 PNGs, 3636 x 4000 px (the catalogue's 5000:5500 shape with the long side at Spreadshirt's
  4000 px limit), transparent, every alpha value 0 or 255 (checked by histogram), each under
  10 MB. Each SVG is redrawn with the catalogue seed and compared byte for byte with the
  catalogue's TeePublic source before it is rendered.
- `listings.csv` and `paste-sheet.md`: title (under 35 characters), description (at most 200
  characters, ending with the honest line), 10 tags taken from the art, and the product colours
  to switch off for each design.
- `contact-sheet.png` for the owner's approval, `owner-steps-he.md`, `manifest.json`.

The colours to switch off are measured: a garment colour is switched off when more than 30% of
a design's opaque pixels fall below a WCAG contrast ratio of 3 against it. The garment names are
generic; Spreadshirt's own names differ by product.

`displate/`

- 12 PNGs, 4060 x 2900 or 2900 x 4060 px, 300 DPI in the pHYs chunk, each under 30 MB: 3
  paper-cut hills (catalogue generator CF08), 3 guilloche medallions (the catalogue's guilloche
  curves in new arrangements), 2 contour maps (CF01) and 4 geometric pieces (QG04, QG01, QG08,
  QG03). One flat background reaches every edge; the art sits inside a shape planned 260 px
  from every edge and measured on the PNG (Displate asks for 200 px).
- `listings.csv`: title, 13 to 15 tags, description ending with the honest line, orientation
  and the largest print size (only portrait prints in XL).
- `contact-sheet.png` with the 1.4:1 crop preview (red line the print edge, dashed line 200 px
  inside it), `owner-steps-he.md`, `manifest.json`, and `src/` (the SVG sources, never
  uploaded).

Every listing says: "Drawn by original code written with an AI coding assistant; no
image-generation model."

## Near-duplicate checks

The catalogue's mask hash (`designcat.maskhash`, 1024 bits, threshold 216) is computed three
ways for every Displate piece and compared with every Adobe Stock file of the catalogue (their
hashes come from the catalogue manifest, after each file's sha256 is checked): the whole image
rendered at 256 px, the whole finished PNG resized with Pillow, and the drawn region alone (the
art inside its shape). A piece under 216 bits on any of them stops the build. The 12 pieces are
also checked against each other on the drawn region, and the 10 Spreadshirt designs against each
other.

## Run

Python 3 with numpy, shapely and Pillow, and Node.js with Playwright's installed Chromium (the
same tools design-catalog uses). Nothing goes to the network.

```bash
cd income/pod-exports
python3 make_kits.py --out '<folder outside the repository>' \
    --catalog '<design-catalog output folder>' --seed '<a Displate seed>' \
    [--owner-notes '<owner notes JSON outside the repository>'] [--only spreadshirt|displate]
python3 -m unittest discover -s tests            # about 10 seconds
```

- `--catalog` is the output folder of a design-catalog build (it holds `manifest.json`,
  `teepublic/src/` and the Adobe Stock files).
- The Displate seed comes from `--seed` or `POD_EXPORTS_SEED` and is never stored here. The same
  inputs give the same files.
- `make_kits.py` refuses an output folder or a notes file inside the repository.
- `--owner-notes` (or `POD_EXPORTS_OWNER_NOTES`): a JSON file with the owner's own lines for the
  Hebrew steps (designer name, payout, tax form, business file). The keys are listed in
  `podexports/owner.py`; without the file the steps use generic lines. Its `private_words` list
  (and `POD_EXPORTS_PRIVATE_WORDS`, comma separated) are words the hygiene test makes sure never
  appear in this folder.
- `--design-catalog` (or `POD_EXPORTS_DESIGN_CATALOG`) points at another copy of design-catalog.
- A full build takes about 4 to 6 minutes; the contour pieces are the slow ones.

## Files

- `make_kits.py`: the command line.
- `podexports/spreadshirt.py`: selection, listings, render and checks for Spreadshirt.
- `podexports/displate.py`: the 12 Displate layouts, listings, render and checks.
- `podexports/compose.py`: wraps catalogue SVGs in shapes on a flat background.
- `podexports/checks.py`: alpha, DPI, clear margin, contrast, mask-hash comparisons.
- `podexports/sheets.py`: contact sheets, labelled with the catalogue's stroke alphabet.
- `podexports/owner.py`: the owner's steps in Hebrew.

## Licences

- This folder: same licence as the repository.
- Shapely (BSD-3-Clause), NumPy (BSD-3-Clause), Pillow (MIT-CMU licence), Playwright
  (Apache-2.0) with Chromium (BSD-3-Clause), all as already used by design-catalog.
- No fonts, images or sounds: every shape and every label is drawn by code.
