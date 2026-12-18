// Renders HTML files to PNG or PDF with headless Chromium (Playwright, Apache-2.0).
// Usage: node render.cjs jobs.json
// jobs.json: [{"html": "/abs/page.html", "out": "/abs/out.png", "width": 1280, "height": 769},
//             {"html": "/abs/doc.html", "out": "/abs/doc.pdf", "pdf": true}]
// For every PNG job it prints one JSON line with any element of class "fit" whose text
// overflows its box (clipped or cut text), so the build can fail on it, plus the page's
// visible text (for the word limit on gig images) and the fonts that loaded.
const fs = require("fs");
const { chromium } = require("playwright");

async function render(browser, job) {
  const width = job.width || 1280;
  const height = job.height || 769;
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  try {
    await page.goto("file://" + job.html, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    const overflow = await page.evaluate(() =>
      Array.from(document.querySelectorAll(".fit"))
        .filter((el) => el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
        .map((el) => el.textContent.trim().slice(0, 60))
    );
    const fonts = await page.evaluate(() =>
      Array.from(document.fonts).filter((f) => f.status === "loaded").map((f) => f.family + " " + f.weight)
    );
    if (job.pdf) {
      await page.pdf({ path: job.out, width: job.pdfWidth || "210mm", height: job.pdfHeight || "297mm",
                       printBackground: true, margin: { top: "0", bottom: "0", left: "0", right: "0" } });
    } else {
      await page.screenshot({ path: job.out, clip: { x: 0, y: 0, width, height } });
    }
    const text = await page.evaluate(() => document.body.innerText);
    console.log(JSON.stringify({ out: job.out, overflow, fonts, text }));
  } finally {
    await page.close();
  }
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  try {
    for (const job of jobs) {
      for (let attempt = 1; ; attempt += 1) {
        try {
          await render(browser, job);
          break;
        } catch (error) {
          if (attempt === 3) throw error;
          console.error(`retrying ${job.out}: ${String(error).split("\n")[0]}`);
        }
      }
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
