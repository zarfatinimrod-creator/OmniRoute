"""Acceptance checks A1-A19 (spec section 6) on the real output of build.py.

python3 verify.py OUT --source SRC --data-dir DATA --epubcheck JAR

Prints one PASS/FAIL line per check (A1 ... A19), writes them to OUT/verify.txt with the
EPUBCheck reports next to it, and exits 1 when any check fails. Read-only towards the
repository: the only git command is `git status --porcelain` (A17).
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
import uuid
import xml.etree.ElementTree as ET  # parses only files this package generated
import zipfile

from fontTools.ttLib import TTFont

from ehs import CODE, SUBTITLE, TITLE, PathError, cover, fonts, is_placeholder_author, meta, \
    outside_repo, pipeline, source, translit, vocab, xhtml
from ehs.text import CANTILLATION, consonants, has_hebrew, is_pointed, niqqud_problems, tokens

X = "{http://www.w3.org/1999/xhtml}"
OPF = "{http://www.idpf.org/2007/opf}"
DC = "{http://purl.org/dc/elements/1.1/}"
NCX = "{http://www.daisy.org/z3986/2005/ncx/}"
EPUB_TYPE = "{http://www.idpf.org/2007/ops}type"
MAX_FONT_EPUB, MAX_NOFONT_EPUB = 1_000_000, 500_000
MAX_COVER = 5_000_000
MM = 72 / 25.4
# Teaching pages: single letters and syllables, not words of the book's vocabulary.
LETTER_PAGES = {"primer.xhtml", "key.xhtml", "howto.xhtml"}
NOTO_LINE = "Copyright 2022 The Noto Project Authors"


class Report:
    def __init__(self):
        self.lines, self.failed = [], 0

    def add(self, code, ok, detail):
        line = "%s %s  %s" % ("PASS" if ok else "FAIL", code, detail)
        self.failed += 0 if ok else 1
        self.lines.append(line)
        print(line, flush=True)

    def info(self, text):
        self.lines.append("INFO " + text)
        print("INFO " + text, flush=True)


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out")
    ap.add_argument("--source", default=os.environ.get("EHS_SOURCE"))
    ap.add_argument("--data-dir", default=os.environ.get("EHS_DATA"))
    ap.add_argument("--epubcheck", required=True, help="path to epubcheck.jar (5.x)")
    ap.add_argument("--skip-tests", action="store_true", help="do not run the unit tests (A19)")
    return ap.parse_args(argv)


def xml(data):
    return ET.fromstring(data if isinstance(data, bytes) else data.encode("utf-8"))


def text_of(el):
    return "".join(el.itertext())


def classed(root, tag, cls):
    return [el for el in root.iter(X + tag) if el.get("class") == cls]


def he_elements(root):
    return [el for el in root.iter() if el.get("lang") == "he"]


def pages_of(zf):
    """{file name: xhtml text} of the text pages, in zip order."""
    return {n.split("/")[-1]: zf.read(n).decode("utf-8") for n in zf.namelist()
            if n.startswith("EPUB/text/")}


# ------------------------------------------------------------------------------ checks


def java(jar, *args):
    """(return code, output without the JVM's 'Picked up ...' environment line)."""
    run = subprocess.run(["java", "-jar", jar, *args], capture_output=True, text=True,
                         timeout=900)
    lines = (run.stdout + run.stderr).splitlines()
    return run.returncode, "\n".join(x for x in lines if not x.startswith("Picked up ")) + "\n"


def a1_epubcheck(r, out, jar, paths):
    version = re.search(r"EPUBCheck v?([\d.]+)", java(jar, "--version")[1])
    for name, path in paths.items():
        code, log = java(jar, path)
        report_name = "epubcheck-%s.txt" % ("nofont" if "nofont" in name else "font")
        with open(os.path.join(out, report_name), "w", encoding="utf-8") as handle:
            handle.write(log)
        m = re.search(r"Messages:\s*(\d+) fatals?\s*/\s*(\d+) errors?\s*/\s*(\d+) warnings?", log)
        counts = tuple(int(g) for g in m.groups()) if m else None
        clean = "No errors or warnings detected" in log
        ok = code == 0 and (counts == (0, 0, 0) or (counts is None and clean))
        r.add("A1", ok, "%s: EPUBCheck %s, fatals/errors/warnings %s (%s)" % (
            name, version.group(1) if version else "?", counts if counts else "none",
            report_name))


def a2_opf(r, zf, name):
    root = xml(zf.read("EPUB/package.opf"))
    md = root.find(OPF + "metadata")
    problems = []
    if [e.text for e in md.iter(DC + "language")] != ["en"]:
        problems.append("language is not en")
    ident = md.find(DC + "identifier").text or ""
    try:
        uuid.UUID(ident.replace("urn:uuid:", ""))
        if not ident.startswith("urn:uuid:"):
            raise ValueError
    except ValueError:
        problems.append("identifier is not a urn:uuid")
    metas = {m.get("property"): m for m in md.iter(OPF + "meta") if m.get("property")
             and not m.get("refines")}
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
                        getattr(metas.get("dcterms:modified"), "text", "") or ""):
        problems.append("no dcterms:modified")
    coll = metas.get("belongs-to-collection")
    refines = {m.get("property"): m.text for m in md.iter(OPF + "meta")
               if coll is not None and m.get("refines") == "#" + (coll.get("id") or "")}
    if coll is None or refines.get("collection-type") != "series" \
            or refines.get("group-position") != "1":
        problems.append("series collection position 1 missing")
    items = list(root.find(OPF + "manifest"))
    if not any("nav" in (i.get("properties") or "").split() for i in items):
        problems.append("no nav item")
    ncx = [i for i in items if i.get("media-type") == "application/x-dtbncx+xml"]
    spine = root.find(OPF + "spine")
    if not ncx or spine.get("toc") != ncx[0].get("id"):
        problems.append("no NCX in the spine toc")
    if spine.get("page-progression-direction") == "rtl":
        problems.append("page-progression-direction rtl")
    r.add("A2", not problems, "%s: %s" % (name, "; ".join(problems) or
                                          "en, %s, modified, series 1, nav, NCX" % ident))


def nav_entries(root):
    """[(label, href, depth)] of the toc nav in document order, and its depth."""
    toc = [n for n in root.iter(X + "nav") if n.get(EPUB_TYPE) == "toc"][0]
    out, depth = [], [0]

    def walk(ol, level):
        depth[0] = max(depth[0], level)
        for li in ol.findall(X + "li"):
            a = li.find(X + "a")
            out.append((text_of(a).strip(), a.get("href"), level))
            for sub in li.findall(X + "ol"):
                walk(sub, level + 1)

    walk(toc.find(X + "ol"), 1)
    return out, depth[0]


def a3_navigation(r, zf, name, book):
    root = xml(zf.read("EPUB/nav.xhtml"))
    entries, depth = nav_entries(root)
    problems = []
    stories = [e for e in entries if e[2] == 1 and e[0].startswith("Story ")]
    if len(stories) != len(book.stories) or len(stories) != 12:
        problems.append("%d stories in the nav" % len(stories))
    labels = [e[0] for e in entries if e[2] == 1]
    for _, _, label in xhtml.FRONT + xhtml.BACK:
        if label not in labels:
            problems.append("nav lacks %s" % label)
    if depth > 2:
        problems.append("nav depth %d" % depth)
    marks = [n for n in root.iter(X + "nav") if n.get(EPUB_TYPE) == "landmarks"]
    kinds = {a.get(EPUB_TYPE): a.get("href") for a in marks[0].iter(X + "a")} if marks else {}
    if "toc" not in kinds or kinds.get("bodymatter") != "text/" + xhtml.story_file(0):
        problems.append("landmarks toc/bodymatter missing")
    opf = xml(zf.read("EPUB/package.opf"))
    spine = [i.get("idref") for i in opf.find(OPF + "spine")]
    hrefs = {i.get("id"): i.get("href") for i in opf.find(OPF + "manifest")}
    if len(spine) < 2 or hrefs.get(spine[1]) != "text/toc.xhtml":
        problems.append("the HTML TOC is not spine item 2")
    toc = xml(zf.read("EPUB/text/toc.xhtml"))
    paras = list(toc.iter(X + "p"))
    if not paras or any(p.find(X + "a") is None for p in paras):
        problems.append("the HTML TOC has lines without links")
    ncx = xml(zf.read("EPUB/toc.ncx"))
    points = [(text_of(p.find(NCX + "navLabel")).strip(), p.find(NCX + "content").get("src"))
              for p in ncx.iter(NCX + "navPoint")]
    if points != [(label, href) for label, href, _ in entries]:
        problems.append("NCX order differs from the nav")
    orders = [int(p.get("playOrder")) for p in ncx.iter(NCX + "navPoint")]
    if orders != list(range(1, len(orders) + 1)):
        problems.append("NCX playOrder not 1..n")
    r.add("A3", not problems, "%s: %s" % (name, "; ".join(problems) or
                                          "%d nav entries, %d stories, depth %d, landmarks, TOC "
                                          "spine item 2 with %d links, NCX = nav"
                                          % (len(entries), len(stories), depth, len(paras))))


def a4_direction(r, zf, name):
    problems = []
    for n in zf.namelist():
        if n.endswith(".xhtml"):
            doc = zf.read(n).decode("utf-8")
            problems += ["%s: %s" % (n.split("/")[-1], p)
                         for p in xhtml.direction_problems(doc) +
                         xhtml.adjacent_hebrew_problems(doc)]
        elif n.endswith((".opf", ".ncx")) and has_hebrew(zf.read(n).decode("utf-8")):
            problems.append("%s holds Hebrew" % n)
    r.add("A4", not problems, "%s: %s" % (name, "; ".join(problems[:5]) or
                                          "every Hebrew character inside lang/xml:lang he + "
                                          "dir rtl; roots en; no two Hebrew items side by side "
                                          "with only punctuation between"))


CSS_RULE = re.compile(r"([^{}]+)\{([^}]*)\}")


def a5_css(r, zf, name):
    css = zf.read("EPUB/css/style.css").decode("utf-8")
    problems = []
    rules = [(sel.strip(), body) for sel, body in CSS_RULE.findall(css)]
    for sel, body in rules:
        selectors = [s.strip() for s in sel.split(",")]
        if any(re.search(r"(^|[\s>+~])body\b", s) for s in selectors):
            problems.append("a rule on body")
        if any(re.match(r"h[1-6]\b", s) for s in selectors) and "text-align" not in body:
            problems.append("heading rule without text-align: %s" % sel)
        if re.search(r"(?<![\w-])-\d", body):
            problems.append("negative value in %s" % sel)
        if re.search(r"font-size\s*:\s*[\d.]+\s*(px|pt)\b", body):
            problems.append("px/pt font size in %s" % sel)
        if re.search(r"text-align\s*:\s*right", body):
            problems.append("forced right alignment in %s" % sel)
    for n, doc in pages_of(zf).items():
        for tag in ("<table", "<script", " style="):
            if tag in doc:
                problems.append("%s in %s" % (tag.strip(), n))
    r.add("A5", not problems, "%s: %s" % (name, "; ".join(problems[:5]) or
                                          "%d CSS rules: nothing on body, headings aligned, no "
                                          "negative values, relative sizes; no table/script/"
                                          "style" % len(rules)))


def a6_fonts(r, zfs, log, font_bytes):
    zf = zfs[pipeline.EPUB_FONT]
    names = sorted(n for n in zf.namelist() if n.startswith("EPUB/fonts/"))
    expect = sorted("EPUB/fonts/" + f for f in
                    [fonts.font_file_name(w) for w in fonts.WEIGHTS] + ["OFL.txt"])
    problems = [] if names == expect else ["font files %s" % names]
    pin = {name: digest for name, _, digest in fonts.pins()}
    if log.get("font_vf_sha256") != pin.get(fonts.VF):
        problems.append("build log VF hash differs from the pin")
    for w in fonts.WEIGHTS:
        member = "EPUB/fonts/" + fonts.font_file_name(w)
        if member in zf.namelist():
            got = pipeline.sha256_bytes(zf.read(member))
            if got != log.get("font_instances_sha256", {}).get(str(w)):
                problems.append("instance %d differs from the build log" % w)
            if font_bytes and got != pipeline.sha256_bytes(font_bytes[w]):
                problems.append("instance %d differs from a fresh cut of the pinned VF" % w)
    styles = {}
    for w in fonts.WEIGHTS:
        member = "EPUB/fonts/" + fonts.font_file_name(w)
        if member in zf.namelist():
            f = TTFont(io.BytesIO(zf.read(member)))
            styles[w] = (f["name"].getDebugName(6), bool(f["OS/2"].fsSelection & 0x20),
                         bool(f["head"].macStyle & 1))
    if len({v[0] for v in styles.values()}) != len(fonts.WEIGHTS):
        problems.append("the two instances share a PostScript name %s" % styles)
    if styles and [w for w, v in styles.items() if v[1] or v[2]] != [700]:
        problems.append("bold bits are not set on the 700 instance only: %s" % styles)
    css = zf.read("EPUB/css/style.css").decode("utf-8")
    for sel, body in CSS_RULE.findall(css):
        if "font-family" in body and sel.strip() not in ("@font-face", '[lang="he"]'):
            problems.append("font-family outside [lang=he]: %s" % sel.strip())
    ofl = (zf.read("EPUB/fonts/OFL.txt").decode("utf-8", "replace")
           if "EPUB/fonts/OFL.txt" in zf.namelist() else "")
    if NOTO_LINE not in ofl:
        problems.append("OFL.txt lacks the Noto copyright line")
    credits = zf.read("EPUB/text/credits.xhtml").decode("utf-8")
    if "Noto Serif Hebrew" not in credits or "Open Font License" not in credits:
        problems.append("credits page does not name the font and the OFL")
    nofont = zfs[pipeline.EPUB_NOFONT]
    if any(n.lower().endswith((".ttf", ".otf", ".woff", ".woff2")) or "/fonts/" in n
           for n in nofont.namelist()):
        problems.append("the no-font build holds a font file")
    nofont_css = nofont.read("EPUB/css/style.css").decode("utf-8")
    if "@font-face" in nofont_css or "font-family" in nofont_css:
        problems.append("the no-font build declares a font")
    r.add("A6", not problems, "; ".join(problems) or
          "font build: 2 subset instances (= fresh cut of VF %s...; %s) + OFL.txt with the "
          "Noto line, font only on [lang=he], credits name it; no-font build: no font"
          % (log.get("font_vf_sha256", "")[:12], " / ".join(v[0] for v in styles.values())))


def a7_niqqud(r, zfs):
    problems, story_tokens = [], 0
    for name, zf in zfs.items():
        for n, doc in pages_of(zf).items():
            if unicodedata.normalize("NFC", doc) != doc:
                problems.append("%s %s not NFC" % (name, n))
            if any(ch in CANTILLATION for ch in unicodedata.normalize("NFD", doc)):
                problems.append("%s %s has cantillation" % (name, n))
            root = xml(doc)
            for el in he_elements(root):
                problems += ["%s: %s" % (n, p) for p in niqqud_problems(text_of(el))]
            if re.fullmatch(r"s\d\d\.xhtml", n) or n == "answers.xhtml":
                for el in he_elements(root):
                    if el.get("class") in ("he-story", "he-title", "he-quote"):
                        for tok in tokens(text_of(el)):
                            story_tokens += 1
                            if tok not in vocab.POINTLESS_OK and not is_pointed(tok):
                                problems.append("%s: unpointed %s" % (n, tok))
    r.add("A7", not problems, "; ".join(sorted(set(problems))[:5]) or
          "NFC, no cantillation, every shin dotted, no stray mark; %d story/answer tokens all "
          "pointed (exception list: %d)" % (story_tokens, len(vocab.POINTLESS_OK)))


def a8_vocab(r, out, book):
    with open(os.path.join(out, "vocab-report.json"), encoding="utf-8") as handle:
        rep = json.load(handle)
    fresh = vocab.check(book)
    t, lim, problems = rep["totals"], vocab.LIMITS, []
    if rep["errors"] or not rep["ok"]:
        problems.append("%d errors in the report" % len(rep["errors"]))
    if t != fresh["totals"]:
        problems.append("the report is stale (totals differ from a fresh check)")
    if t["out_of_list"]:
        problems.append("%d out-of-list tokens" % t["out_of_list"])
    if not lim["lemmas"][0] <= t["lemmas"] <= lim["lemmas"][1]:
        problems.append("%d lemmas" % t["lemmas"])
    if t["names"] > lim["names"]:
        problems.append("%d names" % t["names"])
    for i, s in enumerate(rep["stories"]):
        cap = 45 if i == 0 else 30
        if not 100 <= s["tokens"] <= 150 or s["max_sentence"] > 14 \
                or s["average_sentence"] > 9 or s["new_lemmas"] > cap:
            problems.append("%s: %d tokens, max %d, avg %.2f, new %d/%d" % (
                s["id"], s["tokens"], s["max_sentence"], s["average_sentence"],
                s["new_lemmas"], cap))
    if t["shared_runs"] or any(e.startswith("two spellings") for e in rep["errors"]):
        problems.append("shared 8-token runs or two spellings")
    stories = rep["stories"]
    r.add("A8", not problems, "; ".join(problems) or
          "0 out-of-list, %d lemmas, %d names, tokens %d-%d per story, max sentence %d, max avg "
          "%.2f, new lemmas %d then <= %d, no shared 8-runs, one spelling each" % (
              t["lemmas"], t["names"], min(s["tokens"] for s in stories),
              max(s["tokens"] for s in stories), max(s["max_sentence"] for s in stories),
              max(s["average_sentence"] for s in stories), stories[0]["new_lemmas"],
              max(s["new_lemmas"] for s in stories[1:])))
    return rep


def a9_apparatus(r, zf, book):
    pages = pages_of(zf)
    answers = xml(pages["answers.xhtml"])
    answer_ids = {el.get("id") for el in answers.iter() if el.get("id")}
    problems = []
    titles_en = {s["title_en"] for s in book.stories}
    titles_he = {s["title_he"] for s in book.stories}
    if len(book.stories) != 12 or len(titles_en) != 12 or len(titles_he) != 12:
        problems.append("not 12 stories with distinct titles")
    for i, story in enumerate(book.stories):
        f, sid = xhtml.story_file(i), story["id"]
        root = xml(pages[f])
        ids = {el.get("id") for el in root.iter() if el.get("id")}
        he_text = " ".join(text_of(p) for p in classed(root, "p", "he-story"))
        if tokens(he_text) != [t for s in story["sentences"] for t in tokens(s["he"])]:
            problems.append("%s: printed Hebrew differs from the source" % sid)
        run = tokens(he_text)
        glosses = classed(root, "p", "gloss")
        if not 10 <= len(glosses) <= 15:
            problems.append("%s: %d glossary entries" % (sid, len(glosses)))
        for g in glosses:
            parts = tokens(text_of(g.find(X + "span")))
            if not vocab.contains(run, parts):
                problems.append("%s: glossary %s not in the story" % (sid, " ".join(parts)))
        qs = classed(root, "p", "q")
        if not 3 <= len(qs) <= 5:
            problems.append("%s: %d questions" % (sid, len(qs)))
        for n, q in enumerate(qs, 1):
            href = q.find(X + "a").get("href")
            target = href.split("#", 1)[1]
            if href != "answers.xhtml#a-%s-%d" % (sid, n) or target not in answer_ids:
                problems.append("%s: question %d link broken" % (sid, n))
            back = answers.find(".//*[@id='%s']/%sa" % (target, X))
            if back is None or back.get("href") != "%s#q%d" % (f, n) or "q%d" % n not in ids:
                problems.append("%s: answer %d does not link back" % (sid, n))
        if len(story["sentences"]) != sum(1 for s in story["sentences"] if s["en"].strip()):
            problems.append("%s: a sentence has no translation" % sid)
        heading = root.find(".//*[@id='translation']")
        body = list(root.find(X + "body"))
        after = body[body.index(heading) + 2:] if heading is not None else []
        printed = " ".join(text_of(p) for p in after if p.get("class") == "en")
        if printed.split() != " ".join(s["en"] for s in story["sentences"]).split():
            problems.append("%s: translation differs from the %d source sentences" % (
                sid, len(story["sentences"])))
    r.add("A9", not problems, "; ".join(problems[:6]) or
          "12 stories, distinct titles; 10-15 glossary words found in each story, 3-5 "
          "questions linked both ways, full translation (%d sentences)"
          % sum(len(s["sentences"]) for s in book.stories))


def expected_translit(book, text):
    """(transliteration, kind) recomputed from the vendored rules and the source overrides."""
    lemma_ov = {k: (v.translit, v.reason) for k, v in book.lemmas.items() if v.translit}
    form_ov = {k: (v.translit, v.reason) for k, v in book.forms.items() if v.translit}
    overrides = dict(lemma_ov, **form_ov)

    def one(word):
        if word in book.names:
            base = book.names[word].name
            return source.name_translit(word, base, book.names[base].en)[0], "name"
        if word in overrides:
            value, reason = overrides[word]
            return value, "override" if reason else "override without reason"
        return translit.transliterate(word), "rule"

    if text in overrides or text in book.names:
        return one(text)
    parts = [one(w) for w in text.split()]
    kinds = {k for _, k in parts}
    kind = next((k for k in ("override without reason", "override", "name") if k in kinds),
                "rule")
    return " ".join(v for v, _ in parts), kind


def a10_translit(r, zf, book):
    counts, problems = {}, []
    for n, doc in pages_of(zf).items():
        root = xml(doc)
        for p in root.iter(X + "p"):
            if p.get("class") not in ("gloss", "word"):
                continue
            span, it = p.find(X + "span"), p.find(X + "i")
            if span is None or it is None:
                continue
            hebrew, printed = text_of(span), text_of(it)
            value, kind = expected_translit(book, hebrew)
            counts[kind] = counts.get(kind, 0) + 1
            if printed != value or kind == "override without reason":
                problems.append("%s: %s printed %s, expected %s (%s)" % (
                    n, hebrew, printed, value, kind))
    r.add("A10", not problems, "; ".join(problems[:4]) or
          "%d printed transliterations: %s" % (sum(counts.values()), ", ".join(
              "%d %s" % (v, k) for k, v in sorted(counts.items()))))


ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")


def word_counts(zf):
    """(English word tokens, Hebrew word tokens) of every text page; transliterations (in
    <i> inside glossary and word-list lines) count as neither."""
    counts = {"en": 0, "he": 0, "skip": 0}

    def count(chunk, mode):
        if chunk:
            counts[mode] += len(tokens(chunk)) if mode == "he" else len(ENGLISH_WORD.findall(chunk))

    def walk(el, mode):
        if el.get("lang") == "he":
            mode = "he"
        elif el.tag == X + "i" and mode == "en":
            mode = "skip"
        count(el.text, mode)
        for child in el:
            walk(child, mode)
            count(child.tail, mode)

    for doc in pages_of(zf).values():
        walk(xml(doc).find(X + "body"), "en")
    return counts["en"], counts["he"]


def a11_majority(r, zfs):
    for name, zf in zfs.items():
        en, he = word_counts(zf)
        share = en / (en + he)
        r.add("A11", share >= 0.60, "%s: %d English, %d Hebrew word tokens, English %.1f%%" % (
            name, en, he, 100 * share))


def a12_size(r, paths):
    sizes = {n: os.path.getsize(p) for n, p in paths.items()}
    ok = sizes[pipeline.EPUB_FONT] <= MAX_FONT_EPUB and sizes[pipeline.EPUB_NOFONT] <= \
        MAX_NOFONT_EPUB
    r.add("A12", ok, "font build %d bytes (max %d), no-font build %d bytes (max %d)" % (
        sizes[pipeline.EPUB_FONT], MAX_FONT_EPUB, sizes[pipeline.EPUB_NOFONT], MAX_NOFONT_EPUB))


def a13_cover(r, out):
    from PIL import Image
    path = os.path.join(out, "cover.jpg")
    with Image.open(path) as img:
        fmt, mode, size = img.format, img.mode, img.size
        dpi = tuple(round(float(d)) for d in img.info.get("dpi", (0, 0)))
    nums = cover.checks()
    with open(os.path.join(out, "cover-report.json"), encoding="utf-8") as handle:
        rep = json.load(handle)
    nbytes = os.path.getsize(path)
    problems = []
    if (fmt, mode, size) != ("JPEG", "RGB", (cover.W, cover.H)) or (cover.W, cover.H) != \
            (1600, 2560):
        problems.append("%s %s %s" % (fmt, mode, size))
    if nbytes > MAX_COVER or dpi != (300, 300):
        problems.append("%d bytes, dpi %s" % (nbytes, dpi))
    if nums["title_cap_height_px"] < 120 or nums["subtitle_size_px"] < 55:
        problems.append("title cap %.1f px, subtitle %d px" % (nums["title_cap_height_px"],
                                                               nums["subtitle_size_px"]))
    if nums["min_contrast"] < 7:
        problems.append("contrast %.2f" % nums["min_contrast"])
    if rep.get("iou_vs_chromium", 0) < 0.90:
        problems.append("Hebrew phrase IoU %.3f" % rep.get("iou_vs_chromium", 0))
    if not os.path.exists(os.path.join(out, "cover-thumb.png")):
        problems.append("no cover-thumb.png")
    if " ".join(nums["subtitle_lines"]).lower() != SUBTITLE.lower():
        problems.append("cover subtitle differs from the listing subtitle")
    if nums["subtitle_max_width_px"] > nums["text_width_limit_px"]:
        problems.append("a subtitle line is %.0f px wide" % nums["subtitle_max_width_px"])
    r.add("A13", not problems, "; ".join(problems) or
          "JPEG RGB 1600x2560, %d bytes, 300 dpi; title cap %.1f px, subtitle %d px (= the "
          "listing subtitle, widest line %.0f/%d px), min contrast %.2f:1; phrase IoU vs "
          "Chromium %.4f (mirror control %.4f)" % (
              nbytes, nums["title_cap_height_px"], nums["subtitle_size_px"],
              nums["subtitle_max_width_px"], nums["text_width_limit_px"],
              nums["min_contrast"], rep["iou_vs_chromium"], rep.get("mirror_iou", 0)))


def a14_preview(r, out, book):
    pdf = os.path.join(out, "preview-phone.pdf")
    info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    m = re.search(r"Page size:\s*([\d.]+) x ([\d.]+) pts", info)
    width_mm = float(m.group(1)) / MM if m else 999
    pages = re.search(r"Pages:\s*(\d+)", info)
    listing = subprocess.run(["pdffonts", pdf], capture_output=True, text=True).stdout
    hebrew_fonts = [line for line in listing.splitlines() if "Hebrew" in line]
    embedded = [line for line in hebrew_fonts if re.search(r"\byes\s+yes\b", line)]
    text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
    flat = " ".join(text.split())
    missing = [s["title_en"] for s in book.stories if s["title_en"] not in flat]
    problems = []
    if width_mm > 100:
        problems.append("page width %.1f mm" % width_mm)
    if not embedded:
        problems.append("Hebrew font not embedded")
    if missing:
        problems.append("titles missing: %s" % missing)
    r.add("A14", not problems, "; ".join(problems) or
          "%s pages, %.1f mm wide; %s embedded; all 12 English titles found" % (
              pages.group(1) if pages else "?", width_mm,
              hebrew_fonts[0].split()[0] if hebrew_fonts else "?"))


def epub_word_forms(zf):
    """Distinct Hebrew word forms a reader sees: stories, answers and the word list
    (the letter guides and the word-list letter headings are teaching letters, not words)."""
    forms = set()
    for n, doc in pages_of(zf).items():
        if n in LETTER_PAGES:
            continue
        root = xml(doc)
        skip = {id(s) for h in root.iter(X + "h2") for s in h.iter()}
        for el in he_elements(root):
            if id(el) not in skip:
                forms.update(tokens(text_of(el)))
    return forms


def a15_review(r, out, zf, book):
    with open(os.path.join(out, "review-words.csv"), encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    forms = [row["form"] for row in rows]
    seen = epub_word_forms(zf)
    overrides = book.overrides()
    problems = []
    if len(forms) != len(set(forms)):
        problems.append("a form listed twice")
    if set(forms) != seen:
        problems.append("rows differ from the EPUB: %d missing, %d extra" % (
            len(seen - set(forms)), len(set(forms) - seen)))
    for row in rows:
        if not row["english"].strip() or not row["translit"].strip():
            problems.append("%s lacks English or translit" % row["form"])
        flagged = row["override"] == "yes"
        if flagged != (row["form"] in overrides or row["form"] in book.names):
            problems.append("%s override flag wrong" % row["form"])
    if not os.path.exists(os.path.join(out, "review-words.pdf")):
        problems.append("no review-words.pdf")
    r.add("A15", not problems, "; ".join(problems[:5]) or
          "%d rows = %d distinct Hebrew forms in the EPUB; all with English and translit; %d "
          "flagged (%d names, %d overrides)" % (
              len(rows), len(seen), sum(1 for x in rows if x["override"]),
              sum(1 for x in rows if x["form"] in book.names),
              sum(1 for x in rows if x["form"] in overrides)))


def a16_metadata(r, out, log, zf):
    with open(os.path.join(out, "metadata.json"), encoding="utf-8") as handle:
        m = json.load(handle)
    problems = meta.problems(m)
    if is_placeholder_author(m["author"]) or log.get("draft"):
        problems.append("placeholder author %r or a --draft build: do not upload" % m["author"])
    if xml(zf.read("EPUB/package.opf")).find(".//%screator" % DC).text != m["author"]:
        problems.append("the EPUB author differs from the listing author")
    if m["title"] != TITLE or m["subtitle"] != SUBTITLE:
        problems.append("title or subtitle differs from the book")
    if not m["description"].rstrip().endswith("Easy Hebrew Stories, Book 1."):
        problems.append("series line does not end the description")
    if m["price"]["list_price_usd"] != meta.PRICE_USD or m["price"]["band_70"] != [2.99, 12.99]:
        problems.append("price")
    with open(os.path.join(out, "metadata.md"), encoding="utf-8") as handle:
        if m["description"] not in handle.read():
            problems.append("metadata.md does not hold the description")
    r.add("A16", not problems, "; ".join(problems) or
          "title+subtitle %d/199, description %d/4000 without banned words, %d keywords (max "
          "%d chars), ends with the series line, price %.2f in 2.99-12.99, author %s" % (
              len(m["title"]) + len(m["subtitle"]), len(m["description"]), len(m["keywords"]),
              max(len(k) for k in m["keywords"]), m["price"]["list_price_usd"], m["author"]))


SCRATCH = ["/" + "tmp/claude", "scratch" + "pad", "/" + "root/", "/home/" + "user"]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z][\w.-]*")
PRODUCT = re.compile(r"\.(epub|jpg|pdf)$|review-words|metadata\.(json|md)|vocab-report")


def repo_files():
    for folder, dirs, files in os.walk(CODE):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        for f in files:
            if not f.endswith(".pyc"):
                yield os.path.join(folder, f)


def a17_hygiene(r, book):
    sentences = [s["he"] for st in book.stories for s in st["sentences"]
                 if len(tokens(s["he"])) >= 3]
    problems = []
    count = 0
    for path in repo_files():
        count += 1
        rel = os.path.relpath(path, CODE)
        with open(path, encoding="utf-8", errors="replace") as handle:
            data = handle.read()
        for run in xhtml.HEBREW_RUN.findall(data):
            if len(run.split()) > 12:
                problems.append("%s: a Hebrew run of %d words" % (rel, len(run.split())))
        if EMAIL.search(data):
            problems.append("%s: an email address" % rel)
        for s in SCRATCH:
            if s in data:
                problems.append("%s: a scratch or home path" % rel)
        if any(s in data for s in sentences):
            problems.append("%s: a story sentence" % rel)
        if PRODUCT.search(os.path.basename(path)):
            problems.append("%s: a product file" % rel)
    status = subprocess.run(["git", "-C", CODE, "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True).stdout.splitlines()
    here = os.path.relpath(CODE, subprocess.run(["git", "-C", CODE, "rev-parse",
                                                 "--show-toplevel"], capture_output=True,
                                                text=True).stdout.strip())
    outside = [line for line in status if not line[3:].startswith(here + "/")]
    product_outside = [line for line in outside if PRODUCT.search(line)]
    if product_outside:
        problems.append("product files in git status: %s" % product_outside[:3])
    r.add("A17", not problems, "; ".join(problems[:5]) or
          "%d files under %s: no story sentence, no Hebrew run over 12 words, no email, no "
          "scratch path, no product file; no product file elsewhere in git status" % (count, here))
    if outside:
        r.info("git status lists %d entries outside %s (other work in the checkout; this "
               "build writes only to its --out folder)" % (len(outside), here))


def a18_determinism(r, paths, book, log, font_bytes, ofl, out):
    zf = zipfile.ZipFile(paths[pipeline.EPUB_FONT])
    author = xml(zf.read("EPUB/package.opf")).find(".//%screator" % DC).text
    cover_jpeg = None
    if log.get("inner_cover"):
        with open(os.path.join(out, "cover.jpg"), "rb") as handle:
            cover_jpeg = handle.read()
    again = pipeline.make_epubs(book, author, font_bytes, ofl, log.get("checked", False),
                                log.get("he_line_height", ""), cover_jpeg)
    diffs = []
    for name, path in paths.items():
        with open(path, "rb") as handle:
            if pipeline.sha256_bytes(handle.read()) != pipeline.sha256_bytes(again[name]):
                diffs.append(name)
    r.add("A18", not diffs, "rebuilt in memory: %s" % (
        "differs: %s" % diffs if diffs else "both EPUBs byte-identical (%s, %s)" % (
            pipeline.sha256_bytes(again[pipeline.EPUB_FONT])[:16],
            pipeline.sha256_bytes(again[pipeline.EPUB_NOFONT])[:16])))


def a19_tests(r):
    run = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                         cwd=CODE, capture_output=True, text=True, timeout=1800,
                         env=dict(os.environ))
    tail = [line for line in run.stderr.splitlines() if line.strip()]
    ran = next((line for line in tail if line.startswith("Ran ")), "no tests ran")
    r.add("A19", run.returncode == 0, "%s, %s" % (ran, tail[-1] if tail else "no output"))


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    try:
        out = outside_repo(args.out, "output")
        src = outside_repo(args.source, "source")
        data_dir = outside_repo(args.data_dir, "data")
    except PathError as exc:
        sys.exit("refused: %s" % exc)
    r = Report()
    book = source.load(src)
    paths = {n: os.path.join(out, n) for n in (pipeline.EPUB_FONT, pipeline.EPUB_NOFONT)}
    zfs = {n: zipfile.ZipFile(p) for n, p in paths.items()}
    with open(os.path.join(out, "build-log.json"), encoding="utf-8") as handle:
        log = json.load(handle)
    font_bytes, ofl, _ = fonts.instances(data_dir)

    a1_epubcheck(r, out, args.epubcheck, paths)
    for name, zf in zfs.items():
        a2_opf(r, zf, name)
    for name, zf in zfs.items():
        a3_navigation(r, zf, name, book)
    for name, zf in zfs.items():
        a4_direction(r, zf, name)
    for name, zf in zfs.items():
        a5_css(r, zf, name)
    a6_fonts(r, zfs, log, font_bytes)
    a7_niqqud(r, zfs)
    rep = a8_vocab(r, out, book)
    a9_apparatus(r, zfs[pipeline.EPUB_FONT], book)
    a10_translit(r, zfs[pipeline.EPUB_FONT], book)
    a11_majority(r, zfs)
    a12_size(r, paths)
    a13_cover(r, out)
    a14_preview(r, out, book)
    a15_review(r, out, zfs[pipeline.EPUB_FONT], book)
    a16_metadata(r, out, log, zfs[pipeline.EPUB_FONT])
    a17_hygiene(r, book)
    a18_determinism(r, paths, book, log, font_bytes, ofl, out)
    if args.skip_tests:
        r.info("A19 skipped (--skip-tests)")
    else:
        a19_tests(r)
    flags = rep.get("hspell_flags")
    r.info("hspell (warning only, never auto-corrected): %s" % (
        "not installed" if flags is None else "%d unknown unpointed spellings: %s" % (
            len(flags), " ".join(flags))))
    r.info("vocabulary warnings: %d (see vocab-report.json)" % len(rep["warnings"]))
    summary = "ALL PASS" if not r.failed else "%d FAIL" % r.failed
    r.lines.append(summary)
    print(summary)
    with open(os.path.join(out, "verify.txt"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(r.lines) + "\n")
    return 1 if r.failed else 0


if __name__ == "__main__":
    sys.path.insert(0, CODE)
    sys.exit(main())
