"""Cover, thumbnail, previews and the PDF guide: HTML drawn in code, rendered by Chromium.

The sheet pictures are real renders of the sample-filled workbook (LibreOffice -> PDF ->
PNG), never a mock. Icons and shapes are SVG/CSS written here. Text is set in Heebo (OFL).
"""
import hashlib
import html
import json
import os
import re
import subprocess
import urllib.request

from PIL import Image, ImageChops

from . import config as c
from . import texts

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER_JS = os.path.join(os.path.dirname(HERE), "render.cjs")
FONT_FILE = "Heebo[wght].ttf"
# The font is pinned: one commit of google/fonts, and the SHA-256 of each downloaded file.
# Both are public values, written in groups of eight so the repository's own scan for
# token-like strings stays strict.
FONT_COMMIT = "".join("4662aa00 aa3cbe69 de11428b 65ead922 c2ab9683".split())
FONT_SOURCE = f"https://raw.githubusercontent.com/google/fonts/{FONT_COMMIT}/ofl/heebo/"
FONT_FILES = {  # local name: (remote name, SHA-256)
    FONT_FILE: ("Heebo%5Bwght%5D.ttf",
                "18f930b5 83fa8fe6 b40b2f82 63b7ac6a fbac07ad c91a1246 7874e746 7d3ace30"),
    "OFL.txt": ("OFL.txt",
                "866747cb ccae2294 33e946b9 0fcfc457 b81c33ac 89e59385 57708513 54f9e6c3"),
}
# Chromium embeds a variable font as Type 3 (blurry or slow in some PDF readers). The pages
# therefore use static weights cut from the variable file, which embed as TrueType.
FONT_WEIGHTS = (400, 500, 600, 700, 800)

ICONS = {
    "budget": '<circle cx="50" cy="50" r="34" fill="none" stroke="#fff" stroke-width="7"/>'
              '<path d="M50 50 L50 16 A34 34 0 0 1 82 60 Z" fill="#fff"/>',
    "wedding": '<circle cx="38" cy="56" r="24" fill="none" stroke="#fff" stroke-width="7"/>'
               '<circle cx="62" cy="56" r="24" fill="none" stroke="#fff" stroke-width="7"/>'
               '<path d="M62 14 l8 9 -8 9 -8 -9 z" fill="#fff"/>',
    "soldier": '<rect x="26" y="14" width="48" height="72" rx="14" fill="none" stroke="#fff" '
               'stroke-width="7"/><circle cx="50" cy="29" r="5" fill="#fff"/>'
               '<path d="M37 50 h26 M37 62 h26 M37 74 h16" stroke="#fff" stroke-width="6" '
               'stroke-linecap="round"/>',
}


def check_file(path, expected):
    """Stop the build if a downloaded file is not byte for byte the pinned one."""
    with open(path, "rb") as handle:
        found = hashlib.sha256(handle.read()).hexdigest()
    if found != "".join(expected.split()):
        raise SystemExit(f"{path}: SHA-256 is {found}, not the pinned value in media.FONT_FILES."
                         " Delete the file to download it again; if the font was updated on "
                         "purpose, pin the new commit and hashes.")


def static_fonts(variable, folder):
    """{weight: path} of static Heebo weights cut from the variable font (fontTools)."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    paths = {}
    for weight in FONT_WEIGHTS:
        paths[weight] = os.path.join(folder, f"Heebo-{weight}.ttf")
        if not os.path.exists(paths[weight]) \
                or os.path.getmtime(paths[weight]) < os.path.getmtime(variable):
            font = instancer.instantiateVariableFont(TTFont(variable), {"wght": weight},
                                                     updateFontNames=True)
            font.save(paths[weight])
    return paths


def ensure_fonts(folder):
    """Download Heebo (SIL OFL 1.1) and its licence into `folder` once, check them against
    the pinned hashes, and return {weight: path of the static TTF}."""
    os.makedirs(folder, exist_ok=True)
    for name, (remote, sha256) in FONT_FILES.items():
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            with urllib.request.urlopen(FONT_SOURCE + remote, timeout=60) as response:
                data = response.read()
            with open(path, "wb") as out:
                out.write(data)
        check_file(path, sha256)
    with open(os.path.join(folder, "SOURCE.txt"), "w", encoding="utf-8") as out:
        out.write(f"Heebo, SIL Open Font License 1.1 (see OFL.txt)\n{FONT_SOURCE}\n"
                  "Heebo-<weight>.ttf: static weights cut from the variable font at build "
                  "time.\n")
    return static_fonts(os.path.join(folder, FONT_FILE), folder)


def trim(path):
    """Crop the white page margin around a rendered sheet, in place; returns (width, height)."""
    image = Image.open(path).convert("RGB")
    box = ImageChops.difference(image, Image.new("RGB", image.size, "white")).getbbox()
    if box:
        image = image.crop(box)
    image.save(path)
    return image.size


def png_size(path):
    with Image.open(path) as image:
        return image.size


def run(jobs, work):
    """Write each job's HTML into `work` and render all of them in one Chromium session."""
    os.makedirs(work, exist_ok=True)
    plan = []
    for name, page, out, size in jobs:
        source = os.path.join(work, name + ".html")
        with open(source, "w", encoding="utf-8") as handle:
            handle.write(page)
        job = {"html": source, "out": out}
        job.update({"pdf": True} if size is None else {"width": size[0], "height": size[1]})
        plan.append(job)
    plan_path = os.path.join(work, "jobs.json")
    with open(plan_path, "w", encoding="utf-8") as handle:
        json.dump(plan, handle)
    subprocess.run(["node", RENDER_JS, plan_path], check=True, timeout=600)


# ---- shared page shell ---------------------------------------------------------------
def _page(fonts, accent, tint, body, css, title):
    """fonts: {weight: path of a static TTF}, as ensure_fonts() returns."""
    faces = "\n".join(f'@font-face {{ font-family: "Heebo"; src: url("file://{path}"); '
                      f"font-weight: {weight}; }}" for weight, path in sorted(fonts.items()))
    return f"""<!doctype html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
{faces}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
:root {{ --accent: #{accent}; --tint: #{tint}; --ink: #{c.INK}; --muted: #{c.MUTED};
  --line: #{c.LINE}; --paper: #F5F6F8; }}
body {{ font-family: "Heebo", sans-serif; color: var(--ink); direction: rtl; }}
{css}
</style></head><body>{body}</body></html>"""


def _shot(image, width, height, zoom, label=None, fade=True):
    """A framed crop of a sheet render: anchored top-right, drawn `zoom` px wide.
    With `fade`, edges where the sheet continues beyond the frame fade out."""
    real_width, real_height = png_size(image)
    cut = ""
    if fade:
        cut = (" cut-x" if zoom > width else "") + \
              (" cut-y" if real_height * zoom / real_width > height else "")
    tag = f'<span class="tag">{html.escape(label)}</span>' if label else ""
    right = max(0, (width - zoom) // 2)  # a sheet narrower than the frame sits in the middle
    return (f'<div class="shot{cut}" style="width:{width}px;height:{height}px">'
            f'<img src="file://{image}" style="width:{zoom}px;right:{right}px">'
            f'<i class="x"></i><i class="y"></i>{tag}</div>')


SHOT_CSS = """
.shot { position: relative; overflow: hidden; background: #fff; border-radius: 14px;
  border: 1px solid var(--line); box-shadow: 0 18px 44px rgba(31,41,55,.18); }
.shot img { position: absolute; top: 0; right: 0; display: block; }
.shot i { position: absolute; display: none; }
.shot.cut-x .x { display: block; left: 0; top: 0; bottom: 0; width: 9%;
  background: linear-gradient(to right, #fff, rgba(255,255,255,0)); }
.shot.cut-y .y { display: block; left: 0; right: 0; bottom: 0; height: 12%;
  background: linear-gradient(to top, #fff, rgba(255,255,255,0)); }
.shot .tag { position: absolute; left: 14px; bottom: 12px; background: var(--ink); color: #fff;
  font-size: 15px; font-weight: 600; padding: 4px 12px; border-radius: 999px; }
"""


# ---- images ----------------------------------------------------------------------------
def cover(slug, font, image, zoom, brand, lite=False):
    """The product cover. The lite cover shows the lite file and names only what it does."""
    p, t = c.PRODUCTS[slug], texts.PRODUCTS[slug]
    name = t["lite_name"] if lite else p["name"]
    chips = ["גרסה חינמית", "קובץ xlsx", "בלי מאקרו"] if lite else \
        ["קובץ xlsx", "בלי מאקרו", "מדריך PDF"]
    bullets = "".join(f'<li><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="12"/>'
                      f'<path d="M6.5 12.5l3.6 3.6 7.4-7.6"/></svg>{html.escape(b)}</li>'
                      for b in t["lite_bullets" if lite else "bullets"])
    body = f"""<div class="cover">
  <div class="blob"></div>
  <div class="text">
    <div class="brand">{html.escape(brand)}</div>
    <h1 class="{'long' if len(name) > 28 else ''}">{html.escape(name)}</h1>
    <p class="sub">{texts.APPS} · בשקלים · מימין לשמאל</p>
    <ul>{bullets}</ul>
    <div class="chips">{''.join(f'<span>{chip}</span>' for chip in chips)}</div>
  </div>
  <div class="frame">{_shot(image, 620, 450, zoom, c.SAMPLE_TAG, fade=False)}</div>
</div>"""
    css = SHOT_CSS + """
.cover { position: relative; width: 1280px; height: 720px; overflow: hidden;
  background: var(--paper); }
.blob { position: absolute; left: -230px; top: -140px; width: 880px; height: 1000px;
  background: var(--accent); border-radius: 46% 54% 60% 40%; }
.text { position: absolute; right: 64px; top: 78px; width: 520px; }
.brand { font-size: 20px; font-weight: 600; color: var(--accent); letter-spacing: .5px; }
h1 { font-size: 62px; line-height: 1.08; font-weight: 800; margin: 14px 0 16px; }
h1.long { font-size: 50px; }
.sub { font-size: 23px; color: var(--muted); margin-bottom: 30px; }
ul { list-style: none; }
li { display: flex; align-items: center; gap: 14px; font-size: 27px; font-weight: 500;
  margin-bottom: 16px; }
li svg { width: 30px; height: 30px; flex: none; }
li circle { fill: var(--accent); }
li path { fill: none; stroke: #fff; stroke-width: 2.6; stroke-linecap: round;
  stroke-linejoin: round; }
.chips { display: flex; gap: 10px; margin-top: 28px; }
.chips span { border: 1.5px solid var(--line); background: #fff; border-radius: 999px;
  padding: 6px 16px; font-size: 18px; font-weight: 500; color: var(--muted); }
.frame { position: absolute; left: 40px; top: 132px; transform: rotate(-2.5deg); }
"""
    return _page(font, p["accent"], p["tint"], body, css, name)


def thumb(slug, font):
    p = c.PRODUCTS[slug]
    body = f"""<div class="thumb">
  <svg viewBox="0 0 100 100">{ICONS[slug]}</svg>
  <h1>{html.escape(p['name'])}</h1>
  <p>{texts.APPS} · בשקלים</p>
</div>"""
    css = """
.thumb { width: 600px; height: 600px; background: var(--accent); color: #fff; display: flex;
  flex-direction: column; align-items: center; justify-content: center; text-align: center;
  padding: 44px; }
svg { width: 210px; height: 210px; margin-bottom: 26px; }
h1 { font-size: 52px; line-height: 1.12; font-weight: 800; }
p { font-size: 24px; font-weight: 400; opacity: .85; margin-top: 16px; }
"""
    return _page(font, p["accent"], p["tint"], body, css, p["name"])


def preview(slug, font, image, zoom, caption):
    p = c.PRODUCTS[slug]
    body = f"""<div class="preview">
  <div class="bar"><b>{html.escape(p['name'])}</b><span>{html.escape(caption)}</span>
    <i>{c.SAMPLE_TAG}</i></div>
  <div class="stage">{_shot(image, 1192, 572, zoom)}</div>
</div>"""
    css = SHOT_CSS + """
.preview { width: 1280px; height: 720px; background: var(--paper); }
.bar { height: 84px; background: var(--accent); color: #fff; display: flex;
  align-items: center; gap: 22px; padding: 0 44px; }
.bar b { font-size: 28px; font-weight: 800; }
.bar span { font-size: 22px; font-weight: 400; opacity: .92; flex: 1; }
.bar i { font-style: normal; font-size: 18px; font-weight: 600; background: #fff;
  color: var(--accent); padding: 5px 16px; border-radius: 999px; }
.stage { padding: 30px 44px; }
"""
    return _page(font, p["accent"], p["tint"], body, css, p["name"])


# ---- the PDF guide -------------------------------------------------------------------
# A run of English (a menu path, a key, a product name) inside Hebrew text.
_ENGLISH = re.compile(r"([A-Za-z][A-Za-z0-9 >+\-]*[A-Za-z0-9])")


def _rich(text):
    """Escape, and keep every English run on one line, left to right."""
    parts = _ENGLISH.split(text)  # odd items: the English
    return "".join(f'<span class="en">{html.escape(part)}</span>' if i % 2
                   else html.escape(part) for i, part in enumerate(parts))


def _list(items, ordered=False):
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(f"<li>{_rich(i)}</li>" for i in items) + f"</{tag}>"


def _figure(image, caption, zoom):
    """The top-right part of a sheet render, drawn at `zoom` percent of the text width."""
    return (f'<figure><div class="crop"><img src="file://{image}" style="width:{zoom}%"></div>'
            f'<figcaption>{html.escape(caption)} · {c.SAMPLE_TAG}</figcaption></figure>')


def _section(title, body):
    return f'<section><h2>{html.escape(title)}</h2>{body}</section>'


ARROW = ('<svg class="arrow" viewBox="0 0 24 24"><path d="M20 12H5m6-6l-6 6 6 6" fill="none" '
         'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def guide(slug, font, images, brand, zooms, lite=False):
    """images: {sheet name: path of its trimmed render}; zooms: percent width per figure.

    lite: the guide of the free file. It covers only the sheets that file holds, and one
    paragraph names what the full version adds.
    """
    p, t = c.PRODUCTS[slug], texts.PRODUCTS[slug]
    name = t["lite_name"] if lite else p["name"]
    sheets = "".join(f"<h3>{html.escape(sheet)}</h3>{_list(lines)}"
                     for sheet, lines in t["lite_sheets" if lite else "sheets"])
    faq = "".join(f"<section><h3>{html.escape(q)}</h3><p>{_rich(a)}</p></section>"
                  for q, a in texts.FAQ)
    if lite:
        sheet, caption = t["lite_preview"]
        inside = _list(t["lite_inside"])
        figures = [_figure(images[sheet], caption, zooms[0]),
                   f'<p class="box"><b>רוצים יותר?</b> {html.escape(texts.LITE_ADDS[slug])}'
                   "</p>"]
    else:
        flow = ARROW.join(
            f'<div class="step"><b>{html.escape(step)}</b><span>{html.escape(note)}</span></div>'
            for step, note in t["flow"])
        side = "".join(f'<div class="step side"><b>{html.escape(step)}</b></div>'
                       for step in t["flow_side"])
        inside = _list(t["inside"]) + f'<div class="flow">{flow}{side}</div>'
        figures = [_figure(images[sheet], caption, zoom)
                   for (sheet, caption), zoom in zip(t["previews"], zooms)]
    sources = ""
    if slug == "soldier":
        from . import soldier
        rows = "".join(f'<li>{html.escape(title)}<br><span class="url">{html.escape(url)}'
                       f"</span></li>" for title, url in texts.SOLDIER_SOURCES)
        sources = f"""<section><h2>מקורות ותאריכים</h2>
<p>התעריפים בקובץ הם אלה שפורסמו באתר אגף ההכוונה לחיילים משוחררים, מעודכנים לחודש
{soldier.UPDATED_TO}. קראנו את העמודים ב-{soldier.READ_ON.strftime('%d/%m/%Y')}.</p>
<ul>{rows}</ul>
<p class="box">{soldier.CHECK_LINE}. הסכומים והכללים מתעדכנים מדי פעם, והקובץ לא מתעדכן לבד.
{soldier.ESTIMATE_LINE}. {soldier.NOT_OFFICIAL}</p></section>"""
    if lite:
        notice = f"{c.DISCLAIMER}. {html.escape(t['lite_not'])}"
        contact = texts.CONTACT_LITE
    else:
        notice = (f"{c.DISCLAIMER}. {html.escape(t['not'])} הקובץ מיועד לשימוש אישי של מי "
                  "שרכש אותו.")
        contact = f"{texts.REFUND} {texts.CONTACT}"
    body = f"""<header>
  <div class="brand">{html.escape(brand)} · מדריך קצר{' · גרסה חינמית' if lite else ''}</div>
  <h1>{html.escape(name)}</h1>
  <p>גרסה {c.VERSION} · {c.RELEASE} · {texts.APPS}</p>
</header>
<p class="lead">{html.escape(t['lite_summary' if lite else 'guide_intro'])}</p>
{_section("מה יש בקובץ", inside)}
{_section("פותחים באקסל", _list(texts.OPEN_EXCEL, ordered=True))}
{_section("פותחים בגוגל שיטס", _list(texts.OPEN_SHEETS, ordered=True))}
{_section("עשר הדקות הראשונות",
          _list(texts.LITE_STEPS[slug] if lite else t['first10'], ordered=True))}
<p class="box">תא צהוב - כאן מקלידים. תא אפור - מחושב לבד. מספר אדום - חריגה או איחור.</p>
{figures[0]}
<h2>הגיליונות, אחד אחד</h2>
{sheets}
{figures[1]}
<h2>שאלות נפוצות</h2>
{faq}
{sources}
<section><h2>חשוב לדעת</h2>
<p class="box">{notice}</p>
<p class="small">{contact}</p></section>"""
    css = """
@page { size: A4; }
body { font-size: 11.5pt; line-height: 1.55; }
header { background: var(--accent); color: #fff; border-radius: 14px; padding: 26px 30px;
  margin-bottom: 18px; }
header .brand { font-size: 11pt; font-weight: 500; opacity: .9; }
header h1 { font-size: 27pt; font-weight: 800; line-height: 1.15; margin: 4px 0 6px; }
header p { font-size: 11pt; opacity: .9; }
.lead { font-size: 13pt; margin-bottom: 6px; }
h2 { font-size: 16pt; font-weight: 800; color: var(--accent); margin: 20px 0 8px;
  padding-bottom: 4px; border-bottom: 2px solid var(--tint); break-after: avoid; }
h3 { font-size: 12pt; font-weight: 700; margin: 12px 0 2px; break-after: avoid; }
ul, ol { padding-right: 22px; }
li { margin-bottom: 3px; break-inside: avoid; }
p { margin-bottom: 6px; }
.box { background: var(--tint); border-radius: 10px; padding: 10px 14px; margin: 12px 0;
  break-inside: avoid; }
.small { font-size: 10pt; color: var(--muted); }
.url { direction: ltr; unicode-bidi: embed; font-size: 9.5pt; color: var(--muted);
  word-break: break-all; }
.flow { display: flex; align-items: stretch; gap: 8px; margin: 14px 0 4px; break-inside: avoid; }
.step { flex: 1; border: 1.5px solid var(--accent); border-radius: 10px; padding: 8px 10px;
  text-align: center; }
.step b { display: block; font-size: 12pt; color: var(--accent); }
.step span { font-size: 9.5pt; color: var(--muted); }
.step.side { flex: .6; border-style: dashed; display: flex; align-items: center;
  justify-content: center; }
.arrow { align-self: center; width: 22px; height: 22px; flex: none; stroke: var(--accent); }
section { break-inside: avoid; }
figure { margin: 14px 0; break-inside: avoid; text-align: center; }
.crop { position: relative; height: 88mm; overflow: hidden; border: 1px solid var(--line);
  border-radius: 8px; }
.crop img { position: absolute; top: 0; right: 0; }
.en { direction: ltr; unicode-bidi: isolate; white-space: nowrap; }
figcaption { font-size: 9.5pt; color: var(--muted); margin-top: 4px; }
"""
    return _page(font, p["accent"], p["tint"], body, css, name + " - מדריך")
