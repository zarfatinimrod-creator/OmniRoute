# print3d: parametric 3D-print files in code

Fifteen printable designs (Hebrew letter cookie cutters, letter tiles and puzzle trays, a Purim
gragger, dreidels, a mezuzah case, a tzedakah box, a mishloach manot box and desk organizers),
built as watertight meshes from Python, checked for printability in code, rendered, and packed
with listing texts for zero-cost 3D model marketplaces.

Hebrew geometry comes only from the clean-room letter strokes in
`../tracing-font/data/strokes.json` (see its `PROVENANCE.md`); no font outline is used.

## Run

```
pip install manifold3d                      # once; shapely, numpy and Pillow are assumed installed
python3 build.py --out DIR [--only P1,P5] [--shop-name NAME] [--jobs 4]
python3 verify.py --out DIR                 # writes DIR/verify-report.txt, exit 1 on any FAIL
python3 -m unittest discover -s tests       # offline, about one minute
```

`--out` (or the environment variable `PRINT3D_OUT`) is required; there is no default folder and a
folder inside this repository is refused. `--shop-name` only goes into the licence header and
the Printables link line. The same code gives byte-identical STL, 3MF, PNG and zip files.

## Output, per product `DIR/<P-id>-<slug>/`

- `files/` one binary STL per part and its 3MF twin (millimetres; the gragger 3MF has one object
  per body, tile 3MFs have the letter as a second object for a colour change)
- `plates/` ready 3MF plates, parts 5 mm apart on 180 x 180 mm
- `images/` 1200 x 1200 renders (iso front, iso back, top, front, optional detail), a printed-look
  close-up with a RENDER tag, a top-view grid for the letter sets, `hero-4x3.png`,
  `cover-16x9.png`, `thumb.png`
- `print-settings.txt`, `README.txt`, `LICENSE.txt`, `listing/*.txt`, `<P-id>.zip`

Top level: `handover-he.md`, `build-report.md` (strokes.json SHA-256, files, volumes),
`manifest.json` (SHA-256 of every file), `verify-report.txt`.

## Layout

| Path | What |
|---|---|
| `print3d/strokes.py` | read strokes.json; letter and word footprints (shapely) |
| `print3d/solid.py` | shapely to manifold3d helpers, canonical meshes, horizontal open/close |
| `print3d/designs/` | one module per design group (D1-D15) |
| `print3d/stl.py`, `print3d/threemf.py` | our own binary STL and 3MF core writers and readers |
| `print3d/render.py` | numpy z-buffer renderer (Lambert, contact shadow, layer banding) |
| `print3d/checks.py` | C2-C10 checks on meshes read back from the files |
| `print3d/products.py` | catalogue P1-P11: titles, prices, tags, scenes |
| `print3d/texts.py` | listings, README, licence, print settings, Hebrew handover |
| `print3d/pipeline.py` | builds a product folder and the top-level reports |
| `build.py`, `verify.py` | command line |

## Licences of everything used

| Item | Licence / origin |
|---|---|
| Hebrew letter strokes | made in this repository, clean-room (`../tracing-font/data/PROVENANCE.md`); no font outline used |
| DejaVu Sans, only for the small RENDER tag on the printed-look image | DejaVu / Bitstream Vera licence (free use; the font may not be sold by itself); loaded from the system by Pillow, not shipped |
| manifold3d 3.5.5 (pip) | Apache-2.0 |
| shapely 2.2, numpy | BSD-3-Clause (the numpy wheel also bundles 0BSD, MIT, Zlib and CC0 parts) |
| Pillow | MIT-CMU |
| All geometry, renders and texts | written here in code; no stock, scraped or third-party models or images |

No other font, image or sound is used.
