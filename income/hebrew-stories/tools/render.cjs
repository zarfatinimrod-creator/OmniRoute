// Headless Chromium (Playwright) jobs for Easy Hebrew Stories. Never run "playwright install".
// Usage: node render.cjs jobs.json
// jobs.json is a list of:
//   {"type": "runs", "font": "/abs/font.ttf", "size": 400, "items": [{"text": "...", "out": "/abs/a.png"}]}
//       each Hebrew run drawn alone, black on white, right to left, in the given font file
//       (the approach of income/hebrew-books tools/crossrender.cjs);
//   {"type": "pdf", "html": "/abs/page.html", "pdf": "/abs/out.pdf", "width": "90mm",
//    "height": "170mm", "margin": "6mm", "numbers": true}
//       an HTML file printed to PDF, with page numbers in the footer when "numbers" is true.
const fs = require("fs");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright");

function runsHtml(font, size, items) {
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

async function runs(browser, job) {
  const page = await browser.newPage({ viewport: { width: 3200, height: 1000 }, deviceScaleFactor: 1 });
  await page.setContent(runsHtml(job.font, job.size, job.items), { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  const ok = await page.evaluate(() => document.fonts.check('20px "X"'));
  if (!ok) throw new Error("font did not load: " + job.font);
  for (let i = 0; i < job.items.length; i += 1) {
    await page.locator("#w" + i).screenshot({ path: job.items[i].out });
  }
  await page.close();
}

async function pdf(browser, job) {
  const page = await browser.newPage();
  await page.goto(pathToFileURL(job.html).href, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  const m = job.margin || "6mm";
  await page.pdf({
    path: job.pdf,
    width: job.width,
    height: job.height,
    printBackground: true,
    margin: { top: m, right: m, bottom: job.numbers ? "10mm" : m, left: m },
    displayHeaderFooter: Boolean(job.numbers),
    headerTemplate: "<div></div>",
    footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#555;">' +
      '<span class="pageNumber"></span></div>',
  });
  await page.close();
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  try {
    for (const job of jobs) {
      if (job.type === "runs") await runs(browser, job);
      else if (job.type === "pdf") await pdf(browser, job);
      else throw new Error("unknown job type: " + job.type);
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
