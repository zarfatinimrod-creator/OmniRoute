'use strict';
// Renders local HTML files with headless Chromium (Playwright).
//
//   node tools/render.cjs jobs.json
//
// jobs.json is a list of
//   {"html": "/abs/page.html", "pdf": "/abs/out.pdf", "format": "A4" | "Letter"}
//   {"html": "/abs/page.html", "png": "/abs/out.png", "width": 1280, "height": 720}
// Fonts are loaded by the pages themselves with @font-face from local files.
// Prints one line per job: "ok <out>".
const fs = require('fs');
const { chromium } = require('playwright');

async function main() {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  try {
    for (const job of jobs) {
      const page = await browser.newPage({
        viewport: { width: job.width || 1200, height: job.height || 1600 },
        deviceScaleFactor: 1,
      });
      await page.goto('file://' + job.html, { waitUntil: 'load' });
      await page.evaluate(() => document.fonts.ready);
      // fonts a page does not use stay "unloaded"; a font that failed to load is an error
      const failed = await page.evaluate(() =>
        Array.from(document.fonts).filter((f) => f.status === 'error').map((f) => f.family));
      if (failed.length) throw new Error('fonts failed to load in ' + job.html + ': ' + failed.join(', '));
      if (job.pdf) {
        await page.pdf({ path: job.pdf, format: job.format, printBackground: true, preferCSSPageSize: true });
        console.log('ok ' + job.pdf);
      } else {
        // a screenshot can fail once under load ("Unable to capture screenshot"); retry once
        try {
          await page.screenshot({ path: job.png, clip: { x: 0, y: 0, width: job.width, height: job.height } });
        } catch (e) {
          await page.waitForTimeout(500);
          await page.screenshot({ path: job.png, clip: { x: 0, y: 0, width: job.width, height: job.height } });
        }
        console.log('ok ' + job.png);
      }
      await page.close();
    }
  } finally {
    await browser.close();
  }
}

main().catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
