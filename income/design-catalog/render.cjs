'use strict';
// Renders SVG files to PNG with headless Chromium (Playwright).
//
//   node render.cjs jobs.json
//
// jobs.json is a list of
//   {"svg": "/abs/in.svg", "out": "/abs/out.png", "width": 1000, "height": 1000,
//    "viewBox": "x y w h" (optional, replaces the file's viewBox for this render),
//    "stretch": true (optional, ignore the aspect ratio),
//    "background": "transparent" or "#rrggbb" (default transparent)}
// Prints one line per job: "ok <out>".
const fs = require('fs');
const { chromium } = require('playwright');

async function renderOne(page, job) {
  const text = fs.readFileSync(job.svg, 'utf8').replace(/^<\?xml[^>]*\?>\s*/, '');
  const bg = job.background || 'transparent';
  await page.setViewportSize({ width: job.width, height: job.height });
  const html = '<!doctype html><html><head><meta charset="utf-8"><style>' +
    'html,body{margin:0;padding:0;overflow:hidden;background:' + bg + '}' +
    'svg{display:block;width:' + job.width + 'px;height:' + job.height + 'px}' +
    '</style></head><body>' + text + '</body></html>';
  await page.setContent(html, { waitUntil: 'load' });
  await page.evaluate((opts) => {
    const svg = document.querySelector('svg');
    if (opts.viewBox) svg.setAttribute('viewBox', opts.viewBox);
    if (opts.stretch) svg.setAttribute('preserveAspectRatio', 'none');
  }, { viewBox: job.viewBox || null, stretch: !!job.stretch });
  await page.screenshot({
    path: job.out,
    omitBackground: bg === 'transparent',
    clip: { x: 0, y: 0, width: job.width, height: job.height },
  });
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch({
    args: ['--disable-gpu', '--force-color-profile=srgb', '--hide-scrollbars'],
  });
  try {
    const page = await browser.newPage({ viewport: { width: 100, height: 100 }, deviceScaleFactor: 1 });
    for (const job of jobs) {
      for (let attempt = 1; ; attempt += 1) {
        try {
          await renderOne(page, job);
          break;
        } catch (err) {
          if (attempt >= 3) throw err;
        }
      }
      process.stdout.write('ok ' + job.out + '\n');
    }
  } finally {
    await browser.close();
  }
})().catch((err) => {
  process.stderr.write(String(err && err.stack ? err.stack : err) + '\n');
  process.exit(1);
});
