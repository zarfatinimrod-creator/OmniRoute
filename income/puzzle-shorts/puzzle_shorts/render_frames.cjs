'use strict';
// Drives headless Chromium: loads the player page, asks it for one frame at a
// time and passes the PNG on.  Time is a frame counter, never the clock.
//
//   node render_frames.cjs <player.html> <payload.json>
//       every frame as PNG on stdout (for ffmpeg's image2pipe)
//   node render_frames.cjs <player.html> <payload.json> --frames 0,15,90 --png-dir DIR
//       chosen frames as DIR/<id>_f00015.png; prints {"frame": "md5"} as JSON
//   node render_frames.cjs <player.html> <payload.json> --frames 0,15,90 --audit
//       prints {"frame": [text outside the safe area]} as JSON ({} means all text is inside)
//   node render_frames.cjs <player.html> <payload.json> --frames 0,15,90 --probe
//       prints {"frame": numbers the scene exposes for tests} as JSON
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');

function arg(name) {
  const i = process.argv.indexOf(name);
  return i > 0 ? process.argv[i + 1] : null;
}

(async () => {
  const [playerPath, payloadPath] = process.argv.slice(2);
  const payload = JSON.parse(fs.readFileSync(payloadPath, 'utf8'));
  const fonts = {};
  for (const [weight, file] of Object.entries(payload.fonts)) {
    fonts[weight] = fs.readFileSync(file).toString('base64');
  }
  const browser = await chromium.launch({
    args: ['--disable-gpu', '--force-color-profile=srgb', '--font-render-hinting=none',
      '--disable-lcd-text', '--hide-scrollbars'],
  });
  try {
    const context = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    const problems = [];
    page.on('pageerror', (e) => problems.push(String(e)));
    page.on('console', (m) => { if (m.type() === 'error') problems.push(m.text()); });
    await page.goto(pathToFileURL(path.resolve(playerPath)).href);
    await page.evaluate(([p, f]) => window.initPlayer(p, f), [payload, fonts]);
    const { fps, frames } = payload.timeline;
    const shot = async (n) => {
      const url = await page.evaluate((ms) => window.renderFrame(ms), (n * 1000) / fps);
      if (problems.length) throw new Error('page error at frame ' + n + ': ' + problems[0]);
      return Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
    };
    const pick = arg('--frames');
    if (pick && process.argv.includes('--probe')) {
      const out = {};
      for (const n of pick.split(',').map(Number)) {
        out[n] = await page.evaluate((ms) => window.probeFrame(ms), (n * 1000) / fps);
        if (problems.length) throw new Error('page error at frame ' + n + ': ' + problems[0]);
      }
      process.stdout.write(JSON.stringify(out));
    } else if (pick && process.argv.includes('--audit')) {
      const out = {};
      for (const n of pick.split(',').map(Number)) {
        const outside = await page.evaluate((ms) => window.auditFrame(ms), (n * 1000) / fps);
        if (problems.length) throw new Error('page error at frame ' + n + ': ' + problems[0]);
        if (outside.length) out[n] = outside;
      }
      process.stdout.write(JSON.stringify(out));
    } else if (pick) {
      const dir = arg('--png-dir');
      const out = {};
      for (const n of pick.split(',').map(Number)) {
        const png = await shot(n);
        out[n] = crypto.createHash('md5').update(png).digest('hex');
        if (dir) fs.writeFileSync(path.join(dir, `${payload.script.id}_f${String(n).padStart(5, '0')}.png`), png);
      }
      process.stdout.write(JSON.stringify(out));
    } else {
      for (let n = 0; n < frames; n++) {
        const png = await shot(n);
        if (!process.stdout.write(png)) await new Promise((r) => process.stdout.once('drain', r));
      }
    }
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
