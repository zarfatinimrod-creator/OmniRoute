// Renders Hebrew strings with headless Chromium (dir=rtl) in the same font, one PNG each.
// The cross-check for abooks/hebrew.py: two independent shapers must draw the same ink.
// Usage: node tools/hebrew_proof.cjs <strings.json> <font.ttf> <out dir>
// strings.json: [{"id": "p01", "hebrew": "...", "size": 48}, ...]
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

async function main() {
  const [list, font, out] = process.argv.slice(2);
  if (!list || !font || !out) {
    console.error("usage: node hebrew_proof.cjs <strings.json> <font.ttf> <out dir>");
    process.exit(2);
  }
  const items = JSON.parse(fs.readFileSync(list, "utf8"));
  fs.mkdirSync(out, { recursive: true });
  // the font goes in as data: a page without an origin may not load file:// fonts
  const data = fs.readFileSync(font).toString("base64");
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const rows = items
    .map((it) => `<div class="h" id="${it.id}" dir="rtl" lang="he"
      style="font-size:${it.size}px">${esc(it.hebrew)}</div>`)
    .join("\n");
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    @font-face { font-family: "ProofHebrew"; font-weight: 100 900;
                 src: url("data:font/ttf;base64,${data}") format("truetype"); }
    body { margin: 0; background: #fff; }
    .h { font-family: "ProofHebrew"; font-weight: 400; font-variation-settings: "wght" 400;
         color: #000; display: inline-block;
         padding: 0.6em 0.4em; line-height: 1.6; white-space: nowrap; }
  </style></head><body>${rows}</body></html>`;
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2 });
  await page.setContent(html, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  const loaded = await page.evaluate(() => document.fonts.check('48px "ProofHebrew"', "\u05d0"));
  if (!loaded) throw new Error("the proof font did not load");
  for (const it of items) {
    await page.locator("#" + it.id).screenshot({ path: path.join(out, it.id + ".png") });
  }
  await browser.close();
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
