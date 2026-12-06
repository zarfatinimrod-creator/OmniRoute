"""Build the two Fiverr gig pages: copy-ready text, 3 gallery images each and an
optional gallery video.

  python3 build/make_gigs.py --out OUT --work WORK --fonts FONTS

Reads samples/gigs/*.json, checks every text against hebsvc.fiverr (title, description,
tags, packages, prices, FAQ, contact details, claim words), renders each image with
headless Chromium at exactly 1280x769 (Fiverr's recommended size), fails on clipped text,
counts the words actually visible on each image (max 10), strips PNG metadata, and makes
a silent 1280x720 MP4 slideshow per gig in case the chosen category asks for a video.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil

import common  # noqa: F401
from common import ROOT, check_out_dir, font_face_css, render_html, run, strip_png_metadata

from hebsvc import fiverr

GIGS = ["subtitles-rtl.json", "translation.json"]
RANGES = [(10, 15), (20, 25), (40, 50)]
W, H = fiverr.IMAGE_SIZE

BASE_CSS = """
:root{--navy:#14203a;--ink:#0d1528;--amber:#f2a541;--muted:#a9b8d6;--paper:#ffffff;--bar:#cfd6e3;
      --green:#35b07a;--red:#e2584a}
*{box-sizing:border-box}
html,body{margin:0}
body{width:%dpx;height:%dpx;overflow:hidden;font-family:Heebo,sans-serif;color:#fff;position:relative;
  background:radial-gradient(1100px 760px at 18%% 0%%,#26396a 0%%,#16233f 52%%,#0f182d 100%%)}
.grain{position:absolute;inset:0;background:repeating-linear-gradient(135deg,rgba(255,255,255,.018) 0 2px,transparent 2px 9px)}
.h1{font-weight:800;line-height:normal;letter-spacing:-1px}
.pill{display:inline-block;border-radius:999px;font-weight:700}
.frame{position:absolute;border-radius:18px;overflow:hidden;box-shadow:0 26px 60px rgba(0,0,0,.45);background:#000}
.sub{position:absolute;left:0;right:0;text-align:center;font-weight:700;color:#fff;
  -webkit-text-stroke:5px #000;paint-order:stroke fill;text-shadow:0 2px 6px rgba(0,0,0,.55)}
""" % (W, H)

SCENE = """<svg width="100%" height="100%" viewBox="0 0 640 360" preserveAspectRatio="xMidYMid slice">
<defs><linearGradient id="sky{n}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3b4a7a"/>
<stop offset=".55" stop-color="#e98a6a"/><stop offset="1" stop-color="#f6c27a"/></linearGradient></defs>
<rect width="640" height="360" fill="url(#sky{n})"/>
<circle cx="452" cy="196" r="54" fill="#ffe2a8" opacity=".95"/>
<path d="M0 238 C90 200 170 214 250 232 C330 250 410 206 500 214 C560 220 610 236 640 240 V360 H0Z" fill="#5a4e7c"/>
<path d="M0 278 C110 246 190 262 300 280 C400 296 500 256 640 270 V360 H0Z" fill="#3a3560"/>
<path d="M0 316 C140 292 260 304 380 318 C480 330 560 312 640 306 V360 H0Z" fill="#231f3f"/>
<g fill="#231f3f" opacity=".75"><path d="M120 120 l10 -6 l10 6 l-10 -3z"/><path d="M150 104 l8 -5 l8 5 l-8 -2z"/></g>
</svg>"""


def page(body: str, fonts_css: str, width: int = W, height: int = H) -> str:
    css = BASE_CSS.replace(f"width:{W}px;height:{H}px", f"width:{width}px;height:{height}px")
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{fonts_css}{css}</style></head><body><div class='grain'></div>{body}</body></html>"


def player_bar(x: int, y: int, w: int, done: float) -> str:
    return f"""<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:34px;display:flex;align-items:center;gap:14px">
      <svg width="22" height="24" viewBox="0 0 22 24"><path d="M2 2 L20 12 L2 22Z" fill="#fff"/></svg>
      <div style="flex:1;height:6px;border-radius:3px;background:rgba(255,255,255,.22);position:relative">
        <div style="position:absolute;left:0;top:0;bottom:0;width:{done * 100:.0f}%;border-radius:3px;background:var(--amber)"></div>
        <div style="position:absolute;left:calc({done * 100:.0f}% - 8px);top:-5px;width:16px;height:16px;border-radius:50%;background:#fff"></div>
      </div></div>"""


# ---------------------------------------------------------------- gig 1 images

def g1_hero(f):
    return page(f"""
    <div style="position:absolute;left:84px;top:172px;width:470px">
      <div class="pill" style="background:var(--amber);color:var(--ink);font-size:30px;padding:6px 22px">SRT</div>
      <div class="h1 fit" style="font-size:92px;margin-top:22px;height:224px;line-height:1.1;overflow:hidden">Hebrew<br>Subtitles</div>
      <div class="fit" style="font-size:36px;color:var(--muted);margin-top:22px;font-weight:500;white-space:nowrap;overflow:hidden">English to Hebrew</div>
    </div>
    <div class="frame" style="left:596px;top:200px;width:600px;height:338px">{SCENE.replace('{n}', '1')}
      <div class="sub fit" dir="rtl" lang="he" style="bottom:26px;font-size:36px;white-space:nowrap;overflow:hidden">שלום, ברוכים הבאים.</div>
    </div>
    {player_bar(600, 558, 592, .38)}""", f)


def g1_punct(f):
    def frame(x, d, ok):
        colour = "var(--green)" if ok else "var(--red)"
        icon = ('<path d="M12 25 L21 34 L38 15" stroke="#fff" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
                if ok else '<path d="M15 15 L35 35 M35 15 L15 35" stroke="#fff" stroke-width="6" stroke-linecap="round"/>')
        label = "After" if ok else "Before"
        return f"""
        <div style="position:absolute;left:{x}px;top:231px;display:flex;align-items:center;gap:14px">
          <svg width="50" height="50" viewBox="0 0 50 50"><circle cx="25" cy="25" r="25" fill="{colour}"/>{icon}</svg>
          <div style="font-size:34px;font-weight:700">{label}</div></div>
        <div class="frame" style="left:{x}px;top:307px;width:540px;height:304px">{SCENE.replace('{n}', label)}
          <div class="sub fit" dir="{d}" lang="he" style="bottom:28px;font-size:42px;white-space:nowrap;overflow:hidden">מה שלומך?</div>
          <div style="position:absolute;inset:0;border:5px solid {colour};border-radius:18px"></div>
        </div>"""
    return page(f"""
    <div class="h1 fit" style="position:absolute;left:84px;top:100px;width:1112px;font-size:64px;white-space:nowrap;overflow:hidden">Correct punctuation</div>
    {frame(84, 'ltr', False)}{frame(656, 'rtl', True)}""", f)


def doc_mock(x, y, rtl, label, ok):
    side = "right" if rtl else "left"
    jc = "flex-end" if rtl else "flex-start"
    bars = ""
    for wdt in (78, 64, 72):
        bars += f"""<div style="display:flex;justify-content:{jc};align-items:center;gap:10px;margin:14px 0;flex-direction:{'row-reverse' if rtl else 'row'}">
          <div style="width:12px;height:12px;border-radius:50%;background:var(--amber);flex:none"></div>
          <div style="height:12px;border-radius:6px;background:var(--bar);width:{wdt}%"></div></div>"""
    cols = "".join(f"<div style='flex:{w};border-{'left' if rtl else 'right'}:2px solid #9aa6bd;padding:8px'><div style='height:10px;border-radius:5px;background:{c};width:{p}%;margin-{side}:0;{'margin-left:auto' if rtl else ''}'></div></div>"
                   for w, c, p in ((3, '#1d2c4f', 70), (2, '#1d2c4f', 60), (2, '#1d2c4f', 55)))
    rows = "".join(f"<div style='display:flex;border-top:2px solid #9aa6bd;flex-direction:{'row-reverse' if rtl else 'row'}'>" + "".join(
        f"<div style='flex:{w};padding:8px'><div style='height:9px;border-radius:5px;background:var(--bar);width:{p}%;{'margin-left:auto' if rtl else ''}'></div></div>"
        for w, p in ((3, 80), (2, 50), (2, 64))) + "</div>" for _ in range(2))
    colour = "var(--green)" if ok else "var(--red)"
    icon = ('<path d="M12 25 L21 34 L38 15" stroke="#fff" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
            if ok else '<path d="M15 15 L35 35 M35 15 L15 35" stroke="#fff" stroke-width="6" stroke-linecap="round"/>')
    return f"""
    <div style="position:absolute;left:{x + 150}px;top:{y - 18}px;width:350px;height:230px;border-radius:12px;background:#e3e8f1;transform:rotate({'5' if rtl else '-5'}deg);box-shadow:0 18px 40px rgba(0,0,0,.35);overflow:hidden">
      <div style="height:46px;background:#2b3d68"></div>
      <div style="display:flex;justify-content:{jc};padding:0 26px"><div style="margin-top:20px;height:14px;border-radius:7px;background:#9aa6bd;width:60%"></div></div></div>
    <div style="position:absolute;left:{x}px;top:{y}px;width:440px;height:390px;border-radius:12px;background:var(--paper);padding:34px 36px;box-shadow:0 22px 50px rgba(0,0,0,.45);color:#1d2c4f">
      <div style="display:flex;justify-content:{jc}"><div style="height:20px;border-radius:10px;background:#1d2c4f;width:58%"></div></div>
      {bars}
      <div style="margin-top:22px;border:2px solid #9aa6bd;border-radius:6px;overflow:hidden">
        <div style="display:flex;background:#eef1f7;flex-direction:{'row-reverse' if rtl else 'row'}">{cols}</div>{rows}</div>
      {''.join(f"<div style='display:flex;justify-content:{jc};margin-top:{18 if i == 0 else 12}px'><div style='height:11px;border-radius:6px;background:var(--bar);width:{wd}%'></div></div>" for i, wd in enumerate((92, 84, 60)))}
    </div>
    <div style="position:absolute;left:{x}px;top:{y - 70}px;display:flex;align-items:center;gap:14px">
      <svg width="46" height="46" viewBox="0 0 50 50"><circle cx="25" cy="25" r="25" fill="{colour}"/>{icon}</svg>
      <div style="font-size:32px;font-weight:700">{label}</div></div>"""


def g1_office(f):
    arrow = """<svg style="position:absolute;left:584px;top:410px" width="112" height="60" viewBox="0 0 112 60">
      <path d="M6 30 H92" stroke="#f2a541" stroke-width="10" stroke-linecap="round"/><path d="M78 10 L102 30 L78 50" stroke="#f2a541" stroke-width="10" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    return page(f"""
    <div class="h1 fit" style="position:absolute;left:84px;top:52px;width:1112px;font-size:60px;white-space:nowrap;overflow:hidden">Word and PowerPoint RTL fix</div>
    {doc_mock(100, 262, False, 'Before', False)}{arrow}{doc_mock(740, 262, True, 'After', True)}""", f)


# ---------------------------------------------------------------- gig 2 images

def g2_hero(f):
    return page(f"""
    <div style="position:absolute;left:84px;top:132px;width:560px">
      <div class="h1 fit" style="font-size:96px;height:236px;line-height:1.1;overflow:hidden">English<br>to Hebrew</div>
      <div class="fit" style="font-size:36px;color:var(--muted);margin-top:26px;font-weight:500;white-space:nowrap;overflow:hidden">Documents, apps, websites</div>
    </div>
    <div style="position:absolute;left:700px;top:178px;width:330px;height:150px;border-radius:28px 28px 28px 6px;background:#fff;color:#14203a;display:flex;align-items:center;justify-content:center;box-shadow:0 22px 50px rgba(0,0,0,.4)">
      <div class="fit" style="font-size:66px;font-weight:700;white-space:nowrap;overflow:hidden">Hello</div></div>
    <svg style="position:absolute;left:1004px;top:338px" width="70" height="90" viewBox="0 0 70 90"><path d="M14 6 C58 18 62 52 40 80" stroke="#f2a541" stroke-width="8" fill="none" stroke-linecap="round"/>
      <path d="M26 66 L40 82 L56 70" stroke="#f2a541" stroke-width="8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>
    <div style="position:absolute;left:820px;top:440px;width:330px;height:150px;border-radius:28px 28px 6px 28px;background:var(--amber);color:#14203a;display:flex;align-items:center;justify-content:center;box-shadow:0 22px 50px rgba(0,0,0,.4)">
      <div class="fit" dir="rtl" lang="he" style="font-size:72px;font-weight:800;white-space:nowrap;overflow:hidden">שלום</div></div>""", f)


def g2_placeholders(f):
    def card(x, y, text_html, d, dot):
        return f"""
        <div style="position:absolute;left:{x}px;top:{y}px;width:760px;height:150px;border-radius:16px;background:#0b1222;border:2px solid #2b3b62;box-shadow:0 22px 50px rgba(0,0,0,.4)">
          <div style="height:34px;display:flex;gap:9px;align-items:center;padding:0 18px;border-bottom:2px solid #1f2b48">
            <span style="width:12px;height:12px;border-radius:50%;background:{dot}"></span><span style="width:12px;height:12px;border-radius:50%;background:#46557a"></span><span style="width:12px;height:12px;border-radius:50%;background:#46557a"></span></div>
          <div class="fit" dir="{d}" style="padding:22px 34px;font-size:44px;font-weight:500;white-space:nowrap;overflow:hidden;height:112px">{text_html}</div>
        </div>"""
    chip = "<span dir='ltr' style='background:rgba(242,165,65,.18);color:var(--amber);border:2px solid var(--amber);border-radius:10px;padding:0 10px;font-family:monospace;font-size:38px'>{{name}}</span>"
    tick = """<svg width="64" height="64" viewBox="0 0 50 50"><circle cx="25" cy="25" r="25" fill="#35b07a"/>
      <path d="M12 25 L21 34 L38 15" stroke="#fff" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    return page(f"""
    <div class="h1 fit" style="position:absolute;left:84px;top:100px;width:1112px;font-size:64px;white-space:nowrap;overflow:hidden">Placeholders stay intact</div>
    {card(84, 262, 'Welcome back, ' + chip, 'ltr', '#e2584a')}
    {card(436, 494, '<span lang="he">ברוכים השבים, </span>' + chip, 'rtl', '#35b07a')}
    <div style="position:absolute;left:300px;top:440px">{tick}</div>""", f)


def g2_steps(f):
    icons = [
        """<path d="M50 14 L58 42 L86 50 L58 58 L50 86 L42 58 L14 50 L42 42Z" fill="#14203a"/><circle cx="80" cy="22" r="7" fill="#14203a"/>""",
        """<circle cx="50" cy="34" r="16" fill="#14203a"/><path d="M20 84 C22 62 36 54 50 54 C64 54 78 62 80 84Z" fill="#14203a"/>""",
        """<rect x="22" y="14" width="56" height="72" rx="8" fill="none" stroke="#14203a" stroke-width="7"/>
           <path d="M33 38 L40 45 L52 32 M33 62 L40 69 L52 56" stroke="#14203a" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
           <path d="M58 41 H68 M58 65 H68" stroke="#14203a" stroke-width="6" stroke-linecap="round"/>""",
    ]
    labels = ["AI draft", "Native Hebrew review", "Placeholder and layout check"]
    out = ""
    for i, (ic, lab) in enumerate(zip(icons, labels)):
        x = 84 + i * 392
        out += f"""
        <div style="position:absolute;left:{x}px;top:190px;width:330px;height:400px;border-radius:24px;background:rgba(255,255,255,.06);border:2px solid #2d3e66;display:flex;flex-direction:column;align-items:center;padding-top:56px">
          <div style="width:150px;height:150px;border-radius:50%;background:var(--amber);display:flex;align-items:center;justify-content:center">
            <svg width="100" height="100" viewBox="0 0 100 100">{ic}</svg></div>
          <div class="fit" style="margin-top:40px;width:280px;height:120px;font-size:38px;font-weight:700;text-align:center;line-height:1.18;overflow:hidden">{lab}</div>
        </div>"""
        if i < 2:
            out += f"""<svg style="position:absolute;left:{x + 338}px;top:360px" width="50" height="60" viewBox="0 0 50 60">
              <path d="M10 8 L36 30 L10 52" stroke="#f2a541" stroke-width="9" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    return page(out, f)


def end_card(f, line1, line2):
    return page(f"""<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px">
      <div class="h1 fit" style="font-size:68px;white-space:nowrap;overflow:hidden;max-width:1150px">{html.escape(line1)}</div>
      <div class="fit" style="font-size:34px;color:var(--muted);white-space:nowrap;overflow:hidden;max-width:1150px">{html.escape(line2)}</div></div>""",
                f, 1280, 720)


IMAGES = {"gig-1-hebrew-subtitles-rtl": [g1_hero, g1_punct, g1_office],
          "gig-2-english-hebrew-translation": [g2_hero, g2_placeholders, g2_steps]}
END = {"gig-1-hebrew-subtitles-rtl": ("Hebrew subtitles and RTL fixes", fiverr.AI_LINE),
       "gig-2-english-hebrew-translation": ("English to Hebrew translation", fiverr.AI_LINE)}


# ---------------------------------------------------------------- text page

def gig_markdown(g: dict) -> str:
    L = [f"# {g['slug']}", "",
         "Copy each field into Fiverr's Create a Gig form (desktop browser). English only: Fiverr requires the gig in English.", "",
         f"## Title ({len(g['title'])} characters, limit {fiverr.TITLE_MAX}; first {fiverr.TITLE_CARD} show on the card)", "",
         "Fiverr types the words 'I will' for you; paste the rest:", "", "```", g["title"][len("I will "):], "```", "",
         "## Category (UNVERIFIED: the category tree was not readable on an official page)", "", g["category"], "",
         "Service type: " + g["service_type"], "",
         f"## Search tags ({len(g['tags'])} of {fiverr.TAGS_MAX})", ""]
    L += [f"- {t}" for t in g["tags"]]
    L += ["", "## Packages (prices in USD)", "", "| | Basic | Standard | Premium |", "|---|---|---|---|"]
    pk = g["packages"]
    L.append("| Name | " + " | ".join(p["name"] for p in pk) + " |")
    L.append("| Description | " + " | ".join(p["description"] for p in pk) + " |")
    L.append("| Delivery days | " + " | ".join(str(p["days"]) for p in pk) + " |")
    L.append("| Revisions | " + " | ".join(str(p["revisions"]) for p in pk) + " |")
    L.append("| Price | " + " | ".join(f"${p['price']}" for p in pk) + " |")
    if g.get("extras"):
        L += ["", "Extras (optional, Pricing tab):", ""]
        L += [f"- {e['name']}: ${e['price']}, +{e['days']} day" for e in g["extras"]]
    L += ["", "Delivery days leave time for the native-speaker check of every line.", "",
          f"## Description ({len(g['description'])} characters, limit {fiverr.DESCRIPTION_MAX})", "", "```", g["description"], "```", "",
          f"## FAQ ({len(g['faq'])} of {fiverr.FAQ_MAX})", ""]
    for q in g["faq"]:
        L += [f"**Q:** {q['q']}", "", f"**A:** {q['a']}", ""]
    L += ["## Requirements (questions the buyer answers when ordering)", ""]
    for i, r in enumerate(g["requirements"], 1):
        L.append(f"{i}. {r['question']} ({r['type']}{', required' if r['required'] else ', optional'})")
    L += ["", "## Gallery", "", "Upload in this order (each 1280x769 PNG, at most 10 words of text, no metadata):", ""]
    L += [f"{i}. images/{im['file']}" for i, im in enumerate(g["images"], 1)]
    L += ["", f"Video (only if the category asks for one, or if you want one): video/{g['slug']}-gallery.mp4 "
          "(1280x720, silent, about 25 seconds).", ""]
    return "\n".join(L)


PROFILE = """# Seller profile text (English)

Fiverr asks for a truthful title without words like "expert" or "best", a real photo of you,
and your real name in English as the display name. Fill the languages honestly: Hebrew
(native) and your own English level.

## Title (tagline)

```
Hebrew subtitles, English to Hebrew translation, RTL fixes
```

## About

```
I am a native Hebrew speaker. I make Hebrew subtitles (SRT), translate English to Hebrew, localize app and website string files, and fix right-to-left layout in Word and PowerPoint files. My work is AI-assisted, and every line is checked by a native Hebrew speaker before delivery. Scripts check subtitle timing, line length, app placeholders and document layout. I do not take school assignments or certified, legal or medical translation.
```

## Skills to add

Hebrew, Translation, Subtitling, Localization, Microsoft Word, Microsoft PowerPoint
"""


def make_video(slug: str, images: list[str], end_png: str, out_mp4: str, work: str) -> None:
    """Silent slideshow: each still 7 s, 1 s cross-fades, 1280x720, H.264 + AAC."""
    inputs, filters = [], []
    stills = images + [end_png]
    for i, p in enumerate(stills):
        inputs += ["-loop", "1", "-t", "7", "-i", p]
        filters.append(f"[{i}:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x14203a,"
                       f"setsar=1,fps=30,format=yuv420p[v{i}]")
    chain, last, t = [], "v0", 0
    for i in range(1, len(stills)):
        t += 6
        chain.append(f"[{last}][v{i}]xfade=transition=fade:duration=1:offset={t}[x{i}]")
        last = f"x{i}"
    total = 7 * len(stills) - (len(stills) - 1)
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-f", "lavfi", "-t", str(total), "-i",
         "anullsrc=channel_layout=stereo:sample_rate=48000", "-filter_complex", ";".join(filters + chain),
         "-map", f"[{last}]", "-map", f"{len(stills)}:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", out_mp4])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--fonts", required=True)
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    out = os.path.join(check_out_dir(a.out), "gigs")
    work = os.path.join(os.path.abspath(a.work), "gig-html")
    os.makedirs(work, exist_ok=True)
    fonts_css = font_face_css(a.fonts)
    from PIL import Image

    report = {}
    for name in GIGS:
        with open(os.path.join(ROOT, "samples", "gigs", name), encoding="utf-8") as fh:
            g = json.load(fh)
        problems = fiverr.check_gig(g, RANGES)
        if problems:
            raise SystemExit(f"{name}: " + "; ".join(problems))
        gdir = os.path.join(out, g["slug"])
        idir = os.path.join(gdir, "images")
        os.makedirs(idir, exist_ok=True)
        jobs = []
        for fn, im in zip(IMAGES[g["slug"]], g["images"]):
            hp = os.path.join(work, im["file"].replace(".png", ".html"))
            with open(hp, "w", encoding="utf-8") as fh:
                fh.write(fn(fonts_css))
            jobs.append({"html": hp, "out": os.path.join(idir, im["file"]), "width": W, "height": H})
        end_html = os.path.join(work, g["slug"] + "-end.html")
        with open(end_html, "w", encoding="utf-8") as fh:
            fh.write(end_card(fonts_css, *END[g["slug"]]))
        end_png = os.path.join(work, g["slug"] + "-end.png")
        jobs.append({"html": end_html, "out": end_png, "width": 1280, "height": 720})
        results = render_html(jobs)
        images = []
        for r in results[:-1]:
            words = fiverr.count_words(r["text"])
            if words > fiverr.IMAGE_WORDS_MAX:
                raise SystemExit(f"{r['out']}: {words} words visible (max {fiverr.IMAGE_WORDS_MAX}): {r['text']!r}")
            if not any(f.startswith("Heebo") for f in r["fonts"]):
                raise SystemExit(f"{r['out']}: Heebo did not load")
            strip_png_metadata(r["out"])
            with Image.open(r["out"]) as im:
                if im.size != (W, H):
                    raise SystemExit(f"{r['out']} is {im.size}, expected {(W, H)}")
                info = sorted(k for k in im.info if k not in ("dpi",))
            images.append({"file": os.path.basename(r["out"]), "size": [W, H], "visible_words": words,
                           "visible_text": " ".join(r["text"].split()), "metadata_keys": info,
                           "bytes": os.path.getsize(r["out"])})
        with open(os.path.join(gdir, "gig.md"), "w", encoding="utf-8") as fh:
            fh.write(gig_markdown(g))
        shutil.copy(os.path.join(ROOT, "samples", "gigs", name), os.path.join(gdir, "gig.json"))
        if not a.no_video:
            vdir = os.path.join(gdir, "video")
            os.makedirs(vdir, exist_ok=True)
            make_video(g["slug"], [r["out"] for r in results[:-1]], end_png,
                       os.path.join(vdir, g["slug"] + "-gallery.mp4"), work)
        report[g["slug"]] = {"title_chars": len(g["title"]), "description_chars": len(g["description"]),
                             "prices": [p["price"] for p in g["packages"]], "images": images}
    with open(os.path.join(out, "profile-en.md"), "w", encoding="utf-8") as fh:
        fh.write(PROFILE)
    with open(os.path.join(out, "check-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
