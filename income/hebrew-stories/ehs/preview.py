"""Files for the owner's language check (never uploaded): preview-phone.pdf (the whole book
as on a phone), review-words.csv/.pdf (every distinct Hebrew word form with its meaning) and
review-sentences.pdf (each Hebrew sentence beside its English sentence, numbered).

Chromium (Playwright, tools/render.cjs) prints them, so the vowel points are placed by a real
text engine with the embedded font.
"""
import base64
import csv
import io
import json
import os
import subprocess
import tempfile
from collections import Counter

from . import CODE, TITLE, fonts, vocab, xhtml
from .text import tokens

SCRIPT = os.path.join(CODE, "tools", "render.cjs")
PAGE = {"width": "90mm", "height": "170mm", "margin": "6mm"}
PRINT_CSS = """body { font-family: "Liberation Serif", serif; font-size: 12pt; margin: 0; }
[lang="he"] { font-family: "%(family)s", serif; }
section { break-before: page; }
section:first-child, section.first { break-before: auto; }
h1 { font-size: 17pt; margin: 0 0 6pt 0; }
h2 { font-size: 14pt; margin: 12pt 0 4pt 0; }
p { margin: 4pt 0; }
p.he-story { font-size: 16pt; line-height: 1.6; }
p.he-title { font-size: 19pt; font-weight: bold; }
p.he-quote, p.he-letters { font-size: 15pt; }
span.he { font-size: 14pt; }
p.toc2 { margin-left: 12pt; }
p.tp { text-align: center; }
h1.tp { text-align: center; margin-top: 30pt; }
p.small { font-size: 10pt; }
a { color: inherit; text-decoration: none; }
.row { border-bottom: 0.5pt solid #bbb; padding: 3pt 0; }
.n { color: #666; font-size: 9pt; }
.flag { color: #a00; font-size: 9pt; }
.box { display: inline-block; border: 0.5pt solid #888; width: 30mm; height: 9pt; }
"""


def font_faces(font_bytes):
    rules = []
    for weight in fonts.WEIGHTS:
        data = base64.b64encode(font_bytes[weight]).decode("ascii")
        rules.append('@font-face { font-family: "%s"; font-weight: %s; '
                     'src: url("data:font/ttf;base64,%s"); }'
                     % (fonts.FAMILY, "bold" if weight == 700 else "normal", data))
    return "\n".join(rules)


def html_doc(title, body, font_bytes):
    css = font_faces(font_bytes) + "\n" + PRINT_CSS % {"family": fonts.FAMILY}
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>%s</title>'
            "<style>%s</style></head><body>%s</body></html>" % (xhtml.esc(title), css, body))


def body_of(doc):
    return doc.split("<body>\n", 1)[1].rsplit("\n</body>", 1)[0]


def preview_html(ctx, font_bytes):
    sections = ["<section>%s</section>" % body_of(doc) for _, _, doc in xhtml.pages(ctx)]
    return html_doc(TITLE, "\n".join(sections), font_bytes)


def word_rows(book):
    """One row per distinct Hebrew form the reader sees outside the letter guide: the story
    forms (titles included) in order of first appearance, then the dictionary forms of the
    word list that no story uses ("list" in first_story, count 0). Columns: form, lemma,
    translit, override, english, count, first story, and an empty column for the owner."""
    counts, first, order = Counter(), {}, []
    for story in book.stories:
        texts = [story["title_he"]] + [s["he"] for s in story["sentences"]]
        for text in texts:
            for tok in tokens(text):
                counts[tok] += 1
                if tok not in first:
                    first[tok] = story["id"]
                    order.append(tok)
    owner = {}
    for lemma in vocab.word_list(book):
        for tok in tokens(lemma) + tokens(book.lemmas[lemma].en):
            if tok not in first:
                first[tok] = "list"
                order.append(tok)
            owner.setdefault(tok, lemma)
    rows = []
    for tok in order:
        value, is_override = book.translit(tok)
        if tok in book.names:
            lemma, english = "(name) " + book.names[tok].name, book.names[tok].en
        elif tok in book.forms:
            form = book.forms[tok]
            lemma, english = " + ".join(form.lemmas), form.en
        else:
            lemma = tok if tok in book.lemmas else owner[tok]
            english = book.lemmas[lemma].en
        rows.append({"form": tok, "lemma": lemma, "translit": value,
                     "override": "yes" if is_override else "", "english": english,
                     "count": counts[tok], "first_story": first[tok], "ok_or_fix": ""})
    return rows


def words_csv(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return "﻿" + out.getvalue()      # BOM: spreadsheet apps then read UTF-8


def words_html(rows, font_bytes):
    parts = ["<h1>Every Hebrew word in the book</h1>",
             "<p>%d word forms: the story words in the order they first appear, then the "
             "dictionary forms of the word list that no story uses (marked list). Mark a "
             "wrong vowel point, a wrong meaning or an unnatural word in the box (story "
             "number + the fix). "
             "<span class='flag'>override</span> = the transliteration differs from the "
             "rules on purpose.</p>" % len(rows)]
    for n, r in enumerate(rows, 1):
        flag = " <span class='flag'>override</span>" if r["override"] else ""
        parts.append(
            "<div class='row'><span class='n'>%d. %s, %d&#215;</span><br>%s%s<i>%s</i>%s%s"
            "<br><span class='n'>lemma: </span>%s%s<br><span class='box'></span></div>" % (
                n, r["first_story"], r["count"], xhtml.he(r["form"]), xhtml.DASH,
                xhtml.esc(r["translit"]), xhtml.DASH, xhtml.esc(r["english"]),
                xhtml.mixed(r["lemma"]), flag))
    return html_doc("Review: words", "\n".join(parts), font_bytes)


def sentences_html(book, font_bytes):
    from .meta import OWNER_ORDER
    parts = ["<h1>Every sentence, Hebrew and English</h1>",
             "<p>Numbered per story. Write story number + sentence number + the fix.</p>",
             "<p><b>Order of the check:</b> %s.</p>" % "; ".join(
                 "%d) %s" % (n, xhtml.esc(step)) for n, step in enumerate(OWNER_ORDER, 1))]
    if book.questions:
        parts.append("<h2>Please decide these first</h2>")
        for q in book.questions:
            story = next(s for s in book.stories if s["id"] == q["story"])
            n = book.stories.index(story) + 1
            parts.append("<div class='row'><span class='n'>%d.%d</span>%s<p>%s</p></div>" % (
                n, q["sentence"], xhtml.he_p(story["sentences"][q["sentence"] - 1]["he"],
                                             "he-story"), xhtml.mixed(q["question"])))
    for i, story in enumerate(book.stories, 1):
        parts.append("<section%s><h2>%d. %s</h2>%s" % (
            " class='first'" if i == 1 else "", i,
            xhtml.esc(story["title_en"]), xhtml.he_p(story["title_he"], "he-title")))
        for n, s in enumerate(story["sentences"], 1):
            parts.append("<div class='row'><span class='n'>%d.%d</span>%s<p>%s</p></div>" % (
                i, n, xhtml.he_p(s["he"], "he-story"), xhtml.esc(s["en"])))
        parts.append("</section>")
    return html_doc("Review: sentences", "\n".join(parts), font_bytes)


def render_pdfs(jobs):
    """jobs: [(html text, pdf path)]; prints each with Chromium at phone size."""
    work = tempfile.mkdtemp(prefix="ehs-pdf-")
    spec = []
    for n, (html, pdf_path) in enumerate(jobs):
        path = os.path.join(work, "page%d.html" % n)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(html)
        spec.append(dict(PAGE, type="pdf", html=path, pdf=os.path.abspath(pdf_path),
                         numbers=True))
    spec_path = os.path.join(work, "jobs.json")
    with open(spec_path, "w", encoding="utf-8") as handle:
        json.dump(spec, handle)
    run = subprocess.run(["node", SCRIPT, spec_path], capture_output=True, text=True,
                         timeout=900)
    if run.returncode:
        raise RuntimeError("chromium print failed: " + run.stderr[-500:])
