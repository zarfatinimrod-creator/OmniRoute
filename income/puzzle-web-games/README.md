# Margin Line

An original pencil-and-paper path puzzle for the browser. Draw one line from one door in the frame
to the other. The numbers in the margins say how many squares of each row and column the line
passes through. A dot means the line turns in that square; a ring means it goes straight
through. Every puzzle has exactly one solution, proved by a solver.

Plain HTML, CSS and JavaScript. No server, no network, no tracking, no build step needed to play.
Works from `file://`, offline, from 360x640 to 1920x1080, portrait and landscape, with mouse,
touch and keyboard. Progress is saved in `localStorage` (or the portal's save data where a portal
offers it). The portal builds load that portal's SDK, which runs its ads and their tracking; the
About screen of each build says so (`PRIVACY` in `tools/build.py`).

## What is in the game

- 72 levels in six chapters named after pencil grades (6H, 4H, 2H, HB, 2B, 4B), 4x4 to 7x7.
  A chapter opens after 8 of the 12 levels before it are solved.
- A daily puzzle made from the date (`margin-line-daily:YYYY-MM-DD`), 5x5 to 7x7 by weekday,
  with a streak counter. The build stores the next 400 days in `js/dailies.js`, so the puzzle
  opens at once; a date outside that table is made on the device behind a short message.
- Hint (the first one is free, then one a minute), undo, restart with a confirm step,
  "mark empty" notes.
- Pencil sounds and slow generative music made with WebAudio, each with its own switch.
- A three-step how-to-play screen with an animated example; tips on levels 1 to 4.

## Folder

```
game/                 the game itself (index.html, style.css, js/, fonts/OFL.txt)
  js/engine.js        rules, checker, solver, generator, grader, daily puzzle, hints (UMD)
  js/levels.js        the 72 shipped levels (generated, do not edit by hand)
  js/dailies.js       empty here; the build writes the daily puzzles for a year ahead
  js/ui.js            drawing, input, screens, saving, the test hooks on window.__qpp
  js/adapters/        none.js (itch.io), crazygames.js, gamedistribution.js
store/                store page templates (itch.io game page, itch.io page for the printable
                      PDF, CrazyGames, GameDistribution); the build fills in the numbers
tools/gen_levels.js   builds js/levels.js from tools/levels.seed.json
tools/gen_dailies.js  writes js/dailies.js (called by build.py)
tools/build.py        zips, store texts, media and checks
tools/verify.js       plays the real builds headless (Playwright + Chromium)
tools/capture.js      renders covers, screenshots, the GIF and the videos from the real game
tests/                Python unittest suite (calls Node and Chromium through subprocess)
```

## Play it locally

The fonts are made at build time from the system copies (see Licences), so a fresh checkout needs:

```
python3 tools/build.py --dev-fonts      # writes the subset WOFF files into game/fonts
```

then open `game/index.html` in a browser. Without that step the game still runs, in fallback fonts.

## Build

```
python3 tools/build.py --out OUT_DIR --brand "PUBLISHER NAME" [--gd-game-id GAME_ID] \
  [--pdf-preview PATH/preview-1-cover.png]
```

`--brand` is the publisher name shown on the title screen, in the About screen's credit and
copyright lines, in `build.json` and in the store texts (`{{BRAND}}` in `store/*.md`). It is not
written anywhere in this folder; without it the build uses "Margin Line".

Writes `OUT_DIR/margin-line/1.0.0/`:

- `itch/margin-line-itch.zip`, `crazygames/margin-line-crazygames.zip` and, only when
  `--gd-game-id` is given, `gamedistribution/margin-line-gd.zip` (the GameDistribution SDK needs
  the Game ID from its dashboard, so without it that zip is skipped and the report says so). To
  add it later, rerun with the same `--brand` and `--daily-start` plus `--gd-game-id`; the filled
  `store/gamedistribution.md` and the report's skip note both spell out that command with this
  build's values (`{{DAILY_START}}`).
- `store/` the filled-in store texts, `media/` covers, screenshots, a GIF and two videos rendered
  headless from the real build, `checks/` screenshots from the browser checks,
  `build-report.json` with sizes, hashes and every check result. The media checks include: every
  cover and thumbnail has a paper-coloured border (nothing cut off at the edge), and neither video
  stands still for 2 seconds or more (ffmpeg `freezedetect`).

Options: `--targets itch,crazygames`, `--skip-media`, `--skip-verify`, `--version 1.0.1`,
`--stage-dir DIR` (keep the unpacked builds), `--font-dir DIR` (default `/usr/share/fonts`),
`--daily-start YYYY-MM-DD` (first date in `js/dailies.js`, default today) and `--daily-days N`
(default 400). Zips are deterministic: the same sources and the same `--daily-start` give the
same bytes.

Rebuild the level set (about 25 seconds; the output must not change unless the seed file does):

```
node tools/gen_levels.js [--stats]
```

## Tests

```
cd income/puzzle-web-games && python3 -m unittest discover -s tests
```

About two to three minutes. No network. The suite checks every shipped level and a 400-day
daily table from `tools/gen_dailies.js` with an independent Python solver, checks that the cover
puzzle is not a shipped level, rebuilds `levels.js` byte for byte, builds every zip twice (same
hashes), checks the zip rules of each portal, checks that `--brand` reaches the zips and store texts
and that only the itch zip says "this device only" and "no tracking" (each build's About screen
carries its own privacy line), and plays the builds in headless Chromium: solved by
mouse, touch and keyboard, reload keeps progress and the hint timer, the keyboard still works after
a button is clicked, a solved level never opens a locked chapter, sound starts on a touch with the
browser's autoplay rule emulated, the daily table matches `Q.daily` and the fallback shows its
message, zero console errors, zero network requests, every screen at eight viewport sizes (with
no circled margin number cut off by the canvas edge, on the game and the how-to board), a
throttled load-time check, and the CrazyGames and GameDistribution adapters against stub SDKs
(including an ad the SDK starts by itself) and with no SDK at all.

## Portals

The portal adapters are thin. Each one loads its SDK only on that portal's build, waits at most
three seconds for it, and the game is fully playable when it never arrives.

- Ads only between levels (after "Next level", on the button's pointerup) and an optional
  rewarded ad for a hint while the hint timer runs. Audio is muted and play is paused during an
  ad. No ad ever starts from the keyboard path or during play.
- CrazyGames: SDK v3, `gameplayStart/Stop`, `loadingStart/Stop`, `happytime`, the data module for
  saves when the portal provides it, the portal mute setting.
- GameDistribution: `GD_OPTIONS` with the Game ID, `SDK_GAME_PAUSE` / `SDK_GAME_START`,
  `preloadAd('rewarded')`, the hint only after `SDK_REWARDED_WATCH_COMPLETE`.

## Licences

- Game code, puzzles, drawings, sounds and music: Copyright 2026 the author of this folder. All
  rights reserved. Not covered by the repository licence. This is a deliberate choice, made
  before the folder was first published: `LICENSE` in this folder applies to everything under
  `income/puzzle-web-games/` instead of the repository's MIT licence, so nobody else may upload
  the game to a portal or sell it. The code
  stays readable here (GitHub's terms let other users view and fork public repositories on
  GitHub). Everything visible or audible is produced by the code at run time. No stock, scraped
  or generated images or audio.
- Fonts: Caladea (Copyright 2012 The Caladea Project Authors) and Inter (Copyright 2016 The Inter
  Project Authors), both under the SIL Open Font License 1.1, subset to Latin at build time from
  the Debian/Ubuntu packages `fonts-crosextra-caladea` and `fonts-inter`. The licence text ships in
  every zip as `fonts/OFL.txt`.
- Build and test tools, not shipped in the game: Node.js (MIT), Playwright (Apache-2.0) with its
  Chromium (BSD-style), fontTools (MIT, Python package `fonttools`, already present here; install
  with `pip install fonttools` if missing), ffmpeg (LGPL/GPL) for the GIF and the videos. Nothing
  else is installed.
