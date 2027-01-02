#!/usr/bin/env node
/* Plays the real builds headless and checks them (spec section 7, items 1, 5-10).
   Usage: node tools/verify.js --out DIR --build itch=DIR [--build crazygames=DIR]
          [--build gamedistribution=DIR] [--dates 400] [--date-start YYYY-MM-DD] [--quick]
   Prints one JSON line: {ok, failures, ...}. Screenshots go to --out. No network: every
   request other than file:// and 127.0.0.1 is aborted. */
'use strict';
const fs = require('fs');
const http = require('http');
const path = require('path');
const pw = require('./pw.js');
const Q = require('../game/js/engine.js');

function args() {
  const a = { builds: {}, dates: 400, out: null, quick: false, dateStart: null };
  const v = process.argv.slice(2);
  for (let i = 0; i < v.length; i++) {
    if (v[i] === '--out') a.out = v[++i];
    else if (v[i] === '--build') { const [k, d] = v[++i].split('='); a.builds[k] = path.resolve(d); }
    else if (v[i] === '--dates') a.dates = +v[++i];
    else if (v[i] === '--date-start') a.dateStart = v[++i];
    else if (v[i] === '--quick') a.quick = true;
  }
  return a;
}

const A = args();
const failures = [];
const report = { ok: false, failures, itch: {}, crazygames: {}, gamedistribution: {} };
function fail(where, msg) { failures.push(where + ': ' + msg); }
function expect(cond, where, msg) { if (!cond) fail(where, msg); return !!cond; }
if (A.out) fs.mkdirSync(A.out, { recursive: true });
function shot(name) { return A.out ? path.join(A.out, name) : undefined; }

const AC_COUNTER = `
  window.__acCount = 0;
  (function () {
    var Orig = window.AudioContext;
    if (!Orig) return;
    function Counted(o) { window.__acCount++; return new Orig(o); }
    Counted.prototype = Orig.prototype;
    window.AudioContext = Counted;
    window.webkitAudioContext = Counted;
  })();`;

function onlySdkErrors(lines) {
  return lines.filter((l) => !/Failed to load resource|ERR_FAILED/.test(l));
}

async function cardVisible(page) {
  return page.evaluate(() => !document.getElementById('card').hidden);
}

// ---------------------------------------------------------------- itch

async function itchOffline(browser, dir) {
  const W = 'itch offline';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 }, init: AC_COUNTER });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  expect((await page.evaluate(() => window.__acCount)) === 0, W, 'AudioContext created before any gesture');
  expect((await page.evaluate(() => window.__qpp.audio().created)) === false, W, 'audio created before gesture');
  expect((await page.evaluate(() => window.__qpp.level())) === 1, W, 'first run does not open level 1');
  await pw.solveByMouse(page);
  await page.waitForTimeout(900);
  expect(await page.evaluate(() => window.__qpp.solved()), W, 'level 1 not solved by mouse');
  expect(await cardVisible(page), W, 'level complete card not shown');
  expect((await page.evaluate(() => window.__acCount)) === 1, W, 'AudioContext not created exactly once after the gesture');
  await page.screenshot({ path: shot('itch-solved-1280x720.png') });
  await page.reload();
  await pw.waitReady(page);
  const s = await page.evaluate(() => window.__qpp.save());
  expect(s.solved && s.solved[1], W, 'progress lost after reload');
  expect((await page.evaluate(() => window.__qpp.level())) === 2, W, 'reload does not resume at level 2');
  expect((await page.evaluate(() => window.__qpp.storeKind())) === 'local', W, 'save not in localStorage');
  // Sound and Music switches persist.
  await pw.press(page, '#b-menu');
  await pw.press(page, '#b-sound');
  await pw.press(page, '#b-music');
  await page.reload();
  await pw.waitReady(page);
  const st = await page.evaluate(() => window.__qpp.save().settings);
  expect(st.sound === false && st.music === false, W, 'sound/music switches not saved');
  await pw.press(page, '#b-menu');
  const labels = await page.evaluate(() => [document.getElementById('b-sound').textContent, document.getElementById('b-music').textContent]);
  expect(labels[0] === 'Sound: off' && labels[1] === 'Music: off', W, 'menu labels after reload: ' + labels);
  const other = log.requests.filter((u) => !u.startsWith('file:') && !u.startsWith('data:'));
  expect(other.length === 0, W, 'network requests attempted: ' + other.join(' '));
  expect(log.console.length + log.errors.length === 0, W, 'console: ' + log.console.concat(log.errors).join(' | '));
  report.itch.offline = { requests_non_file: other.length, console: log.console.length + log.errors.length };
  await ctx.close();
}

async function itchTouchAndKeys(browser, dir) {
  let W = 'itch touch';
  let o = await pw.openPage(browser, { viewport: { width: 360, height: 640 }, touch: true });
  await o.page.goto(pw.fileUrl(dir));
  await pw.waitReady(o.page);
  await pw.solveByTouch(o.page);
  await o.page.waitForTimeout(900);
  expect(await o.page.evaluate(() => window.__qpp.solved()), W, 'level 1 not solved by touch');
  expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
  await o.ctx.close();

  W = 'itch keyboard';
  o = await pw.openPage(browser, { viewport: { width: 1280, height: 720 } });
  await o.page.goto(pw.fileUrl(dir));
  await pw.waitReady(o.page);
  const p = await o.page.evaluate(() => window.__qpp.puzzle());
  const keyFor = { 0: 'ArrowUp', 1: 'ArrowRight', 2: 'ArrowDown', 3: 'ArrowLeft' };
  await o.page.keyboard.press('ArrowRight'); // shows the cursor on the first door square
  await o.page.keyboard.press('Space'); // draw mode on
  for (let i = 1; i < p.solution.length; i++) {
    await o.page.keyboard.press(keyFor[Q.dirBetween(p.size, p.solution[i - 1], p.solution[i])]);
  }
  await o.page.waitForTimeout(900);
  expect(await o.page.evaluate(() => window.__qpp.solved()), W, 'level 1 not solved by keyboard');
  expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
  await o.ctx.close();

  // Undo, hint and cooldown on level 2 with the mouse.
  W = 'itch hint';
  o = await pw.openPage(browser, { viewport: { width: 1280, height: 720 } });
  await o.page.goto(pw.fileUrl(dir));
  await pw.waitReady(o.page);
  await o.page.evaluate(() => window.__qpp.goLevel(5));
  await pw.press(o.page, '#b-hint');
  expect((await o.page.evaluate(() => window.__qpp.hints())) === 1, W, 'first hint not immediate');
  expect((await o.page.evaluate(() => window.__qpp.segs().length)) === 1, W, 'hint did not draw a piece');
  await pw.press(o.page, '#b-hint');
  expect((await o.page.evaluate(() => window.__qpp.hints())) === 1, W, 'second hint given during cooldown');
  expect(await o.page.evaluate(() => document.getElementById('dlg').hidden), W, 'no-SDK build opened a hint panel');
  const tip = await o.page.evaluate(() => document.getElementById('tip').textContent);
  expect(/Next hint in \d+ s\./.test(tip), W, 'no countdown message: ' + tip);
  await pw.press(o.page, '#b-undo');
  expect((await o.page.evaluate(() => window.__qpp.segs().length)) === 0, W, 'undo did not remove the hint piece');
  // A reload does not reset the hint cooldown.
  await o.page.reload();
  await pw.waitReady(o.page);
  expect((await o.page.evaluate(() => window.__qpp.level())) === 5, W, 'reload did not resume level 5');
  const waitAfter = await o.page.evaluate(() => window.__qpp.hintWait());
  expect(waitAfter > 50000, W, 'hint cooldown reset by a reload: ' + waitAfter);
  report.itch.hint_wait_after_reload_ms = Math.round(waitAfter);
  expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
  await o.ctx.close();

  // After a mouse click on Undo, Space and the arrows still draw (the button gives the focus back).
  W = 'itch focus';
  o = await pw.openPage(browser, { viewport: { width: 1280, height: 720 } });
  await o.page.goto(pw.fileUrl(dir));
  await pw.waitReady(o.page);
  await pw.press(o.page, '#b-undo');
  await o.page.keyboard.press('ArrowRight'); // cursor on the first door square
  await o.page.keyboard.press('Space'); // draw mode on
  await o.page.keyboard.press('ArrowRight');
  const drawn = await o.page.evaluate(() => window.__qpp.segs().length);
  expect(drawn === 1, W, 'after a click on Undo, Space + arrow drew ' + drawn + ' pieces');
  expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
  await o.ctx.close();

  // Solving the last level of a chapter with fewer than 8 solved: Continue stays in an open chapter
  // on the next unsolved level (not level 1, not a locked level).
  W = 'itch continue';
  o = await pw.openPage(browser, { viewport: { width: 1280, height: 720 } });
  await o.page.goto(pw.fileUrl(dir));
  await pw.waitReady(o.page);
  await o.page.evaluate(() => {
    const s = window.__qpp.save();
    for (let id = 1; id <= 5; id++) s.solved[id] = { t: 30, h: 0 };
    window.__qpp.setSave(s);
    window.__qpp.goLevel(12);
  });
  await pw.solveByMouse(o.page);
  await o.page.waitForTimeout(900);
  expect((await o.page.evaluate(() => window.__qpp.save().cur)) === 6, W, 'save.cur after level 12: ' + (await o.page.evaluate(() => window.__qpp.save().cur)));
  await o.page.reload();
  await pw.waitReady(o.page);
  expect((await o.page.evaluate(() => window.__qpp.level())) === 6, W, 'reload opened level ' + (await o.page.evaluate(() => window.__qpp.level())));
  expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
  await o.ctx.close();
}

// Headless Chromium runs an AudioContext without any gesture, with or without the autoplay flag,
// so it cannot show the iPhone problem by itself. This wrapper applies the HTML user-activation
// rule: resume() only works inside an activating event (pointerup, touchend, click, keydown,
// mousedown, or a pointerdown from a mouse). A board stroke by touch must then start the sound.
const STRICT_AUDIO = `
  window.__resumes = [];
  (function () {
    var Orig = window.AudioContext;
    if (!Orig) return;
    function Strict(o) {
      var c = new Orig(o), state = 'suspended', real = c.resume.bind(c);
      c.suspend();
      Object.defineProperty(c, 'state', { get: function () { return state; } });
      c.suspend = function () { state = 'suspended'; return Promise.resolve(); };
      c.resume = function () {
        var e = window.event, t = e ? e.type : null;
        var ok = t === 'pointerup' || t === 'touchend' || t === 'click' || t === 'keydown' || t === 'mousedown' ||
          (t === 'pointerdown' && e.pointerType === 'mouse');
        window.__resumes.push(t + (e && e.pointerType ? ':' + e.pointerType : '') + (ok ? ':ok' : ':refused'));
        if (!ok) return Promise.reject(new Error('NotAllowedError'));
        state = 'running';
        return real();
      };
      return c;
    }
    Strict.prototype = Orig.prototype;
    window.AudioContext = Strict;
    window.webkitAudioContext = Strict;
  })();`;

async function itchStrictAudio(dir) {
  const W = 'itch audio (activation rule, no autoplay flag)';
  const browser = await pw.launch({ autoplayFlag: false });
  try {
    const o = await pw.openPage(browser, { viewport: { width: 360, height: 640 }, touch: true, init: STRICT_AUDIO });
    await o.page.goto(pw.fileUrl(dir));
    await pw.waitReady(o.page);
    await pw.solveByTouch(o.page); // board strokes only, no button
    await o.page.waitForTimeout(300);
    const a = await o.page.evaluate(() => window.__qpp.audio());
    const resumes = await o.page.evaluate(() => window.__resumes);
    expect(a.created && a.running, W, 'sound not running after a touch stroke: ' + JSON.stringify(a) + ' ' + resumes.join(','));
    expect(resumes.some((r) => /^pointerup:touch:ok/.test(r)), W, 'no resume on the stroke pointerup: ' + resumes.join(','));
    expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
    report.itch.strict_audio = { running: a.running, resumes: resumes.slice(0, 6) };
    await o.ctx.close();
  } finally {
    await browser.close();
  }
}

const SIZES = [[360, 640], [640, 360], [768, 1024], [800, 450], [800, 600], [821, 462], [1280, 720], [1920, 1080]];

async function layoutProblems(page, where) {
  return page.evaluate((w) => {
    const out = [];
    const de = document.documentElement;
    if (de.scrollWidth > innerWidth || de.scrollHeight > innerHeight) out.push(w + ' page scrolls ' + de.scrollWidth + 'x' + de.scrollHeight);
    document.querySelectorAll('button').forEach((b) => {
      const r = b.getBoundingClientRect();
      if (!r.width || !r.height || getComputedStyle(b).visibility === 'hidden') return;
      if (r.width < 44 || r.height < 44) out.push(w + ' small button ' + (b.id || b.textContent) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
      if (r.left < -0.5 || r.top < -0.5 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5) out.push(w + ' button off screen ' + (b.id || b.textContent));
    });
    document.querySelectorAll('.screen:not([hidden]) .panel, #tip').forEach((el) => {
      if (el.scrollHeight > el.clientHeight + 1 && getComputedStyle(el).overflow !== 'visible') out.push(w + ' clipped ' + (el.id || el.className));
      const r = el.getBoundingClientRect();
      if (r.bottom > innerHeight + 0.5 || r.top < -0.5) out.push(w + ' off screen ' + (el.id || el.className));
    });
    // A screen hides what overflows it, so every line of the open screen must be inside the window.
    document.querySelectorAll('.screen:not([hidden]) .panel > :not(.about), .screen:not([hidden]) .about > *').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.height && (r.bottom > innerHeight + 0.5 || r.top < -0.5)) out.push(w + ' cut off ' + (el.id || el.className || el.tagName) + ' ' + JSON.stringify((el.textContent || '').trim().slice(0, 30)));
    });
    return out;
  }, where);
}

// Pixels of the canvas's left column and top row that something is drawn on (alpha 100 or more),
// apart from the red margin rule. A circled clue cut off by the canvas edge crosses them with a
// full stroke (alpha 153); one that stays inside leaves at most a faint anti-aliased edge.
async function clueRingsCut(page, id) {
  return page.evaluate((cid) => {
    const cv = document.getElementById(cid), v = cid === 'board' ? window.__qpp.view() : cv._v;
    // Read a copy, so the game's own canvas is never switched to slow read-back mode.
    const cp = document.createElement('canvas');
    cp.width = cv.width;
    cp.height = cv.height;
    const c = cp.getContext('2d', { willReadFrequently: true });
    c.drawImage(cv, 0, 0);
    const rule = (v.x0 - 4.5) * v.dpr;
    const left = c.getImageData(0, 0, 1, cv.height).data, top = c.getImageData(0, 0, cv.width, 1).data;
    let n = 0;
    for (let y = 0; y < cv.height; y++) if (left[4 * y + 3] >= 100) n++;
    for (let x = 0; x < cv.width; x++) if (Math.abs(x - rule) > 3 * v.dpr && top[4 * x + 3] >= 100) n++;
    return n;
  }, id);
}

async function itchViewports(browser, dir) {
  const W = 'itch viewports';
  const res = {};
  for (const [w, h] of SIZES) {
    // Reduced motion: the how-to board shows its whole line at once, so every clue is circled.
    const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: w, height: h }, reducedMotion: 'reduce' });
    await page.goto(pw.fileUrl(dir));
    await pw.waitReady(page);
    await page.evaluate(() => window.__qpp.goLevel(61));
    await page.waitForTimeout(150);
    const v = await page.evaluate(() => window.__qpp.view());
    const rect = await page.evaluate(() => { const r = document.getElementById('board').getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; });
    const probs = await layoutProblems(page, w + 'x' + h + ' game');
    if (rect.l < 0 || rect.t < 0 || rect.r > w || rect.b > h) probs.push(w + 'x' + h + ' board not fully visible');
    if (w === 360 && h === 640 && v.cell < 44) probs.push('360x640 cell ' + v.cell + ' < 44');
    if (v.cell < 44) probs.push(w + 'x' + h + ' cell ' + v.cell + ' < 44');
    if (v.fs < 16) probs.push(w + 'x' + h + ' margin digits ' + v.fs + ' px');
    await page.screenshot({ path: shot(`viewport-${w}x${h}-game.png`) });
    for (const scr of ['menu', 'levels', 'daily', 'howto', 'about']) {
      await page.evaluate((s) => window.__qpp.open(s), scr);
      await page.waitForTimeout(80);
      probs.push(...(await layoutProblems(page, `${w}x${h} ${scr}`)));
      if ((w === 360 && h === 640) || (w === 640 && h === 360)) await page.screenshot({ path: shot(`viewport-${w}x${h}-${scr}.png`) });
    }
    // Every clue circled: the how-to board at step 3 and level 61 solved. No circle may be cut off.
    await page.evaluate(() => { window.__qpp.open('howto'); window.__qpp.setHowStep(2); });
    await page.waitForTimeout(80);
    const cutHow = await clueRingsCut(page, 'howto-canvas');
    if (cutHow) probs.push(`${w}x${h} how-to: ${cutHow} edge pixels inked (a circled clue is cut off)`);
    await page.evaluate(() => window.__qpp.goLevel(61));
    await page.waitForTimeout(80);
    await pw.solveByMouse(page);
    await page.waitForTimeout(80);
    const cutGame = (await page.evaluate(() => window.__qpp.solved())) ? await clueRingsCut(page, 'board') : -1;
    if (cutGame) probs.push(`${w}x${h} game: ${cutGame < 0 ? 'level 61 not solved' : cutGame + ' edge pixels inked (a circled clue is cut off)'}`);
    probs.forEach((p) => fail(W, p));
    if (log.console.length + log.errors.length) fail(W, `${w}x${h} console: ` + log.console.concat(log.errors).join(' | '));
    res[`${w}x${h}`] = { cell: v.cell, digits_px: v.fs, strips: [v.x0, v.y0], ring_edge_px: [cutHow, cutGame], problems: probs.length };
    await ctx.close();
  }
  report.itch.viewports = res;
}

function serve(dir) {
  const types = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css', '.woff': 'font/woff', '.json': 'application/json', '.txt': 'text/plain' };
  const server = http.createServer((req, res) => {
    const rel = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
    const file = path.join(dir, rel);
    if (!file.startsWith(dir) || !fs.existsSync(file)) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(server)));
}

async function itchLoadTime(browser, dir) {
  const W = 'itch load';
  const server = await serve(dir);
  const port = server.address().port;
  const { ctx, page } = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: (1.6e6 / 8), uploadThroughput: (0.75e6 / 8) });
  const t0 = Date.now();
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await pw.waitReady(page);
  const ms = Date.now() - t0;
  report.itch.load_ms_1_6mbps_150ms = ms;
  expect(ms < 3000, W, 'board interactive after ' + ms + ' ms');
  await ctx.close();
  server.close();
}

async function dailyParity(browser, dir) {
  const W = 'daily parity';
  const start = A.dateStart || Q.localDate(new Date());
  const dates = [];
  let t = Date.UTC(+start.slice(0, 4), +start.slice(5, 7) - 1, +start.slice(8, 10));
  for (let i = 0; i < A.dates; i++, t += 86400000) dates.push(new Date(t).toISOString().slice(0, 10));
  const node = dates.map((d) => JSON.stringify(Q.daily(d)));
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  const web = await page.evaluate((ds) => ds.map((d) => JSON.stringify(window.QPP.daily(d))), dates);
  let diff = 0;
  dates.forEach((d, i) => { if (node[i] !== web[i]) diff++; });
  expect(diff === 0, W, diff + ' dates differ between Node and Chromium');
  expect(node.every((s) => s !== 'null'), W, 'a daily puzzle failed to generate');
  expect(log.console.length + log.errors.length === 0, W, 'console: ' + log.console.concat(log.errors).join(' | '));
  report.itch.daily_parity = { dates: dates.length, first: dates[0], last: dates[dates.length - 1], differ: diff };
  await ctx.close();
}

// js/dailies.js (written by the build): every entry is the same puzzle as Q.daily(date) in Node,
// and a date outside the table is made on the device behind "Making today's puzzle."
const DAILY_KEYS = ['id', 'size', 'doors', 'rows', 'cols', 'marks', 'solution'];
function dailyCore(p) { const o = {}; DAILY_KEYS.forEach((k) => { o[k] = p[k]; }); return JSON.stringify(o); }

async function dailyTable(browser, dir) {
  let W = 'daily table';
  let o = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await o.page.goto(pw.fileUrl(dir));
  await pw.waitReady(o.page);
  const t = await o.page.evaluate(() => window.__qpp.dailyTable());
  expect(t.days > 0 && /^\d{4}-\d{2}-\d{2}$/.test(t.start), W, 'no daily table in the build: ' + JSON.stringify(t));
  const dates = [];
  let ms = Date.UTC(+t.start.slice(0, 4), +t.start.slice(5, 7) - 1, +t.start.slice(8, 10));
  for (let i = 0; i < t.days; i++, ms += 86400000) dates.push(new Date(ms).toISOString().slice(0, 10));
  const web = await o.page.evaluate((ds) => ds.map((d) => window.__qpp.tableDaily(d)), dates);
  let diff = 0;
  dates.forEach((d, i) => { if (!web[i] || dailyCore(web[i]) !== dailyCore(Q.daily(d))) diff++; });
  expect(diff === 0, W, diff + ' table entries differ from Q.daily');
  report.itch.daily_table = { start: t.start, days: t.days, differ: diff };
  await o.ctx.close();

  W = 'daily outside the table';
  const late = '2031-03-04';
  o = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await o.page.goto(pw.fileUrl(dir, 'date=' + late));
  await pw.waitReady(o.page);
  await o.page.evaluate(() => {
    window.__seen = [];
    new MutationObserver(() => {
      const b = document.getElementById('blocker');
      if (!b.hidden) window.__seen.push(document.getElementById('blocker-text').textContent);
    }).observe(document.getElementById('blocker'), { attributes: true, childList: true, subtree: true });
  });
  await pw.press(o.page, '#b-menu');
  await o.page.evaluate(() => window.__qpp.open('daily'));
  await pw.press(o.page, '#b-daily-play');
  await o.page.waitForFunction((d) => window.__qpp.level() === 'daily-' + d, late, { timeout: 15000 });
  const seen = await o.page.evaluate(() => window.__seen);
  expect(seen.includes("Making today's puzzle."), W, 'no message while the puzzle was made: ' + JSON.stringify(seen));
  expect(await o.page.evaluate(() => document.getElementById('blocker').hidden), W, 'message still shown');
  expect((await o.page.evaluate(() => JSON.stringify(window.__qpp.puzzle()))) !== 'null', W, 'no puzzle');
  // A started board on that date is resumed the same way after a reload.
  const pz = await o.page.evaluate(() => window.__qpp.puzzle());
  const two = await pw.centers(o.page, pz.solution.slice(0, 2), pz.size);
  await o.page.mouse.move(two[0].x, two[0].y);
  await o.page.mouse.down();
  await o.page.mouse.move(two[1].x, two[1].y, { steps: 3 });
  await o.page.mouse.up();
  await o.page.reload();
  await pw.waitReady(o.page);
  const back = await o.page.evaluate(() => [window.__qpp.level(), window.__qpp.segs().length]);
  expect(back[0] === 'daily-' + late && back[1] === 1, W, 'daily board not resumed after a reload: ' + back);
  expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
  await o.ctx.close();
}

// ---------------------------------------------------------------- CrazyGames

const CG_STUB = `
  window.__cg = { calls: [], data: {}, listeners: [], pending: null };
  (function () {
    function rec(n, extra) {
      var q = window.__qpp;
      var e = { n: n, solved: q && q.ready ? q.solved() : null, screen: q && q.ready ? q.screen() : null };
      for (var k in extra || {}) e[k] = extra[k];
      window.__cg.calls.push(e);
    }
    window.CrazyGames = { SDK: {
      environment: 'crazygames',
      init: function () { rec('init'); return Promise.resolve(); },
      game: {
        settings: { muteAudio: false },
        loadingStart: function () { rec('loadingStart'); },
        loadingStop: function () { rec('loadingStop'); },
        gameplayStart: function () { rec('gameplayStart'); },
        gameplayStop: function () { rec('gameplayStop'); },
        happytime: function () { rec('happytime'); },
        addSettingsChangeListener: function (fn) { window.__cg.listeners.push(fn); }
      },
      ad: {
        hasAdblock: function () { return Promise.resolve(false); },
        requestAd: function (type, cb) { rec('requestAd', { type: type }); window.__cg.pending = { type: type, cb: cb }; }
      },
      data: {
        getItem: function (k) { return k in window.__cg.data ? window.__cg.data[k] : null; },
        setItem: function (k, v) { window.__cg.data[k] = String(v); },
        removeItem: function (k) { delete window.__cg.data[k]; },
        clear: function () { window.__cg.data = {}; }
      }
    } };
  })();`;

async function cgStub(browser, dir) {
  const W = 'crazygames stub';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 }, init: CG_STUB });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  const names = async () => (await page.evaluate(() => window.__cg.calls)).map((c) => c.n);
  let n = await names();
  expect(n.filter((x) => x === 'loadingStart').length === 1 && n.filter((x) => x === 'loadingStop').length === 1, W, 'loadingStart/Stop not once each: ' + n);
  expect(n.indexOf('loadingStart') < n.indexOf('loadingStop'), W, 'loadingStop before loadingStart');
  expect(n[n.length - 1] === 'gameplayStart', W, 'no gameplayStart when the level starts: ' + n);
  expect((await page.evaluate(() => window.__qpp.storeKind())) === 'portal', W, 'save not on SDK.data');
  // Solve level 1, then the midgame ad only from Next level.
  await pw.solveByMouse(page);
  await page.waitForTimeout(900);
  n = await names();
  expect(n[n.length - 1] === 'gameplayStop', W, 'no gameplayStop on level complete');
  expect(!n.includes('requestAd'), W, 'ad requested before Next level');
  expect(await page.evaluate(() => !!window.__cg.data['qpp.marginline.v1']), W, 'progress not saved to SDK.data');
  await pw.press(page, '#b-next');
  let pending = await page.evaluate(() => window.__cg.pending && window.__cg.pending.type);
  expect(pending === 'midgame', W, 'Next level did not request a midgame ad');
  await page.evaluate(() => window.__cg.pending.cb.adStarted());
  let a = await page.evaluate(() => window.__qpp.audio());
  expect(a.adMute === true, W, 'audio not muted during the ad');
  expect(await page.evaluate(() => !document.getElementById('blocker').hidden), W, 'input not blocked during the ad');
  await page.evaluate(() => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adFinished(); });
  await page.waitForTimeout(100);
  a = await page.evaluate(() => window.__qpp.audio());
  expect(a.adMute === false, W, 'audio not restored after the ad');
  expect((await page.evaluate(() => window.__qpp.level())) === 2, W, 'next level not opened after the ad');
  n = await names();
  expect(n[n.length - 1] === 'gameplayStart', W, 'no gameplayStart after the ad');
  // adError continues the game.
  await pw.solveByMouse(page);
  await page.waitForTimeout(900);
  await pw.press(page, '#b-next');
  await page.evaluate(() => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adError({ code: 'unfilled' }); });
  await page.waitForTimeout(100);
  expect((await page.evaluate(() => window.__qpp.level())) === 3, W, 'adError did not continue to the next level');
  // Rewarded hint: only from the panel, reward only on adFinished.
  await page.evaluate(() => window.__qpp.goLevel(13));
  await pw.press(page, '#b-hint');
  expect((await page.evaluate(() => window.__qpp.hints())) === 1, W, 'first hint not free');
  expect(!(await page.evaluate(() => window.__cg.calls.some((c) => c.n === 'requestAd' && c.type === 'rewarded'))), W, 'rewarded requested for a free hint');
  await pw.press(page, '#b-hint');
  expect(await page.evaluate(() => !document.getElementById('dlg').hidden), W, 'hint panel not shown during cooldown');
  n = await names();
  expect(n[n.length - 1] === 'gameplayStop', W, 'no gameplayStop when the hint panel opens');
  const watch = await page.evaluate(() => Array.from(document.querySelectorAll('#g-buttons button')).map((b) => b.textContent));
  expect(watch.some((t) => /Watch a short ad/.test(t)), W, 'no rewarded button in the panel: ' + watch);
  await pw.press(page, '#g-buttons button.primary');
  pending = await page.evaluate(() => window.__cg.pending && window.__cg.pending.type);
  expect(pending === 'rewarded', W, 'watch button did not request a rewarded ad');
  await page.evaluate(() => window.__cg.pending.cb.adStarted());
  expect((await page.evaluate(() => window.__qpp.hints())) === 1, W, 'reward given before adFinished');
  await page.evaluate(() => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adFinished(); });
  await page.waitForTimeout(100);
  expect((await page.evaluate(() => window.__qpp.hints())) === 2, W, 'no hint after adFinished');
  expect((await page.evaluate(() => window.__qpp.hintWait())) > 50000, W, 'cooldown not restarted after an ad hint');
  await pw.press(page, '#b-hint');
  await pw.press(page, '#g-buttons button.primary');
  await page.evaluate(() => window.__cg.pending.cb.adStarted());
  await page.evaluate(() => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adError({ code: 'unfilled' }); });
  await page.waitForTimeout(100);
  expect((await page.evaluate(() => window.__qpp.hints())) === 2, W, 'hint given after adError');
  await pw.press(page, '#b-hint');
  const after = await page.evaluate(() => Array.from(document.querySelectorAll('#g-buttons button')).map((b) => b.textContent));
  expect(!after.some((t) => /Watch/.test(t)), W, 'ad button shown again right after unfilled');
  await pw.press(page, '#g-buttons button');
  // Midgame was never requested while a level was active.
  const calls = await page.evaluate(() => window.__cg.calls);
  calls.filter((c) => c.n === 'requestAd' && c.type === 'midgame').forEach((c) => {
    expect(c.solved === true, W, 'midgame requested while a level was active');
  });
  // Portal mute wins over the in-game switch.
  await page.evaluate(() => window.__cg.listeners.forEach((f) => f({ muteAudio: true })));
  await pw.press(page, '#b-menu');
  await pw.press(page, '#b-sound');
  await pw.press(page, '#b-sound');
  a = await page.evaluate(() => window.__qpp.audio());
  expect(a.portalMute === true && a.sfxOn === false && a.musicOn === false, W, 'sound on while muteAudio is true: ' + JSON.stringify(a));
  await page.evaluate(() => window.__cg.listeners.forEach((f) => f({ muteAudio: false })));
  a = await page.evaluate(() => window.__qpp.audio());
  expect(a.sfxOn === true, W, 'sound not back after muteAudio false');
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.crazygames.stub_calls = calls.map((c) => c.n + (c.type ? ':' + c.type : ''));
  await ctx.close();
}

async function noSdk(browser, dir, target) {
  const W = target + ' without SDK';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  if (target === 'gamedistribution') {
    expect(await page.evaluate(() => !document.getElementById('s-title').hidden), W, 'no title screen');
    await pw.press(page, '#b-play');
    await page.waitForTimeout(100);
  }
  expect((await page.evaluate(() => window.__qpp.portal().ready)) === false, W, 'portal ready without an SDK');
  await pw.solveByMouse(page);
  await page.waitForTimeout(900);
  expect(await page.evaluate(() => window.__qpp.solved()), W, 'level 1 not solved');
  await pw.press(page, '#b-next');
  await page.waitForTimeout(100);
  expect((await page.evaluate(() => window.__qpp.level())) === 2, W, 'Next level failed without SDK');
  await pw.press(page, '#b-hint');
  await pw.press(page, '#b-hint');
  expect(await page.evaluate(() => document.getElementById('dlg').hidden), W, 'hint panel (ad UI) shown without SDK');
  const errs = onlySdkErrors(log.console.concat(log.errors));
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  const blocked = log.blocked.filter((u) => !/sdk\.crazygames\.com|html5\.api\.gamedistribution\.com/.test(u));
  expect(blocked.length === 0, W, 'unexpected requests: ' + blocked.join(' '));
  report[target].no_sdk = { blocked: log.blocked };
  await ctx.close();
}

// Each portal build has its own About text (its privacy line): it must fit every viewport too.
async function portalAbout(browser, dir, target) {
  const W = target + ' about';
  for (const [w, h] of SIZES) {
    const { ctx, page } = await pw.openPage(browser, { viewport: { width: w, height: h } });
    await page.goto(pw.fileUrl(dir));
    await pw.waitReady(page);
    await page.evaluate(() => window.__qpp.open('about'));
    await page.waitForTimeout(60);
    (await layoutProblems(page, `${w}x${h} about`)).forEach((p) => fail(W, p));
    await ctx.close();
  }
}

// ---------------------------------------------------------------- GameDistribution

const GD_STUB = `
  window.__gd = { calls: [], ready: false, pending: null, opts: null };
  (function () {
    var stub = {
      showAd: function (type) {
        var q = window.__qpp;
        window.__gd.calls.push({ n: 'showAd', type: type || 'interstitial', ev: window.event ? window.event.type : null,
          ready: window.__gd.ready, screen: q.screen(), solved: q.solved() });
        return new Promise(function (resolve, reject) { window.__gd.pending = { type: type || 'interstitial', resolve: resolve, reject: reject }; });
      },
      preloadAd: function (type) { window.__gd.calls.push({ n: 'preloadAd', type: type }); return Promise.resolve(); }
    };
    window.__gd.fire = function (name) { window.__gd.opts.onEvent({ name: name }); };
    Object.defineProperty(window, 'GD_OPTIONS', { configurable: true,
      get: function () { return window.__gd.opts; },
      set: function (v) {
        window.__gd.opts = v;
        window.__gd.calls.push({ n: 'options', gameId: v.gameId });
        setTimeout(function () { window.__gd.ready = true; window.gdsdk = stub; v.onEvent({ name: 'SDK_READY' }); }, 100);
      } });
  })();`;

async function gdAd(page, W, complete) {
  await page.evaluate(() => window.__gd.fire('SDK_GAME_PAUSE'));
  const a = await page.evaluate(() => window.__qpp.audio());
  expect(a.adMute === true, W, 'not muted on SDK_GAME_PAUSE');
  expect(await page.evaluate(() => !document.getElementById('blocker').hidden), W, 'input not blocked during the ad');
  if (complete) await page.evaluate(() => window.__gd.fire('SDK_REWARDED_WATCH_COMPLETE'));
  await page.evaluate(() => window.__gd.fire('SDK_GAME_START'));
  await page.evaluate(() => { var p = window.__gd.pending; window.__gd.pending = null; p.resolve(); });
  await page.waitForTimeout(800);
  expect((await page.evaluate(() => window.__qpp.audio())).adMute === false, W, 'not unmuted on SDK_GAME_START');
  const tap = await page.evaluate(() => document.getElementById('blocker-text').textContent);
  expect(tap === 'Tap to continue', W, 'no "Tap to continue" after the ad');
  await pw.press(page, '#blocker');
  await page.waitForTimeout(50);
}

async function gdStub(browser, dir) {
  const W = 'gamedistribution stub';
  const url = 'https://html5.api.gamedistribution.com/main.min.js';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 }, init: GD_STUB, fulfill: { [url]: '' } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  expect(await page.evaluate(() => !document.getElementById('s-title').hidden), W, 'no title screen');
  const gid = await page.evaluate(() => window.__gd.calls.filter((c) => c.n === 'options').map((c) => c.gameId)[0]);
  expect(!!gid, W, 'GD_OPTIONS.gameId not set');
  expect(!(await page.evaluate(() => window.__gd.calls.some((c) => c.n === 'showAd'))), W, 'ad before Play');
  await page.waitForFunction(() => window.__gd.ready);
  await pw.press(page, '#b-play');
  let last = await page.evaluate(() => window.__gd.calls.filter((c) => c.n === 'showAd').pop());
  expect(last && last.ready && last.ev === 'pointerup', W, 'preroll not on Play pointerup after SDK_READY: ' + JSON.stringify(last));
  await gdAd(page, W, false);
  expect((await page.evaluate(() => window.__qpp.screen())) === 'game', W, 'game not started after the preroll');
  // An ad the SDK starts on its own (no showAd from the game) also pauses and mutes.
  await page.evaluate(() => window.__gd.fire('SDK_GAME_PAUSE'));
  let own = await page.evaluate(() => [window.__qpp.audio().adMute, window.__qpp.adActive(), !document.getElementById('blocker').hidden]);
  expect(own[0] === true && own[1] === true && own[2] === true, W, 'SDK-started ad did not pause and mute: ' + own);
  await page.evaluate(() => window.__gd.fire('SDK_GAME_START'));
  own = await page.evaluate(() => [window.__qpp.audio().adMute, window.__qpp.adActive(), !document.getElementById('blocker').hidden]);
  expect(own[0] === false && own[1] === false && own[2] === false, W, 'game not resumed after an SDK-started ad: ' + own);
  await pw.solveByMouse(page);
  await page.waitForTimeout(900);
  await pw.press(page, '#b-next');
  last = await page.evaluate(() => window.__gd.calls.filter((c) => c.n === 'showAd').pop());
  expect(last && last.type === 'interstitial' && last.ev === 'pointerup' && last.solved === true, W, 'midroll not from Next level pointerup');
  await gdAd(page, W, false);
  expect((await page.evaluate(() => window.__qpp.level())) === 2, W, 'level 2 not opened after the midroll');
  // Rewarded: no reward without SDK_REWARDED_WATCH_COMPLETE, a hint with it.
  await page.evaluate(() => window.__qpp.goLevel(13));
  await pw.press(page, '#b-hint');
  await pw.press(page, '#b-hint');
  await page.waitForTimeout(50);
  const btns = await page.evaluate(() => Array.from(document.querySelectorAll('#g-buttons button')).map((b) => b.textContent));
  expect(btns.some((t) => /Watch a short ad/.test(t)), W, 'no rewarded button: ' + btns);
  await pw.press(page, '#g-buttons button.primary');
  last = await page.evaluate(() => window.__gd.calls.filter((c) => c.n === 'showAd').pop());
  expect(last && last.type === 'rewarded' && last.ev === 'pointerup', W, 'rewarded not from pointerup');
  await gdAd(page, W, false);
  expect((await page.evaluate(() => window.__qpp.hints())) === 1, W, 'hint given without SDK_REWARDED_WATCH_COMPLETE');
  await page.waitForTimeout(50);
  await pw.press(page, '#b-hint');
  await pw.press(page, '#g-buttons button.primary');
  await gdAd(page, W, true);
  expect((await page.evaluate(() => window.__qpp.hints())) === 2, W, 'no hint after SDK_REWARDED_WATCH_COMPLETE');
  const calls = await page.evaluate(() => window.__gd.calls.filter((c) => c.n === 'showAd'));
  calls.forEach((c) => expect(c.ev === 'pointerup' || c.ev === 'touchend', W, 'showAd outside pointerup: ' + c.ev));
  calls.filter((c) => c.type === 'interstitial').forEach((c) => expect(c.screen === 'title' || c.solved === true, W, 'interstitial during play'));
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.gamedistribution.stub_calls = calls.map((c) => c.type + '@' + c.ev);
  await ctx.close();
}

(async () => {
  const browser = await pw.launch();
  try {
    const b = A.builds;
    if (b.itch) {
      await itchOffline(browser, b.itch);
      await itchTouchAndKeys(browser, b.itch);
      if (!A.quick) {
        await itchViewports(browser, b.itch);
        await itchLoadTime(browser, b.itch);
        await dailyParity(browser, b.itch);
      }
      await dailyTable(browser, b.itch);
      await itchStrictAudio(b.itch);
    }
    if (b.crazygames) {
      await cgStub(browser, b.crazygames);
      await noSdk(browser, b.crazygames, 'crazygames');
      if (!A.quick) await portalAbout(browser, b.crazygames, 'crazygames');
    }
    if (b.gamedistribution) {
      await gdStub(browser, b.gamedistribution);
      await noSdk(browser, b.gamedistribution, 'gamedistribution');
      if (!A.quick) await portalAbout(browser, b.gamedistribution, 'gamedistribution');
    }
  } catch (e) {
    fail('verify', String(e && e.stack || e));
  } finally {
    await browser.close();
  }
  report.ok = failures.length === 0;
  console.log(JSON.stringify(report));
})();
