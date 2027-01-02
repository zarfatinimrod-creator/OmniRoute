"""Fonts: pinned files from the google/fonts repository, checked by SHA-256.

Andika (made by SIL for beginning readers) sets every English word; Noto Sans Hebrew
is never embedded as a font: its glyph outlines are drawn as paths (abooks/hebrew.py).
Both are SIL Open Font License 1.1. The files are downloaded at build time into a
font folder outside the repository and never committed.
"""
import hashlib
import os
import urllib.request

COMMIT = "4662aa00aa3cbe69de11428b65ead922c2ab9683"
BASE = "https://raw.githubusercontent.com/google/fonts/%s/ofl/" % COMMIT

# local name: (path in google/fonts, sha256 or None for licence texts)
FILES = {
    "Andika-Regular.ttf": ("andika/Andika-Regular.ttf",
                           "202b96b1f174a4a43baefe885b40dacacb81786755efd08ed4b7704e79c45515"),
    "Andika-Bold.ttf": ("andika/Andika-Bold.ttf",
                        "4361126189a2d0e0da66999352db58aaf1b4ca940faf8a8239d725f8303d890d"),
    "NotoSansHebrew-Variable.ttf": ("notosanshebrew/NotoSansHebrew%5Bwdth%2Cwght%5D.ttf",
                                    "7ef36a2c3593758cdb622e1bdef4f84523e92fbc3ccc667438dd80ff54c2de88"),
    "Andika-OFL.txt": ("andika/OFL.txt", None),
    "NotoSansHebrew-OFL.txt": ("notosanshebrew/OFL.txt", None),
}
# other spellings the same files may have in a folder the user points at
ALIASES = {"NotoSansHebrew-Variable.ttf": ["NotoSansHebrew[wdth,wght].ttf"]}

REGULAR, BOLD = "Andika", "Andika-Bold"


class FontError(Exception):
    pass


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def locate(folder, name):
    for candidate in [name] + ALIASES.get(name, []):
        path = os.path.join(folder, candidate)
        if os.path.exists(path):
            return path
    return None


def verify(folder):
    """{name: path} of the font files in `folder`; raises FontError if one is missing
    or its hash differs from the pinned one."""
    found = {}
    for name, (_, digest) in FILES.items():
        path = locate(folder, name)
        if path is None:
            if digest is None:
                continue
            raise FontError("%s missing in %s" % (name, folder))
        if digest and sha256(path) != digest:
            raise FontError("%s does not match the pinned SHA-256" % path)
        found[name] = path
    return found


def ensure(folder, download=True):
    """Make sure the pinned fonts are in `folder`, downloading what is missing."""
    os.makedirs(folder, exist_ok=True)
    for name, (remote, digest) in FILES.items():
        if locate(folder, name):
            continue
        if not download:
            raise FontError("%s missing in %s (no download allowed)" % (name, folder))
        target = os.path.join(folder, name)
        with urllib.request.urlopen(BASE + remote, timeout=60) as response:
            data = response.read()
        if digest and hashlib.sha256(data).hexdigest() != digest:
            raise FontError("downloaded %s does not match the pinned SHA-256" % name)
        with open(target, "wb") as handle:
            handle.write(data)
    return verify(folder)


_registered = {}


def register(paths):
    """Register Andika with reportlab (embedded as subsets). Returns the font names."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for face, name in ((REGULAR, "Andika-Regular.ttf"), (BOLD, "Andika-Bold.ttf")):
        if _registered.get(face) != paths[name]:
            pdfmetrics.registerFont(TTFont(face, paths[name]))
            _registered[face] = paths[name]
    return REGULAR, BOLD


_ink = {}


def ink_band(face, text, size):
    """(lowest, highest) ink of `text` set in the registered face at `size`, in pt from
    the baseline, read from the glyph outlines (a font's ascent and descent leave room
    for accents the text may not have)."""
    from fontTools.ttLib import TTFont as FTFont
    from reportlab.pdfbase import pdfmetrics

    path = pdfmetrics.getFont(face).face.filename
    if path not in _ink:
        f = FTFont(path)
        _ink[path] = (f["head"].unitsPerEm, f.getBestCmap(), f["glyf"])
    upm, cmap, glyf = _ink[path]
    lo, hi = 0.0, 0.0
    for ch in text:
        g = glyf[cmap[ord(ch)]] if ord(ch) in cmap else None
        if g is not None and g.numberOfContours:
            if not hasattr(g, "yMin"):
                g.recalcBounds(glyf)
            lo, hi = min(lo, g.yMin), max(hi, g.yMax)
    return lo * size / upm, hi * size / upm


def default_folder():
    """A font folder given by the environment, if any (tests use it to find fonts)."""
    return os.environ.get("ACTIVITY_FONT_DIR")
