"""HTML for the specimen, the worksheets, the free sample and the cover images.

Pages are rendered by tools/render.cjs (headless Chromium). The fonts are loaded with
@font-face from the built files; English text uses DejaVu Sans (spec F3), loaded the same
way. Every Hebrew character on these pages is drawn by the Alef Bet Steps fonts, except in
the free sample: it is given away, so it loads no Alef Bet Steps font and draws each letter
as an SVG shape from the same glyph layouts the fonts are built from (Ctx.as_vector).
"""
import copy
import html
import math
import os
import re
import subprocess

from fontTools.pens.svgPathPen import SVGPathPen

from . import params as P
from .fontbuild import draw_glyph
from .texts import LICENSE

LETTERS = "אבגדהוזחטיכךלמםנןסעפףצץקרשת"
NAMES = ["alef", "bet", "gimel", "dalet", "he", "vav", "zayin", "het", "tet", "yod", "kaf",
         "final kaf", "lamed", "mem", "final mem", "nun", "final nun", "samekh", "ayin", "pe",
         "final pe", "tsadi", "final tsadi", "qof", "resh", "shin", "tav"]
WORDS = ["אבא", "שלום", "ילד", "ספר"]
INK = "#1d2433"
SOFT = "#5b6475"
PAPER = "#fbf8f1"
ACCENT = "#2f5f8f"
PAGE_SIZES = {"A4": (210.0, 297.0), "Letter": (215.9, 279.4)}
SIZE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)(mm|px)$")


def dejavu_paths():
    """DejaVu Sans regular and bold, found through fontconfig (spec F3)."""
    out = []
    for style in ("Book", "Bold"):
        try:
            p = subprocess.run(["fc-match", "-f", "%{file}", "DejaVu Sans:style=" + style],
                               capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            p = ""
        if "DejaVuSans" not in os.path.basename(p):
            raise RuntimeError("DejaVu Sans %s not found by fc-match" % style)
        out.append(p)
    return out


class Ctx:
    """Font locations and family metrics shared by all pages."""

    def __init__(self, font_dir, ascender, descender, layouts=None):
        self.font_dir = font_dir
        self.ascender, self.descender = ascender, descender
        self.asc = ascender / P.UPM
        self.desc = -descender / P.UPM
        self.line = self.asc + self.desc
        self.dejavu = dejavu_paths()
        self.layouts = layouts    # {style: {char: layout.Glyph}}, for as_vector()
        self.vector = False

    def as_vector(self):
        """A copy that draws Hebrew as SVG shapes and loads no Alef Bet Steps font."""
        if not self.layouts:
            raise ValueError("vector pages need the glyph layouts")
        other = copy.copy(self)
        other.vector = True
        return other

    def css(self, page=None):
        faces = []
        for st in ([] if self.vector else P.STYLES):
            # TrueType outlines: Chromium embeds them as CID TrueType (CFF would become Type 3)
            path = os.path.join(self.font_dir, "TTF", "%s-%s.ttf" % (P.PS_FAMILY, st))
            faces.append("@font-face{font-family:'ABS %s';src:url('file://%s') format('truetype');}"
                         % (st, path))
        faces.append("@font-face{font-family:'DV';src:url('file://%s');font-weight:400;}" % self.dejavu[0])
        faces.append("@font-face{font-family:'DV';src:url('file://%s');font-weight:700;}" % self.dejavu[1])
        base = ("*{box-sizing:border-box;margin:0;padding:0}"
                "html,body{background:%s;color:%s;font-family:'DV';}" % (PAPER, INK))
        if not self.vector:
            base += (".Dotted{font-family:'ABS Dotted'}.DottedStart{font-family:'ABS DottedStart'}"
                     ".Arrows{font-family:'ABS Arrows'}"
                     ".he{direction:rtl;unicode-bidi:isolate;line-height:%.4f;white-space:nowrap}"
                     % self.line)
        if page:
            w, h = PAGE_SIZES[page]
            base += ("@page{size:%smm %smm;margin:0}"
                     ".page{width:%smm;height:%smm;padding:14mm 16mm;position:relative;"
                     "overflow:hidden;page-break-after:always;break-after:page}"
                     ".page:last-child{page-break-after:auto;break-after:auto}"
                     ".foot{position:absolute;left:16mm;right:16mm;bottom:8mm;font-size:8pt;"
                     "color:%s;display:flex;justify-content:space-between}" % (w, h, w, h, SOFT))
        return "".join(faces) + base

    def doc(self, body, page=None, extra_css="", title="Alef Bet Steps"):
        return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>%s</title>"
                "<style>%s%s</style></head><body>%s</body></html>"
                % (html.escape(title), self.css(page), extra_css, body))

    def he(self, text, style, size, extra=""):
        if self.vector:
            return self.svg(text, style, size, extra)
        return ("<span class=\"he %s\" lang=\"he\" dir=\"rtl\" style=\"font-size:%s;%s\">%s</span>"
                % (style, size, extra, html.escape(text)))

    def svg(self, text, style, size, extra=""):
        """Hebrew text as one inline SVG: the glyph contours laid right to left by their
        advances, in a box of the span's size and with the span's baseline, so the page
        looks as it does with the fonts."""
        m = SIZE.match(size)
        if not m or "letter-spacing" in extra:
            raise ValueError("vector text needs a mm or px size and no letter-spacing")
        num, unit = float(m.group(1)), m.group(2)
        # Chromium puts the text baseline at the whole-pixel ascent plus the floored half
        # leading, not at the exact ascender; copy that so a letter does not move by ~1 px
        px = num * 96 / 25.4 if unit == "mm" else num
        a = math.floor(self.ascender * px / P.UPM + 0.5)
        d = math.floor(-self.descender * px / P.UPM + 0.5)
        base = (a + math.floor((self.line * px - a - d) / 2)) * P.UPM / px
        glyphs = self.layouts[style]
        for ch in text:
            if ch != " " and not "\u05d0" <= ch <= "\u05ea":
                raise ValueError("vector text is Hebrew letters and spaces only: %r" % text)
        advs = [P.SPACE_ADVANCE if ch == " " else glyphs[ch].advance for ch in text]
        x = sum(advs)
        paths = []
        for ch, adv in zip(text, advs):  # logical order; the first letter is the rightmost
            x -= adv
            if ch == " ":
                continue
            pen = SVGPathPen(None)
            draw_glyph(glyphs[ch], pen)
            paths.append("<path transform=\"translate(%d %.2f) scale(1 -1)\" d=\"%s\"/>"
                         % (x, base, pen.getCommands()))
        w, h = sum(advs), self.ascender - self.descender
        k = num / P.UPM
        return ("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 %d %d\" width=\"%.3f%s\" "
                "height=\"%.3f%s\" fill=\"currentColor\" aria-hidden=\"true\" "
                "style=\"vertical-align:%.3f%s;%s\">%s</svg>"
                % (w, h, w * k, unit, h * k, unit, (base - h) * k, unit, extra, "".join(paths)))

    def guide_row(self, items, size_mm, gap_mm=7.0, width_mm=None):
        """One worksheet row: the given (text, style) items right to left on guide lines."""
        line_h = self.line * size_mm
        base = self.asc * size_mm
        top = base - P.X_HEIGHT / P.UPM * size_mm
        mid = (base + top) / 2
        low = base + 0.16 * size_mm
        rules = (
            "<div style=\"position:absolute;left:0;right:0;top:%.2fmm;border-top:0.35mm solid #9aa3b2\"></div>"
            "<div style=\"position:absolute;left:0;right:0;top:%.2fmm;border-top:0.3mm dashed #c3c9d3\"></div>"
            "<div style=\"position:absolute;left:0;right:0;top:%.2fmm;border-top:0.45mm solid #7d8798\"></div>"
            "<div style=\"position:absolute;left:0;right:0;top:%.2fmm;border-top:0.25mm dotted #c3c9d3\"></div>"
            % (top, mid, base, low))
        spans = "".join(self.he(t, st, "%smm" % size_mm, "margin-left:%smm" % gap_mm) for t, st in items)
        w = ("width:%smm;" % width_mm) if width_mm else ""
        return ("<div style=\"position:relative;height:%.2fmm;%s\">%s"
                "<div style=\"position:absolute;right:0;top:0;direction:rtl;line-height:%.2fmm\">%s</div>"
                "</div>" % (line_h, w, rules, line_h, spans))


# ---------- pages ----------

def _label(text, size="9pt", color=SOFT, extra=""):
    return "<div style=\"font-size:%s;color:%s;%s\">%s</div>" % (size, color, extra, html.escape(text))


def chart_page(ctx, page, title, foot_left):
    """The Alef-Bet chart in Arrows: 27 cells, right to left, 6 per row."""
    w, h = PAGE_SIZES[page]
    cols = 6
    rows = 5
    cell_w = (w - 32) / cols
    cell_h = (h - 28 - 28) / rows
    size = min(cell_h / (ctx.line + 0.22), cell_w / 0.72)
    cells = []
    for ch, name in zip(LETTERS, NAMES):
        cells.append(
            "<div style=\"width:%.2fmm;height:%.2fmm;display:flex;flex-direction:column;"
            "align-items:center;justify-content:center;border:0.3mm solid #e4e0d6;"
            "border-radius:2mm;background:#fff\">%s%s</div>"
            % (cell_w - 2, cell_h - 2, ctx.he(ch, "Arrows", "%.2fmm" % size),
               _label(name, "8pt", SOFT, "margin-top:0.5mm")))
    grid = ("<div style=\"display:flex;flex-wrap:wrap;direction:rtl;gap:2mm;margin-top:4mm\">%s</div>"
            % "".join(cells))
    head = ("<div style=\"display:flex;justify-content:space-between;align-items:baseline\">"
            "<div style=\"font-size:17pt;font-weight:700\">%s</div>%s</div>"
            % (html.escape(title), _label("Numbers show the stroke order; arrows show the direction.")))
    foot = "<div class=\"foot\"><span>%s</span><span>Alef Bet Steps - Arrows</span></div>" % html.escape(foot_left)
    return "<section class=\"page\">%s%s%s</section>" % (head, grid, foot)


def practice_page(ctx, page, title, foot_left, rows=None):
    """Rows of one Arrows letter, one Dotted Start letter and four Dotted letters."""
    w, h = PAGE_SIZES[page]
    rows = rows or [(c, 4) for c in LETTERS[:8]]
    usable = h - 28 - 30
    size = min(usable / len(rows) / (ctx.line + 0.3), 19.0)
    body = []
    for text, copies in rows:
        items = [(text, "Arrows"), (text, "DottedStart")] + [(text, "Dotted")] * copies
        body.append("<div style=\"margin-top:%.2fmm\">%s</div>"
                    % (0.3 * size, ctx.guide_row(items, size, gap_mm=0.45 * size)))
    head = ("<div style=\"display:flex;justify-content:space-between;align-items:baseline\">"
            "<div style=\"font-size:17pt;font-weight:700\">%s</div>%s</div>"
            % (html.escape(title), _label("Name: ______________________", "10pt", INK)))
    sub = _label("Trace the arrows first, then the big start dot, then the dotted letters.", "9pt",
                 SOFT, "margin-top:1mm")
    foot = "<div class=\"foot\"><span>%s</span><span>Alef Bet Steps</span></div>" % html.escape(foot_left)
    return "<section class=\"page\">%s%s%s%s</section>" % (head, sub, "".join(body), foot)


def _licence_html():
    """LICENSE.txt word for word, one paragraph per clause (its hard line wraps joined)."""
    paras, cur = [], ""
    for line in LICENSE.strip("\n").split("\n"):
        if line.startswith("   ") and cur:
            cur += " " + line.strip()
        else:
            if cur:
                paras.append(cur)
            cur = line
    paras.append(cur)
    return "".join("<p style=\"margin-top:1.5mm\">%s</p>" % html.escape(p) for p in paras)


def specimen(ctx):
    styles = [("Dotted", "Dotted", "Each letter as a dotted line along the pen path."),
              ("DottedStart", "Dotted Start", "The same, with a large dot where each stroke begins."),
              ("Arrows", "Arrows", "Dotted letters with small numbered arrows for stroke order and direction.")]
    blocks = []
    for st, name, desc in styles:
        blocks.append(
            "<div style=\"margin-top:7mm;padding:4mm 5mm;background:#fff;border:0.3mm solid #e4e0d6;"
            "border-radius:2mm\"><div style=\"display:flex;justify-content:space-between;align-items:baseline;"
            "gap:6mm\"><div style=\"font-size:13pt;font-weight:700;white-space:nowrap\">Alef Bet Steps %s</div>"
            "%s</div>"
            "<div style=\"text-align:right;margin-top:2mm\">%s</div>"
            "<div style=\"text-align:right\">%s</div></div>"
            % (name, _label(desc), ctx.he(LETTERS[:14], st, "18mm", "letter-spacing:1.2mm"),
               ctx.he(LETTERS[14:], st, "18mm", "letter-spacing:1.2mm")))
    p1 = ("<section class=\"page\"><div style=\"font-size:30pt;font-weight:700\">Alef Bet Steps</div>"
          "%s%s%s<div class=\"foot\"><span>Specimen, page 1 of 4</span><span>Version 1.000</span></div>"
          "</section>" % (_label("Hebrew tracing font family: Dotted, Dotted Start, Arrows", "13pt", INK,
                                 "margin-top:1mm"),
                          _label("22 letters and 5 final forms, digits 0-9, maqaf, geresh, gershayim, "
                                 "full stop and comma. All three styles have the same letter widths.",
                                 "9.5pt", SOFT, "margin-top:2mm"), "".join(blocks)))
    word_rows = []
    letter_rows = [("א", 4), ("ל", 4), ("ש", 4)]
    for wd in WORDS:
        word_rows.append((wd, 1))
    p2 = practice_page(ctx, "A4", "Sample worksheet page", "Specimen, page 2 of 4",
                       rows=letter_rows + word_rows)
    glyph_rows = []
    extra = ["0123456789", "\u05be", "\u05f3", "\u05f4", ".", ","]
    for st, name, _ in styles:
        cells = "".join("<span style=\"margin-left:7mm\">%s</span>" % ctx.he(t, st, "14mm", "letter-spacing:1mm")
                        for t in extra)
        glyph_rows.append(
            "<div style=\"margin-top:5mm\">%s<div style=\"direction:rtl;text-align:right\">%s</div></div>"
            % (_label(name, "10pt", INK, "font-weight:700"), cells))
    names = _label("Shown right to left: digits 0-9, maqaf (the high hyphen), geresh, gershayim, full stop, "
                   "comma.", "9pt", SOFT, "margin-top:3mm")
    sample_words = ("<div style=\"margin-top:8mm\">%s<div style=\"text-align:right;margin-top:2mm\">%s</div>"
                    "<div style=\"text-align:right\">%s</div></div>"
                    % (_label("Words and abbreviations", "10pt", INK, "font-weight:700"),
                       ctx.he("שלום ילדים", "Dotted", "14mm"),
                       ctx.he("בית־ספר צה״ל", "DottedStart", "14mm")))
    missing = ("<div style=\"margin-top:10mm;padding:4mm 5mm;border:0.4mm solid #d9b8b0;border-radius:2mm;"
               "background:#fff\"><div style=\"font-size:11pt;font-weight:700\">Not included in this version"
               "</div><div style=\"font-size:10pt;margin-top:1.5mm\">Vowel points (niqqud), script "
               "letters (ktav yad), lined guide styles. The guide lines in the worksheets are drawn by "
               "the page, not by the fonts.</div></div>")
    p3 = ("<section class=\"page\"><div style=\"font-size:17pt;font-weight:700\">Digits and punctuation"
          "</div>%s%s%s%s<div class=\"foot\"><span>Specimen, page 3 of 4</span><span>Alef Bet Steps</span>"
          "</div></section>" % ("".join(glyph_rows), names, sample_words, missing))
    install = ("<div style=\"font-size:13pt;font-weight:700;margin-top:9mm\">Install</div>"
               "<ul style=\"font-size:10pt;line-height:1.5;margin:2mm 0 0 5mm\">"
               "<li>Windows: right-click each font file and choose Install. Restart the app.</li>"
               "<li>macOS: double-click each font file and press Install Font in Font Book.</li>"
               "<li>Linux: copy the files to ~/.local/share/fonts and run fc-cache -f.</li>"
               "<li>Install one format only: OTF or TTF.</li>"
               "<li>Microsoft Word: if Hebrew text does not change font, set it under Format &gt; Font "
               "&gt; Complex scripts.</li>"
               "<li>Google Docs cannot use fonts installed on your computer.</li></ul>")
    p4 = ("<section class=\"page\"><div style=\"font-size:17pt;font-weight:700\">Licence</div>"
          "<div style=\"font-size:10pt;line-height:1.55;margin-top:4mm;padding:4mm 5mm;background:#fff;"
          "border:0.3mm solid #e4e0d6;border-radius:2mm\">%s</div>%s<div class=\"foot\"><span>Specimen, page "
          "4 of 4</span><span>Alef Bet Steps</span></div></section>" % (_licence_html(), install))
    return ctx.doc(p1 + p2 + p3 + p4, page="A4", title="Alef Bet Steps specimen")


def worksheet(ctx, page):
    body = (chart_page(ctx, page, "Hebrew Alef-Bet", "Sample worksheet, page 1 of 2")
            + practice_page(ctx, page, "Practice: alef to het", "Sample worksheet, page 2 of 2"))
    return ctx.doc(body, page=page, title="Alef Bet Steps sample worksheet")


def free_sample(ctx):
    ctx = ctx.as_vector()  # given away free: no Alef Bet Steps font may be embedded
    note = ("<section class=\"page\"><div style=\"font-size:20pt;font-weight:700;margin-top:30mm\">"
            "Letters from the Alef Bet Steps fonts</div>"
            "<div style=\"font-size:11pt;line-height:1.6;margin-top:6mm;max-width:150mm\">"
            "The letters on these pages are the letters of Alef Bet Steps, a family of three Hebrew "
            "tracing fonts: Dotted, Dotted Start and Arrows. With the fonts installed you can type your own "
            "worksheets with any letters and words, in any app that uses installed fonts.</div>"
            "<div style=\"font-size:11pt;line-height:1.6;margin-top:4mm;max-width:150mm\">"
            "The font family (OTF and TTF files, a printable specimen and sample worksheets in A4 "
            "and US Letter) is sold in the same shop as this free sample.</div>"
            "<div style=\"margin-top:10mm;text-align:right\">%s</div>"
            "<div style=\"text-align:right\">%s</div>"
            "<div style=\"text-align:right\">%s</div>"
            "<div style=\"font-size:9pt;color:%s;margin-top:10mm\">This free sample may be printed "
            "and copied for personal and classroom use. It contains no Alef Bet Steps font files: "
            "its Hebrew letters are printed as drawn shapes, not as text.</div>"
            "<div class=\"foot\"><span>Free sample, page 3 of 3</span><span>Alef Bet Steps</span></div>"
            "</section>" % (ctx.he("אבג", "Dotted", "22mm"),
                            ctx.he("אבג", "DottedStart", "22mm"),
                            ctx.he("אבג", "Arrows", "22mm"), SOFT))
    body = (chart_page(ctx, "A4", "Hebrew Alef-Bet", "Free sample, page 1 of 3")
            + practice_page(ctx, "A4", "Practice: alef to het", "Free sample, page 2 of 3") + note)
    return ctx.doc(body, page="A4", title="Alef Bet Steps free sample")


# ---------- cover images (px) ----------

def _px_doc(ctx, w, h, inner):
    css = ("html,body{width:%dpx;height:%dpx;overflow:hidden}"
           ".cv{position:relative;width:%dpx;height:%dpx;background:%s;overflow:hidden}" % (w, h, w, h, PAPER))
    return ctx.doc("<div class=\"cv\">%s</div>" % inner, extra_css=css, title="cover")


def _style_rows(ctx, text, size_px, label_px, gap_px):
    rows = []
    for st, name in (("Dotted", "Dotted"), ("DottedStart", "Dotted Start"), ("Arrows", "Arrows")):
        rows.append("<div style=\"display:flex;align-items:center;justify-content:flex-end;gap:%dpx;"
                    "margin-top:%dpx\">%s<div style=\"width:%dpx;font-size:%dpx;color:%s;text-align:left\">"
                    "%s</div></div>" % (gap_px, gap_px // 3, ctx.he(text, st, "%dpx" % size_px),
                                        label_px * 7, label_px, SOFT, name))
    return "".join(rows)


def _grid(ctx, cols, size_px, cell_w, cell_h):
    cells = "".join(
        "<div style=\"width:%dpx;height:%dpx;display:flex;align-items:center;justify-content:center;"
        "background:#fff;border:1px solid #e4e0d6;border-radius:8px\">%s</div>"
        % (cell_w, cell_h, ctx.he(ch, "Arrows", "%dpx" % size_px)) for ch in LETTERS)
    return ("<div style=\"display:grid;grid-template-columns:repeat(%d,%dpx);gap:10px;direction:rtl;"
            "justify-content:center\">%s</div>" % (cols, cell_w, cells))


def cover_1(ctx):
    left = ("<div style=\"position:absolute;left:64px;top:96px;width:470px\">"
            "<div style=\"font-size:64px;font-weight:700;line-height:1.05\">Alef Bet Steps</div>"
            "<div style=\"font-size:30px;margin-top:18px\">Hebrew tracing font family</div>"
            "<div style=\"font-size:21px;color:%s;margin-top:30px;line-height:1.6\">Dotted, Dotted Start "
            "and Arrows<br>22 letters, 5 final forms, digits 0-9<br>OTF and TTF</div></div>" % SOFT)
    right = ("<div style=\"position:absolute;right:56px;top:70px;width:640px\">%s</div>"
             % _style_rows(ctx, "אבג", 150, 22, 30))
    return _px_doc(ctx, 1280, 720, left + right)


def cover_2(ctx):
    head = ("<div style=\"text-align:center;padding-top:26px;font-size:30px;font-weight:700\">"
            "All 27 letters in the Arrows style</div>"
            "<div style=\"text-align:center;font-size:18px;color:%s;margin-top:6px\">Numbers show the stroke "
            "order, arrows the direction</div>" % SOFT)
    grid = "<div style=\"margin-top:22px\">%s</div>" % _grid(ctx, 9, 112, 128, 168)
    return _px_doc(ctx, 1280, 720, head + grid)


def cover_3(ctx, page_html_body):
    # the practice page itself, scaled down onto the cover
    scale = 0.56
    page = ("<div style=\"position:absolute;left:70px;top:44px;width:%.0fpx;height:%.0fpx;overflow:hidden;"
            "box-shadow:0 6px 24px rgba(29,36,51,0.18);background:%s\"><div style=\"transform:scale(%s);"
            "transform-origin:0 0\">%s</div></div>"
            % (794 * scale, 1123 * scale, PAPER, scale, page_html_body))
    text = ("<div style=\"position:absolute;left:600px;top:150px;width:610px\">"
            "<div style=\"font-size:46px;font-weight:700;line-height:1.15\">Type your own Hebrew "
            "tracing worksheets</div><div style=\"font-size:22px;color:%s;margin-top:24px;line-height:1.6\">"
            "Sample worksheets included, A4 and US Letter.<br>The page shown here was typed with the three "
            "fonts.</div></div>" % SOFT)
    return _px_doc(ctx, 1280, 720, page + text)


def thumb(ctx):
    inner = ("<div style=\"position:absolute;left:0;right:0;top:40px;text-align:center\">%s</div>"
             "<div style=\"position:absolute;left:0;right:0;bottom:46px;text-align:center;font-size:44px;"
             "font-weight:700\">Alef Bet Steps</div>" % ctx.he("א", "Arrows", "400px"))
    return _px_doc(ctx, 600, 600, inner)


def square_1(ctx):
    head = ("<div style=\"text-align:center;padding-top:80px\"><div style=\"font-size:104px;font-weight:700\">"
            "Alef Bet Steps</div><div style=\"font-size:50px;margin-top:14px\">Hebrew tracing font family</div>"
            "</div>")
    rows = ("<div style=\"position:absolute;left:120px;right:160px;top:330px\">%s</div>"
            % _style_rows(ctx, "אבג", 300, 40, 36))
    foot = ("<div style=\"position:absolute;left:0;right:0;bottom:90px;text-align:center;font-size:36px;"
            "color:%s\">22 letters, 5 final forms, digits 0-9. OTF and TTF.</div>" % SOFT)
    return _px_doc(ctx, 1600, 1600, head + rows + foot)


def square_2(ctx):
    head = ("<div style=\"text-align:center;padding-top:70px;font-size:60px;font-weight:700\">"
            "All 27 letters, Arrows style</div>")
    grid = "<div style=\"margin-top:50px\">%s</div>" % _grid(ctx, 6, 175, 210, 228)
    foot = ("<div style=\"position:absolute;left:0;right:0;bottom:70px;text-align:center;font-size:34px;"
            "color:%s\">Also included: Dotted and Dotted Start, with the same letter widths.</div>" % SOFT)
    return _px_doc(ctx, 1600, 1600, head + grid + foot)


HE_SPAN = re.compile(r'<span class="he [^"]*"[^>]*>[^<]*</span>')
HEBREW_CHAR = re.compile("[\u0590-\u05ff]")


def stray_hebrew(page_html):
    """Hebrew characters outside the font spans (they would render in a fallback font)."""
    return sorted(set(HEBREW_CHAR.findall(HE_SPAN.sub("", page_html))))


COVERS = [("cover-1.png", 1280, 720), ("cover-2.png", 1280, 720), ("cover-3.png", 1280, 720),
          ("thumb.png", 600, 600), ("square-1.png", 1600, 1600), ("square-2.png", 1600, 1600)]


def cover_pages(ctx):
    practice = practice_page(ctx, "A4", "Practice: alef to het", "Sample worksheet")
    # the scaled page needs the page CSS rules
    page_css = ("<style>.page{width:210mm;height:297mm;padding:14mm 16mm;position:relative;overflow:hidden}"
                ".foot{position:absolute;left:16mm;right:16mm;bottom:8mm;font-size:8pt;color:%s;"
                "display:flex;justify-content:space-between}</style>" % SOFT)
    return {
        "cover-1.png": cover_1(ctx),
        "cover-2.png": cover_2(ctx),
        "cover-3.png": cover_3(ctx, page_css + practice),
        "thumb.png": thumb(ctx),
        "square-1.png": square_1(ctx),
        "square-2.png": square_2(ctx),
    }
