// Renders HTML files to PNG or PDF with headless Chromium (Playwright).
// Usage: node render.cjs jobs.json
// jobs.json: [{"html": "/abs/page.html", "out": "/abs/out.png", "width": 1280, "height": 720},
//             {"html": "/abs/guide.html", "out": "/abs/guide.pdf", "pdf": true}]
const fs = require("fs");
const { chromium } = require("playwright");

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  try {
    for (const job of jobs) {
      const width = job.width || 794;
      const height = job.height || 1123;
      const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
      await page.goto("file://" + job.html, { waitUntil: "load" });
      await page.evaluate(() => document.fonts.ready);
      if (job.pdf) {
        await page.pdf({
          path: job.out,
          format: "A4",
          printBackground: true,
          margin: { top: "15mm", bottom: "15mm", left: "14mm", right: "14mm" },
        });
      } else {
        await page.screenshot({ path: job.out, clip: { x: 0, y: 0, width, height } });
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
