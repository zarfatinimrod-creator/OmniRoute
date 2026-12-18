/* Adapted from income/puzzle-web-games/tools/pw.js (2026-12-06).
   Small Playwright helpers shared by verify.js and capture.js. Uses the system Playwright and its
   installed Chromium. Every page blocks the network: only file://, data: and 127.0.0.1 requests
   pass, anything else is aborted and recorded. */
'use strict';
const path = require('path');
const { chromium } = require('playwright');

// opts.autoplayFlag: false launches without --autoplay-policy=no-user-gesture-required.
async function launch(opts) {
  if (opts && opts.autoplayFlag === false) return chromium.launch();
  return chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
}

// opts: viewport {width,height}, fulfill (map url -> body), init (script run before page scripts),
// touch (bool), dpr, reducedMotion
async function openPage(browser, opts) {
  const ctx = await browser.newContext({
    viewport: opts.viewport || { width: 1280, height: 720 },
    deviceScaleFactor: opts.dpr || 1,
    hasTouch: !!opts.touch,
    isMobile: !!opts.touch,
    reducedMotion: opts.reducedMotion || 'no-preference'
  });
  const log = { console: [], errors: [], blocked: [], requests: [] };
  await ctx.route('**/*', (route) => {
    const url = route.request().url();
    log.requests.push(url);
    if (opts.fulfill && opts.fulfill[url] !== undefined) {
      return route.fulfill({ status: 200, contentType: 'application/javascript', body: opts.fulfill[url] });
    }
    if (url.startsWith('file:') || url.startsWith('http://127.0.0.1') || url.startsWith('data:')) return route.continue();
    log.blocked.push(url);
    return route.abort();
  });
  if (opts.init) await ctx.addInitScript(opts.init);
  const page = await ctx.newPage();
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') log.console.push(m.type() + ': ' + m.text());
  });
  page.on('pageerror', (e) => log.errors.push(String(e && e.message)));
  return { ctx, page, log };
}

function fileUrl(dir, query) {
  return 'file://' + path.join(dir, 'index.html') + (query ? '?' + query : '');
}

async function waitReady(page) {
  await page.waitForFunction(() => window.__qpp && window.__qpp.ready, null, { timeout: 15000 });
}

// Run test actions from the game's test API: {type:'tap', x, y, button?, hold?} or
// {type:'drag', pts:[{x,y},...]}, with real mouse events or real touch events (DevTools protocol).
async function perform(page, acts, mode, pause) {
  let cdp = null;
  if (mode === 'touch') cdp = await page.context().newCDPSession(page);
  const tp = (pt) => [{ x: pt.x, y: pt.y, id: 1, radiusX: 4, radiusY: 4, force: 1 }];
  for (const a of acts) {
    const pts = a.type === 'tap' ? [{ x: a.x, y: a.y }] : a.pts;
    if (mode === 'touch') {
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: tp(pts[0]) });
      for (let i = 1; i < pts.length; i++) {
        const p0 = pts[i - 1], p1 = pts[i];
        for (let k = 1; k <= 4; k++) {
          const pt = { x: p0.x + ((p1.x - p0.x) * k) / 4, y: p0.y + ((p1.y - p0.y) * k) / 4 };
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: tp(pt) });
        }
      }
      if (a.hold) await page.waitForTimeout(a.hold);
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      const button = a.button || 'left';
      await page.mouse.move(pts[0].x, pts[0].y);
      await page.mouse.down({ button });
      for (let i = 1; i < pts.length; i++) await page.mouse.move(pts[i].x, pts[i].y, { steps: 5 });
      if (a.hold) await page.waitForTimeout(a.hold);
      await page.mouse.up({ button });
    }
    if (pause) await page.waitForTimeout(pause);
  }
}

// Press keys one by one (names as Playwright's keyboard.press takes them).
async function pressKeys(page, keys, pause) {
  for (const k of keys) {
    await page.keyboard.press(k);
    if (pause) await page.waitForTimeout(pause);
  }
}

// Click a button with a real mouse press and release (pointerdown/pointerup/click).
async function press(page, selector) {
  const box = await page.locator(selector).boundingBox();
  if (!box) throw new Error('not visible: ' + selector);
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
}

module.exports = { launch, openPage, fileUrl, waitReady, perform, pressKeys, press };
