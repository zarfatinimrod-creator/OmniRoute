#!/usr/bin/env python3
"""Acceptance checks 1-21 of the spec on a built output folder. Exit 1 if any check fails.

  python3 verify.py --out DIR [--skip-determinism]

Reads the products from their zips (the unpacked work folders are deleted after a build), so a
reviewer can re-run it on exactly what would be uploaded. Writes DIR/verify-report.txt.
"""

import argparse
import csv
import hashlib
import io
import itertools
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from gamepacks import audio_io as aio  # noqa: E402
from gamepacks import docs, sfxbuild, texbuild, texmaps as tm  # noqa: E402
from gamepacks import reel  # noqa: E402
from gamepacks import sfx_recipes as sr  # noqa: E402
from gamepacks import tex_recipes as tr  # noqa: E402

MAPS = ["basecolor", "normal_gl", "normal_dx", "roughness", "metallic", "height", "ao", "orm",
        "metallic_smoothness"]
NAME_RE = re.compile(r"^sfx_[a-z]+_[a-z0-9_]+_\d{2}$")


class Report:
    def __init__(self):
        self.rows = []

    def add(self, num, name, ok, detail=""):
        self.rows.append((num, name, bool(ok), detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {num:>2} {name}: {detail}", flush=True)

    @property
    def failed(self):
        return [r for r in self.rows if not r[2]]


# ---------------------------------------------------------------- zip helpers

class Pack:
    def __init__(self, path):
        self.path = path
        self.zf = zipfile.ZipFile(path)
        names = self.zf.namelist()
        tops = {n.split("/")[0] for n in names}
        self.top = (tops.pop() + "/") if len(tops) == 1 and all("/" in n for n in names) else ""
        self.files = sorted(n[len(self.top):] for n in names if not n.endswith("/"))

    def read(self, rel):
        return self.zf.read(self.top + rel)

    def image(self, rel):
        return Image.open(io.BytesIO(self.read(rel)))

    def array(self, rel):
        im = self.image(rel)
        if im.mode == "I;16":
            return np.asarray(im, dtype=np.uint16).astype(np.float64) / 257.0
        return np.asarray(im).astype(np.float64)

    def extract(self, rel, dst_dir):
        p = os.path.join(dst_dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(self.read(rel))
        return p


def product_zip(out, key):
    p = docs.PRODUCTS[key]
    return os.path.join(out, p["dir"], "dist", p["zip"])


# ---------------------------------------------------------------- texture checks

def seam_ratio(a):
    a = a if a.ndim == 3 else a[..., None]
    worst = 0.0
    ok = True
    for axis in (1, 0):
        b = np.moveaxis(a, axis, 0)
        edge = np.abs(b[0] - b[-1]).mean()
        inner = np.abs(np.diff(b, axis=0)).mean()
        ok &= edge <= 1.25 * inner + 0.5
        worst = max(worst, edge / max(inner, 1e-9))
    return ok, worst


def check_textures(out, rep, skip_det, seed):
    packs = {"A": Pack(product_zip(out, "A")), "B": Pack(product_zip(out, "B"))}
    d = Pack(product_zip(out, "D"))
    sets = []  # (label, pack obj, prefix-in-zip, pack, slug)
    for key, pk in packs.items():
        pack = docs.PRODUCTS[key]["pack"]
        for slug in [m[0] for m in tr.PACKS[pack]["materials"]]:
            sets.append((key, pk, "", pack, slug))
    for pack, slug in docs.SAMPLER_MATERIALS:
        sets.append(("D", d, "Textures/", pack, slug))

    # 1 structure
    probs = []
    for key, pk in packs.items():
        pack = docs.PRODUCTS[key]["pack"]
        mats = {f.split("/")[1] for f in pk.files if f.startswith("1K/")}
        want = {m[0] for m in tr.PACKS[pack]["materials"]}
        if mats != want:
            probs.append(f"{key}: material folders differ")
        for res, size in (("1k", 1024), ("2k", 2048)):
            folder = res.upper()
            if res == "2k" and not any(f.startswith("2K/") for f in pk.files):
                continue
            for slug in want:
                names = MAPS + (["opacity"] if slug == "metal_grate_floor" else [])
                for n in names:
                    rel = f"{folder}/{slug}/{texbuild.map_filename(pack, slug, res, n)}"
                    if rel not in pk.files:
                        probs.append(f"missing {rel}")
                        continue
                    if pk.image(rel).size != (size, size):
                        probs.append(f"size {rel}")
        for slug in want:
            rel = f"Retro256/{pack}_{slug}_256_basecolor.png"
            if rel not in pk.files or pk.image(rel).size != (256, 256):
                probs.append(f"retro {rel}")
            elif len(pk.image(rel).convert("RGB").getcolors(1 << 16) or []) > 32:
                probs.append(f"retro colours {rel}")
    for pack, slug in docs.SAMPLER_MATERIALS:
        for n in MAPS:
            if f"Textures/1K/{slug}/{texbuild.map_filename(pack, slug, '1k', n)}" not in d.files:
                probs.append(f"sampler missing {slug} {n}")
    rep.add(1, "texture folders, maps, sizes", not probs,
            f"A 15 + B 15 + sampler 3 materials, 1K maps (2K not shipped)" if not probs else "; ".join(probs[:5]))

    seam_bad, worst = [], {}
    n_bad, ms_bad, h_bad, orm_bad, metal_bad, prev_bad = [], [], [], [], [], []
    thumbs = {"A": {}, "B": {}}
    flat = []
    meta = {}
    for key, pk in packs.items():
        meta.update({(docs.PRODUCTS[key]["pack"], m["slug"]): m for m in json.loads(pk.read("materials.json"))})
    for key, pk, pre, pack, slug in sets:
        base = f"{pre}1K/{slug}/"
        arr = {}
        names = MAPS + (["opacity"] if slug == "metal_grate_floor" else [])
        for n in names:
            arr[n] = pk.array(base + texbuild.map_filename(pack, slug, "1k", n))
        w = 0.0
        for n, a in arr.items():
            ok, r = seam_ratio(a)
            w = max(w, r)
            if not ok:
                seam_bad.append(f"{slug}/{n} {r:.2f}")
        worst[slug] = round(w, 3)
        gl, dx = arr["normal_gl"], arr["normal_dx"]
        v = gl / 255.0 * 2 - 1
        ln = np.sqrt((v ** 2).sum(-1))
        if (np.abs(ln - 1) <= 0.04).mean() < 0.99 or gl[..., 2].min() < 128 or not np.array_equal(dx[..., 1], 255 - gl[..., 1]):
            n_bad.append(slug)
        him = pk.image(base + texbuild.map_filename(pack, slug, "1k", "height"))
        hv = np.asarray(him, dtype=np.uint16)
        if him.mode != "I;16" or len(np.unique(hv)) < 1000 or not (150 <= arr["ao"].mean() <= 250):
            h_bad.append(f"{slug} mode={him.mode} distinct={len(np.unique(hv))} ao={arr['ao'].mean():.0f}")
        orm = arr["orm"]
        if not (np.array_equal(orm[..., 0], arr["ao"]) and np.array_equal(orm[..., 1], arr["roughness"])
                and np.array_equal(orm[..., 2], arr["metallic"])):
            orm_bad.append(slug)
        ms = arr["metallic_smoothness"]
        if not (np.array_equal(ms[..., 0], arr["metallic"]) and np.abs(ms[..., 3] - (255 - arr["roughness"])).max() <= 1):
            ms_bad.append(slug)
        m = meta[(pack, slug)]
        if m["is_metal"]:
            if m["metallic_mean_on_bare_metal"] < 128:
                metal_bad.append(f"{slug} bare-metal mean {m['metallic_mean_on_bare_metal']}")
        elif arr["metallic"].max() > 10:
            metal_bad.append(f"{slug} non-metal max {arr['metallic'].max():.0f}")
        bc = arr["basecolor"]
        if bc.std() < 6:
            flat.append(slug)
        if key in thumbs:
            thumbs[key][slug] = np.asarray(Image.fromarray(bc.astype(np.uint8)).resize((64, 64), Image.BOX), float)
        for kind in ("sphere", "tile2x2"):
            rel = f"{pre}Previews/{slug}_{kind}.jpg"
            if rel not in pk.files:
                prev_bad.append(f"missing {rel}")
                continue
            im = pk.image(rel)
            if im.size != (1024, 1024) or np.asarray(im.convert("L"), float).std() <= 10:
                prev_bad.append(rel)
    w_list = sorted(worst.items(), key=lambda kv: -kv[1])
    rep.add(2, "seams (edge vs interior differences)", not seam_bad,
            "worst ratio per material: " + ", ".join(f"{k} {v}" for k, v in w_list[:6]) + " ..."
            if not seam_bad else "; ".join(seam_bad[:6]))
    rep.add(3, "normal maps (unit length, blue>=128, DX = GL green inverted)", not n_bad, ", ".join(n_bad) or "33 sets")
    rep.add(4, "16-bit height (>=1000 levels) and AO mean 150-250", not h_bad, "; ".join(h_bad[:5]) or "33 sets")
    rep.add(5, "ORM and metallic-smoothness channels", not (orm_bad or ms_bad), ", ".join(orm_bad + ms_bad) or "33 sets")
    rep.add(6, "metallic values (metals >=128 on bare metal, non-metals <=10)", not metal_bad,
            "; ".join(metal_bad) or "9 metals, 24 non-metal sets")
    var_bad = []
    for key, th in thumbs.items():
        for (a, x), (b, y) in itertools.combinations(th.items(), 2):
            if np.abs(x - y).mean() < 12:
                var_bad.append(f"{a}~{b} {np.abs(x - y).mean():.1f}")
    rep.add(7, "variety (thumbnail difference >=12/255, std >=6/255)", not (var_bad or flat),
            "; ".join(var_bad + flat) or "all pairs differ")
    rep.add(9, "previews (sphere + 2x2, 1024 px, not blank)", not prev_bad, "; ".join(prev_bad[:5]) or "66 images")

    if skip_det:
        rep.add(8, "1K = 2x2 box average of 2K", True, "skipped (--skip-determinism)")
        return
    # 8 + part of 20: regenerate two materials at 2K and compare with the shipped 1K files
    bad8, bad20 = [], []
    for pack, slug, key in (("sbr", "cobblestone", "A"), ("wmp", "steel_diamond_plate", "B")):
        maps2k, _f = texbuild.generate(pack, slug, seed)
        pk = packs[key]
        for n, a2 in maps2k.items():
            shipped = pk.array(f"1K/{slug}/{texbuild.map_filename(pack, slug, '1k', n)}")
            a = a2.astype(np.float64) / (257.0 if n == "height" else 1.0)
            if a.ndim == 2:
                box = a.reshape(1024, 2, 1024, 2).mean(axis=(1, 3))
            else:
                box = a.reshape(1024, 2, 1024, 2, a.shape[2]).mean(axis=(1, 3))
            tol = 2.0 if n.startswith("normal") else 1.0
            if n.startswith("normal"):
                v = box / 255.0 * 2 - 1
                v /= np.linalg.norm(v, axis=-1, keepdims=True)
                box = (v + 1) / 2 * 255.0
            if np.abs(box - shipped).max() > tol + 0.5:
                bad8.append(f"{slug}/{n} {np.abs(box - shipped).max():.2f}")
        m1k = tm.downsample_maps(maps2k)
        for n, a in m1k.items():
            data = tm.png_bytes(tm.to_image(n, a), 9)
            if data != pk.read(f"1K/{slug}/{texbuild.map_filename(pack, slug, '1k', n)}"):
                bad20.append(f"{slug}/{n}")
    rep.add(8, "1K = 2x2 box average of 2K (regenerated)", not bad8, "; ".join(bad8) or "cobblestone, steel_diamond_plate")
    return bad20


# ---------------------------------------------------------------- audio checks

def ffprobe_duration(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1",
                        path], capture_output=True, text=True, check=True)
    return float(p.stdout.strip())


def envelope(x, hop=480):
    m = x if x.ndim == 1 else x.mean(axis=1)
    n = len(m) // hop
    return np.sqrt((m[:n * hop].reshape(n, hop) ** 2).mean(axis=1))


def ncc(a, b, max_lag=5):
    n = max(len(a), len(b))
    a = np.pad(a, (0, n - len(a)))
    b = np.pad(b, (0, n - len(b)))
    best = -1.0
    for lag in range(-max_lag, max_lag + 1):
        bb = np.roll(b, lag)
        den = np.linalg.norm(a) * np.linalg.norm(bb)
        if den > 0:
            best = max(best, float(np.dot(a, bb) / den))
    return best


def check_audio(out, rep, tmp, skip_det, seed):
    c = Pack(product_zip(out, "C"))
    d = Pack(product_zip(out, "D"))
    problems = {11: [], 12: [], 13: [], 14: []}
    loud = {}
    envs = {}
    for label, pk, pre, want in (("C", c, "", 100), ("D", d, "Sounds/", 15)):
        man = {r["file"]: r for r in csv.DictReader(io.StringIO(pk.read("manifest.csv").decode()))}
        wavs = [f for f in pk.files if f.startswith(pre + "WAV/") and f.endswith(".wav")]
        oggs = [f for f in pk.files if f.startswith(pre + "OGG/") and f.endswith(".ogg")]
        if len(wavs) != want or len(oggs) != want:
            problems[11].append(f"{label}: {len(wavs)} WAV / {len(oggs)} OGG")
        for w in wavs:
            stem = os.path.splitext(os.path.basename(w))[0]
            cat = w.split("/")[-2]
            o = re.sub(r"(^|/)WAV/", r"\1OGG/", w)[:-4] + ".ogg"
            if not NAME_RE.match(stem) or not stem.startswith(f"sfx_{cat}_"):
                problems[11].append(f"name {stem}")
            if o not in pk.files:
                problems[11].append(f"no ogg for {stem}")
                continue
            wp = pk.extract(w, os.path.join(tmp, label))
            op = pk.extract(o, os.path.join(tmp, label))
            x, rate, ch, sw = aio.read_wav(wp)
            dur = len(x) / rate
            if abs(ffprobe_duration(op) - dur) > 0.025:
                problems[11].append(f"ogg length {stem}")
            row = man.get(w)
            if rate != 48000 or sw != 3 or row is None or int(row["channels"]) != ch:
                problems[12].append(f"format {stem}")
            peak = aio.db(np.abs(x).max())
            m, tp = sfxbuild.ffmpeg_measure(wp)
            if peak > -1.0 or tp > -1.0:
                problems[12].append(f"peak {stem} {peak:.2f}/{tp:.2f}")
            x2 = aio.as2d(x)
            lim60 = 10 ** (-60 / 20)
            a = np.abs(x2).max(axis=1)
            lead = np.nonzero(a > 10 ** (-40 / 20))[0]
            above = np.nonzero(a > lim60)[0]
            end = above[-1] + 1 if above.size else 0
            fade_win = a[max(0, end - int(0.005 * rate)):end]
            lo, hi = sr.LENGTH_LIMITS[cat]
            if (not np.isfinite(x2).all() or a.max() == 0 or np.abs(x2.mean(axis=0)).max() > 0.001
                    or a[0] >= lim60 or a[-int(0.002 * rate):].max() >= lim60
                    or not lead.size or lead[0] > 0.005 * rate
                    or fade_win.max() > 0.5 * a.max() or not (lo <= dur <= hi)):
                problems[13].append(f"{stem} dur={dur:.3f}")
            if not (-26 <= m <= -10) or abs(m - float(row["m_max_lufs"])) > 0.5:
                problems[14].append(f"{stem} M={m:.1f} manifest={row['m_max_lufs']}")
            if label == "C":
                loud.setdefault(cat, []).append(m)
                envs.setdefault(cat, []).append((stem, envelope(x)))
    for cat, ms in loud.items():
        if max(ms) - min(ms) > 6:
            problems[14].append(f"{cat} spread {max(ms) - min(ms):.1f} LU")
    if statistics.median(loud["ui"]) > statistics.median(loud["explosion"]) - 4:
        problems[14].append("UI median not 4 LU below explosion median")
    rep.add(11, "100 + 15 WAV/OGG pairs, names, equal lengths", not problems[11], "; ".join(problems[11][:5]) or "ok")
    rep.add(12, "48 kHz 24-bit, channels, peak <= -1 dBFS, true peak <= -1 dBTP", not problems[12],
            "; ".join(problems[12][:5]) or "ok")
    rep.add(13, "DC, clean edges, lead-in, fade-out, length limits", not problems[13], "; ".join(problems[13][:5]) or "ok")
    spread = ", ".join(f"{k} {max(v) - min(v):.1f}" for k, v in loud.items())
    rep.add(14, "loudness -26..-10 LUFS, spread <=6 LU, UI vs explosion", not problems[14],
            "; ".join(problems[14][:5]) or f"spread per category: {spread}; UI median "
            f"{statistics.median(loud['ui']):.1f}, explosion median {statistics.median(loud['explosion']):.1f}")
    sim = []
    worst = (0, "")
    for cat, es in envs.items():
        for (a, ea), (b, eb) in itertools.combinations(es, 2):
            v = ncc(ea, eb)
            if v > worst[0]:
                worst = (v, f"{a} ~ {b}")
            if v >= 0.98:
                sim.append(f"{a}~{b} {v:.3f}")
    rep.add(15, "no near-identical sounds (envelope NCC < 0.98)", not sim,
            "; ".join(sim[:5]) or f"highest {worst[0]:.3f} ({worst[1]})")

    # 16 reel
    rows = [r for r in csv.DictReader(io.StringIO(c.read("manifest.csv").decode())) if r["file"].endswith(".wav")]
    n_cats = len({r["category"] for r in rows})
    expect = sum(float(r["duration_s"]) for r in rows) + reel.GAP_S * len(rows) + reel.CARD_S * n_cats
    rp = c.extract("Preview/sfx_preview_reel.mp4", tmp)
    w, h, dur, has_a = reel.probe(rp)
    ok = (w, h) == (1920, 1080) and has_a and abs(dur - expect) <= 2.0
    hp = c.extract("Preview/sfx_highlight_30s.mp4", tmp)
    hw, hh, hd, ha = reel.probe(hp)
    ok &= (hw, hh) == (1920, 1080) and ha and abs(hd - 30.0) <= 0.5
    ok &= "Preview/sfx_spectrogram_sheet.png" in c.files
    page_ok, page_detail = check_listen_page(out, tmp)
    rep.add(16, "reel MP4 + listen page", ok and page_ok,
            f"reel {w}x{h} {dur:.1f}s (expected {expect:.1f}s incl. {n_cats} title cards), highlight {hd:.1f}s; "
            + page_detail)

    if skip_det:
        return []
    bad = []
    stems = ["sfx_ui_click_soft_01", "sfx_pickup_coin_01", "sfx_hit_sword_01", "sfx_explosion_large_01",
             "sfx_magic_teleport_01"]
    dt = os.path.join(tmp, "det")
    rows2 = sfxbuild.build_all(seed, os.path.join(dt, "WAV"), os.path.join(dt, "OGG"), workers=1, only=stems)
    for r in rows2:
        for kind, ext in (("WAV", "wav"), ("OGG", "ogg")):
            with open(os.path.join(dt, kind, r["category"], f"{r['file']}.{ext}"), "rb") as fh:
                if fh.read() != c.read(f"{kind}/{r['category']}/{r['file']}.{ext}"):
                    bad.append(f"{r['file']}.{ext}")
    return bad


def check_listen_page(out, tmp):
    e = Pack(product_zip(out, "E"))
    ok = "index.html" in e.files and len(e.files) <= 1000 and os.path.getsize(e.path) < 50 * 1024 * 1024
    root = os.path.join(tmp, "listen")
    for f in e.files:
        e.extract(f, root)
    html = e.read("index.html").decode()
    srcs = re.findall(r'data-src="([^"]+)"', html)
    missing = [s for s in srcs if s not in e.files]
    if re.search(r'(src|href)="(https?:)?//', html):
        ok = False
    js = os.path.join(tmp, "listen_check.cjs")
    with open(js, "w") as fh:
        fh.write(PLAY_JS)
    p = subprocess.run(["node", js, root], capture_output=True, text=True, timeout=600)
    try:
        res = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return False, f"listen page check did not run: {p.stderr.strip()[:200]}"
    ok &= (not missing and res["buttons"] == len(srcs) == 100 and res["played"] == res["buttons"]
           and not res["outside"] and not res["missing"])
    return ok, (f"listen page: {res['buttons']} buttons, {res['played']} played, {len(missing)} missing files, "
                f"{len(res['outside'])} outside requests, {len(e.files)} files, "
                f"{docs.human_size(os.path.getsize(e.path))}")


PLAY_JS = r"""
'use strict';
const http = require('http'); const fs = require('fs'); const path = require('path');
const { chromium } = require('playwright');
const root = path.resolve(process.argv[2]);
const srv = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  const p = path.resolve(root, '.' + (u === '/' ? '/index.html' : u));
  if (!p.startsWith(root)) { res.writeHead(403); res.end(); return; }
  fs.readFile(p, (e, d) => {
    if (e) { res.writeHead(404); res.end(); return; }
    const t = p.endsWith('.html') ? 'text/html' : (p.endsWith('.ogg') ? 'audio/ogg' : 'application/octet-stream');
    res.writeHead(200, { 'Content-Type': t }); res.end(d);
  });
});
srv.listen(0, '127.0.0.1', async () => {
  const base = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage();
  const outside = []; const missing = [];
  page.on('response', (r) => { if (r.status() >= 400) missing.push(r.url()); });
  await page.route('**/*', (route) => {
    const u = route.request().url();
    if (u.startsWith(base)) return route.continue();
    outside.push(u); return route.abort();
  });
  // a sound counts as played when its file loaded with a positive duration after a click
  await page.addInitScript(() => {
    window.__played = new Set();
    document.addEventListener('loadedmetadata', (e) => {
      const el = e.target;
      if (el.duration > 0) window.__played.add(el.currentSrc);
    }, true);
    const orig = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      if (!this.__hooked) {
        this.__hooked = true;
        this.addEventListener('loadedmetadata', () => { if (this.duration > 0) window.__played.add(this.currentSrc); });
      }
      return orig.call(this);
    };
  });
  await page.goto(base + '/');
  const n = await page.locator('button[data-src]').count();
  for (let i = 0; i < n; i++) {
    await page.locator('button[data-src]').nth(i).click();
    await page.waitForFunction((k) => window.__played.size >= k, i + 1, { timeout: 3000 }).catch(() => {});
  }
  const played = await page.evaluate(() => window.__played.size);
  console.log(JSON.stringify({ buttons: n, played, outside, missing }));
  await browser.close(); srv.close();
});
"""


# ---------------------------------------------------------------- zips, store, honesty

def check_zips(out, rep):
    bad = []
    sizes = []
    for key in "ABCDE":
        z = product_zip(out, key)
        if not os.path.exists(z):
            bad.append(f"{key} missing")
            continue
        size = os.path.getsize(z)
        sizes.append(f"{key} {docs.human_size(size)}")
        if size > 950 * 1024 * 1024:
            bad.append(f"{key} too large")
        pk = Pack(z)
        if pk.zf.testzip() is not None:
            bad.append(f"{key} corrupt")
        if key == "E":
            continue
        need = ["README.txt", "LICENSE.txt", "manifest.csv"] + (["IMPORT_NOTES.txt"] if key in "ABD" else [])
        for n in need:
            if n not in pk.files:
                bad.append(f"{key} lacks {n}")
        man = {r["file"]: r for r in csv.DictReader(io.StringIO(pk.read("manifest.csv").decode()))}
        listed = set(man)
        actual = set(pk.files) - {"manifest.csv"}
        if listed != actual:
            bad.append(f"{key} manifest lists {len(listed)} vs {len(actual)} files")
        for f in actual & listed:
            if hashlib.sha256(pk.read(f)).hexdigest() != man[f]["sha256"]:
                bad.append(f"{key} sha {f}")
    rep.add(10, "zips (<=950 MB, open, docs inside, SHA-256 manifest)", not bad, "; ".join(bad[:5]) or ", ".join(sizes))


def png_size(path):
    with Image.open(path) as im:
        return im.size


def check_store(out, rep):
    bad = []
    for key in "ABCDE":
        sd = os.path.join(out, "store", docs.PRODUCTS[key]["dir"])
        need = {"cover_630x500.png": (630, 500), "cover_1260x1000.png": (1260, 1000)}
        if key in "ABCD":
            need.update({"gumroad_cover_1280x720.png": (1280, 720), "thumb_1000x1000.png": (1000, 1000)})
            shots = sorted(f for f in os.listdir(sd) if f.startswith("screenshot_"))
            if not 5 <= len(shots) <= 8:
                bad.append(f"{key} {len(shots)} screenshots")
            for s in shots:
                need[s] = SHOT
        if key in "ABC":
            need.update({"unity/card_420x280.png": (420, 280), "unity/cover_1950x1300.png": (1950, 1300),
                         "unity/icon_160x160.png": (160, 160), "unity/social_1200x630.png": (1200, 630)})
        for f, size in need.items():
            p = os.path.join(sd, f)
            if not os.path.exists(p):
                bad.append(f"{key} missing {f}")
            elif png_size(p) != size:
                bad.append(f"{key} {f} is {png_size(p)}")
    rep.add(17, "store images at exact sizes", not bad, "; ".join(bad[:5]) or "A-E covers, screenshots, Unity, shop images")


SHOT = (1920, 1080)


def banned_hits(text):
    hits = []
    for w in docs.BANNED_WORDS:
        pat = re.escape(w) if not w[0].isalnum() else r"\b" + re.escape(w) + r"\b"
        if re.search(pat, text, flags=re.IGNORECASE):
            hits.append(w)
    return hits


def check_texts(out, rep):
    bad = []
    texts = {}
    for key in "ABCDE":
        sd = os.path.join(out, "store", docs.PRODUCTS[key]["dir"])
        for f in sorted(os.listdir(sd)):
            if f.endswith((".md", ".html")):
                with open(os.path.join(sd, f), encoding="utf-8") as fh:
                    texts[f"{key}/{f}"] = fh.read()
    readmes = {}
    for key in "ABCD":
        pk = Pack(product_zip(out, key))
        readmes[key] = pk.read("README.txt").decode()
        texts[f"{key}/README.txt"] = readmes[key]
        if docs.licence_text(docs.PRODUCTS[key]["title"]) != pk.read("LICENSE.txt").decode():
            bad.append(f"{key} LICENSE.txt differs from the fixed text")
    reviewed = any(docs.REVIEW_SENTENCE in t for t in texts.values())
    for name, t in texts.items():
        flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
        if docs.DISCLOSURE_CORE not in flat:
            bad.append(f"{name}: disclosure missing")
        if reviewed != (docs.REVIEW_SENTENCE in flat):
            bad.append(f"{name}: review sentence inconsistent")
        if not name.startswith("E/") and docs.LICENSE_SUMMARY not in flat:
            bad.append(f"{name}: licence summary missing")
        hits = banned_hits(flat)
        if hits:
            bad.append(f"{name}: banned {hits}")
    for key in "AB":
        pack = docs.PRODUCTS[key]["pack"]
        mats = [m[0] for m in tr.PACKS[pack]["materials"]]
        t = texts[f"{key}/itch.md"]
        if f"{len(mats)} seamless PBR materials" not in t:
            bad.append(f"{key} count")
        for s in mats:
            if s.replace("_", " ") not in t or s not in readmes[key]:
                bad.append(f"{key} lacks {s}")
    t = texts["C/itch.md"]
    cats = docs.sounds_by_category()
    if "100 synthesized sound effects" not in t:
        bad.append("C count")
    for c, v in cats.items():
        if f"{sr.CATEGORY_TITLES[c]}: {len(v)}" not in t:
            bad.append(f"C lacks count {c}")
    if "[LISTEN_URL]" not in t:
        bad.append("C lacks [LISTEN_URL]")
    if f"{len(docs.SAMPLER_MATERIALS)} seamless PBR materials and {len(docs.SAMPLER_SOUNDS)}" not in texts["D/itch.md"]:
        bad.append("D counts")
    for key in "ABCDE":
        p = docs.PRODUCTS[key]
        if len(p["tagline"]) > 100 or len(p["tags"]) > 10:
            bad.append(f"{key} tagline/tags too long")
        if p["title"] not in texts[f"{key}/itch.md"] or ", ".join(p["tags"]) not in texts[f"{key}/itch.md"]:
            bad.append(f"{key} title/tags not in itch.md")
    rep.add(18, "store texts: disclosure, licence, counts, banned words", not bad,
            "; ".join(bad[:6]) or f"{len(texts)} texts; review sentence {'present' if reviewed else 'absent (owner review pending)'}")


SECRET_PATTERNS = [
    r"/" + "tmp/", r"/" + "home/", r"/" + "root/", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}",
    r"gh" + r"p_[A-Za-z0-9]{20,}", r"s" + r"k-[A-Za-z0-9]{20,}", r"AK" + r"IA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE" + " KEY-----", r"xox[bap]-[A-Za-z0-9-]{10,}",
]
TEXT_EXT = (".py", ".cjs", ".js", ".md", ".txt", ".csv", ".json", ".html")


def check_secrets(out, rep):
    bad = []
    pats = [re.compile(p) for p in SECRET_PATTERNS]

    def scan(name, text):
        for p in pats:
            m = p.search(text)
            if m:
                bad.append(f"{name}: {m.group(0)[:30]}")

    for d, dirs, files in os.walk(HERE):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", ".git", "node_modules")]
        for f in files:
            if f.endswith(TEXT_EXT):
                p = os.path.join(d, f)
                with open(p, encoding="utf-8", errors="replace") as fh:
                    scan(os.path.relpath(p, HERE), fh.read())
    for key in "ABCDE":
        pk = Pack(product_zip(out, key))
        for f in pk.files:
            if f.endswith(TEXT_EXT):
                scan(f"{key}:{f}", pk.read(f).decode("utf-8", errors="replace"))
    for d, dirs, files in os.walk(os.path.join(out, "store")):
        for f in files:
            if f.endswith(TEXT_EXT):
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    scan(f"store/{f}", fh.read())
    hp = os.path.join(out, "handover-he.md")
    if os.path.exists(hp):
        with open(hp, encoding="utf-8") as fh:
            scan("handover-he.md", fh.read())
    with open(os.path.join(out, "build-info.json")) as fh:
        info = json.load(fh)
    if set(info) != {"seed"}:
        bad.append("build-info.json holds more than the seed")
    rep.add(19, "no secrets, emails, tmp/home paths or tokens", not bad, "; ".join(bad[:5]) or
            "repo folder, product text files, store texts, handover")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-determinism", action="store_true")
    a = ap.parse_args(argv)
    out = os.path.realpath(a.out)
    with open(os.path.join(out, "build-info.json")) as fh:
        seed = int(json.load(fh)["seed"])
    rep = Report()
    tmp = tempfile.mkdtemp(prefix="gamepacks-verify-")
    try:
        bad_tex = check_textures(out, rep, a.skip_determinism, seed) or []
        check_zips(out, rep)
        bad_snd = check_audio(out, rep, tmp, a.skip_determinism, seed) or []
        check_store(out, rep)
        check_texts(out, rep)
        check_secrets(out, rep)
        if a.skip_determinism:
            rep.add(20, "determinism", True, "skipped (--skip-determinism)")
        else:
            rep.add(20, "determinism (2 materials + 5 sounds rebuilt, bytes equal)", not (bad_tex or bad_snd),
                    "; ".join((bad_tex + bad_snd)[:6]) or "all bytes equal")
        p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=HERE,
                           capture_output=True, text=True)
        last = [ln for ln in p.stderr.strip().splitlines() if ln.startswith(("Ran ", "OK", "FAILED"))]
        rep.add(21, "unit tests", p.returncode == 0, " / ".join(last))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rep.rows.sort(key=lambda r: r[0])
    lines = [f"{'PASS' if ok else 'FAIL'}  {n:>2}  {name}: {det}" for n, name, ok, det in rep.rows]
    lines.append("PENDING 22  owner review: contact sheets (store/*/screenshot_01-02.png) and review/sfx_preview_reel.mp4 "
                 "must be seen before upload")
    with open(os.path.join(out, "verify-report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"\n{len(rep.rows) - len(rep.failed)}/{len(rep.rows)} checks passed")
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
