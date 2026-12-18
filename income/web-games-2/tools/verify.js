#!/usr/bin/env node
/* Adapted from income/puzzle-web-games/tools/verify.js (2026-12-06). */
/* Plays the real builds headless and checks them (spec section 8, items 3 and 6-11).
   Usage: node tools/verify.js --game rootlace|bargeway --build itch=DIR [--build crazygames=DIR]
          [--build gamedistribution=DIR] [--build gamepix=DIR] [--out DIR] [--dates N] [--quick]
   --dates: how many table dates are compared between Node and Chromium (default: all for
   Rootlace, 30 spread over the table for Bargeway, whose dailies take about a second each).
   Prints one JSON line: {ok, failures, ...}. Screenshots go to --out. No network: every request
   other than file:// and 127.0.0.1 is aborted. */
'use strict';
const fs = require('fs');
const http = require('http');
const path = require('path');
const pw = require('./pw.js');

function args() {
  const a = { builds: {}, dates: 0, out: null, quick: false, game: null };
  const v = process.argv.slice(2);
  for (let i = 0; i < v.length; i++) {
    if (v[i] === '--out') a.out = v[++i];
    else if (v[i] === '--game') a.game = v[++i];
    else if (v[i] === '--build') { const [k, d] = v[++i].split('='); a.builds[k] = path.resolve(d); }
    else if (v[i] === '--dates') a.dates = +v[++i];
    else if (v[i] === '--quick') a.quick = true;
  }
  if (!/^(rootlace|bargeway)$/.test(a.game || '')) {
    console.error('usage: node tools/verify.js --game rootlace|bargeway --build itch=DIR ...');
    process.exit(2);
  }
  return a;
}

const A = args();
const RL = A.game === 'rootlace';
const E = require(path.join(__dirname, '..', A.game, 'game', 'js', 'engine.js'));
const SAVE_KEY = RL ? 'w2.rootlace.v1' : 'w2.bargeway.v1';
const MAKING = RL ? "Making today's garden." : "Making today's basin.";
const BIG_LEVEL = 61; // first level of the last chapter: the largest boards (7x7)
const failures = [];
const report = { ok: false, game: A.game, failures, itch: {}, crazygames: {}, gamedistribution: {}, gamepix: {} };
function fail(where, msg) { failures.push(where + ': ' + msg); }
function expect(cond, where, msg) { if (!cond) fail(where, msg); return !!cond; }
if (A.out) fs.mkdirSync(A.out, { recursive: true });
function shot(name) { return A.out ? path.join(A.out, name) : undefined; }
const SDK_HOSTS = /sdk\.crazygames\.com|html5\.api\.gamedistribution\.com|integration\.gamepix\.com/;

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
async function q(page, fn, arg) { return page.evaluate(fn, arg); }
async function cardVisible(page) { return q(page, () => !document.getElementById('card').hidden); }

// Solve the open board: 'mouse' / 'touch' (taps for Rootlace, drags for Bargeway), 'taps'
// (Bargeway: tap a boat, tap the water), 'keys'.
async function solve(page, mode) {
  if (mode === 'keys') {
    const keys = await q(page, () => window.__qpp.keyPlan());
    await pw.pressKeys(page, keys, RL ? 25 : 30);
  } else {
    const acts = await q(page, (m) => (m === 'taps' ? window.__qpp.tapActions() : window.__qpp.actions()), mode);
    await pw.perform(page, acts, mode === 'touch' ? 'touch' : 'mouse', 60);
  }
  try {
    await page.waitForFunction(() => window.__qpp.solved(), null, { timeout: 6000 });
    // the card opens after the bloom / sail-out
    await page.waitForFunction(() => !document.getElementById('card').hidden, null, { timeout: 4000 });
  } catch (e) { /* reported by the caller */ }
  await page.waitForTimeout(100);
}

// ---------------------------------------------------------------- itch

async function itchOffline(browser, dir) {
  const W = 'itch offline (mouse)';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 }, init: AC_COUNTER });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  expect((await q(page, () => window.__acCount)) === 0, W, 'AudioContext created before any gesture');
  expect((await q(page, () => window.__qpp.screen())) === 'game', W, 'itch build does not open in play');
  expect((await q(page, () => window.__qpp.level())) === 1, W, 'first run is not level 1');
  await page.screenshot({ path: shot('itch-level1-1280x720.png') });
  await solve(page, 'mouse');
  expect(await q(page, () => window.__qpp.solved()), W, 'level 1 not solved by mouse');
  expect(await cardVisible(page), W, 'no level card after solving');
  await page.screenshot({ path: shot('itch-solved-1280x720.png') });
  await pw.press(page, '#b-next');
  await page.waitForTimeout(150);
  expect((await q(page, () => window.__qpp.level())) === 2, W, 'Next level did not open level 2');
  await pw.press(page, '#b-hint');
  await page.waitForTimeout(400);
  expect((await q(page, () => window.__qpp.hints())) === 1, W, 'first hint not given');
  const wait0 = await q(page, () => window.__qpp.hintWait());
  expect(wait0 > 55000, W, 'hint cooldown not started: ' + wait0);
  await pw.press(page, '#b-hint');
  await page.waitForTimeout(50);
  expect(await q(page, () => document.getElementById('dlg').hidden), W, 'hint panel (ad UI) shown in the itch build');
  expect((await q(page, () => window.__qpp.hints())) === 1, W, 'second hint given during the cooldown');
  // Settings and progress survive a reload.
  await pw.press(page, '#b-menu');
  await pw.press(page, '#b-music');
  await page.waitForTimeout(400); // debounced save
  await page.reload();
  await pw.waitReady(page);
  expect((await q(page, () => window.__qpp.level())) === 2, W, 'level 2 not resumed after a reload');
  const wait1 = await q(page, () => window.__qpp.hintWait());
  expect(wait1 > 40000 && wait1 <= wait0, W, 'hint timer did not survive a reload: ' + wait1);
  const s = await q(page, () => window.__qpp.save());
  expect(s.solved && s.solved['1'], W, 'level 1 not in the save');
  expect(s.settings && s.settings.music === false, W, 'Music switch not saved');
  const reqs = log.requests.filter((u) => !u.startsWith('file:'));
  expect(reqs.length === 0, W, 'network requests: ' + reqs.join(' '));
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.itch.offline = { requests_outside_file: reqs.length, hint_wait_after_reload_ms: wait1, store: await q(page, () => window.__qpp.storeKind()) };
  await ctx.close();
}

async function itchOtherInputs(browser, dir) {
  const modes = RL ? ['touch', 'keys'] : ['touch', 'keys', 'taps'];
  for (const mode of modes) {
    const W = 'itch level 1 by ' + mode;
    const { ctx, page, log } = await pw.openPage(browser, { viewport: mode === 'touch' ? { width: 360, height: 640 } : { width: 800, height: 600 }, touch: mode === 'touch' });
    await page.goto(pw.fileUrl(dir));
    await pw.waitReady(page);
    await solve(page, mode);
    expect(await q(page, () => window.__qpp.solved()), W, 'not solved');
    expect(await cardVisible(page), W, 'no level card');
    if (mode === 'touch') await page.screenshot({ path: shot('itch-solved-touch-360x640.png') });
    const errs = log.console.concat(log.errors);
    expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
    report.itch['solved_by_' + mode] = await q(page, () => window.__qpp.solved());
    await ctx.close();
  }
  if (RL) await rootlaceExtraInput(browser, dir);
  else await bargewayExtraInput(browser, dir);
}

// Right-click turns back, long press pins (and a pinned square does not turn), Undo steps back.
async function rootlaceExtraInput(browser, dir) {
  const W = 'rootlace input';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  const plan = await q(page, () => window.__qpp.plan());
  const cell = plan[0].cell;
  const pt = await q(page, (c) => window.__qpp.cellCenter(c), cell);
  const r0 = await q(page, () => window.__qpp.rot());
  await pw.perform(page, [{ type: 'tap', x: pt.x, y: pt.y, button: 'right' }], 'mouse', 250);
  const r1 = await q(page, () => window.__qpp.rot());
  expect(r1[cell] === E.rotCCW(r0[cell]), W, 'right-click did not turn anticlockwise');
  await pw.press(page, '#b-undo');
  await page.waitForTimeout(250);
  expect((await q(page, () => window.__qpp.rot()))[cell] === r0[cell], W, 'Undo did not step back');
  await pw.perform(page, [{ type: 'tap', x: pt.x, y: pt.y, hold: 650 }], 'mouse', 250);
  expect((await q(page, () => window.__qpp.pins())).indexOf(cell) >= 0, W, 'long press did not pin');
  await pw.perform(page, [{ type: 'tap', x: pt.x, y: pt.y }], 'mouse', 250);
  expect((await q(page, () => window.__qpp.rot()))[cell] === r0[cell], W, 'a pinned square turned');
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  await ctx.close();
}

// A drag counts one move; a blocked drag counts none; Undo steps back.
async function bargewayExtraInput(browser, dir) {
  const W = 'bargeway input';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  await q(page, () => window.__qpp.goLevel(13));
  const acts = await q(page, () => window.__qpp.actions());
  await pw.perform(page, [acts[0]], 'mouse', 300);
  expect((await q(page, () => window.__qpp.moves())) === 1, W, 'a drag did not count one move');
  await pw.press(page, '#b-undo');
  await page.waitForTimeout(200);
  expect((await q(page, () => window.__qpp.moves())) === 0, W, 'Undo did not step back');
  const par = await q(page, () => window.__qpp.par());
  const stat = await q(page, () => document.getElementById('stat').textContent);
  expect(stat.indexOf(String(par)) >= 0, W, 'fewest moves not shown: ' + stat);
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  await ctx.close();
}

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
    const acts = await q(o.page, () => window.__qpp.actions());
    await pw.perform(o.page, acts.slice(0, 1), 'touch', 300); // one board gesture, no button
    const a = await q(o.page, () => window.__qpp.audio());
    const resumes = await q(o.page, () => window.__resumes);
    expect(a.created && a.running, W, 'sound not running after a touch on the board: ' + JSON.stringify(a) + ' ' + resumes.join(','));
    expect(resumes.some((r) => /:ok$/.test(r)), W, 'no allowed resume: ' + resumes.join(','));
    expect(o.log.console.length + o.log.errors.length === 0, W, 'console: ' + o.log.console.concat(o.log.errors).join(' | '));
    report.itch.strict_audio = { running: a.running, resumes: resumes.slice(0, 6) };
    await o.ctx.close();
  } finally {
    await browser.close();
  }
}

const SIZES = [[360, 640], [640, 360], [640, 480], [768, 1024], [800, 450], [800, 600], [821, 462], [907, 510], [1280, 720], [1920, 1080]];

async function layoutProblems(page, where) {
  return page.evaluate((w) => {
    const out = [];
    const de = document.documentElement;
    if (de.scrollWidth > innerWidth || de.scrollHeight > innerHeight) out.push(w + ' page scrolls ' + de.scrollWidth + 'x' + de.scrollHeight);
    const visible = (el) => {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return false;
      for (let e = el; e; e = e.parentElement) {
        if (e.hidden || getComputedStyle(e).visibility === 'hidden' || getComputedStyle(e).display === 'none') return false;
      }
      return true;
    };
    document.querySelectorAll('button').forEach((b) => {
      if (!visible(b)) return;
      const r = b.getBoundingClientRect();
      if (r.width < 44 || r.height < 44) out.push(w + ' small button ' + (b.id || b.textContent) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
      if (r.left < -0.5 || r.top < -0.5 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5) out.push(w + ' button off screen ' + (b.id || b.textContent));
    });
    document.querySelectorAll('.screen:not([hidden]) .panel, #tip').forEach((el) => {
      if (!visible(el)) return;
      if (el.scrollHeight > el.clientHeight + 1 && getComputedStyle(el).overflow !== 'visible') out.push(w + ' clipped ' + (el.id || el.className));
      const r = el.getBoundingClientRect();
      if (r.bottom > innerHeight + 0.5 || r.top < -0.5) out.push(w + ' off screen ' + (el.id || el.className));
    });
    document.querySelectorAll('.screen:not([hidden]) .panel > :not(.about), .screen:not([hidden]) .about > *, #card:not([hidden]) .card > *').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.height && (r.bottom > innerHeight + 0.5 || r.top < -0.5)) out.push(w + ' cut off ' + (el.id || el.className || el.tagName) + ' ' + JSON.stringify((el.textContent || '').trim().slice(0, 30)));
    });
    // Text at least 16 px wherever there is visible text.
    document.querySelectorAll('p, button, h1, h2, span, div, strong').forEach((el) => {
      if (!visible(el)) return;
      const own = Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim());
      if (!own) return;
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (fs < 16) out.push(w + ' text under 16 px (' + fs + ') in ' + (el.id || el.className || el.tagName));
    });
    const c = document.getElementById('board');
    if (visible(c)) {
      const r = c.getBoundingClientRect();
      if (r.left < -0.5 || r.top < -0.5 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5) out.push(w + ' board not fully visible');
    }
    return out;
  }, where);
}

async function itchViewports(browser, dir) {
  const W = 'itch viewports';
  const res = {};
  for (const [w, h] of SIZES) {
    const tag = `${w}x${h}`;
    const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: w, height: h } });
    await page.goto(pw.fileUrl(dir));
    await pw.waitReady(page);
    await page.waitForTimeout(80);
    (await layoutProblems(page, tag + ' game')).forEach((p) => fail(W, p));
    await q(page, (id) => window.__qpp.goLevel(id), BIG_LEVEL);
    await page.waitForTimeout(80);
    (await layoutProblems(page, tag + ' big board')).forEach((p) => fail(W, p));
    const cell = await q(page, () => { const a = window.__qpp.cellCenter(0), b = window.__qpp.cellCenter(1); return b.x - a.x; });
    res[tag] = { big_board_cell_px: Math.round(cell * 10) / 10 };
    if (w === 360 && h === 640) expect(cell >= 44, W, tag + ' cells on the largest board are ' + cell + ' px');
    if (w === 360 || w === 1280 || w === 640) await page.screenshot({ path: shot(`itch-big-${tag}.png`) });
    for (const name of ['menu', 'levels', 'daily', 'howto', 'about']) {
      await q(page, (n) => window.__qpp.open(n), name);
      await page.waitForTimeout(60);
      (await layoutProblems(page, tag + ' ' + name)).forEach((p) => fail(W, p));
      if (w === 360 && h === 640) await page.screenshot({ path: shot(`itch-${name}-${tag}.png`) });
    }
    await q(page, () => window.__qpp.goLevel(1));
    await page.waitForTimeout(80);
    await solve(page, 'mouse');
    expect(await cardVisible(page), W, tag + ' no card after solving level 1');
    (await layoutProblems(page, tag + ' card')).forEach((p) => fail(W, p));
    const errs = log.console.concat(log.errors);
    expect(errs.length === 0, W, tag + ' console: ' + errs.join(' | '));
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

// Bargeway: the hint at every level start (the game's path, and a fresh search for comparison),
// and one move off the stored path (always a fresh search).
async function hintTiming(browser, dir) {
  if (RL) return;
  const W = 'bargeway hint time';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  const r = await q(page, () => {
    const L = window.GAME_LEVELS.levels, BW = window.BW;
    let hint = 0, fresh = 0, off = 0, bad = 0;
    L.forEach((lv) => {
      let t = performance.now();
      const mv = BW.nextMove(lv, lv.start);
      hint = Math.max(hint, performance.now() - t);
      t = performance.now();
      const f = BW.solveFrom(lv, lv.start, BW.MAX_STATES);
      fresh = Math.max(fresh, performance.now() - t);
      if (!mv || f.dist !== lv.par) bad++;
      const other = BW.moves(lv, lv.start).filter((m) => JSON.stringify(m.mv || m) !== JSON.stringify(lv.sol[0]))[0];
      if (other) {
        const a2 = BW.applyMove(lv, lv.start, other.mv || other);
        t = performance.now();
        BW.nextMove(lv, a2);
        off = Math.max(off, performance.now() - t);
      }
    });
    return { worst_hint_ms: Math.round(hint), worst_fresh_search_ms: Math.round(fresh), worst_off_path_ms: Math.round(off), bad };
  });
  expect(r.bad === 0, W, r.bad + ' levels: hint missing or search distance differs from par');
  expect(r.worst_hint_ms < 300 && r.worst_fresh_search_ms < 300 && r.worst_off_path_ms < 300, W, 'too slow: ' + JSON.stringify(r));
  expect(log.console.length + log.errors.length === 0, W, 'console: ' + log.console.concat(log.errors).join(' | '));
  report.itch.hint_timing = r;
  await ctx.close();
}

function dateAdd(start, days) {
  const t = Date.UTC(+start.slice(0, 4), +start.slice(5, 7) - 1, +start.slice(8, 10)) + days * 86400000;
  return new Date(t).toISOString().slice(0, 10);
}
const CORE = RL ? ['w', 'h', 'k', 'c', 'sol', 'start', 'pins'] : ['n', 'gate', 'winch', 'posts', 'pieces', 'start', 'par', 'sol'];
function core(p) { const o = {}; CORE.forEach((k) => { o[k] = p[k] === undefined && k === 'pins' ? [] : p[k]; }); return JSON.stringify(o); }

// js/dailies.js: every table date opens in Chromium; sampled dates are the same puzzle as the
// engine makes in Node and in Chromium; a date outside the table is made on the device behind
// the message.
async function dailyChecks(browser, dir) {
  const W = 'daily';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  const info = await q(page, () => window.__qpp.dailyTable());
  expect(info.days >= 1 && /^\d{4}-\d{2}-\d{2}$/.test(info.start), W, 'no daily table: ' + JSON.stringify(info));
  const all = [];
  for (let i = 0; i < info.days; i++) all.push(dateAdd(info.start, i));
  const table = await q(page, (ds) => ds.map((d) => { const p = window.__qpp.dailyFromTable(d); return p ? 1 : 0; }), all);
  const missing = table.filter((x) => !x).length;
  expect(missing === 0, W, missing + ' table dates rejected by the game');
  let n = A.dates || (RL ? all.length : 30);
  n = Math.min(n, all.length);
  const sample = [];
  for (let i = 0; i < n; i++) sample.push(all[Math.floor((i * all.length) / n)]);
  const node = sample.map((d) => core(E.daily(d)));
  const web = await q(page, (ds) => ds.map((d) => window.__qpp.dailyMake(d)), sample);
  const fromTable = await q(page, (ds) => ds.map((d) => window.__qpp.dailyFromTable(d)), sample);
  let diff = 0, tdiff = 0;
  sample.forEach((d, i) => {
    if (node[i] !== core(web[i])) diff++;
    if (node[i] !== core(fromTable[i])) tdiff++;
  });
  expect(diff === 0, W, diff + ' of ' + sample.length + ' dates differ between Node and Chromium');
  expect(tdiff === 0, W, tdiff + ' of ' + sample.length + ' table entries differ from the engine');
  await ctx.close();
  // A date after the table: the message shows, then a valid puzzle.
  const outside = dateAdd(info.start, info.days + 3);
  const o = await pw.openPage(browser, { viewport: { width: 800, height: 600 } });
  await o.page.goto(pw.fileUrl(dir, 'date=' + outside));
  await pw.waitReady(o.page);
  await q(o.page, () => window.__qpp.open('daily'));
  await o.page.waitForTimeout(60);
  await pw.press(o.page, '#b-daily-play');
  const msg = await q(o.page, () => !document.getElementById('blocker').hidden && document.getElementById('blocker-text').textContent);
  expect(msg === MAKING, W, 'no "' + MAKING + '" message for ' + outside + ': ' + msg);
  await o.page.waitForFunction(() => document.getElementById('blocker').hidden && window.__qpp.screen() === 'game', null, { timeout: 20000 });
  const p = await q(o.page, () => window.__qpp.puzzle());
  let valid;
  if (RL) valid = E.check(p, p.sol).solved && !E.check(p, p.start).solved;
  else {
    let s = p.start.slice();
    valid = p.sol.every((mv) => { const ok = E.legalMove(p, s, mv); if (ok) s = E.applyMove(p, s, mv); return ok; }) && E.isGoal(p, s);
  }
  expect(valid && core(p) === core(E.daily(outside)), W, 'puzzle for a date outside the table is not valid or not the engine one');
  const errs = log.console.concat(log.errors, o.log.console, o.log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.itch.daily = { table_start: info.start, table_days: info.days, rejected: missing, compared: sample.length, differ_node_chromium: diff, differ_table: tdiff, outside_date: outside, outside_ok: valid };
  await o.ctx.close();
}

// ---------------------------------------------------------------- shared portal checks

async function noSdk(browser, dir, target) {
  const W = target + ' without SDK';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  if (target !== 'crazygames') {
    expect(await q(page, () => !document.getElementById('s-title').hidden), W, 'no title screen');
    await pw.press(page, '#b-play');
    await page.waitForTimeout(100);
  }
  expect((await q(page, () => window.__qpp.portal().ready)) === false, W, 'portal ready without an SDK');
  await solve(page, 'mouse');
  expect(await q(page, () => window.__qpp.solved()), W, 'level 1 not solved');
  await pw.press(page, '#b-next');
  await page.waitForTimeout(100);
  expect((await q(page, () => window.__qpp.level())) === 2, W, 'Next level failed without SDK');
  await pw.press(page, '#b-hint');
  await page.waitForTimeout(300);
  await pw.press(page, '#b-hint');
  expect(await q(page, () => document.getElementById('dlg').hidden), W, 'hint panel (ad UI) shown without SDK');
  const errs = onlySdkErrors(log.console.concat(log.errors));
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  const blocked = log.blocked.filter((u) => !SDK_HOSTS.test(u));
  expect(blocked.length === 0, W, 'unexpected requests: ' + blocked.join(' '));
  report[target].no_sdk = { blocked: log.blocked };
  await ctx.close();
}

async function portalAbout(browser, dir, target) {
  const W = target + ' about';
  for (const [w, h] of SIZES) {
    const { ctx, page } = await pw.openPage(browser, { viewport: { width: w, height: h } });
    await page.goto(pw.fileUrl(dir));
    await pw.waitReady(page);
    await q(page, () => window.__qpp.open('about'));
    await page.waitForTimeout(60);
    (await layoutProblems(page, `${w}x${h} about`)).forEach((p) => fail(W, p));
    if (target !== 'crazygames') {
      await q(page, () => window.__qpp.open('title'));
      await page.waitForTimeout(60);
      (await layoutProblems(page, `${w}x${h} title`)).forEach((p) => fail(W, p));
    }
    await ctx.close();
  }
}

// The rewarded panel: first hint free, the second opens the panel with the video button.
async function openRewardPanel(page, W) {
  await q(page, () => window.__qpp.goLevel(13));
  await pw.press(page, '#b-hint');
  await page.waitForTimeout(300);
  expect((await q(page, () => window.__qpp.hints())) === 1, W, 'first hint not free');
  await pw.press(page, '#b-hint');
  await page.waitForTimeout(50);
  expect(await q(page, () => !document.getElementById('dlg').hidden), W, 'hint panel not shown during the cooldown');
  const btns = await q(page, () => Array.from(document.querySelectorAll('#g-buttons button')).map((b) => b.textContent));
  expect(btns.some((t) => /Watch a short ad/.test(t)), W, 'no rewarded button in the panel: ' + btns);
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
  const url = 'https://sdk.crazygames.com/crazygames-sdk-v3.js';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 }, init: CG_STUB, fulfill: { [url]: '' } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  const names = async () => (await q(page, () => window.__cg.calls)).map((c) => c.n);
  let n = await names();
  expect(n.filter((x) => x === 'loadingStart').length === 1 && n.filter((x) => x === 'loadingStop').length === 1, W, 'loadingStart/Stop not once each: ' + n);
  expect(n.indexOf('loadingStart') < n.indexOf('loadingStop'), W, 'loadingStop before loadingStart');
  expect(n[n.length - 1] === 'gameplayStart', W, 'no gameplayStart when the level starts: ' + n);
  expect((await q(page, () => window.__qpp.screen())) === 'game', W, 'does not open straight into play');
  expect((await q(page, () => window.__qpp.storeKind())) === 'portal', W, 'save not on SDK.data');
  await solve(page, 'mouse');
  n = await names();
  expect(n[n.length - 1] === 'gameplayStop', W, 'no gameplayStop on level complete');
  expect(!n.includes('requestAd'), W, 'ad requested before Next level');
  expect(await q(page, (k) => !!window.__cg.data[k], SAVE_KEY), W, 'progress not saved to SDK.data');
  await pw.press(page, '#b-next');
  let pending = await q(page, () => window.__cg.pending && window.__cg.pending.type);
  expect(pending === 'midgame', W, 'Next level did not request a midgame ad');
  await q(page, () => window.__cg.pending.cb.adStarted());
  let a = await q(page, () => window.__qpp.audio());
  expect(a.adMute === true, W, 'audio not muted during the ad');
  expect(await q(page, () => !document.getElementById('blocker').hidden), W, 'input not blocked during the ad');
  await q(page, () => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adFinished(); });
  await page.waitForTimeout(100);
  a = await q(page, () => window.__qpp.audio());
  expect(a.adMute === false, W, 'audio not restored after the ad');
  expect((await q(page, () => window.__qpp.level())) === 2, W, 'next level not opened after the ad');
  n = await names();
  expect(n[n.length - 1] === 'gameplayStart', W, 'no gameplayStart after the ad');
  await solve(page, 'mouse');
  await pw.press(page, '#b-next');
  await q(page, () => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adError({ code: 'unfilled' }); });
  await page.waitForTimeout(100);
  expect((await q(page, () => window.__qpp.level())) === 3, W, 'adError did not continue to the next level');
  await openRewardPanel(page, W);
  n = await names();
  expect(n[n.length - 1] === 'gameplayStop', W, 'no gameplayStop when the hint panel opens');
  await pw.press(page, '#g-buttons button.primary');
  pending = await q(page, () => window.__cg.pending && window.__cg.pending.type);
  expect(pending === 'rewarded', W, 'watch button did not request a rewarded ad');
  await q(page, () => window.__cg.pending.cb.adStarted());
  expect((await q(page, () => window.__qpp.hints())) === 1, W, 'reward given before adFinished');
  await q(page, () => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adFinished(); });
  await page.waitForTimeout(300);
  expect((await q(page, () => window.__qpp.hints())) === 2, W, 'no hint after adFinished');
  expect((await q(page, () => window.__qpp.hintWait())) > 50000, W, 'cooldown not restarted after an ad hint');
  await pw.press(page, '#b-hint');
  await pw.press(page, '#g-buttons button.primary');
  await q(page, () => window.__cg.pending.cb.adStarted());
  await q(page, () => { var p = window.__cg.pending; window.__cg.pending = null; p.cb.adError({ code: 'unfilled' }); });
  await page.waitForTimeout(100);
  expect((await q(page, () => window.__qpp.hints())) === 2, W, 'hint given after adError');
  await pw.press(page, '#b-hint');
  const after = await q(page, () => Array.from(document.querySelectorAll('#g-buttons button')).map((b) => b.textContent));
  expect(!after.some((t) => /Watch/.test(t)), W, 'ad button shown again right after unfilled');
  await pw.press(page, '#g-buttons button');
  const calls = await q(page, () => window.__cg.calls);
  calls.filter((c) => c.n === 'requestAd' && c.type === 'midgame').forEach((c) => {
    expect(c.solved === true, W, 'midgame requested while a level was active');
  });
  await q(page, () => window.__cg.listeners.forEach((f) => f({ muteAudio: true })));
  await pw.press(page, '#b-menu');
  await pw.press(page, '#b-sound');
  await pw.press(page, '#b-sound');
  a = await q(page, () => window.__qpp.audio());
  expect(a.portalMute === true && a.sfxOn === false && a.musicOn === false, W, 'sound on while muteAudio is true: ' + JSON.stringify(a));
  await q(page, () => window.__cg.listeners.forEach((f) => f({ muteAudio: false })));
  a = await q(page, () => window.__qpp.audio());
  expect(a.sfxOn === true, W, 'sound not back after muteAudio false');
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.crazygames.stub_calls = calls.map((c) => c.n + (c.type ? ':' + c.type : ''));
  await ctx.close();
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
  await q(page, () => window.__gd.fire('SDK_GAME_PAUSE'));
  const a = await q(page, () => window.__qpp.audio());
  expect(a.adMute === true, W, 'not muted on SDK_GAME_PAUSE');
  expect(await q(page, () => !document.getElementById('blocker').hidden), W, 'input not blocked during the ad');
  if (complete) await q(page, () => window.__gd.fire('SDK_REWARDED_WATCH_COMPLETE'));
  await q(page, () => window.__gd.fire('SDK_GAME_START'));
  await q(page, () => { var p = window.__gd.pending; window.__gd.pending = null; p.resolve(); });
  await page.waitForTimeout(800);
  expect((await q(page, () => window.__qpp.audio())).adMute === false, W, 'not unmuted on SDK_GAME_START');
  const tap = await q(page, () => document.getElementById('blocker-text').textContent);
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
  expect(await q(page, () => !document.getElementById('s-title').hidden), W, 'no title screen');
  const gid = await q(page, () => window.__gd.calls.filter((c) => c.n === 'options').map((c) => c.gameId)[0]);
  expect(!!gid, W, 'GD_OPTIONS.gameId not set');
  expect(!(await q(page, () => window.__gd.calls.some((c) => c.n === 'showAd'))), W, 'ad before Play');
  await page.waitForFunction(() => window.__gd.ready);
  await pw.press(page, '#b-play');
  let last = await q(page, () => window.__gd.calls.filter((c) => c.n === 'showAd').pop());
  expect(last && last.ready && last.ev === 'pointerup', W, 'preroll not on Play pointerup after SDK_READY: ' + JSON.stringify(last));
  await gdAd(page, W, false);
  expect((await q(page, () => window.__qpp.screen())) === 'game', W, 'game not started after the preroll');
  await q(page, () => window.__gd.fire('SDK_GAME_PAUSE'));
  let own = await q(page, () => [window.__qpp.audio().adMute, window.__qpp.adActive(), !document.getElementById('blocker').hidden]);
  expect(own[0] === true && own[1] === true && own[2] === true, W, 'SDK-started ad did not pause and mute: ' + own);
  await q(page, () => window.__gd.fire('SDK_GAME_START'));
  own = await q(page, () => [window.__qpp.audio().adMute, window.__qpp.adActive(), !document.getElementById('blocker').hidden]);
  expect(own[0] === false && own[1] === false && own[2] === false, W, 'game not resumed after an SDK-started ad: ' + own);
  await solve(page, 'mouse');
  await pw.press(page, '#b-next');
  last = await q(page, () => window.__gd.calls.filter((c) => c.n === 'showAd').pop());
  expect(last && last.type === 'interstitial' && last.ev === 'pointerup' && last.solved === true, W, 'midroll not from Next level pointerup');
  await gdAd(page, W, false);
  expect((await q(page, () => window.__qpp.level())) === 2, W, 'level 2 not opened after the midroll');
  await openRewardPanel(page, W);
  await pw.press(page, '#g-buttons button.primary');
  last = await q(page, () => window.__gd.calls.filter((c) => c.n === 'showAd').pop());
  expect(last && last.type === 'rewarded' && last.ev === 'pointerup', W, 'rewarded not from pointerup');
  await gdAd(page, W, false);
  expect((await q(page, () => window.__qpp.hints())) === 1, W, 'hint given without SDK_REWARDED_WATCH_COMPLETE');
  await page.waitForTimeout(50);
  await pw.press(page, '#b-hint');
  await pw.press(page, '#g-buttons button.primary');
  await gdAd(page, W, true);
  expect((await q(page, () => window.__qpp.hints())) === 2, W, 'no hint after SDK_REWARDED_WATCH_COMPLETE');
  const calls = await q(page, () => window.__gd.calls.filter((c) => c.n === 'showAd'));
  calls.forEach((c) => expect(c.ev === 'pointerup' || c.ev === 'touchend', W, 'showAd outside pointerup: ' + c.ev));
  calls.filter((c) => c.type === 'interstitial').forEach((c) => expect(c.screen === 'title' || c.solved === true, W, 'interstitial during play'));
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.gamedistribution.stub_calls = calls.map((c) => c.type + '@' + c.ev);
  await ctx.close();
}

// ---------------------------------------------------------------- GamePix

const GP_STUB = `
  window.__gp = { calls: [], loaded: false, pending: null, on: {}, writes: [] };
  (function () {
    var setItem = Storage.prototype.setItem;
    Storage.prototype.setItem = function (k, v) {
      window.__gp.writes.push({ k: k, loaded: window.__gp.loaded, st: window.__gp.loaded ? '' : String(new Error().stack).slice(0, 600) });
      return setItem.call(this, k, v);
    };
    function rec(n, extra) {
      var q = window.__qpp;
      var e = { n: n, ev: window.event ? window.event.type : null, solved: q && q.ready ? q.solved() : null,
        screen: q && q.ready ? q.screen() : null };
      for (var k in extra || {}) e[k] = extra[k];
      window.__gp.calls.push(e);
    }
    function ad(type) {
      rec(type);
      return new Promise(function (resolve, reject) { window.__gp.pending = { type: type, resolve: resolve, reject: reject }; });
    }
    window.GamePix = {
      lifecycle: {
        loading: function (p) { rec('loading', { p: p }); },
        loaded: function () {
          rec('loaded');
          return new Promise(function (resolve) { setTimeout(function () { window.__gp.loaded = true; rec('loaded:done'); resolve(); }, 400); });
        },
        gameStart: function () { rec('gameStart'); }
      },
      events: { on: function (name, fn) { window.__gp.on[name] = fn; } },
      ads: { interstitial: function () { return ad('interstitial'); }, reward: function () { return ad('reward'); } }
    };
  })();`;

async function gpStub(browser, dir) {
  const W = 'gamepix stub';
  const url = 'https://integration.gamepix.com/sdk/v3/gamepix.sdk.js';
  const { ctx, page, log } = await pw.openPage(browser, { viewport: { width: 1280, height: 720 }, init: GP_STUB, fulfill: { [url]: '' } });
  await page.goto(pw.fileUrl(dir));
  await pw.waitReady(page);
  expect((await q(page, () => window.GamePixConfig && window.GamePixConfig.lifecycle)) === 'manual', W, 'GamePixConfig.lifecycle is not manual');
  expect(await q(page, () => !document.getElementById('s-title').hidden), W, 'no title screen');
  await page.waitForTimeout(600);
  const names = async () => (await q(page, () => window.__gp.calls)).map((c) => c.n);
  let n = await names();
  expect(n.includes('loading') && n.indexOf('loading') < n.indexOf('loaded'), W, 'loading() not before loaded(): ' + n);
  expect(!n.includes('gameStart'), W, 'gameStart before the first level');
  await pw.press(page, '#b-play');
  await page.waitForTimeout(100);
  n = await names();
  expect(!n.includes('interstitial'), W, 'an ad on Play (GamePix has no preroll)');
  expect(n.filter((x) => x === 'gameStart').length === 1, W, 'gameStart not called once at the first level: ' + n);
  await solve(page, 'mouse');
  await page.waitForTimeout(400);
  const early = await q(page, () => window.__gp.writes.filter((w) => !w.loaded));
  const done = await q(page, () => window.__gp.writes.filter((w) => w.loaded));
  expect(early.length === 0, W, early.length + ' localStorage writes before loaded() settled');
  expect(done.length > 0, W, 'progress never saved after loaded()');
  expect(!(await names()).includes('interstitial'), W, 'interstitial before Next level');
  await pw.press(page, '#b-next');
  let p = await q(page, () => window.__gp.pending && window.__gp.pending.type);
  expect(p === 'interstitial', W, 'Next level did not request an interstitial');
  expect((await q(page, () => window.__qpp.audio())).adMute === true, W, 'not muted during the interstitial');
  expect(await q(page, () => !document.getElementById('blocker').hidden), W, 'input not blocked during the interstitial');
  await q(page, () => { var x = window.__gp.pending; window.__gp.pending = null; x.resolve({}); });
  await page.waitForTimeout(150);
  expect((await q(page, () => window.__qpp.level())) === 2, W, 'level 2 not opened after the interstitial');
  expect((await q(page, () => window.__qpp.audio())).adMute === false, W, 'not unmuted after the interstitial');
  await openRewardPanel(page, W);
  await pw.press(page, '#g-buttons button.primary');
  p = await q(page, () => window.__gp.pending && window.__gp.pending.type);
  expect(p === 'reward', W, 'watch button did not call ads.reward()');
  await q(page, () => { var x = window.__gp.pending; window.__gp.pending = null; x.resolve({ success: true }); });
  await page.waitForTimeout(300);
  expect((await q(page, () => window.__qpp.hints())) === 2, W, 'no hint after a successful reward');
  await pw.press(page, '#b-hint');
  await pw.press(page, '#g-buttons button.primary');
  await q(page, () => { var x = window.__gp.pending; window.__gp.pending = null; x.resolve({ success: false }); });
  await page.waitForTimeout(200);
  expect((await q(page, () => window.__qpp.hints())) === 2, W, 'hint given on a failed reward');
  // The platform pauses and resumes the game.
  await q(page, () => window.__gp.on.pause());
  let own = await q(page, () => [window.__qpp.audio().adMute, window.__qpp.adActive()]);
  expect(own[0] === true && own[1] === true, W, 'pause event did not pause and mute: ' + own);
  await q(page, () => window.__gp.on.resume());
  own = await q(page, () => [window.__qpp.audio().adMute, window.__qpp.adActive()]);
  expect(own[0] === false && own[1] === false, W, 'resume event did not resume: ' + own);
  // Audio stops while the page is hidden.
  await q(page, () => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  expect((await q(page, () => window.__qpp.audio())).hidden === true, W, 'audio not paused on a hidden page');
  await q(page, () => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  const calls = await q(page, () => window.__gp.calls);
  calls.filter((c) => c.n === 'interstitial').forEach((c) => {
    expect(c.solved === true && (c.ev === 'pointerup' || c.ev === 'touchend'), W, 'interstitial not from Next level: ' + JSON.stringify(c));
  });
  const errs = log.console.concat(log.errors);
  expect(errs.length === 0, W, 'console: ' + errs.join(' | '));
  report.gamepix.stub_calls = calls.map((c) => c.n).filter((x) => x !== 'loading');
  await ctx.close();
}

// ---------------------------------------------------------------- run

(async () => {
  const browser = await pw.launch();
  try {
    const b = A.builds;
    if (b.itch) {
      await itchOffline(browser, b.itch);
      await itchOtherInputs(browser, b.itch);
      if (!A.quick) {
        await itchViewports(browser, b.itch);
        await itchLoadTime(browser, b.itch);
      }
      await hintTiming(browser, b.itch);
      await dailyChecks(browser, b.itch);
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
    if (b.gamepix) {
      await gpStub(browser, b.gamepix);
      await noSdk(browser, b.gamepix, 'gamepix');
      if (!A.quick) await portalAbout(browser, b.gamepix, 'gamepix');
    }
  } catch (e) {
    fail('verify', String(e && e.stack || e));
  } finally {
    await browser.close();
  }
  report.ok = failures.length === 0;
  console.log(JSON.stringify(report));
})();
