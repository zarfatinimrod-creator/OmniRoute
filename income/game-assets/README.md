# Code-made game asset packs

Builds five products from procedural code only (no photos, no recordings, no image or audio
generation model):

| | Product | What is in it |
|---|---|---|
| A | Stone, Brick & Ruins - 15 Seamless PBR Materials (1K + Retro 256) | 15 tileable materials, 9 maps each at 1024 px, 256 px retro colour maps, previews |
| B | Wood, Metal & Panels - 15 Seamless PBR Materials (1K + Retro 256) | same, plus an opacity map for the grate |
| C | Synth Game SFX - 100 UI, Coin, Jump, Hit, Magic & Explosion Sounds (WAV + OGG) | 100 sounds, WAV 48 kHz 24-bit + OGG, preview reel, spectrogram sheet |
| D | Procedural Asset Sampler - 3 PBR Materials + 15 Sound Effects (Free) | 3 materials from A/B, 15 sounds from C |
| E | Synth Game SFX - Listen to Every Sound (browser preview) | one offline `index.html` with 100 small OGG previews |

Plus store files for every product (covers, screenshots, Unity key images, shop images, itch /
Gumroad / Payhip / Unity texts) and `handover-he.md`, the owner's click list in Hebrew.

The output folder must be **outside** this repository (`build.py` refuses a path inside it).
The product seed is passed on the command line and only written to `<out>/build-info.json`.

## Run

```bash
# once: three.js for the material previews, in a build folder outside the repo
npm install --prefix "$BUILD_DIR" three@0.187.0

python3 build.py --out "$OUT" --seed <N> --three "$BUILD_DIR/node_modules/three"
python3 verify.py --out "$OUT"                 # acceptance checks 1-21, exit 1 on any failure
python3 -m unittest discover -s tests          # unit tests (no network, small sizes)
```

Options:

- `--only textures|sfx|sampler|listen|store` (repeatable): run some steps. Later steps re-open the
  zips of earlier ones, so `--only store` works on a finished build.
- `--res 2k`: also write 2048 px map folders (off by default: 2K would push the products far over
  the disk budget; the maps are always generated at 2048 px and box-averaged to 1024 px).
- `--workers N`: parallel processes (default 3; one 2048 px material needs about 2-3 GB RAM).
- `--owner-reviewed`: add the sentence "Every material and sound was reviewed by a person before
  release." to every disclosure. Use it only after the owner has really looked at the contact
  sheets and listened to the reel.
- `--keep-work`: keep the unpacked work folder (normally deleted after the zips are written).

A full build takes about 25 minutes on 4 cores (textures 13 min, sounds and reels 6 min).

## Output layout

```
<out>/
  build-info.json                 {"seed": N}
  A_stone_brick_ruins/dist/*.zip  B_wood_metal_panels/dist/*.zip  C_synth_sfx_100/dist/*.zip
  D_free_sampler/dist/*.zip       E_listen_page/dist/listen_page.zip
  store/<product>/                covers, screenshot_NN.png, unity/, shop images, itch.md, itch.html,
                                  gumroad.md, payhip.md, unity.md
  review/                         sfx_preview_reel.mp4, sfx_highlight_30s.mp4 (for the owner)
  handover-he.md                  verify-report.txt (written by verify.py)
```

## How it works

- `gamepacks/noise.py`, `voronoi.py`: periodic building blocks. Spectral noise uses integer
  frequency bins, blurs run in the FFT domain, Voronoi cells use toroidal distance, brick, course,
  herringbone and hexagon layouts divide the tile exactly, so everything tiles.
- `gamepacks/tex_recipes.py`: one named recipe per material (layout, palette, masks, noise
  settings) with its intent and techniques (written to `materials.json` in each pack).
- `gamepacks/texmaps.py`, `texbuild.py`: height -> OpenGL and DirectX normals, ambient occlusion,
  ORM and Unity metallic-smoothness packing, 16-bit height, 1K = exact 2x2 box average of the
  2048 px set, 256 px / 32-colour retro maps. The tile starts at its calmest row and column (a
  circular shift of the periodic maps), so mortar joints and stone gaps do not sit on the border.
- `gamepacks/render.cjs`, `previews.py`: lit sphere and 2 x 2 plane per material with three.js in
  headless Chromium (Playwright); files are served from 127.0.0.1 and every other request is blocked.
- `gamepacks/synth.py`, `sfx_recipes.py`: oscillators, FM, noise colours, filters, envelopes,
  reverb; 100 named sound recipes.
- `gamepacks/audio_io.py`, `sfxbuild.py`: 24-bit WAV, DC removal, trims, fades, a short peak
  limiter, BS.1770 loudness targets per category, true-peak ceiling, a lead-in trim (first sample
  above -40 dBFS within 5 ms), OGG via ffmpeg, measurement via ffmpeg `ebur128`.
- `gamepacks/reel.py`, `listen.py`, `store.py`, `docs.py`, `zips.py`: preview reels, listen page,
  store images, every text, SHA-256 manifests and deterministic zips.

## Dependencies and licences

| Tool | Licence | Used for |
|---|---|---|
| Python 3 standard library (`wave`, `zipfile`, `csv`, ...) | PSF | everything |
| numpy | BSD-3-Clause | all maths |
| Pillow | MIT-CMU (HPND) | PNG/JPEG writing, store images |
| ffmpeg / ffprobe (system binary, with libvorbis, libx264, aac) | LGPL/GPL build, used as a tool only | OGG encoding, loudness/true-peak measurement, reels, spectrograms |
| three.js 0.187.0 (npm, outside the repo) | MIT | material previews (incl. `RoomEnvironment` from its examples) |
| Playwright for Node with its Chromium (already installed; resolvable through `NODE_PATH`) | Apache-2.0 | rendering previews, checking the listen page |
| Inter font (system font, found with `fc-match`, or `GAMEPACKS_FONT_DIR`) | SIL OFL 1.1 | text in images and the reel only; the font file is not shipped |

No other assets are used: every pixel and every sample comes from the code here.

## Honesty rules built into the texts

Every README and store text carries the fixed disclosure: the files are made by procedural code
written with help from an AI coding assistant (Claude, by Anthropic), no image- or
audio-generation model was used, and the packs contain no photos, recordings or third-party
samples. `verify.py` checks that sentence, the licence text, the counts and a list of banned
words (no "hand-made", "photoreal", "best" and similar claims).
