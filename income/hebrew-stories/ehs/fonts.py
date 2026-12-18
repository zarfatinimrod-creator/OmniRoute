"""The pinned Noto Serif Hebrew variable font and its static, subset instances.

The variable font and its OFL.txt are the same files income/hebrew-books uses (same commit,
same SHA-256, rows copied into data/pins.tsv). They live in a cache folder given on the
command line (--data-dir or $EHS_DATA), never in this repository. Static instances
(wght 400 and 700, wdth 100) are cut with fontTools' instancer and subset to the Hebrew
block, the Hebrew presentation forms, Basic Latin and a little punctuation, keeping every
OpenType layout feature so the vowel points still attach to their letters.
"""
import hashlib
import io
import os
import urllib.request

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from . import CODE, outside_repo

PINS = os.path.join(CODE, "data", "pins.tsv")
FONTS_COMMIT = "".join("4662aa00 aa3cbe69 de11428b 65ead922 c2ab9683".split())
SOURCES = {"F": "https://raw.githubusercontent.com/google/fonts/%s/ofl/" % FONTS_COMMIT}
VF, OFL = "NotoSerifHebrew-VF.ttf", "NotoSerifHebrew-OFL.txt"
FAMILY = "EHS Noto Serif Hebrew"
WEIGHTS = (400, 700)
UNICODES = (list(range(0x0590, 0x0600)) + list(range(0xFB1D, 0xFB50)) +
            list(range(0x20, 0x7F)) + [0xA0, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D,
                                       0x2026, 0x20AA])
FIXED_TIME = 3_880_000_000   # head.created/modified in seconds since 1904: a fixed value


class FontError(RuntimeError):
    pass


def pins():
    """[(name, url, sha256)] from data/pins.tsv."""
    rows = []
    with open(PINS, encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#") or not line.strip():
                continue
            name, source, digest = line.rstrip("\n").split("\t")
            base, rel = source.split(":", 1)
            rows.append((name, SOURCES[base] + rel, "".join(digest.split())))
    return rows


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def ensure(data_dir, fetch=True):
    """{name: path} of the pinned files, downloaded when missing; a hash mismatch stops."""
    data_dir = outside_repo(data_dir, "data")
    paths = {}
    for name, url, digest in pins():
        path = os.path.join(data_dir, name)
        if not os.path.exists(path):
            if not fetch:
                raise FontError("missing %s in the data folder" % name)
            os.makedirs(data_dir, exist_ok=True)
            with urllib.request.urlopen(url, timeout=120) as response:
                body = response.read()
            with open(path + ".part", "wb") as out:
                out.write(body)
            os.replace(path + ".part", path)
        if sha256(path) != digest:
            raise FontError("%s does not match its pinned SHA-256" % name)
        paths[name] = path
    return paths


def static_subset(vf_path, weight):
    """Bytes of a static, subset TrueType instance; the same input gives the same bytes."""
    font = instancer.instantiateVariableFont(TTFont(vf_path), {"wght": weight, "wdth": 100})
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.notdef_outline = True
    options.recalc_timestamp = False
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=UNICODES)
    subsetter.subset(font)
    set_style(font, weight)
    font["head"].created = font["head"].modified = FIXED_TIME
    font.recalcTimestamp = False
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


BOLD_NAMES = {2: "Bold", 3: "2.004;GOOG;NotoSerifHebrew-Bold", 4: "Noto Serif Hebrew Bold",
              6: "NotoSerifHebrew-Bold"}


def set_style(font, weight):
    """Make the 700 instance say it is Bold: the instancer keeps the default (Regular) names
    and bits, so both embedded faces would share one PostScript name and a reader or the
    Kindle converter that matches fonts by name could drop one of them."""
    if weight != 700:
        return
    for record in font["name"].names:
        if record.nameID in BOLD_NAMES:
            record.string = BOLD_NAMES[record.nameID]
        elif record.nameID == 17:
            record.string = "Bold"
    font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~0x40) | 0x20
    font["head"].macStyle |= 0x01


def instances(data_dir):
    """{weight: font bytes} for both weights, plus the OFL text: (dict, str, vf sha256)."""
    paths = ensure(data_dir)
    with open(paths[OFL], encoding="utf-8") as handle:
        ofl = handle.read()
    return ({w: static_subset(paths[VF], w) for w in WEIGHTS}, ofl, sha256(paths[VF]))


def font_file_name(weight):
    return "EHSNotoSerifHebrew-%d.ttf" % weight
