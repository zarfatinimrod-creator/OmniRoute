#!/usr/bin/env node
/* Renders the store media from the real game (no mock-ups): covers, screenshots, a GIF and two
   videos, with real mouse input and the game's virtual clock (?capture=1) so frames are exact.
   Usage: node tools/capture.js --game BUILD_DIR --out MEDIA_DIR [--pdf-preview PNG]
   Needs ffmpeg on PATH. The network is blocked for every page. Prints one JSON line. */
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const pw = require('./pw.js');

const argv = process.argv.slice(2);
function arg(name) { const i = argv.indexOf(name); return i >= 0 ? argv[i + 1] : null; }
const GAME = path.resolve(arg('--game'));
const OUT = path.resolve(arg('--out'));
const PDF_PREVIEW = arg('--pdf-preview');
const made = [];
const videoPlans = [];

function dir(...p) { const d = path.join(OUT, ...p); fs.mkdirSync(d, { recursive: true }); return d; }

async function open(browser, w, h, query, dpr) {
  const o = await pw.openPage(browser, { viewport: { width: w, height: h }, dpr: dpr || 1 });
  await o.page.goto(pw.fileUrl(GAME, query));
  return o;
}

async function cover(browser, w, h, file) {
  const o = await open(browser, w, h, `capture=cover&w=${w}&h=${h}`);
  await o.page.waitForFunction(() => window.__coverReady === true, null, { timeout: 15000 });
  await o.page.screenshot({ path: file });
  if (!path.relative(OUT, file).startsWith('..')) made.push(path.relative(OUT, file));
  await o.ctx.close();
}

async function game(browser, w, h, dpr, setup) {
  const o = await open(browser, w, h, 'capture=1&date=2026-12-09', dpr);
  await pw.waitReady(o.page);
  if (setup) await setup(o.page);
  return o;
}

async function tick(page, ms) { await page.evaluate((m) => window.__qpp.tick(m), ms); }

// Mouse-drag along `cells`, calling frame() after every small move.
async function dragPath(page, cells, n, perSeg, frame) {
  const pts = await pw.centers(page, cells, n);
  await page.mouse.move(pts[0].x, pts[0].y);
  await page.mouse.down();
  for (let i = 1; i < pts.length; i++) {
    for (let k = 1; k <= perSeg; k++) {
      await page.mouse.move(pts[i - 1].x + ((pts[i].x - pts[i - 1].x) * k) / perSeg, pts[i - 1].y + ((pts[i].y - pts[i - 1].y) * k) / perSeg);
      if (frame) await frame();
    }
  }
  await page.mouse.up();
}

async function partial(page, frac) {
  const p = await page.evaluate(() => window.__qpp.puzzle());
  const k = Math.max(2, Math.round(p.solution.length * frac));
  await dragPath(page, p.solution.slice(0, k), p.size, 2);
  return p;
}

function ffmpeg(args) { execFileSync('ffmpeg', ['-y', '-loglevel', 'error'].concat(args)); }

async function main() {
  const browser = await pw.launch();
  try {
    // ---- covers
    await cover(browser, 630, 500, path.join(dir('itch'), 'cover-630x500.png'));
    await cover(browser, 1920, 1080, path.join(dir('crazygames'), 'cover-1920x1080.png'));
    await cover(browser, 800, 1200, path.join(dir('crazygames'), 'cover-800x1200.png'));
    await cover(browser, 800, 800, path.join(dir('crazygames'), 'cover-800x800.png'));
    await cover(browser, 512, 512, path.join(dir('gamedistribution'), 'thumb-512x512.png'));
    await cover(browser, 512, 384, path.join(dir('gamedistribution'), 'thumb-512x384.png'));
    await cover(browser, 200, 120, path.join(dir('gamedistribution'), 'thumb-200x120.png'));

    // ---- itch screenshots
    const itch = dir('itch');
    let o = await game(browser, 1280, 720, 1, async (page) => {
      await page.evaluate(() => window.__qpp.goLevel(40));
      await partial(page, 0.55);
      await tick(page, 100);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-1-in-progress.png') });
    await o.ctx.close();

    o = await game(browser, 1280, 720, 1, async (page) => {
      await page.evaluate(() => window.__qpp.goLevel(30));
      await tick(page, 20); // the first frame only starts the clock
      await tick(page, 95000);
      await pw.solveByMouse(page);
      await tick(page, 700);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-2-solved.png') });
    await o.ctx.close();

    o = await game(browser, 360, 640, 2, async (page) => {
      await page.evaluate(() => window.__qpp.goDaily('2026-12-09'));
      await partial(page, 0.4);
      await tick(page, 100);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-3-daily-portrait.png') });
    await o.ctx.close();

    o = await game(browser, 1280, 720, 1, async (page) => {
      await page.evaluate(() => {
        const s = window.__qpp.save();
        for (let id = 1; id <= 17; id++) if (id !== 15) s.solved[id] = { t: 40 + id * 7, h: id % 5 === 0 ? 1 : 0 };
        s.cur = 15;
        window.__qpp.setSave(s);
        window.__qpp.open('levels');
        window.__qpp.setLevelsTab(1);
      });
      await tick(page, 50);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-4-levels.png') });
    await o.ctx.close();

    o = await game(browser, 1280, 720, 1, async (page) => {
      await page.evaluate(() => { window.__qpp.open('howto'); window.__qpp.setHowStep(2); });
      await tick(page, 2200); // 5 of 6 pieces: the line turns at the dot and goes straight through the ring
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-5-how-to-play.png') });
    await o.ctx.close();
    made.push('itch/screenshot-1..5');

    // ---- GIF: a scripted solve of a 5x5 level, 640x400, 12 fps
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'qpp-frames-'));
    try {
      let fi = 0;
      const gdir = path.join(tmp, 'gif');
      fs.mkdirSync(gdir);
      o = await game(browser, 640, 400, 1, async (page) => { await page.evaluate(() => window.__qpp.goLevel(16)); });
      const snap = async () => { await o.page.screenshot({ path: path.join(gdir, `f${String(fi++).padStart(4, '0')}.png`) }); };
      const step = async () => { await tick(o.page, 83); await snap(); };
      for (let i = 0; i < 8; i++) await step();
      const p16 = await o.page.evaluate(() => window.__qpp.puzzle());
      await dragPath(o.page, p16.solution, p16.size, 4, step);
      while (fi < 108) await step();
      await o.ctx.close();
      ffmpeg(['-framerate', '12', '-i', path.join(gdir, 'f%04d.png'), '-vf',
        'split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle',
        '-loop', '0', path.join(itch, 'solve.gif')]);
      made.push('itch/solve.gif');

      // ---- CrazyGames videos: 16 s, 30 fps (captured at 15 fps), first frame = the cover, no audio.
      // Two levels solved in full; the frames per piece are worked out so that the second level's
      // card shows for the whole last second and nothing stands still for 2 s or more.
      const cg = dir('crazygames');
      const FPS = 15, TOTAL = 16 * FPS, COVER_FRAMES = 23, MAX_STILL = 2 * FPS - 1, CARD_DELAY = 10;
      for (const [name, vw, vh, coverFile] of [
        ['video-landscape-1920x1080.mp4', 960, 540, 'cover-1920x1080.png'],
        ['video-portrait-1080x1620.mp4', 540, 810, 'cover-1080x1620.png']
      ]) {
        const [la, lb] = [26, 27];
        const vdir = path.join(tmp, name);
        fs.mkdirSync(vdir);
        const coverPath = path.join(tmp, coverFile);
        if (coverFile === 'cover-1920x1080.png') fs.copyFileSync(path.join(cg, coverFile), coverPath);
        else await cover(browser, vw * 2, vh * 2, coverPath);
        let vi = 0;
        const sig = []; // one game-state signature per frame, for the stillness checks below
        const put = (src) => { fs.copyFileSync(src, path.join(vdir, `f${String(vi++).padStart(4, '0')}.png`)); sig.push('cover'); };
        for (let i = 0; i < COVER_FRAMES; i++) put(coverPath);
        o = await game(browser, vw, vh, 2, async (page) => {
          await page.evaluate((id) => {
            // a player who has solved every level before this one, so "Next level" opens the next level
            const s = window.__qpp.save();
            for (let i = 1; i < id; i++) s.solved[i] = { t: 60 + i * 9, h: 0 };
            window.__qpp.setSave(s);
            window.__qpp.goLevel(id);
          }, la);
        });
        const state = () => o.page.evaluate(() => [window.__qpp.level(), window.__qpp.segs().length, window.__qpp.solved(),
          !document.getElementById('card').hidden].join('|'));
        const shotV = async () => {
          await o.page.screenshot({ path: path.join(vdir, `f${String(vi++).padStart(4, '0')}.png`) });
          sig.push(await state());
        };
        const stepV = async () => { await tick(o.page, 1000 / FPS); await shotV(); };
        const pa = await o.page.evaluate(() => window.__qpp.puzzle());
        const lenB = await o.page.evaluate((id) => window.QPP_LEVELS.levels[id - 1].solution.length, lb);
        const segsAll = pa.solution.length - 1 + (lenB - 1);
        // Frame plan: cover, pause, draw A, card A, pause, draw B, card B to the end. The card shows
        // CARD_DELAY frames after the solve (650 ms), and the solve itself lands up to `per` frames
        // before the drag ends, so the last card run is endHold - CARD_DELAY plus 0..per frames.
        const preB = 6, cardA = CARD_DELAY + 16, endMin = CARD_DELAY + FPS + 2;
        let preA = 6, endHold = endMin;
        const free = TOTAL - COVER_FRAMES - preA - cardA - preB - endHold;
        const per = Math.min(6, Math.floor(free / segsAll));
        if (per < 2) throw new Error('video plan: ' + segsAll + ' pieces do not fit in ' + free + ' frames');
        const endMax = CARD_DELAY + MAX_STILL - per - 1;
        let slack = free - per * segsAll;
        const addEnd = Math.min(slack, endMax - endHold);
        endHold += addEnd;
        slack -= addEnd;
        preA += slack;
        for (let i = 0; i < preA; i++) await stepV();
        await dragPath(o.page, pa.solution, pa.size, per, stepV);
        for (let i = 0; i < cardA; i++) await stepV();
        await pw.press(o.page, '#b-next');
        for (let i = 0; i < preB; i++) await stepV();
        const pn = await o.page.evaluate(() => window.__qpp.puzzle());
        await dragPath(o.page, pn.solution, pn.size, per, stepV);
        while (vi < TOTAL) await stepV();
        await o.ctx.close();
        // Checks: exactly TOTAL frames; level B solved with its card showing for the last second;
        // the picture changes at least every 2 s.
        if (vi !== TOTAL) throw new Error(name + ': ' + vi + ' frames, want ' + TOTAL);
        const last = sig.slice(TOTAL - FPS);
        if (!last.every((x) => x === lb + '|' + (lenB - 1) + '|true|true')) throw new Error(name + ': last second is not the solved card of level ' + lb + ': ' + last.join(' '));
        let run = 1, longest = 1, at = 0;
        for (let i = 1; i < sig.length; i++) {
          run = sig[i] === sig[i - 1] ? run + 1 : 1;
          if (run > longest) { longest = run; at = i - run + 1; }
        }
        if (longest > MAX_STILL) throw new Error(name + ': ' + longest + ' frames without change from frame ' + at + ' (' + sig[at] + ')');
        ffmpeg(['-framerate', String(FPS), '-i', path.join(vdir, 'f%04d.png'), '-vf', 'fps=30,format=yuv420p',
          '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-an', '-movflags', '+faststart', path.join(cg, name)]);
        made.push('crazygames/' + name);
        videoPlans.push({ name, frames_per_piece: per, levels: [la, lb], longest_still_frames: longest });
      }
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }

    // ---- itch cover for the printable PDF page: a padded copy of the first preview
    if (PDF_PREVIEW) {
      const pdir = dir('pdf-page');
      const htmlDir = fs.mkdtempSync(path.join(os.tmpdir(), 'qpp-pdf-'));
      try {
        const img = path.join(htmlDir, 'preview.png');
        fs.copyFileSync(PDF_PREVIEW, img);
        fs.writeFileSync(path.join(htmlDir, 'index.html'),
          '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;width:630px;height:500px;background:#f6f1e4;overflow:hidden}' +
          'img{position:absolute;left:50%;top:20px;height:460px;transform:translateX(-50%);box-shadow:0 3px 14px rgba(47,47,47,.25)}</style>' +
          '<img src="preview.png" alt="">');
        const p = await pw.openPage(browser, { viewport: { width: 630, height: 500 } });
        await p.page.goto('file://' + path.join(htmlDir, 'index.html'));
        await p.page.waitForFunction(() => document.querySelector('img').complete);
        await p.page.screenshot({ path: path.join(pdir, 'cover-630x500.png') });
        await p.ctx.close();
        made.push('pdf-page/cover-630x500.png');
      } finally {
        fs.rmSync(htmlDir, { recursive: true, force: true });
      }
    }
  } finally {
    await browser.close();
  }
  console.log(JSON.stringify({ ok: true, made, videos: videoPlans }));
}

main().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
