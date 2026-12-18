'use strict';
// Chromium checks for spec 5, item 3k.
//
//   node tools/render_check.cjs input.json
//
// input.json: {"fonts": [{"family": "...", "path": "/abs/font.otf"}, ...],
//              "chars": ["...", ...], "advances": {"<family>": {"<char>": units}}, "upm": 1000}
// Prints one JSON object: {"<family>": {"loaded", "check", "differs": [...], "rtl_order",
//                          "advance_errors": [...]}}
const fs = require('fs');
const { chromium } = require('playwright');

async function main() {
  const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  const page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
  const faces = input.fonts.map((f) =>
    "@font-face{font-family:'" + f.family + "';src:url('file://" + f.path + "');}").join('');
  const html = '<!doctype html><html><head><meta charset="utf-8"><style>' + faces +
    'body{margin:0;font-size:100px}</style></head><body><div id="box"></div></body></html>';
  const tmp = process.argv[2] + '.html';
  fs.writeFileSync(tmp, html);
  await page.goto('file://' + tmp, { waitUntil: 'load' });
  const result = await page.evaluate(async (input) => {
    const out = {};
    const SIZE = 100;
    const canvas = document.createElement('canvas');
    canvas.width = 200; canvas.height = 200;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    function pixels(font, ch) {
      ctx.clearRect(0, 0, 200, 200);
      ctx.font = SIZE + 'px ' + font;
      ctx.fillStyle = '#000';
      ctx.fillText(ch, 40, 140);
      return ctx.getImageData(0, 0, 200, 200).data;
    }
    function same(a, b) {
      for (let i = 3; i < a.length; i += 4) if (a[i] !== b[i]) return false;
      return true;
    }
    for (const f of input.fonts) {
      const fam = "'" + f.family + "'";
      const r = { loaded: false, check: false, differs: [], same_as_fallback: [], rtl_order: false,
                  advance_errors: [] };
      try {
        const loaded = await document.fonts.load(SIZE + 'px ' + fam, 'א');
        r.loaded = loaded.length > 0 && loaded.every((x) => x.status === 'loaded');
      } catch (e) { r.loaded = false; }
      r.check = document.fonts.check(SIZE + 'px ' + fam, 'אבג');
      for (const ch of input.chars) {
        if (ch === ' ') continue;
        const a = pixels(fam + ', monospace', ch);
        const b = pixels('monospace', ch);
        if (same(a, b)) r.same_as_fallback.push(ch); else r.differs.push(ch);
      }
      const box = document.getElementById('box');
      box.replaceChildren();
      const span = document.createElement('span');
      span.dir = 'rtl';
      span.style.fontFamily = fam;
      span.textContent = 'אבג';
      box.appendChild(span);
      const node = span.firstChild;
      const xs = [];
      for (let i = 0; i < 3; i++) {
        const range = document.createRange();
        range.setStart(node, i); range.setEnd(node, i + 1);
        xs.push(range.getBoundingClientRect().left);
      }
      r.rtl_xs = xs;
      r.rtl_order = xs[0] > xs[1] && xs[1] > xs[2];
      ctx.font = SIZE + 'px ' + fam;
      const adv = input.advances[f.family];
      for (const ch of Object.keys(adv)) {
        const want = adv[ch] * SIZE / input.upm;
        const got = ctx.measureText(ch).width;
        if (Math.abs(got - want) > 1) r.advance_errors.push([ch, got, want]);
      }
      out[f.family] = r;
    }
    return out;
  }, input);
  fs.unlinkSync(tmp);
  await browser.close();
  console.log(JSON.stringify(result));
}

main().catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
