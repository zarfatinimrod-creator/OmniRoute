"""Vendored OFL Hebrew fonts: @font-face CSS, licences and glyph coverage checks."""

import functools
import os
import pathlib

from . import FONTS_DIR

# key -> (CSS family name, [(file, weight or "lo hi")], display name)
FONTS = {
    "heebo": ("Inv Heebo", [("heebo/Heebo[wght].ttf", "100 900")], "Heebo"),
    "assistant": ("Inv Assistant", [("assistant/Assistant[wght].ttf", "200 800")], "Assistant"),
    "rubik": ("Inv Rubik", [("rubik/Rubik[wght].ttf", "300 900")], "Rubik"),
    "frankruhllibre": (
        "Inv Frank Ruhl Libre",
        [("frankruhllibre/FrankRuhlLibre[wght].ttf", "300 900")],
        "Frank Ruhl Libre",
    ),
    "davidlibre": (
        "Inv David Libre",
        [
            ("davidlibre/DavidLibre-Regular.ttf", "400"),
            ("davidlibre/DavidLibre-Medium.ttf", "500"),
            ("davidlibre/DavidLibre-Bold.ttf", "700"),
        ],
        "David Libre",
    ),
    "suezone": ("Inv Suez One", [("suezone/SuezOne-Regular.ttf", "400")], "Suez One"),
    "secularone": ("Inv Secular One", [("secularone/SecularOne-Regular.ttf", "400")], "Secular One"),
    "bellefair": ("Inv Bellefair", [("bellefair/Bellefair-Regular.ttf", "400")], "Bellefair"),
    "notoserifhebrew": (
        "Inv Noto Serif Hebrew",
        [("notoserifhebrew/NotoSerifHebrew[wdth,wght].ttf", "100 900")],
        "Noto Serif Hebrew",
    ),
    "varelaround": ("Inv Varela Round", [("varelaround/VarelaRound-Regular.ttf", "400")], "Varela Round"),
    "fredoka": ("Inv Fredoka", [("fredoka/Fredoka[wdth,wght].ttf", "300 700")], "Fredoka"),
}

# Full niqqud coverage (18/18 marks) - used when a field's niqqud is missing from its font.
NIQQUD_FALLBACK = "frankruhllibre"
# tried in order when a design font cannot draw a mark (Noto Serif Hebrew covers every point)
NIQQUD_FALLBACKS = (NIQQUD_FALLBACK, "notoserifhebrew")
GERSH_ASCII = {"״": '"', "׳": "'"}


def font_path(rel):
    return os.path.join(FONTS_DIR, rel)


def css_family(key):
    return FONTS[key][0]


STATIC_WEIGHTS = (200, 300, 400, 500, 600, 700, 800)


def cache_dir():
    """Where static instances of the variable fonts are kept (outside the code folder)."""
    d = os.environ.get("INV_FONT_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "invitation-fonts")
    os.makedirs(d, exist_ok=True)
    return d


def static_instance(rel, weight):
    """A static TTF of a variable font at one weight (fontTools instancer).

    Chromium embeds static fonts in the PDF as CID TrueType; variable fonts would become Type 3,
    which print shops often reject. Instances are cached, never committed.
    """
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    src = font_path(rel)
    stem = os.path.splitext(os.path.basename(rel))[0].replace("[", "_").replace("]", "").replace(",", "_")
    dst = os.path.join(cache_dir(), f"{stem}-{weight}-{int(os.path.getmtime(src))}.ttf")
    if not os.path.exists(dst):
        font = TTFont(src)
        loc = {"wght": weight}
        if any(a.axisTag == "wdth" for a in font["fvar"].axes):
            loc["wdth"] = 100
        inst = instancer.instantiateVariableFont(font, loc)
        tmp = dst + ".tmp"
        inst.save(tmp)
        os.replace(tmp, dst)
    return dst


def font_face_css(keys):
    """@font-face rules (absolute file:// URLs) for the given font keys.

    Variable fonts are declared as one static instance per weight in their range.
    """
    out = []
    rule = "@font-face{font-family:'%s';src:url('%s') format('truetype');font-weight:%s;font-style:normal;font-display:block;}"
    for key in sorted(set(keys)):
        fam, files, _ = FONTS[key]
        for rel, weight in files:
            if " " in weight:  # variable font: "lo hi"
                lo, hi = (int(x) for x in weight.split())
                for w in STATIC_WEIGHTS:
                    if lo <= w <= hi:
                        url = pathlib.Path(static_instance(rel, w)).as_uri()
                        out.append(rule % (fam, url, w))
            else:
                out.append(rule % (fam, pathlib.Path(font_path(rel)).as_uri(), weight))
    return "\n".join(out)


@functools.lru_cache(maxsize=None)
def cmap(key):
    """Union of code points over every file of a family (fontTools, MIT)."""
    from fontTools.ttLib import TTFont

    cps = set()
    for rel, _ in FONTS[key][1]:
        font = TTFont(font_path(rel), lazy=True)
        cps |= set(font.getBestCmap().keys())
        font.close()
    return frozenset(cps)


def missing_chars(key, text):
    """Characters of text the font cannot draw (spaces and controls ignored)."""
    cps = cmap(key)
    return sorted({ch for ch in text if not ch.isspace() and ord(ch) >= 32 and ord(ch) not in cps})


def licence_rows():
    """(display name, folder, licence file) for every vendored family."""
    rows = []
    for key, (_, files, name) in sorted(FONTS.items()):
        folder = files[0][0].split("/")[0]
        rows.append((name, folder, os.path.join(folder, "OFL.txt")))
    return rows
