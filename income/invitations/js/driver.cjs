/* Headless Chromium driver (Playwright, Apache-2.0).
 * Usage: node driver.cjs job.json  -> prints a JSON report on stdout.
 * Per page: load the HTML, run the fit checker, then write the PNG, the PDF and/or the MP4
 * (frames are produced by stepping every CSS animation to an exact time and piped into ffmpeg;
 * a frame whose time repeats the previous one reuses that capture).
 */
"use strict";
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");

let chromium;
try {
  ({ chromium } = require("playwright"));
} catch (e) {
  process.stderr.write("playwright is not installed for node (require('playwright') failed)\n");
  process.exit(3);
}

function runFfmpeg(args) {
  const ff = spawn("ffmpeg", args, { stdio: ["pipe", "ignore", "pipe"] });
  let err = "";
  ff.stderr.on("data", (d) => {
    err += d.toString();
    if (err.length > 20000) err = err.slice(-20000);
  });
  const done = new Promise((resolve) => ff.on("close", (code) => resolve({ code, err })));
  return { ff, done };
}

async function writeFrame(stream, buf) {
  if (!stream.write(buf)) await new Promise((r) => stream.once("drain", r));
}

// Chromium occasionally refuses a capture when the machine is busy; try again before giving up.
async function shot(page, opts, tries = 4) {
  for (let i = 1; ; i++) {
    try {
      return await page.screenshot(opts);
    } catch (e) {
      if (i >= tries) throw e;
      await new Promise((r) => setTimeout(r, 400 * i));
    }
  }
}

async function renderVideo(page, v) {
  await page.evaluate(() => {
    document.body.classList.add("anim");
  });
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  const nAnims = await page.evaluate(() => {
    const a = document.getAnimations();
    a.forEach((x) => x.pause());
    return a.length;
  });
  const total = Math.round(v.fps * v.seconds);
  // v.times: the animation time to show in each output frame; a time equal to the previous one
  // reuses the previous capture (see capture_times in invite/media.py).
  const times = v.times && v.times.length === total ? v.times : null;
  const { ff, done } = runFfmpeg(v.ffmpeg);
  const t0 = Date.now();
  let buf = null;
  let shownAt = null;
  let captures = 0;
  for (let i = 0; i < total; i++) {
    const ms = (i * 1000) / v.fps;
    const at = times ? times[i] : ms;
    if (at !== shownAt) {
      await page.evaluate((t) => {
        for (const a of document.getAnimations()) a.currentTime = t;
      }, at);
      buf = await shot(page, { type: "jpeg", quality: v.quality || 92 });
      shownAt = at;
      captures++;
    }
    await writeFrame(ff.stdin, buf);
    if (v.stills && v.stills.length) {
      for (const s of v.stills) if (Math.abs(s.t * 1000 - ms) < 500 / v.fps) fs.writeFileSync(s.path, buf);
    }
  }
  ff.stdin.end();
  const res = await done;
  return { frames: total, captures, animations: nAnims, ms: Date.now() - t0, ffmpegCode: res.code, ffmpegTail: res.code ? res.err.slice(-1500) : "" };
}

async function main() {
  const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch({ args: ["--font-render-hinting=none", "--disable-lcd-text"] });
  const report = { pages: [] };
  try {
    for (const p of job.pages) {
      const t0 = Date.now();
      const ctx = await browser.newContext({
        viewport: { width: Math.round(p.width), height: Math.round(p.height) },
        deviceScaleFactor: p.scale || 1,
      });
      const page = await ctx.newPage();
      const consoleErrors = [];
      page.on("console", (m) => {
        if (m.type() === "error") consoleErrors.push(m.text());
      });
      page.on("pageerror", (e) => consoleErrors.push(String(e)));
      page.on("requestfailed", (r) => consoleErrors.push("request failed: " + r.url()));
      await page.goto("file://" + p.html, { waitUntil: "load" });
      await page.addScriptTag({ path: job.fitScript });
      const fit = await page.evaluate(() => window.invFit());
      const out = { id: p.id, fit, consoleErrors, outputs: [] };
      if (p.png) {
        await shot(page, { path: p.png, type: "png" });
        out.outputs.push(p.png);
      }
      if (p.pdf) {
        await page.emulateMedia({ media: "screen" });
        await page.pdf({
          path: p.pdf.path,
          width: p.pdf.width,
          height: p.pdf.height,
          printBackground: true,
          preferCSSPageSize: true,
          margin: { top: "0", right: "0", bottom: "0", left: "0" },
          tagged: false,
        });
        out.outputs.push(p.pdf.path);
      }
      if (p.video) {
        out.video = await renderVideo(page, p.video);
        out.outputs.push(p.video.path);
      }
      out.ms = Date.now() - t0;
      report.pages.push(out);
      await ctx.close();
    }
  } finally {
    await browser.close();
  }
  process.stdout.write(JSON.stringify(report));
}

main().catch((e) => {
  process.stderr.write(String((e && e.stack) || e) + "\n");
  process.exit(2);
});
