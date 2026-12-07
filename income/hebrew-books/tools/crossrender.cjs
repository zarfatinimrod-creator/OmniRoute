// Renders Hebrew runs with headless Chromium (Playwright) for the cross-render check.
// Usage: node crossrender.cjs jobs.json
// jobs.json: [{"font": "/abs/font.ttf", "size": 200, "items": [{"text": "...", "out": "/abs/a.png"}]}]
// Each run is drawn alone, black on white, right to left, in the given font file.
const fs = require("fs");
const { chromium } = require("playwright");

function html(font, size, items) {
  const cells = items
    .map((it, i) => `<div class="w" id="w${i}" dir="rtl" lang="he">${it.text}</div>`)
    .join("\n");
  return `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: "X"; src: url("data:font/ttf;base64,${fs.readFileSync(font).toString("base64")}"); }
html, body { margin: 0; background: #fff; }
.w { font-family: "X"; font-size: ${size}px; line-height: 1.6; color: #000;
     display: inline-block; padding: 0.3em 0.4em; white-space: nowrap; }
</style></head><body>${cells}</body></html>`;
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  try {
    for (const job of jobs) {
      const page = await browser.newPage({ viewport: { width: 3200, height: 1000 },
                                           deviceScaleFactor: 1 });
      await page.setContent(html(job.font, job.size, job.items), { waitUntil: "load" });
      await page.evaluate(() => document.fonts.ready);
      const ok = await page.evaluate(() => document.fonts.check('20px "X"'));
      if (!ok) throw new Error("font did not load: " + job.font);
      for (let i = 0; i < job.items.length; i += 1) {
        await page.locator("#w" + i).screenshot({ path: job.items[i].out });
      }
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
