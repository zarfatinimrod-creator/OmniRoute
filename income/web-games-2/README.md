# Rootlace and Bargeway

Two original browser puzzle games built for itch.io, CrazyGames, GameDistribution and GamePix.
Plain JavaScript (classic scripts, no framework, no npm dependencies); everything you see or hear is
drawn or synthesised by the code at run time. Each game opens from `file://`, works offline, and
uses the network only for the portal SDK on that portal's build.

## The games

**Rootlace.** Turn square tiles so the roots join every bud to its seed. No root may end loose and
the roots may not form a loop. Later gardens have two seeds (gold and violet) whose root systems
may never meet, stone bridges that let one root cross another, and pebbles that hold no root.
72 levels in 6 chapters of 12 (Sprout, Seedling, Pebble path, Two seeds, Stone bridges, Old
garden). Every level has exactly one solution, checked by the solver in `game/js/engine.js` and by
an independent Python solver in `tests/`. Tap/click turns clockwise, right-click turns
anticlockwise, a long press (450 ms) pins a square. Keyboard: arrows, Space/Enter, Shift+Space, P,
Z (undo), H (hint), R (restart).

**Bargeway.** A sliding-block canal. Slide barges along their length, ferries in any direction,
and sail the gold barge out through the lock gate; a barred gate opens only while a boat stands on
the winch square. 72 levels in 6 chapters of 12 (Harbour, Busy basin, Ferries, Winch, Long haul,
Night shift). Each level shows the exact fewest moves (breadth-first search over every reachable
position, at most 150,000 per level), and the hint gives the next move of a shortest solution from
any position. Drag a piece, or tap it and tap a cell. Keyboard: arrows move the cursor, Space picks
up and puts down, arrows slide the held piece, Z, H, R.

Both games: a daily puzzle made from the date (a 400-day table is written into each build, later
dates are made on the device), unlimited undo, hints (the first is free, then a 60-second wait; on
the CrazyGames, GameDistribution and GamePix builds a rewarded ad can skip the wait), sound effects
and music made with WebAudio (separate switches, remembered), a three-step animated "How to play",
and progress saved in the browser. Layout from 360x640 to 1920x1080, mouse, touch and keyboard.

## Folder

```
rootlace/game/        the Rootlace game (index.html, style.css, js/, fonts/OFL.txt)
rootlace/tools/       gen_levels.js + levels.seed.json (rebuilds js/levels.js byte for byte)
rootlace/store/       store texts with {{PLACEHOLDERS}} filled by the build
bargeway/...          the same for Bargeway
shared/               the shell both games run in (menus, saves, hints, audio, portal adapters)
tools/build.py        builds the zips, store texts, media and checks
tools/gen_dailies.js  writes the daily table for a build
tools/verify.js       plays the real builds headless (Playwright + Chromium)
tools/capture.js      renders covers, screenshots, the GIF and the videos from the real game
tests/                Python unittest suite (calls Node and Chromium through subprocess)
```

## Play it locally

```
python3 tools/build.py --game rootlace --dev-fonts   # writes the subset WOFF files into rootlace/game/fonts
```

then open `rootlace/game/index.html` (or the Bargeway one). Without the fonts the game still runs,
in fallback fonts.

## Build

```
python3 tools/build.py --game rootlace|bargeway --out OUT_DIR --brand "PUBLISHER NAME" \
  [--gd-game-id GAME_ID] [--daily-start YYYY-MM-DD] [--daily-days 400]
```

Writes `OUT_DIR/<game>/1.0.0/`: `itch/`, `crazygames/`, `gamepix/` and, only with `--gd-game-id`,
`gamedistribution/` zips; `store/` (filled texts with the measured counts), `media/<portal>/`
(covers, screenshots, GIF, videos rendered headless from the real itch build), `checks/`
(screenshots from the browser checks) and `build-report.json` (sizes, file counts, sha256, level
stats, every check). Without `--gd-game-id` the GameDistribution zip is skipped and the report
gives the rebuild command (same `--brand` and `--daily-start`). Output folder, brand and ids come
only from the arguments; nothing about the publisher is stored in this folder.

Options: `--targets itch,crazygames,gamedistribution,gamepix`, `--version 1.0.1`, `--skip-media`,
`--skip-verify`, `--stage-dir DIR` (keep the unpacked builds), `--font-dir DIR` (default
`/usr/share/fonts`). The daily table for 400 days takes about 5 minutes for Bargeway. Zips are
deterministic: the same sources and arguments give the same bytes. Extra cover sizes, when a portal
dashboard asks for one: `node tools/capture.js --game rootlace --build STAGED_ITCH_DIR --out DIR --size 1024x768`.

Rebuild the level sets (seconds; the output must not change unless the seed file does):

```
node rootlace/tools/gen_levels.js
node bargeway/tools/gen_levels.js
```

## Tests

```
cd income/web-games-2 && python3 -m unittest discover -s tests
```

About five minutes, no network. Every shipped level against an independent Python solver
(Rootlace: exactly one solution, equal to the stored one; Bargeway: par, reachable-state count,
stored solution, no duplicate or mirrored basin, and the JS hint from the start and 20 random
positions per level lowers the distance by exactly 1), the chapter ramps, a 14-day daily sample
(`W2_FULL=1` for 400 days), byte-identical level regeneration, two builds with identical zip
hashes, the zip and text rules, the How-to text against the rules, repository hygiene, and the
headless browser run of `tools/verify.js` (mouse, touch and keyboard solves, reload keeps progress
and the hint timer, no AudioContext before a gesture, zero console errors and zero network
requests, ten viewport sizes on every screen, a throttled load-time check, Bargeway hint timing,
daily parity between Node and Chromium, and the three portal adapters against stub SDKs and with no
SDK). `W2_OUT=OUT_DIR` adds checks on a finished output folder (every day of the shipped daily
tables, zip hashes, media sizes, video freezes, first frame = cover).

## Portals

The adapters (`shared/js/adapters/`) load the SDK only on that portal's build, wait at most three
seconds for it, and the game is fully playable without it. Ads only between levels (after "Next
level") and an optional rewarded ad for a hint while the hint wait runs; play is paused and audio
muted during an ad. CrazyGames SDK v3 (loading and gameplay events, data module saves, the portal
mute setting), GameDistribution (`GD_OPTIONS`, `SDK_GAME_PAUSE`/`SDK_GAME_START`, rewarded only
after `SDK_REWARDED_WATCH_COMPLETE`), GamePix SDK v3 (`lifecycle.loading`/`loaded`/`gameStart`, no
save written before `loaded()` settles, `ads.interstitial()` between levels, `ads.reward()` counted
only on a `{success: true}` result, `pause`/`resume` events).

## Licences

- Game code, puzzles, drawings, sounds and music: Copyright 2026 the author of this folder. All
  rights reserved. Not covered by the repository licence (`LICENSE` in this folder applies to
  everything under `income/web-games-2/`). No stock, scraped or generated images or audio.
- Fonts: Caladea Bold (Copyright 2012 The Caladea Project Authors) and Inter / Inter Display
  (Copyright 2016 The Inter Project Authors), SIL Open Font License 1.1 with no Reserved Font Name,
  subset to Basic Latin at build time from the Debian packages `fonts-crosextra-caladea` and
  `fonts-inter`. The licence ships in every zip as `fonts/OFL.txt`.
- Build and test tools, not shipped in the games: Python 3 standard library, fontTools (MIT,
  already installed; no pip install needed), Node.js (MIT), Playwright (Apache-2.0) with the
  installed Chromium (never `playwright install`), ffmpeg (LGPL/GPL, used as a tool only; its
  output is not encumbered). No GPL or LGPL code is inside any game.
- Parts of `tools/` and `shared/` are adapted from `income/puzzle-web-games/` (same author); each
  such file names its source on its first line.
