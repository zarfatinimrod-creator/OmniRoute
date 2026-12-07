"""A reportlab canvas with a drawing log.

Every text the books draw goes through Doc.text (English, embedded Liberation fonts) or
Doc.heb (Hebrew, shaped paths), and is logged with its page, size, position and role. The
verifier reads the log back: font sizes (check 15), grid letters (check 10), what is on
which page.
"""
import json
import os

from reportlab.lib.colors import CMYKColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

LIBERATION_DIRS = ("/usr/share/fonts/truetype/liberation", "/usr/share/fonts/liberation",
                   "/usr/share/fonts/truetype/liberation2")
ENGLISH = {
    "sans": "LiberationSans-Regular.ttf",
    "sans-bold": "LiberationSans-Bold.ttf",
    "sans-italic": "LiberationSans-Italic.ttf",
    "serif": "LiberationSerif-Regular.ttf",
    "serif-bold": "LiberationSerif-Bold.ttf",
    "serif-italic": "LiberationSerif-Italic.ttf",
}
PT = 72.0


def liberation_dir():
    env = os.environ.get("HEBBOOKS_LIBERATION")
    for folder in ((env,) if env else ()) + LIBERATION_DIRS:
        if folder and os.path.exists(os.path.join(folder, ENGLISH["sans"])):
            return folder
    raise FileNotFoundError("Liberation fonts not found; set HEBBOOKS_LIBERATION")


_registered = set()


def register_english():
    folder = liberation_dir()
    for key, name in ENGLISH.items():
        face = "HB-" + key
        if face not in _registered:
            pdfmetrics.registerFont(TTFont(face, os.path.join(folder, name)))
            _registered.add(face)


def face(key):
    return "HB-" + key


def string_width(text, key, size):
    register_english()
    return pdfmetrics.stringWidth(text, face(key), size)


def grey(level):
    """Grey ink as CMYK black (K only), so the interior stays black-ink."""
    return CMYKColor(0, 0, 0, level)


class Doc:
    """Pages of one fixed size with mirrored margins (inside margin at the spine)."""

    def __init__(self, path, width_in, height_in, inside_in, outside_in, top_in, bottom_in,
                 title="", author=""):
        register_english()
        self.path = path
        self.w, self.h = width_in * PT, height_in * PT
        self.inside, self.outside = inside_in * PT, outside_in * PT
        self.top, self.bottom = top_in * PT, bottom_in * PT
        self.c = rl_canvas.Canvas(path, pagesize=(self.w, self.h), pageCompression=1,
                                  initialFontName=face("sans"))
        self.c.setTitle(title)
        self.c.setAuthor(author)
        self.c.setCreator("hebbooks")
        self.page = 1
        self.log = []
        self.page_roles = {}
        self.page_meta = {}
        self._fresh = True
        self.ink(1.0)

    # ------------------------------------------------------------------ pages
    def live(self, page=None):
        """(x0, y0, x1, y1) of the live area of a page (odd pages have the spine left)."""
        page = page or self.page
        if page % 2 == 1:
            x0, x1 = self.inside, self.w - self.outside
        else:
            x0, x1 = self.outside, self.w - self.inside
        return x0, self.bottom, x1, self.h - self.top

    def role(self, name, **meta):
        self.page_roles[self.page] = name
        if meta:
            self.page_meta[self.page] = meta

    def next_page(self):
        self.c.showPage()
        self.page += 1
        self.ink(1.0)

    def ink(self, level):
        self.c.setFillColor(grey(level))
        self.c.setStrokeColor(grey(level))

    # ------------------------------------------------------------------ text
    def text(self, x, y, s, size, key="sans", align="left", role="text", level=1.0,
             extra=None):
        """English text at baseline y; returns its width. extra: more fields for the log."""
        s = str(s)
        width = pdfmetrics.stringWidth(s, face(key), size)
        if align == "right":
            x -= width
        elif align == "center":
            x -= width / 2.0
        self.c.setFillColor(grey(level))
        self.c.setFont(face(key), size)
        self.c.drawString(x, y, s)
        self.c.setFillColor(grey(1.0))
        item = {"page": self.page, "kind": "en", "text": s, "size": size, "x": round(x, 2),
                "y": round(y, 2), "w": round(width, 2), "role": role}
        if extra:
            item.update(extra)
        self.log.append(item)
        return width

    def heb(self, font, x, y, s, size, align="left", role="heb", level=1.0, extra=None,
            mode="fill", line=0.6):
        """Hebrew run as shaped paths at baseline y; returns its width. mode="outline"
        strokes the outline (tracing letters) instead of filling it."""
        self.c.setFillColor(grey(level))
        self.c.setStrokeColor(grey(level))
        self.c.setLineWidth(line)
        left = font.draw(self.c, s, x, y, size, align, mode=mode)
        self.c.setFillColor(grey(1.0))
        self.c.setStrokeColor(grey(1.0))
        width = font.width(s, size)
        item = {"page": self.page, "kind": "he", "text": s, "size": size, "x": round(left, 2),
                "y": round(y, 2), "w": round(width, 2), "role": role, "font": font.label}
        if extra:
            item.update(extra)
        self.log.append(item)
        return width

    def wrap(self, x, y, width, s, size, key="sans", leading=None, role="text", align="left"):
        """Wrapped English paragraph from baseline y downwards; returns the y after it."""
        leading = leading or size * 1.3
        line = ""
        for word in s.split():
            trial = (line + " " + word).strip()
            if pdfmetrics.stringWidth(trial, face(key), size) <= width or not line:
                line = trial
            else:
                self.text(x if align == "left" else x + width / 2.0, y, line, size, key,
                          align=align, role=role)
                y -= leading
                line = word
        if line:
            self.text(x if align == "left" else x + width / 2.0, y, line, size, key, align=align,
                      role=role)
            y -= leading
        return y

    def folio(self, size=12):
        """Page number centred at the foot of the live area."""
        x0, y0, x1, _ = self.live()
        self.text((x0 + x1) / 2.0, y0 + 2, str(self.page), size, "sans", align="center",
                  role="folio")

    # ------------------------------------------------------------------ output
    def save(self, log_path=None):
        self.c.save()
        if log_path:
            with open(log_path, "w", encoding="utf-8") as out:
                json.dump({"pages": self.page, "size": [self.w, self.h],
                           "margins": [self.inside, self.outside, self.top, self.bottom],
                           "roles": self.page_roles, "meta": self.page_meta, "log": self.log},
                          out, ensure_ascii=False)
        return self.page
