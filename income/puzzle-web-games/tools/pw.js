/* Small Playwright helpers shared by verify.js and capture.js.
   Uses the system Playwright and its installed Chromium. Every page blocks the network:
   only file:// and 127.0.0.1 requests pass, anything else is aborted and recorded. */
'use strict';
const path = require('path');
const { chromium } = require('playwright');

// opts.autoplayFlag: false launches without --autoplay-policy=no-user-gesture-required.
async function launch(opts) {
  if (opts && opts.autoplayFlag === false) return chromium.launch();
  return chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
}

// opts: viewport {width,height}, allow (array of URL prefixes besides file:// and localhost),
// fulfill (map url -> body), init (script string run before page scripts), touch (bool)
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

async function centers(page, cells, n) {
  return page.evaluate(
    ([cs, size]) => cs.map((c) => window.__qpp.cellCenter(Math.floor(c / size), c % size)),
    [cells, n]
  );
}

// Draw the whole solution with real mouse events in one drag.
async function solveByMouse(page, steps) {
  const p = await page.evaluate(() => window.__qpp.puzzle());
  const pts = await centers(page, p.solution, p.size);
  await page.mouse.move(pts[0].x, pts[0].y);
  await page.mouse.down();
  for (let i = 1; i < pts.length; i++) await page.mouse.move(pts[i].x, pts[i].y, { steps: steps || 3 });
  await page.mouse.up();
  return p;
}

// Draw the solution with real touch events through the DevTools protocol (pointerType "touch").
async function solveByTouch(page) {
  const p = await page.evaluate(() => window.__qpp.puzzle());
  const pts = await centers(page, p.solution, p.size);
  const cdp = await page.context().newCDPSession(page);
  const tp = (pt) => [{ x: pt.x, y: pt.y, id: 1, radiusX: 4, radiusY: 4, force: 1 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: tp(pts[0]) });
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i];
    for (let k = 1; k <= 3; k++) {
      const pt = { x: a.x + ((b.x - a.x) * k) / 3, y: a.y + ((b.y - a.y) * k) / 3 };
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: tp(pt) });
    }
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  return p;
}

// Click a button with a real mouse press and release (pointerdown/pointerup/click).
async function press(page, selector) {
  const box = await page.locator(selector).boundingBox();
  if (!box) throw new Error('not visible: ' + selector);
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
}

module.exports = { launch, openPage, fileUrl, waitReady, solveByMouse, solveByTouch, press, centers };
