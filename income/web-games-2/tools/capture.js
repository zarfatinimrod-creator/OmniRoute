#!/usr/bin/env node
/* Adapted from income/puzzle-web-games/tools/capture.js (2026-12-06). */
/* Renders the store media from the real game build (no mock-ups): covers, screenshots, a GIF and
   two videos, with real mouse input and the game's virtual clock (?capture=1) so frames are exact.
   Usage: node tools/capture.js --game rootlace|bargeway --build BUILD_DIR --out MEDIA_DIR
          [--size WxH ...]   (only extra covers at these sizes, into MEDIA_DIR/extra/)
   Needs ffmpeg on PATH. The network is blocked for every page. Prints one JSON line. */
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const pw = require('./pw.js');

const argv = process.argv.slice(2);
function arg(name) { const i = argv.indexOf(name); return i >= 0 ? argv[i + 1] : null; }
const NAME = arg('--game');
const BUILD = path.resolve(arg('--build') || '.');
const OUT = path.resolve(arg('--out') || '.');
const SIZES = argv.map((v, i) => (argv[i - 1] === '--size' ? v : null)).filter(Boolean);
if (!/^(rootlace|bargeway)$/.test(NAME || '') || !arg('--build') || !arg('--out')) {
  console.error('usage: node tools/capture.js --game rootlace|bargeway --build BUILD_DIR --out MEDIA_DIR [--size WxH]');
  process.exit(2);
}
const RL = NAME === 'rootlace';
const DATE = '2026-12-12'; // a Saturday: the Rootlace daily is a 6x7 two-seed garden
// Levels used (all shipped levels; covers use their own seeds, never a level's solution).
const PICK = RL
  ? { progress: 40, solved: 30, levelsTab: 1, gif: 14, video: [[16, 17], [20, 21], [13, 14], [5, 6]] }
  : { progress: 40, solved: 30, levelsTab: 1, gif: 5, video: [[9, 10], [7, 8], [11, 12], [5, 6]] };
const made = [];
const videoPlans = [];

function dir(...p) { const d = path.join(OUT, ...p); fs.mkdirSync(d, { recursive: true }); return d; }
function ffmpeg(args) { execFileSync('ffmpeg', ['-y', '-loglevel', 'error'].concat(args)); }

async function open(browser, w, h, query, dpr) {
  const o = await pw.openPage(browser, { viewport: { width: w, height: h }, dpr: dpr || 1 });
  await o.page.goto(pw.fileUrl(BUILD, query));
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
  const o = await open(browser, w, h, 'capture=1&date=' + DATE, dpr);
  await pw.waitReady(o.page);
  await tick(o.page, 20); // the first frame only starts the clock
  if (setup) await setup(o.page);
  return o;
}

async function tick(page, ms) { await page.evaluate((m) => window.__qpp.tick(m), ms); }

// A player who has solved every level before `id`, so "Next level" simply opens the next one.
async function goLevelAsPlayer(page, id) {
  await page.evaluate((n) => {
    const s = window.__qpp.save();
    for (let i = 1; i < n; i++) s.solved[i] = { t: 50 + i * 7, h: 0 };
    s.cur = n;
    window.__qpp.setSave(s);
    window.__qpp.goLevel(n);
  }, id);
}

// One action (a tap, or a drag) played with `frames` frames, calling frame() after each.
async function act(page, a, frames, frame) {
  if (a.type === 'tap') {
    await page.mouse.click(a.x, a.y);
    for (let i = 0; i < frames; i++) await frame();
    return;
  }
  const [p0, p1] = [a.pts[0], a.pts[a.pts.length - 1]];
  const moving = Math.max(1, frames - 2);
  await page.mouse.move(p0.x, p0.y);
  await page.mouse.down();
  for (let k = 1; k <= moving; k++) {
    await page.mouse.move(p0.x + ((p1.x - p0.x) * k) / moving, p0.y + ((p1.y - p0.y) * k) / moving);
    await frame();
  }
  await page.mouse.up();
  for (let i = moving; i < frames; i++) await frame();
}

async function playPart(page, frac) {
  const acts = await page.evaluate(() => window.__qpp.actions());
  const k = Math.max(1, Math.round(acts.length * frac));
  for (const a of acts.slice(0, k)) await act(page, a, 4, () => tick(page, 60));
}

async function solveAll(page) {
  const acts = await page.evaluate(() => window.__qpp.actions());
  for (const a of acts) await act(page, a, 4, () => tick(page, 60));
}

async function main() {
  const browser = await pw.launch();
  try {
    if (SIZES.length) {
      for (const s of SIZES) {
        const m = /^(\d{2,4})x(\d{2,4})$/.exec(s);
        if (!m) throw new Error('bad --size ' + s);
        await cover(browser, +m[1], +m[2], path.join(dir('extra'), `cover-${s}.png`));
      }
      console.log(JSON.stringify({ ok: true, made }));
      return;
    }
    // ---- covers and thumbnails (the game's own cover scene; title inside an 8% margin)
    await cover(browser, 630, 500, path.join(dir('itch'), 'cover-630x500.png'));
    await cover(browser, 1920, 1080, path.join(dir('crazygames'), 'cover-1920x1080.png'));
    await cover(browser, 800, 1200, path.join(dir('crazygames'), 'cover-800x1200.png'));
    await cover(browser, 800, 800, path.join(dir('crazygames'), 'cover-800x800.png'));
    await cover(browser, 512, 512, path.join(dir('gamedistribution'), 'thumb-512x512.png'));
    await cover(browser, 512, 384, path.join(dir('gamedistribution'), 'thumb-512x384.png'));
    await cover(browser, 200, 120, path.join(dir('gamedistribution'), 'thumb-200x120.png'));
    await cover(browser, 1280, 720, path.join(dir('gamepix'), 'cover-1280x720.png'));
    await cover(browser, 512, 512, path.join(dir('gamepix'), 'icon-512x512.png'));

    // ---- itch screenshots
    const itch = dir('itch');
    let o = await game(browser, 1280, 720, 1, async (page) => {
      await goLevelAsPlayer(page, PICK.progress);
      await tick(page, 64000);
      await playPart(page, 0.5);
      await tick(page, 600);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-1-in-progress.png') });
    await o.ctx.close();

    o = await game(browser, 1280, 720, 1, async (page) => {
      await goLevelAsPlayer(page, PICK.solved);
      await tick(page, 95000);
      await solveAll(page);
      for (let i = 0; i < 40; i++) await tick(page, 60);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-2-solved.png') });
    await o.ctx.close();

    o = await game(browser, 360, 640, 2, async (page) => {
      await page.evaluate((d) => window.__qpp.goDaily(d), DATE);
      await tick(page, 40);
      await playPart(page, 0.4);
      await tick(page, 600);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-3-daily-portrait.png') });
    await o.ctx.close();

    o = await game(browser, 1280, 720, 1, async (page) => {
      await page.evaluate(() => {
        const s = window.__qpp.save();
        for (let id = 1; id <= 19; id++) if (id !== 15 && id !== 18) s.solved[id] = { t: 40 + id * 7, h: id % 5 === 0 ? 1 : 0 };
        s.cur = 15;
        window.__qpp.setSave(s);
        window.__qpp.open('levels');
      });
      await page.evaluate((t) => window.__qpp.setLevelsTab(t), PICK.levelsTab);
      await tick(page, 50);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-4-levels.png') });
    await o.ctx.close();

    o = await game(browser, 1280, 720, 1, async (page) => {
      await page.evaluate(() => { window.__qpp.open('howto'); window.__qpp.setHowStep(2); });
      await tick(page, RL ? 2400 : 3300);
    });
    await o.page.screenshot({ path: path.join(itch, 'screenshot-5-how-to-play.png') });
    await o.ctx.close();
    made.push('itch/screenshot-1..5');

    // ---- Poki form: three of the landscape screenshots
    const poki = dir('poki');
    fs.copyFileSync(path.join(itch, 'screenshot-1-in-progress.png'), path.join(poki, 'screenshot-1.png'));
    fs.copyFileSync(path.join(itch, 'screenshot-2-solved.png'), path.join(poki, 'screenshot-2.png'));
    fs.copyFileSync(path.join(itch, 'screenshot-5-how-to-play.png'), path.join(poki, 'screenshot-3.png'));
    made.push('poki/screenshot-1..3');

    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'w2-frames-'));
    try {
      // ---- GIF: a scripted solve, 640x400, 12 fps, 9 s
      let fi = 0;
      const gdir = path.join(tmp, 'gif');
      fs.mkdirSync(gdir);
      o = await game(browser, 640, 400, 1, async (page) => { await goLevelAsPlayer(page, PICK.gif); });
      const snap = async () => { await o.page.screenshot({ path: path.join(gdir, `f${String(fi++).padStart(4, '0')}.png`) }); };
      const step = async () => { await tick(o.page, 83); await snap(); };
      for (let i = 0; i < 10; i++) await step();
      const gacts = await o.page.evaluate(() => window.__qpp.actions());
      const gper = Math.max(2, Math.min(RL ? 4 : 8, Math.floor(70 / gacts.length)));
      for (const a of gacts) await act(o.page, a, gper, step);
      while (fi < 108) await step();
      await o.ctx.close();
      ffmpeg(['-framerate', '12', '-i', path.join(gdir, 'f%04d.png'), '-vf',
        'split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle',
        '-loop', '0', path.join(itch, 'solve.gif')]);
      made.push('itch/solve.gif');

      // ---- CrazyGames videos: 16 s, 30 fps (captured at 15 fps), first frame = the cover, no
      // audio. Two levels solved in full; the frames per action are worked out so the second
      // level's card shows for the last second and the game state changes at least every 2 s.
      const cg = dir('crazygames');
      const FPS = 15, TOTAL = 16 * FPS, COVER_FRAMES = 23, MAX_STILL = 2 * FPS - 1;
      const CARD_DELAY = Math.ceil((RL ? 900 : 1400) / (1000 / FPS)) + 1;
      for (const [name, vw, vh, coverFile] of [
        ['video-landscape-1920x1080.mp4', 960, 540, 'cover-1920x1080.png'],
        ['video-portrait-1080x1620.mp4', 540, 810, 'cover-1080x1620.png']
      ]) {
        const vdir = path.join(tmp, name);
        fs.mkdirSync(vdir);
        const coverPath = path.join(tmp, coverFile);
        if (coverFile === 'cover-1920x1080.png') fs.copyFileSync(path.join(cg, coverFile), coverPath);
        else await cover(browser, vw * 2, vh * 2, coverPath);
        let plan = null;
        for (const [la, lb] of PICK.video) {
          o = await game(browser, vw, vh, 2, async (page) => { await goLevelAsPlayer(page, la); });
          const na = (await o.page.evaluate(() => window.__qpp.actions())).length;
          const nb = await o.page.evaluate((id) => {
            // the number of actions level B needs from its start (same rule as actions())
            window.__qpp.goLevel(id);
            const n = window.__qpp.actions().length;
            return n;
          }, lb);
          await goLevelAsPlayer(o.page, la);
          // endMin: the card must show for the last second; the solve lands `after` frames before
          // the action ends (a tap: at its first frame; a drag: two frames before its end).
          const preB = 6, cardA = CARD_DELAY + 14, endMin = CARD_DELAY + FPS + 1 - 2;
          const free = TOTAL - COVER_FRAMES - 6 - cardA - preB - endMin;
          const per = Math.min(RL ? 5 : 9, Math.floor(free / (na + nb)));
          if (per >= (RL ? 3 : 5)) { plan = { la, lb, na, nb, per, preB, cardA, endMin, free }; break; }
          await o.ctx.close();
          o = null;
        }
        if (!plan) throw new Error(name + ': no level pair fits the video');
        let vi = 0;
        const sig = [];
        const put = (src) => { fs.copyFileSync(src, path.join(vdir, `f${String(vi++).padStart(4, '0')}.png`)); sig.push('cover'); };
        for (let i = 0; i < COVER_FRAMES; i++) put(coverPath);
        const state = () => o.page.evaluate(() => [window.__qpp.level(), JSON.stringify(window.__qpp.board()), window.__qpp.solved(),
          !document.getElementById('card').hidden].join('|'));
        const shotV = async () => {
          await o.page.screenshot({ path: path.join(vdir, `f${String(vi++).padStart(4, '0')}.png`) });
          sig.push(await state());
        };
        const stepV = async () => { await tick(o.page, 1000 / FPS); await shotV(); };
        const after = RL ? plan.per : 2;
        const endMax = CARD_DELAY + MAX_STILL - after - 3;
        let slack = plan.free - plan.per * (plan.na + plan.nb);
        let endHold = Math.max(CARD_DELAY + FPS + 1 - after, 1);
        slack += plan.endMin - endHold;
        const addEnd = Math.min(slack, endMax - endHold);
        endHold += addEnd;
        slack -= addEnd;
        // What is left becomes a short pause after each action (not after the last one of a
        // level), so a level with few moves is played at a calm pace instead of a long lead-in.
        const slots = Math.max(0, plan.na - 1) + Math.max(0, plan.nb - 1);
        const gap = slots ? Math.max(0, Math.min(MAX_STILL - plan.per - 2, Math.floor(slack / slots))) : 0;
        slack -= gap * slots;
        const preA = 6 + slack;
        if (preA > MAX_STILL) throw new Error(name + ': lead-in of ' + preA + ' frames stands still too long');
        const playLevel = async () => {
          const acts = await o.page.evaluate(() => window.__qpp.actions());
          for (let k = 0; k < acts.length; k++) {
            await act(o.page, acts[k], plan.per, stepV);
            if (k < acts.length - 1) for (let i = 0; i < gap; i++) await stepV();
          }
        };
        for (let i = 0; i < preA; i++) await stepV();
        await playLevel();
        for (let i = 0; i < plan.cardA; i++) await stepV();
        await pw.press(o.page, '#b-next');
        for (let i = 0; i < plan.preB; i++) await stepV();
        await playLevel();
        while (vi < TOTAL) await stepV();
        await o.ctx.close();
        if (vi !== TOTAL) throw new Error(name + ': ' + vi + ' frames, want ' + TOTAL);
        const last = sig.slice(TOTAL - FPS);
        if (!last.every((x) => x.startsWith(plan.lb + '|') && x.endsWith('|true|true'))) throw new Error(name + ': last second is not the solved card of level ' + plan.lb);
        let run = 1, longest = 1, at = 0;
        for (let i = 1; i < sig.length; i++) {
          run = sig[i] === sig[i - 1] ? run + 1 : 1;
          if (run > longest) { longest = run; at = i - run + 1; }
        }
        if (longest > MAX_STILL) throw new Error(name + ': ' + longest + ' frames without change from frame ' + at);
        ffmpeg(['-framerate', String(FPS), '-i', path.join(vdir, 'f%04d.png'), '-vf', 'fps=30,format=yuv420p',
          '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-an', '-movflags', '+faststart', path.join(cg, name)]);
        made.push('crazygames/' + name);
        videoPlans.push({ name, levels: [plan.la, plan.lb], actions: [plan.na, plan.nb], frames_per_action: plan.per, pause_frames: gap, longest_still_frames: longest });
      }
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  } finally {
    await browser.close();
  }
  console.log(JSON.stringify({ ok: true, made, videos: videoPlans }));
}

main().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
