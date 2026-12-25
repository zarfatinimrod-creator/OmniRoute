"""The hand-off to the owner, who works mostly from a phone.

- paste-cards.md: one card per design in upload order, each field in its own fenced block.
- handoff/spoonflower-part-N-of-M.zip: each upload in the plan split into zips of at most
  plan.PER_ZIP designs, holding their tiles, 3 x 3 previews and the text files, so the owner never
  sorts files by hand.
- handoff/index.html: the hand-off page, published as a private claude.ai Artifact with the tiles
  beside it: a copy button for every field and a save button for every tile. An Artifact cannot
  serve .zip files, so the zips go to a private folder in the owner's Google Drive and step 0
  links to it (handoff_url, from build.py --handoff-url or SPOONFLOWER_HANDOFF_URL).

Everything here is deterministic (fixed zip dates, sorted entries), like the rest of the build."""

import html
import os
import zipfile

from . import plan

ZIP_DATE = (2026, 1, 1, 0, 0, 0)
DOCS = ("owner-steps-he.md", "paste-cards.md", "listings.csv", "upload-plan.csv")
PART_MAX = 10 * 1000 * 1000  # the Google Drive connector uploads files up to 10 MB
TAGS_NOTE = "If the Tags box takes one tag at a time, type each tag and press Enter."
FIELDS = (("Title", "title"), ("Description", "description"), ("Tags", "tags"))


def uploads(plan_rows):
    """[(upload number, action, files, zip names)] in upload order."""
    actions = [(a, f) for _, _, a, f in plan_rows if a in (plan.UPLOAD_APPLICATION, plan.UPLOAD_AND_SELL)]
    parts = plan.zip_parts(plan_rows)
    return [
        (u, a, list(files), [name for name, pu, _ in parts if pu == u])
        for u, (a, files) in enumerate(actions, start=1)
    ]


def field_text(row, key):
    v = row[key]
    return ", ".join(v) if isinstance(v, list) else str(v)


def paste_cards_md(rows, plan_rows):
    """The three fields of every design, in upload order, each in its own fenced block (one tap
    copies a block in most Markdown viewers)."""
    by_file = {r["file"]: r for r in rows}
    out = [
        "# Paste cards",
        "",
        "Upload order. Copy each block into the Spoonflower field of the same name, exactly as written.",
        TAGS_NOTE,
    ]
    n = 0
    parts = uploads(plan_rows)
    for i, action, files, names in parts:
        out += ["", "## Upload %d of %d (%s): %s" % (i, len(parts), ", ".join(names), action)]
        for f in files:
            n += 1
            out += ["", "### %d. %s" % (n, f)]
            for label, key in FIELDS:
                out += ["", label, "", "```text", field_text(by_file[f], key), "```"]
    return "\n".join(out) + "\n"


def _add(zf, arcname, data):
    info = zipfile.ZipInfo(arcname, date_time=ZIP_DATE)
    info.external_attr = 0o644 << 16
    if arcname.endswith(".png"):
        info.compress_type = zipfile.ZIP_STORED  # PNG is already compressed
        zf.writestr(info, data)
    else:
        info.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(info, data, compresslevel=9)


def write_zips(out, plan_rows, part_max=PART_MAX):
    """The zips of plan.zip_parts under out/handoff/. Returns [(name, upload number, files, bytes)]."""
    folder = os.path.join(out, "handoff")
    os.makedirs(folder, exist_ok=True)
    made = []
    for name, upload, files in plan.zip_parts(plan_rows):
        entries = [("tiles/" + f, os.path.join(out, "tiles", f)) for f in files]
        entries += [
            ("previews/%s-3x3.png" % f[:-4], os.path.join(out, "previews", f[:-4] + "-3x3.png"))
            for f in files
        ]
        entries += [(d, os.path.join(out, d)) for d in DOCS]
        path = os.path.join(folder, name)
        with zipfile.ZipFile(path, "w") as zf:
            for arc, src in entries:
                with open(src, "rb") as fh:
                    _add(zf, arc, fh.read())
        size = os.path.getsize(path)
        if size > part_max:
            raise ValueError("%s is %d bytes, over the %d a hand-off file may be" % (name, size, part_max))
        made.append((name, upload, files, size))
    return made


# ------------------------------------------------------------------ the hand-off page

PAGE_STYLE = """
/* VOICE work: a hand-off kit the owner uses on his phone, beside the Spoonflower upload page
   IDEA a printer's swatch book: every design as a real repeating swatch, its label card under it
   PICTURE the five application designs as tall swatches, each one repeating, across the top
   COLOUR white ground, near-black ink, aubergine buttons from the plum dusk family; night aubergine
   TYPE Rubik 700 for headings, Heebo for text (both carry Hebrew)
   LAYOUT title over the swatch strip, then step 0 (the zips), then one band per upload; phone: one column */
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#141216);--ink:light-dark(#1b1a1f,#f1ede6);--soft:light-dark(#5c5862,#b9b2bf);--line:light-dark(#e4e0e6,#2c2830);--panel:light-dark(#f6f4f7,#1d1a20);--acc:light-dark(#3a2740,#cdbcdf);--on:light-dark(#ffffff,#141216);--ok:light-dark(#2f6b3a,#9fd0a8)}
:root[data-theme=light]{color-scheme:light}
:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{background:var(--bg);color:var(--ink);font:16px/1.55 Heebo,system-ui,sans-serif;overflow-x:clip;margin:0}
.band{padding-block:clamp(22px,3.4vw,48px);padding-left:max(5vw,16px,env(safe-area-inset-left,0px));padding-right:max(5vw,16px,env(safe-area-inset-right,0px))}
.wrap{max-width:1240px;margin:0 auto}
h1,h2{font-family:Rubik,Heebo,system-ui,sans-serif;font-weight:700;letter-spacing:-.02em;line-height:1.08;margin:0}
h1{font-size:clamp(32px,5vw,50px)}
h2{font-size:clamp(22px,3vw,30px)}
p{margin:.4em 0}
.lead{color:var(--soft);max-width:60ch}
.strip{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-top:22px}
.strip figure{margin:0}
.strip .sw{height:clamp(150px,24vw,300px);border-radius:6px}
.strip figcaption{font-size:13px;color:var(--soft);margin-top:6px;overflow-wrap:anywhere}
.sw{background-repeat:repeat;background-position:0 0;border:1px solid var(--line)}
.step0{background:var(--panel);border-block:1px solid var(--line)}
.zips{display:grid;grid-template-columns:repeat(auto-fit,minmax(16em,1fr));gap:12px;margin-top:14px}
.zip{display:flex;flex-direction:column;gap:6px;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:14px}
.zip b{font-size:17px}
.zip small{color:var(--soft)}
button{font:500 15px/1 Heebo,system-ui,sans-serif;min-height:44px;padding:0 16px;border-radius:8px;border:1px solid var(--acc);background:var(--acc);color:var(--on);cursor:pointer}
button.ghost{background:transparent;color:var(--acc)}
button:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
button.done{background:var(--ok);border-color:var(--ok);color:var(--on)}
a.btn{display:inline-flex;align-items:center;font:500 15px/1 Heebo,system-ui,sans-serif;min-height:44px;padding:0 18px;border-radius:8px;background:var(--acc);color:var(--on);text-decoration:none;margin-top:12px}
a.btn:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.note{font-size:14px;color:var(--soft)}
.uphead{display:flex;flex-wrap:wrap;gap:12px 20px;align-items:end;justify-content:space-between;border-bottom:2px solid var(--ink);padding-bottom:12px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,22em),1fr));gap:16px;margin-top:18px}
.card{border:1px solid var(--line);border-radius:10px;overflow:hidden;display:flex;flex-direction:column}
.card .sw{height:170px;border:0;border-bottom:1px solid var(--line)}
.card .body{padding:12px 14px 14px;display:grid;gap:10px}
.fn{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.fn code{font:13px/1.4 ui-monospace,Menlo,monospace;overflow-wrap:anywhere;direction:ltr}
.fn .n{font-family:Rubik,Heebo,sans-serif;font-weight:700;margin-inline-end:6px}
.field{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:start;border-top:1px solid var(--line);padding-top:10px}
.field .lab{grid-column:1/-1;font-size:13px;color:var(--soft)}
.field .val{margin:0;direction:ltr;text-align:left;overflow-wrap:anywhere;font-size:15px}
.field button{min-width:5.5em}
footer{color:var(--soft);font-size:14px}
@media(max-width:600px){.strip{gap:6px}.strip .sw{height:150px}.strip figcaption{display:none}}
"""

PAGE_SCRIPT = """
{
const flash = (b, text) => { const old = b.dataset.label || b.textContent; b.dataset.label = old; b.textContent = text; b.classList.add('done'); setTimeout(() => { b.textContent = old; b.classList.remove('done'); }, 1600); };
const copyText = async (text) => {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) {}
  const t = document.createElement('textarea'); t.value = text; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
  document.body.appendChild(t); t.select(); let ok = false; try { ok = document.execCommand('copy'); } catch (e) {} t.remove(); return ok;
};
document.querySelectorAll('button.copy').forEach(b => b.addEventListener('click', async () => {
  const v = b.closest('.field').querySelector('.val').textContent;
  flash(b, (await copyText(v)) ? 'הועתק' : 'לא הועתק: סמנו והעתיקו ידנית');
}));
let dl = null;
const saveNote = document.getElementById('save-note');
const ready = window.claude && window.claude.use ? window.claude.use('downloads') : Promise.resolve(null);
ready.then(d => { dl = d; if (!d) saveNote.hidden = false; }).catch(() => { saveNote.hidden = false; });
document.querySelectorAll('button[data-save]').forEach(b => b.addEventListener('click', async () => {
  if (!dl) { saveNote.hidden = false; saveNote.scrollIntoView({block: 'center'}); return; }
  const path = b.dataset.save, name = path.split('/').pop();
  const old = b.dataset.label || b.textContent; b.dataset.label = old; b.textContent = 'מוריד...';
  try {
    const r = await fetch(path); if (!r.ok) throw new Error('fetch');
    await dl.save({filename: name, data: await r.blob()});
    flash(b, 'נשמר');
  } catch (e) {
    b.textContent = old;
    const code = e && e.code;
    if (code === 'declined') return;
    saveNote.hidden = false;
    if (code === 'host_unavailable') saveNote.textContent = 'האפליקציה הזאת לא שומרת קבצים. פתחו את הקישור בדפדפן (Chrome) או במחשב ונסו שוב.';
  }
}));
}
"""


def _esc(text):
    return html.escape(str(text), quote=True)


def _swatch_size(across):
    """CSS background-size that shows `across` repeats side by side, keeping the tile's shape."""
    return "%.4g%% auto" % (100.0 / across)


def page_html(rows, plan_rows, made, handoff_url=None, title="Pattern Upload Kit"):
    """The hand-off page (an Artifact page body: no doctype, the publisher wraps it).
    made = write_zips(...) result; handoff_url is the folder that holds the zips, linked only when
    it is an https:// address. Every text value is escaped; file names match FILE_RE."""
    by_file = {r["file"]: r for r in rows}
    ups = uploads(plan_rows)
    total = sum(len(files) for _, _, files, _ in ups)
    app = ups[0][2]
    o = [
        "<title>%s</title>" % _esc(title),
        '<meta name="claude:viewport-fit-sides" content="cover">',
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700&family=Rubik:wght@700&display=swap" rel="stylesheet">',
        "<style>%s</style>" % PAGE_STYLE,
        '<div dir="rtl" lang="he">',
        '<header class="band"><div class="wrap">',
        "<h1>חבילת ההעלאה ל-Spoonflower</h1>",
        '<p class="lead">%d עיצובים ב-%d העלאות. לכל עיצוב: הקובץ, ושלושת השדות עם כפתור העתקה.'
        " הצעדים המלאים ב-<code>owner-steps-he.md</code> שבתוך כל zip. אין שום תשלום בשום שלב.</p>"
        % (total, len(ups)),
        '<div class="strip">',
    ]
    for f in app:
        o.append(
            '<figure><div class="sw" role="img" aria-label="%s" style="background-image:url(\'tiles/%s\');'
            'background-size:%s"></div><figcaption>%s</figcaption></figure>'
            % (_esc(by_file[f]["collection"]), _esc(f), _swatch_size(2), _esc(by_file[f]["collection"]))
        )
    o += [
        "</div>",
        '<p class="note">חמשת העיצובים של הבקשה (Artist Application), כל אחד בחזרה אמיתית.</p>',
        "</div></header>",
        '<section class="band step0"><div class="wrap">',
        "<h2>צעד 0: מורידים את הקבצים</h2>",
        "<p>%d קובצי zip בתיקייה פרטית ב-Google Drive שלך. מורידים את כולם ופותחים כל zip"
        " (בטלפון: Files, לחיצה על הקובץ, Extract). בתוך כל zip: הקבצים להעלאה, התצוגות 3 על 3 וכל קובצי הטקסט.</p>"
        % len(made),
    ]
    if handoff_url and str(handoff_url).startswith("https://"):
        o.append(
            '<a class="btn" href="%s" target="_blank" rel="noopener">פתיחת התיקייה</a>' % _esc(handoff_url)
        )
    else:
        o.append('<p class="note">הקישור לתיקייה נמצא בהודעה ש-Claude שלח לך.</p>')
    o.append('<div class="zips">')
    for name, u, files, size in made:
        o.append(
            '<div class="zip"><b>להעלאה %d</b><small dir="ltr">%s · %.1f MB · %d PNG</small></div>'
            % (u, _esc(name), size / 1e6, len(files))
        )
    o += [
        "</div>",
        '<p class="note">אפשר גם לשמור כל קובץ לבד מהכפתור "שמירת PNG" שבכרטיס שלו.</p>',
        '<p class="note" id="save-note" hidden>השמירה לא זמינה בתצוגה הזאת. פתחו את הקישור בדפדפן או במחשב.</p>',
        "</div></section>",
    ]
    n = 0
    labels = {
        plan.UPLOAD_APPLICATION: "בקשת אמן (לא למכירה עדיין)",
        plan.UPLOAD_AND_SELL: "אחרי האישור: העלאה, בדיקה והעמדה למכירה",
    }
    for i, action, files, names in ups:
        o += [
            '<section class="band" id="upload-%d"><div class="wrap">' % i,
            '<div class="uphead"><h2>העלאה %d מתוך %d: %s</h2>' % (i, len(ups), labels[action]),
            '<small dir="ltr">%s · %d PNG</small></div>' % (_esc(", ".join(names)), len(files)),
            '<p class="note">מעתיקים כל שדה לשדה באותו שם ב-Spoonflower. אם תיבת Tags מקבלת תגית אחת בכל פעם,'
            " מקלידים כל תגית ולוחצים Enter.</p>",
            '<div class="cards">',
        ]
        for f in files:
            n += 1
            r = by_file[f]
            o += [
                '<article class="card"><div class="sw" style="background-image:url(\'tiles/%s\');background-size:%s"></div>'
                % (_esc(f), _swatch_size(3)),
                '<div class="body"><div class="fn"><span><span class="n">%d.</span><code>%s</code></span>'
                '<button class="ghost" data-save="tiles/%s">שמירת PNG</button></div>' % (n, _esc(f), _esc(f)),
            ]
            for label, key in FIELDS:
                o.append(
                    '<div class="field"><span class="lab">%s</span><p class="val">%s</p>'
                    '<button class="copy">העתקה</button></div>' % (label, _esc(field_text(r, key)))
                )
            o.append("</div></article>")
        o += ["</div>", "</div></section>"]
    o += [
        '<footer class="band"><div class="wrap">',
        "<p>כל קובץ: PNG ברוחב 1800 פיקסלים (12 אינץ' ב-150 DPI), חזרה Basic, קנה מידה 100%. התיאור של כל עיצוב"
        " מסתיים במשפט הגילוי הנאות על הקוד ועוזר התכנות.</p>",
        "</div></footer>",
        "</div>",
        "<script>%s</script>" % PAGE_SCRIPT,
    ]
    return "\n".join(o) + "\n"
