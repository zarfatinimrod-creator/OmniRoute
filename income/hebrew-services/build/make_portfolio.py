"""Build the three portfolio samples into OUT/portfolio/.

  python3 build/make_portfolio.py --out OUT --work WORK --fonts FONTS [--only srt|strings|office]

OUT    finished files (must be outside the repository)
WORK   cache for downloads and intermediate files (the NASA video is fetched once)
FONTS  folder with Heebo-400/500/700/800.ttf (SIL OFL 1.1)

(a) srt      English-to-Hebrew SRT for an excerpt of a NASA video (US-government work),
             with 3 preview frames that have the Hebrew burned in, a before/after frame
             for the punctuation fix and a short MP4 preview.
(b) strings  a fictional demo app ("Little Habits"): JSON, Android and iOS string files,
             before and after, the translation sheet, the placeholder check, a QA demo
             where broken placeholders are caught, and a two-phone preview image.
(c) office   a Word file and a PowerPoint file made here with broken right-to-left
             layout, repaired by hebsvc.office_rtl, with before/after previews.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request

import common  # noqa: F401  (puts the package on sys.path)
from common import ROOT, check_out_dir, font_face_css, office_to_pngs, render_html, run, strip_png_metadata

from hebsvc import bidi, office_rtl, sheet, srt, strings

SAMPLES = os.path.join(ROOT, "samples")

# ------------------------------------------------------------------ (a) subtitles

NASA_ID = "jsc2022m000294_TheJourneyofArtemisI"
NASA_BASE = f"https://images-assets.nasa.gov/video/{NASA_ID}/"
NASA_PAGE = f"https://images.nasa.gov/details/{NASA_ID}"
EXCERPT_START_MS, EXCERPT_END_MS = 34_000, 107_073   # 0:34.000 - 1:47.073 of the original
VIDEO_START_S, VIDEO_END_S = 34.0, 108.0
FRAMES = [(26.4, "frame-1-question.png"), (38.0, "frame-2-units.png"), (59.8, "frame-3-countdown.png")]
# Cues that NASA's own on-screen text (the date/place caption at 0:00-0:03) would collide with:
# in the burned-in preview only they move to the top of the frame ({\an8}, read by libass).
# excerpt-he.srt itself stays plain.
TOP_CUES = {1}


def fetch(url: str, dest: str) -> str:
    if not os.path.exists(dest):
        tmp = dest + ".part"
        req = urllib.request.Request(url, headers={"User-Agent": "hebsvc-build/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(tmp, dest)
    return dest


def burn_style(fonts_dir: str) -> list[str]:
    style = ("FontName=Heebo,Fontsize=21,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             "BorderStyle=1,Outline=1.6,Shadow=0.6,MarginV=26")
    return [style, os.path.abspath(fonts_dir)]


def subtitles_filter(srt_path: str, fonts_dir: str) -> str:
    style, fdir = burn_style(fonts_dir)
    esc = lambda p: p.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")  # noqa: E731
    return f"subtitles=filename='{esc(srt_path)}':fontsdir='{esc(fdir)}':force_style='{style}'"


def build_srt(out: str, work: str, fonts_dir: str) -> dict:
    dst = os.path.join(out, "portfolio", "1-subtitles-srt")
    os.makedirs(dst, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    src_srt = fetch(NASA_BASE + urllib.parse.quote(f"{NASA_ID}.srt"), os.path.join(work, "nasa-artemis1-en.srt"))
    src_mp4 = fetch(NASA_BASE + urllib.parse.quote(f"{NASA_ID}~medium.mp4"), os.path.join(work, "nasa-artemis1-medium.mp4"))

    # 1. English source: cut the excerpt and join the 2-3 word caption fragments into cues
    full = srt.read_srt(src_srt)
    english = srt.regroup(srt.cut(full, EXCERPT_START_MS, EXCERPT_END_MS))
    srt.write_srt(os.path.join(dst, "excerpt-en.srt"), english)

    # 2. translation sheet: written by a person; checked against the English cue text
    with open(os.path.join(SAMPLES, "artemis1_he.csv"), encoding="utf-8") as f:
        he_rows = list(csv.DictReader(f))
    if [r["source"] for r in he_rows] != [c.text for c in english]:
        raise SystemExit("samples/artemis1_he.csv no longer matches the English cues; re-check the translation")
    # " / " in a target cell is a line break chosen by the translator, as in every sheet
    # (srt.targets_from_rows); wrap_text keeps it when both lines fit.
    targets = [r["target"].replace(" / ", "\n") for r in he_rows]
    sheet.write_rows(os.path.join(dst, "translation-sheet.csv"), srt.to_rows(english, targets), extra=["start", "end"])

    # 3. merge: every timecode kept, lines wrapped, RLM marks added
    hebrew = srt.merge_translation(english, targets)
    assert srt.same_timing(english, hebrew)
    he_path = os.path.join(dst, "excerpt-he.srt")
    srt.write_srt(he_path, hebrew)
    issues = srt.validate(hebrew)
    issues_en = srt.validate(english)
    burn = [srt.Cue(c.index, c.start, c.end, ("{\\an8}" if c.index in TOP_CUES else "") + c.text) for c in hebrew]
    burn_path = os.path.join(work, "excerpt-he-burn.srt")
    srt.write_srt(burn_path, burn)
    no_fix_path = os.path.join(work, "excerpt-he-no-rlm.srt")
    srt.write_srt(no_fix_path, [srt.Cue(c.index, c.start, c.end, bidi.unmark_text(c.text)) for c in burn])

    # 4. video excerpt, preview frames and a burned-in preview MP4
    clip = os.path.join(work, "excerpt.mp4")
    if not os.path.exists(clip):
        run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(VIDEO_START_S), "-to", str(VIDEO_END_S), "-i", src_mp4,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "128k", clip])
    for t, name in FRAMES:
        run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.2f}", "-copyts", "-i", clip,
             "-vf", subtitles_filter(burn_path, fonts_dir), "-frames:v", "1", os.path.join(dst, name)])
    t = FRAMES[0][0]
    for srt_file, name in ((no_fix_path, "punct-without-rlm.png"), (burn_path, "punct-with-rlm.png")):
        run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.2f}", "-copyts", "-i", clip,
             "-vf", subtitles_filter(srt_file, fonts_dir) + ",crop=1280:220:0:500", "-frames:v", "1",
             os.path.join(work, name)])
    stack_labeled([(os.path.join(work, "punct-without-rlm.png"), "Without RLM marks: the question mark jumps to the wrong end", (170, 40, 40)),
                   (os.path.join(work, "punct-with-rlm.png"), "With RLM marks (excerpt-he.srt): correct", (30, 120, 80))],
                  os.path.join(dst, "punctuation-before-after.png"))
    preview = os.path.join(dst, "preview-he-subtitles.mp4")
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", clip, "-vf", "scale=960:540," + subtitles_filter(burn_path, fonts_dir),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-c:a", "aac", "-b:a", "96k",
         "-movflags", "+faststart", preview])

    with open(os.path.join(dst, "check-report.txt"), "w", encoding="utf-8") as f:
        f.write("Hebrew SRT check (python3 -m hebsvc srt check excerpt-he.srt)\n")
        f.write(f"{len(hebrew)} cues, every timecode identical to excerpt-en.srt: {srt.same_timing(english, hebrew)}\n")
        f.write(f"limits: {srt.MAX_CHARS} chars per line, {srt.MAX_LINES} lines, {srt.MAX_CPS:g} chars/sec\n")
        f.write("\n".join(str(i) for i in issues) or "no issues")
        f.write("\n\nEnglish excerpt for comparison (the source caption timing itself):\n")
        f.write("\n".join(str(i) for i in issues_en) or "no issues")
        f.write("\n")
    with open(os.path.join(dst, "SOURCE.md"), "w", encoding="utf-8") as f:
        f.write(SOURCE_MD.format(page=NASA_PAGE, base=NASA_BASE, nasa_id=NASA_ID))
    return {"cues": len(hebrew), "issues": [str(i) for i in issues], "english_issues": len(issues_en)}


SOURCE_MD = """# Sample 1: English to Hebrew subtitles (SRT)

Video: "To the Moon and Back: The Journey of Artemis I", NASA Johnson Space Center, 2022.
NASA id `{nasa_id}`, page {page}, files {base}
Excerpt used: 0:34.000 to 1:48.000 of the original (the narrated part about the rocket).

Status: a work of the US government (NASA). NASA's media guidelines (nasa.gov, "Images and Media",
read 2026-12-06) say NASA still images, audio and video "generally are not subject to copyright in
the United States", that use must not imply NASA endorsement, that the NASA insignia and logotype
are not in the public domain, and that NASA imagery can be used editorially in works that are not
promotional. So: this sample is shown as a work sample (for example in a chat with a client), it
is not used in gig images or ads, and it does not suggest any link with NASA.

Files
- excerpt-en.srt: NASA's own English captions for the excerpt, cut and joined into readable cues
  with `hebsvc.srt.cut` and `hebsvc.srt.regroup` (no timing invented: each cue runs from its first
  fragment to its last).
- translation-sheet.csv: the sheet the translator fills (key, start, end, source, target).
  " / " in a cell marks the line break inside the subtitle.
- excerpt-he.srt: the Hebrew SRT, merged with `hebsvc.srt.merge_translation`: every index and
  timecode equal to the English file, lines wrapped to at most 42 characters and 2 lines, and an
  RLM mark at both ends of every Hebrew line so players that lay lines out left to right still
  show the comma, period or question mark at the end of the Hebrew sentence.
- check-report.txt: line length, line count and reading speed check.
- frame-*.png: three frames with the Hebrew burned in (ffmpeg + libass, Heebo font, SIL OFL 1.1).
  Frame 3 has a faint NASA watermark in the video's background grid; it is part of the original.
- punctuation-before-after.png: the same line without the RLM marks (top: the question mark jumps
  to the wrong end) and with them (bottom).
- preview-he-subtitles.mp4: the excerpt with the Hebrew burned in. In the preview, cue 1 sits at
  the top of the frame so it does not cover NASA's own date and place caption (0:00-0:03); the
  SRT file itself has no position tags (they can be added on request, but not every player reads
  them).

Localization choices
- US units changed to metric for Israeli viewers: 322 feet = 98 m; 5.75 million pounds = about
  2,600 t; about six (US) tons a second = about 5.4 t.
- "Artemis I" is written ארטמיס 1, as Hebrew news sites write it; NASA is נאס״א.
- On-screen English graphics inside the video ("5.75 Million lbs.") are part of the picture and are
  not changed; the subtitle gives the metric figure.
"""


# ------------------------------------------------------------------ (b) app strings

APP_FILES = [  # (source file in samples/little-habits, output path for Hebrew)
    ("en.json", "he.json"),
    ("strings.xml", os.path.join("values-iw", "strings.xml")),
    ("Localizable.strings", os.path.join("he.lproj", "Localizable.strings")),
]


def build_strings(out: str, fonts_dir: str, work: str) -> dict:
    src_dir = os.path.join(SAMPLES, "little-habits")
    dst = os.path.join(out, "portfolio", "2-app-strings")
    before, after = os.path.join(dst, "before-english"), os.path.join(dst, "after-hebrew")
    for d in (before, after):
        os.makedirs(d, exist_ok=True)
    with open(os.path.join(src_dir, "he.csv"), encoding="utf-8") as f:
        he = {(r["file"], r["key"]): r for r in csv.DictReader(f)}
    all_rows, results = [], []
    for name, out_rel in APP_FILES:
        src = os.path.join(src_dir, name)
        shutil.copy(src, os.path.join(before, name))
        entries = strings.extract(src)
        rows = []
        for e in entries:
            r = he.get((name, e.key))
            if r is None:
                raise SystemExit(f"no Hebrew for {name} {e.key}")
            rows.append({"file": name, "key": e.key, "source": e.source, "target": r["target"], "allow": r["allow"],
                         "translator_note": r.get("translator_note", "")})
        res = strings.check_rows(rows)
        bad = [x for x in res if not x.ok]
        if bad:
            raise SystemExit("placeholder problems: " + "; ".join(map(str, bad)))
        out_path = os.path.join(after, out_rel)
        os.makedirs(os.path.dirname(out_path) or after, exist_ok=True)
        n = strings.insert(src, {r["key"]: r["target"] for r in rows}, out_path)
        results.append((name, len(entries), n, res))
        all_rows.extend(rows)
    sheet.write_rows(os.path.join(dst, "translation-sheet.csv"), all_rows, extra=["file"])

    # QA demo: three typical slips, caught by the checker before anything is written
    demo = [dict(r) for r in all_rows]
    slips = {("en.json", "home.greeting"): "בוקר טוב",                       # {{name}} dropped
             ("strings.xml", "today_summary"): "%d מתוך %2$d הרגלים בוצעו היום",   # %1$d altered
             ("strings.xml", "tip_tap_hold"): "כדי <b>לערוך הרגל, לוחצים עליו לחיצה ארוכה."}  # </b> lost
    for r in demo:
        if (r["file"], r["key"]) in slips:
            r["target"] = slips[(r["file"], r["key"])]
    caught = [x for x in strings.check_rows(demo) if not x.ok]

    with open(os.path.join(dst, "check-report.txt"), "w", encoding="utf-8") as f:
        f.write("Placeholder check (python3 -m hebsvc strings check translation-sheet.csv)\n\n")
        for name, total, n, res in results:
            f.write(f"{name}: {total} strings extracted, {n} written in Hebrew, "
                    f"{sum(1 for x in res if not x.ok)} placeholder problems\n")
            for x in res:
                if x.warnings:
                    f.write(f"  note {x}\n")
        notes = [r for r in all_rows if r.get("translator_note")]
        if notes:
            f.write("\nTranslator notes for the developer (also in the sheet's translator_note column):\n")
            for r in notes:
                f.write(f"  {r['file']} {r['key']}: {r['translator_note']}\n")
        f.write("\nQA demo: the same sheet with three typical slips put in on purpose.\n")
        f.write("The check stops the insert and names each one:\n")
        for x in caught:
            f.write(f"  {x}\n")
    with open(os.path.join(dst, "README.md"), "w", encoding="utf-8") as f:
        f.write(STRINGS_MD)
    render_phones(dst, fonts_dir, work)
    return {"files": [(n, t, w) for n, t, w, _ in results], "qa_demo_caught": [str(x) for x in caught]}


STRINGS_MD = """# Sample 2: app strings, English to Hebrew

"Little Habits" is a fictional demo app made for this sample; it is not a real product.

- before-english/: the three source files a developer would send: `en.json` (web / React Native,
  i18next style), `strings.xml` (Android) and `Localizable.strings` (iOS).
- after-hebrew/: the same files in Hebrew: `he.json`, `values-iw/strings.xml`,
  `he.lproj/Localizable.strings`. Structure, order, comments, keys and untranslatable entries
  (`translatable="false"`) are kept; only values change.
- translation-sheet.csv: all strings in one sheet (key,file,source,target,allow,translator_note).
- check-report.txt: every placeholder ({{name}}, %1$s, %2$d, %@, %ld), tag (<b>, <a href>) and
  escape is present in the Hebrew exactly as in the English; plus a QA demo where three slips are
  caught before any file is written.
- phones-before-after.png: how the strings read on a phone screen, left to right and right to left.

Localization choices
- Gender-neutral Hebrew for the user (plural imperative or impersonal forms, or past-tense verbs
  that are spelled the same for both genders), so one string fits every user.
- Hebrew dual form in the Android plural: "יומיים ברצף" for two days. The number placeholder is
  left out there on purpose and recorded in the sheet's allow column.
- Two source strings have no plural form: `home.streak` (en.json) and `history.badge`
  (Localizable.strings). A Hebrew sentence there would read "1 ימים" or "1 חדשים" for one, and
  would miss the dual for two. The Hebrew uses a label and a number instead ("ימים ברצף: 12",
  "חדשים: 3"), which reads correctly for any number, and the sheet's translator_note column asks
  the developer for plural keys (i18next `_one`, `_two`, `_other`, or an iOS `.stringsdict`) if a
  full sentence is wanted.
- The app name stays in English, as its `translatable="false"` flag asks.
"""


def phone_html(lang: str, s: dict, css_fonts: str) -> str:
    rtl = lang == "he"
    d = "rtl" if rtl else "ltr"
    return f"""
    <div class="phone" dir="{d}" lang="{lang}">
      <div class="status"><span>9:41</span></div>
      <div class="app">
        <div class="hello fit">{html.escape(s['greeting'])}</div>
        <div class="streak fit">{html.escape(s['streak'])}</div>
        <div class="card">
          <div class="row"><span class="dot done"></span><span class="fit">{html.escape(s['h1'])}</span></div>
          <div class="row"><span class="dot done"></span><span class="fit">{html.escape(s['h2'])}</span></div>
          <div class="row"><span class="dot"></span><span class="fit">{html.escape(s['h3'])}</span></div>
        </div>
        <div class="progress fit">{html.escape(s['progress'])}</div>
        <div class="tip fit">{s['tip']}</div>
        <div class="btn fit">{html.escape(s['new'])}</div>
      </div>
    </div>"""


def render_phones(dst: str, fonts_dir: str, work: str) -> None:
    def load_json(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    en = load_json(os.path.join(SAMPLES, "little-habits", "en.json"))
    he = load_json(os.path.join(dst, "after-hebrew", "he.json"))
    tip_en = "Tap and hold a habit to <b>edit</b> it."
    tip_he = "כדי <b>לערוך</b> הרגל, לוחצים עליו לחיצה ארוכה."
    fill = lambda t: t.replace("{{name}}", "Dana").replace("{{count}}", "12").replace("{{done}}", "2").replace("{{total}}", "3")  # noqa: E731
    fill_he = lambda t: t.replace("{{name}}", "דנה").replace("{{count}}", "12").replace("{{done}}", "2").replace("{{total}}", "3")  # noqa: E731
    s_en = {"greeting": fill(en["home"]["greeting"]), "streak": fill(en["home"]["streak"]),
            "h1": "Drink a glass of water", "h2": "Walk 10 minutes", "h3": "Read 5 pages",
            "progress": fill(en["home"]["progress"]), "tip": tip_en, "new": en["habit"]["new"]}
    s_he = {"greeting": fill_he(he["home"]["greeting"]), "streak": fill_he(he["home"]["streak"]),
            "h1": "לשתות כוס מים", "h2": "ללכת 10 דקות", "h3": "לקרוא 5 עמודים",
            "progress": fill_he(he["home"]["progress"]), "tip": tip_he, "new": he["habit"]["new"]}
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {font_face_css(fonts_dir)}
    body{{margin:0;width:1200px;height:900px;background:#eef1f5;font-family:Heebo,sans-serif;display:flex;
      align-items:center;justify-content:center;gap:90px}}
    .col{{display:flex;flex-direction:column;align-items:center;gap:18px}}
    .label{{font-size:22px;font-weight:700;color:#334;letter-spacing:.5px}}
    .phone{{width:340px;height:700px;background:#fff;border-radius:44px;border:12px solid #1d2433;
      box-shadow:0 20px 50px rgba(20,30,50,.25);overflow:hidden;position:relative}}
    .status{{height:34px;font-size:14px;font-weight:600;color:#222;display:flex;align-items:center;padding:0 26px}}
    .app{{padding:18px 24px}}
    .hello{{font-size:27px;font-weight:800;color:#1d2433;white-space:nowrap;overflow:hidden}}
    .streak{{margin-top:6px;font-size:17px;color:#e0662f;font-weight:600;white-space:nowrap;overflow:hidden}}
    .card{{margin-top:22px;background:#f6f7fb;border-radius:18px;padding:8px 16px}}
    .row{{display:flex;align-items:center;gap:12px;padding:13px 0;font-size:18px;color:#222;border-bottom:1px solid #e5e8ef}}
    .row:last-child{{border-bottom:0}}
    .row span.fit{{white-space:nowrap;overflow:hidden}}
    .dot{{width:22px;height:22px;border-radius:50%;border:2px solid #9aa3b5;flex:none}}
    .dot.done{{background:#2f9e6e;border-color:#2f9e6e}}
    .progress{{margin-top:18px;font-size:17px;color:#555;white-space:nowrap;overflow:hidden}}
    .tip{{margin-top:16px;font-size:15.5px;color:#444;background:#fff6e8;border-radius:12px;padding:12px 14px;line-height:1.45}}
    .btn{{position:absolute;bottom:34px;left:24px;right:24px;height:54px;border-radius:27px;background:#1d2433;color:#fff;
      font-size:19px;font-weight:700;display:flex;align-items:center;justify-content:center;white-space:nowrap;overflow:hidden}}
    </style></head><body>
    <div class="col"><div class="label">English (source)</div>{phone_html('en', s_en, '')}</div>
    <div class="col"><div class="label">Hebrew (right to left)</div>{phone_html('he', s_he, '')}</div>
    </body></html>"""
    hp = os.path.join(work, "phones.html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(page)
    outp = os.path.join(dst, "phones-before-after.png")
    render_html([{"html": hp, "out": outp, "width": 1200, "height": 900}])
    strip_png_metadata(outp)


# ------------------------------------------------------------------ (c) office RTL

def clean_core(cp) -> None:
    """The python-docx / python-pptx templates carry their author's name and a 'generated
    by' comment in docProps/core.xml; a client who opens File > Info on a sample would see
    them. Blank them and date the file today."""
    import datetime

    cp.author = ""
    cp.last_modified_by = ""
    cp.comments = ""
    cp.title = ""
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None)
    cp.created = now
    cp.modified = now
    cp.revision = 1


def broken_docx(path: str) -> None:
    """A Hebrew meeting summary saved the way an English template leaves it: every paragraph
    left to right, the table columns left to right, Hebrew bold and size set only on the
    Latin properties. Fictional content."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Arial"
    st.font.size = Pt(11)
    h = d.add_paragraph()
    r = h.add_run("סיכום פגישה: השקת האתר החדש")
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = RGBColor(0x1D, 0x24, 0x33)
    d.add_paragraph("תאריך: 3 בדצמבר 2026. משתתפים: צוות שיווק וצוות פיתוח (4 אנשים).")
    hd = d.add_paragraph()
    hr = hd.add_run("החלטות")
    hr.bold = True
    hr.font.size = Pt(14)
    for t in ["עוברים ל-WordPress עד סוף החודש (כולל העברת התוכן הקיים).",
              "תקציב הפרסום לרבעון הראשון: 4,500 ש״ח.",
              "בודקים את הדוח של Google Analytics פעם בשבוע, בימי ראשון."]:
        d.add_paragraph(t, style="List Bullet")
    p = d.add_paragraph("הלקוחות ביקשו טופס הרשמה קצר יותר: שם, טלפון ודוא״ל בלבד. האם צריך גם שדה לעיר?")
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT  # someone right-aligned it by hand; the direction is still wrong
    hd = d.add_paragraph()
    hr = hd.add_run("משימות להמשך")
    hr.bold = True
    hr.font.size = Pt(14)
    rows = [("משימה", "אחראי", "תאריך יעד", "סטטוס"),
            ("עיצוב דף הבית", "דנה", "10.12.2026", "בתהליך"),
            ("כתיבת תוכן ל-SEO", "יואב", "17.12.2026", "טרם התחיל"),
            ("בדיקות בטלפון", "מיכל", "24.12.2026", "טרם התחיל")]
    tbl = d.add_table(rows=len(rows), cols=4)
    tbl.style = "Table Grid"
    for i, row in enumerate(rows):
        for j, txt in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = txt
            if i == 0:
                cell.paragraphs[0].runs[0].bold = True
    d.add_paragraph("")
    d.add_paragraph("הפגישה הבאה: יום חמישי, 11 בדצמבר, בשעה 10:00.")
    d.add_paragraph("Sample document made for a portfolio. Names and numbers are fictional.")
    clean_core(d.core_properties)
    d.save(path)


def broken_pptx(path: str) -> None:
    """A short Hebrew deck built on the default English template: every paragraph left to
    right, bullets on the left, table columns left to right. Fictional numbers."""
    from pptx import Presentation
    from pptx.util import Inches, Pt

    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[0])
    s1.shapes.title.text = "דוח רבעוני: מה השתנה?"
    s1.placeholders[1].text = "רבעון 4, 2026 – סיכום לצוות"
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "עיקרי הדברים"
    body = s2.placeholders[1].text_frame
    items = ["המכירות עלו ב-12% לעומת הרבעון הקודם.",
             "השקנו גרסה חדשה של האפליקציה (2.0) ל-iOS ול-Android.",
             "זמן מענה ממוצע לפניות: 4 שעות.",
             "היעד הבא: 1,000 לקוחות פעילים."]
    body.text = items[0]
    for t in items[1:]:
        body.add_paragraph().text = t
    s3 = prs.slides.add_slide(prs.slide_layouts[5])
    s3.shapes.title.text = "מספרים לפי חודש"
    data = [("חודש", "הכנסות (₪)", "לקוחות חדשים"), ("אוקטובר", "38,200", "64"),
            ("נובמבר", "41,750", "71"), ("דצמבר", "44,900", "83")]
    tbl = s3.shapes.add_table(4, 3, Inches(1), Inches(2), Inches(8), Inches(3)).table
    for i, row in enumerate(data):
        for j, txt in enumerate(row):
            tbl.cell(i, j).text = txt
            for p in tbl.cell(i, j).text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(22)
    note = s3.shapes.add_textbox(Inches(1), Inches(5.6), Inches(8), Inches(0.6)).text_frame
    note.text = "Sample deck made for a portfolio. Numbers are fictional."
    note.paragraphs[0].runs[0].font.size = Pt(12)
    clean_core(prs.core_properties)
    prs.save(path)


def side_by_side(left: str, right: str, out: str, labels=("Before", "After: repaired by the toolbelt"), scale=1.0) -> None:
    from PIL import Image, ImageDraw, ImageFont

    a, b = Image.open(left).convert("RGB"), Image.open(right).convert("RGB")
    if scale != 1.0:
        a = a.resize((int(a.width * scale), int(a.height * scale)))
        b = b.resize((int(b.width * scale), int(b.height * scale)))
    pad, top = 24, 56
    W = a.width + b.width + pad * 3
    H = max(a.height, b.height) + top + pad
    im = Image.new("RGB", (W, H), (238, 241, 245))
    im.paste(a, (pad, top))
    im.paste(b, (pad * 2 + a.width, top))
    dr = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT_BOLD, 24)
    dr.text((pad, 16), labels[0], fill=(170, 40, 40), font=font)
    dr.text((pad * 2 + a.width, 16), labels[1], fill=(30, 120, 80), font=font)
    for x0, img in ((pad, a), (pad * 2 + a.width, b)):
        dr.rectangle([x0 - 1, top - 1, x0 + img.width, top + img.height], outline=(190, 196, 206))
    im.save(out, optimize=True)


FONT_BOLD = ""


def stack_labeled(items, out: str) -> None:
    """Stack images vertically, each under a coloured caption line."""
    from PIL import Image, ImageDraw, ImageFont

    imgs = [(Image.open(p).convert("RGB"), label, colour) for p, label, colour in items]
    W = max(i.width for i, _, _ in imgs)
    cap = 44
    H = sum(i.height + cap for i, _, _ in imgs)
    im = Image.new("RGB", (W, H), (238, 241, 245))
    dr = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT_BOLD, 24)
    y = 0
    for img, label, colour in imgs:
        dr.text((16, y + 9), label, fill=colour, font=font)
        im.paste(img, (0, y + cap))
        y += img.height + cap
    im.save(out, optimize=True)


def build_office(out: str, work: str) -> dict:
    dst = os.path.join(out, "portfolio", "3-office-rtl")
    os.makedirs(dst, exist_ok=True)
    prev = os.path.join(work, "office-previews")
    shutil.rmtree(prev, ignore_errors=True)
    os.makedirs(prev)
    profile = os.path.join(work, "lo-profile")
    result = {}
    for kind, maker in (("docx", broken_docx), ("pptx", broken_pptx)):
        before = os.path.join(dst, f"before-broken.{kind}")
        after = os.path.join(dst, f"after-repaired.{kind}")
        maker(before)
        rep = office_rtl.repair(before, after)
        with open(os.path.join(dst, f"repair-report-{kind}.txt"), "w", encoding="utf-8") as f:
            f.write(rep.to_text() + "\n")
        b_pngs = office_to_pngs(before, os.path.join(prev, f"b-{kind}"), dpi=70 if kind == "docx" else 60, profile_dir=profile)
        a_pngs = office_to_pngs(after, os.path.join(prev, f"a-{kind}"), dpi=70 if kind == "docx" else 60, profile_dir=profile)
        if kind == "docx":
            side_by_side(b_pngs[0], a_pngs[0], os.path.join(dst, "word-before-after.png"))
        else:
            for k, (bp, ap) in enumerate(zip(b_pngs, a_pngs), start=1):
                side_by_side(bp, ap, os.path.join(dst, f"powerpoint-slide-{k}-before-after.png"))
        result[kind] = {"changes": len(rep.changes), "text_unchanged": rep.text_unchanged,
                        "before": office_rtl.direction_summary(before), "after": office_rtl.direction_summary(after),
                        "pages_before": len(b_pngs), "pages_after": len(a_pngs)}
    with open(os.path.join(dst, "README.md"), "w", encoding="utf-8") as f:
        f.write(OFFICE_MD)
    return result


OFFICE_MD = """# Sample 3: right-to-left repair for Word and PowerPoint

Both files were made here for this sample (fictional meeting summary and quarterly deck).

- before-broken.docx / .pptx: Hebrew typed into an English template. Paragraphs run left to right,
  so punctuation and parentheses land at the wrong end, bullets sit on the left, table columns run
  left to right, and in Word the bold and size of Hebrew text were set only on the Latin font
  properties.
- after-repaired.docx / .pptx: the same files after `python3 -m hebsvc office fix`. Every word is
  kept (the report checks the text before and after); only direction, alignment, language and the
  complex-script twins of bold and size change. English paragraphs stay left to right.
- repair-report-*.txt: every change, paragraph by paragraph.
- *-before-after.png: LibreOffice renders of the first page / each slide, before and after.
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--fonts", required=True)
    ap.add_argument("--only", choices=["srt", "strings", "office"])
    a = ap.parse_args()
    out = check_out_dir(a.out)
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    global FONT_BOLD
    FONT_BOLD = os.path.join(a.fonts, "Heebo-700.ttf")
    summary = {}
    if a.only in (None, "srt"):
        summary["srt"] = build_srt(out, work, a.fonts)
    if a.only in (None, "strings"):
        summary["strings"] = build_strings(out, a.fonts, work)
    if a.only in (None, "office"):
        summary["office"] = build_office(out, work)
    lic = os.path.join(out, "licences")
    os.makedirs(lic, exist_ok=True)
    for fn in os.listdir(a.fonts):
        if fn.endswith("OFL.txt"):
            shutil.copy(os.path.join(a.fonts, fn), os.path.join(lic, fn))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
