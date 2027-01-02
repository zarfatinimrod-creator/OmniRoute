"""The book's XHTML pages, its stylesheet, its navigation tree and the direction check.

The book language is English (left to right). Every element that holds Hebrew carries
lang="he" xml:lang="he" dir="rtl": story paragraphs are <p class="he-story">, inline Hebrew
is <span class="he">. EPUB forbids `unicode-bidi` and `direction` in style sheets; the dir
attribute on a span already isolates it (HTML's default style for [dir]). Glossaries and the
word list are paragraphs, never tables. The stylesheet follows the Kindle Publishing Guidelines: nothing
on body, explicit text-align on headings, relative sizes, no negative values, no script.
"""
import re
import xml.etree.ElementTree as ET  # parses only XHTML this package generated
from dataclasses import dataclass
from xml.sax.saxutils import escape

from . import SERIES, SUBTITLE, TITLE, VOLUME, fonts, vocab
from .text import consonants, is_hebrew_char, tokens

XHTML_NS = "http://www.w3.org/1999/xhtml"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
HE_ATTRS = 'lang="he" xml:lang="he" dir="rtl"'
DASH = " — "
SERIES_LINE = "%s, Book %d." % (SERIES, VOLUME)

CSS = """h1 { font-size: 1.6em; font-weight: bold; text-align: left; margin-top: 1em; margin-bottom: 0.5em; }
h1.tp { font-size: 1.8em; text-align: center; margin-top: 2em; }
h2 { font-size: 1.25em; font-weight: bold; text-align: left; margin-top: 1.4em; margin-bottom: 0.4em; }
p.tp { text-align: center; text-indent: 0; margin-top: 0.8em; }
p.he-title { font-size: 1.5em; font-weight: bold; text-indent: 0; margin-top: 0; margin-bottom: 0.8em; }
p.he-story { font-size: 1.25em; text-indent: 0; margin-top: 0.5em; margin-bottom: 0.5em; }
p.he-quote { font-size: 1.15em; text-indent: 0; margin-top: 0.2em; margin-bottom: 0.8em; }
p.he-letters { font-size: 1.4em; text-indent: 0; margin-top: 0.3em; margin-bottom: 0.3em; }
span.he { font-size: 1.15em; }
p.gloss, p.word, p.q, p.answer, p.rule, p.toc1, p.toc2, p.en { text-indent: 0; margin-top: 0.3em; margin-bottom: 0.3em; }
p.toc1 { margin-top: 0.6em; }
p.toc2 { margin-left: 1.5em; }
p.en { margin-top: 0.5em; margin-bottom: 0.5em; }
p.small { font-size: 0.85em; text-indent: 0; margin-top: 0.3em; margin-bottom: 0.3em; }
"""
FONT_CSS = """@font-face { font-family: "%(family)s"; font-weight: normal; font-style: normal; src: url(../fonts/%(regular)s); }
@font-face { font-family: "%(family)s"; font-weight: bold; font-style: normal; src: url(../fonts/%(bold)s); }
[lang="he"] { font-family: "%(family)s", serif; }
"""


@dataclass
class Context:
    book: object
    author: str
    font: bool = True
    ofl: str = ""
    checked: bool = False
    year: int = 2026
    he_line_height: str = ""


def stylesheet(ctx):
    css = CSS
    if ctx.he_line_height:
        css += "p.he-story { line-height: %s; }\n" % ctx.he_line_height
    if ctx.font:
        css = FONT_CSS % {"family": fonts.FAMILY, "regular": fonts.font_file_name(400),
                          "bold": fonts.font_file_name(700)} + css
    return css


def esc(text):
    return escape(text, {'"': "&quot;"})


def he(text, cls="he"):
    """Inline Hebrew inside English text."""
    return '<span %s class="%s">%s</span>' % (HE_ATTRS, cls, esc(text))


HEBREW_RUN = re.compile("[\u0590-\u05FF\uFB1D-\uFB4F]+(?:[ \u05BE][\u0590-\u05FF\uFB1D-\uFB4F]+)*")


def mixed(text):
    """English text that may hold Hebrew words: escaped, each Hebrew run in a he span."""
    out, last = [], 0
    for m in HEBREW_RUN.finditer(text):
        out.append(esc(text[last:m.start()]))
        out.append(he(m.group(0)))
        last = m.end()
    out.append(esc(text[last:]))
    return "".join(out)


def he_p(text, cls):
    return '<p %s class="%s">%s</p>' % (HE_ATTRS, cls, esc(text))


def page(title, body):
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">\n'
            '<head>\n<meta charset="utf-8"/>\n<title>%s</title>\n'
            '<link rel="stylesheet" type="text/css" href="../css/style.css"/>\n</head>\n'
            '<body>\n%s\n</body>\n</html>\n' % (esc(title), body))


def translit_of(book, text):
    """(transliteration, uses an override) of a word or a short phrase: an override for the
    exact phrase first, else word by word (each word's own override or the rules)."""
    if " " in text and text in book.overrides():
        return book.overrides()[text], True
    parts = [book.translit(w) for w in text.split()]
    return " ".join(p[0] for p in parts), any(p[1] for p in parts)


def paragraphs(sentences, size=3):
    """Groups of sentence indexes: a quoted line stands alone, otherwise up to `size`."""
    groups, current, last_quoted = [], [], False
    for i, s in enumerate(sentences):
        quoted = s["he"].lstrip().startswith('"')
        if current and (quoted or last_quoted or len(current) >= size):
            groups.append(current)
            current = []
        current.append(i)
        last_quoted = quoted
    if current:
        groups.append(current)
    return groups


def story_file(i):
    return "s%02d.xhtml" % (i + 1)


def story_heading(i, story):
    return "Story %d: %s" % (i + 1, story["title_en"])


# ------------------------------------------------------------------------------- pages


def title_page(ctx):
    body = ('<h1 class="tp">%s</h1>\n<p class="tp">%s</p>\n<p class="tp">%s</p>\n'
            '<p class="tp">%s</p>' % (esc(TITLE), esc(SUBTITLE), esc(SERIES_LINE[:-1]),
                                      esc(ctx.author)))
    return page(TITLE, body)


def toc_page(ctx):
    """The HTML contents page: top-level entries only, so it stays short near the front of
    the book; nav.xhtml and toc.ncx keep the Glossary/Questions/Translation entries."""
    lines = ['<h1>Contents</h1>']
    for title, href, _ in nav_tree(ctx):
        if href != "toc.xhtml":
            lines.append('<p class="toc1"><a href="%s">%s</a></p>' % (href, esc(title)))
    return page("Contents", "\n".join(lines))


def ai_sentence(ctx):
    text = ("The stories, glossaries, questions and translations were written with an AI "
            "assistant")
    return text + (" and checked by a native Hebrew speaker." if ctx.checked else ".")


def font_credit(ctx):
    if not ctx.font:
        return "Hebrew is shown in your reading device's own font."
    return ("Hebrew text is set in Noto Serif Hebrew, Copyright 2022 The Noto Project "
            "Authors, used under the SIL Open Font License, Version 1.1. The licence text is "
            "printed at the end of the book.")


def copyright_page(ctx):
    rows = [esc(TITLE), esc(SERIES_LINE),
            "Copyright © %d %s. All rights reserved." % (ctx.year, esc(ctx.author)),
            "No part of this book may be copied or shared without the author's permission, "
            "except short quotations.",
            "All names, people and events in the stories are fictional.",
            esc(ai_sentence(ctx)),
            esc(font_credit(ctx)),
            "The cover was drawn by computer code for this book."]
    body = "<h1>Copyright</h1>\n" + "\n".join('<p class="small">%s</p>' % r for r in rows)
    return page("Copyright", body)


def howto_page(ctx):
    n = len(vocab.word_list(ctx.book))
    parts = [
        "<h1>How to use this book</h1>",
        '<p class="en">This book has twelve short stories in easy modern Hebrew. Each story '
        "is about one hundred words long, uses short sentences and is written mostly in the "
        "present tense. Every word carries its vowel points (niqqud), so you can sound out "
        "every word.</p>",
        "<h2>Each story has four parts</h2>",
        '<p class="rule"><b>The story</b> in Hebrew. Read it first, slowly, out loud if you '
        "can.</p>",
        '<p class="rule"><b>Glossary:</b> 10 to 15 words that are new in the story, with a '
        "transliteration and the English meaning.</p>",
        '<p class="rule"><b>Questions:</b> 3 to 5 questions in English. Each one links to its '
        "answer at the back of the book, and each answer links back.</p>",
        '<p class="rule"><b>Translation:</b> the whole story in English, paragraph by '
        "paragraph. It comes after the questions, so that you can try the Hebrew first.</p>",
        "<h2>A good way to read</h2>",
        '<p class="rule">1. Read the Hebrew once without stopping, for the general idea.</p>',
        '<p class="rule">2. Read it again with the glossary.</p>',
        '<p class="rule">3. Answer the questions, then check the answer key. Each answer also '
        "shows the Hebrew sentence where the answer is.</p>",
        '<p class="rule">4. Read the translation, then read the Hebrew one more time.</p>',
        "<h2>The words</h2>",
        '<p class="en">The whole book uses a closed list of %d words. A program checked every '
        "word form in the stories against this list, and the full list is printed at the "
        "back of the book in alef-bet order.</p>" % n,
        '<p class="en">Hebrew writes some short words as part of the next word: %s (the), '
        "%s (and), %s (to, for) and %s (in, at). So %s means “the coffee”. The "
        "glossaries give such words as they appear in the story; the word list gives the "
        "plain dictionary form.</p>" % (he("הַ"), he("וְ"), he("לְ"), he("בְּ"), he("הַקָּפֶה")),
        "<h2>Transliteration</h2>",
        '<p class="en">The transliterations help you check your reading; they do not replace '
        "it. They follow simple rules, explained on the transliteration key page. Stress is "
        "not marked.</p>",
        "<h2>Spelling</h2>",
        '<p class="en">The stories use the pointed spelling of Israeli children’s books '
        "and learner texts. Without vowel points, everyday Hebrew often adds the letters "
        "%s and %s to show vowels, so some words look a little different on signs and in "
        "newspapers.</p>" % (he("ו"), he("י")),
        "<h2>Still learning the letters?</h2>",
        '<p class="en">See <a href="primer.xhtml">The letters and the vowel points</a> and the '
        '<a href="key.xhtml">Transliteration key</a> at the back of the book.</p>',
        "<h2>Level</h2>",
        '<p class="en">The level label A1 follows the CEFR description of a beginner level. '
        "It is the author’s own judgement, not an official test. This book is not a "
        "grammar course and has no audio.</p>",
        "<h2>Names</h2>",
        '<p class="en">The people in the stories (and one cat) have common Israeli first '
        "names. They are listed after the word list.</p>",
    ]
    return page("How to use this book", "\n".join(parts))


# One letter per line: two Hebrew letters side by side with only neutral characters between
# them can be reordered by a reader that treats dir="rtl" as an embedding.
LETTERS = [
    ("א", "Alef", "no sound of its own; it carries a vowel"),
    ("בּ", "Bet", "b"), ("ב", "Vet", "v"), ("ג", "Gimel", "g"), ("ד", "Dalet", "d"),
    ("ה", "He", "h; silent at the end of a word"),
    ("ו", "Vav", "v; also the vowels o and u"), ("ז", "Zayin", "z"),
    ("ח", "Chet", "ch, as in Bach"), ("ט", "Tet", "t"),
    ("י", "Yod", "y; also part of the vowels i and e"),
    ("כּ", "Kaf", "k"), ("כ", "Khaf", "kh, as ch in Bach"), ("ל", "Lamed", "l"),
    ("מ", "Mem", "m"), ("נ", "Nun", "n"), ("ס", "Samekh", "s"),
    ("ע", "Ayin", "no sound of its own in everyday speech; it carries a vowel"),
    ("פּ", "Pe", "p"), ("פ", "Fe", "f"), ("צ", "Tsadi", "ts"), ("ק", "Qof", "k"),
    ("ר", "Resh", "r, said in the throat"), ("שׁ", "Shin", "sh"), ("שׂ", "Sin", "s"),
    ("ת", "Tav", "t"),
]
FINALS = [("ך", "final Khaf"), ("ם", "final Mem"), ("ן", "final Nun"), ("ף", "final Fe"),
          ("ץ", "final Tsadi")]
VOWELS = [
    ("מַ", "patach", "a"), ("מָ", "qamats", "a (sometimes o, see below)"),
    ("מֶ", "segol", "e"), ("מֵ", "tsere", "e"), ("מִ", "hiriq", "i"), ("מִי", "hiriq with yod", "i"),
    ("מֹ", "holam", "o"), ("מוֹ", "holam with vav", "o"), ("מֻ", "qubuts", "u"),
    ("מוּ", "shuruk (vav with a dot)", "u"),
    ("מְ", "shva", "a short e, or no vowel at all"),
    ("אֲ", "hataf patach", "a"), ("אֱ", "hataf segol", "e"), ("אֳ", "hataf qamats", "o"),
]


def primer_page(ctx):
    parts = ["<h1>The letters and the vowel points</h1>",
             '<p class="en">Hebrew is read from right to left. There are 22 letters, all '
             "consonants. Vowels are small points and lines (niqqud) under, over or inside "
             "the letters. Three letters change their sound when they have a dot inside, and "
             "one letter has its dot on the right or the left, so they are listed twice.</p>",
             "<h2>The letters</h2>"]
    for letters, name, sound in LETTERS:
        parts.append('<p class="word">%s%s%s%s%s</p>' % (he(letters), DASH, name, DASH, sound))
    parts.append("<h2>Final letters</h2>")
    parts.append('<p class="en">Five letters have a different shape at the end of a word:</p>')
    for letter, name in FINALS:
        parts.append('<p class="word">%s%s%s</p>' % (he(letter), DASH, name))
    parts.append("<h2>The vowel points</h2>")
    parts.append('<p class="en">Here the points sit on the letter %s (m), so you can see each '
                 "one with a sound; the hataf vowels are shown on %s (alef), as they come "
                 "mostly under the throat letters alef, he, chet and ayin.</p>"
                 % (he("מ"), he("א")))
    for sample, name, sound in VOWELS:
        parts.append('<p class="word">%s%s%s%s%s</p>' % (he(sample), DASH, name, DASH, sound))
    parts += [
        "<h2>Other marks</h2>",
        '<p class="en"><b>Dagesh</b> is a dot inside a letter. In %s (b), %s (k) and %s (p) it '
        "changes v, kh and f to b, k and p. In other letters it does not change the sound.</p>"
        % (he("בּ"), he("כּ"), he("פּ")),
        '<p class="en"><b>Shin and sin:</b> with a dot on the right, %s means sh; with a dot '
        "on the left, %s means s.</p>" % (he("שׁ"), he("שׂ")),
        '<p class="en"><b>Qamats said o:</b> in a few words the qamats is said o, as in %s '
        "(kol, every). The glossaries and the word list show the sound.</p>" % he("כָּל"),
        '<p class="en">The vowel comes after its letter in speech: %s is said ma, %s is said '
        "mi. One exception: a patach under a final %s or %s is said before the letter: %s "
        "ruach, %s tapuach.</p>" % (he("מַ"), he("מִ"), he("ח"), he("ע"), he("רוּחַ"),
                                   he("תַּפּוּחַ")),
    ]
    return page("The letters and the vowel points", "\n".join(parts))


def overrides_in_print(ctx):
    """[(pointed form, transliteration, reason)] for every override printed in the book."""
    book, rows, seen = ctx.book, [], set()
    printed = [g["form"] for s in book.stories for g in s["glossary"]]
    printed += vocab.word_list(book)
    for text in printed:
        for word in text.split():
            if word in seen or word in book.names:
                continue
            seen.add(word)
            value, is_override = book.translit(word)
            if is_override:
                form = book.forms.get(word)
                reason = form.reason if form and form.translit else book.lemmas[word].reason
                rows.append((word, value, reason))
    return sorted(rows, key=lambda r: vocab.alefbet_key(r[0]))


def key_page(ctx):
    rules = [
        "Letters: b for %s and v for %s; k for %s and kh for %s; p for %s and f for %s." % (
            he("בּ"), he("ב"), he("כּ"), he("כ"), he("פּ"), he("פ")),
        "ch is %s and kh is %s without a dot; both sound like ch in Bach." % (he("ח"), he("כ")),
        "ts is %s; sh is %s and s is %s or %s." % (he("צ"), he("שׁ"), he("שׂ"), he("ס")),
        "An apostrophe (') marks a sounded %s or %s in the middle of a word, as in "
        "ta'im (tasty)." % (he("א"), he("ע")),
        "Vowels: a, e, i, o, u as in Spanish or Italian.",
        "A shva that is said is written e; a silent shva is not written.",
        "Silent letters are not written: %s at the end of a word, and %s or %s without a "
        "vowel of their own." % (he("ה"), he("א"), he("ע")),
        "A doubled letter (dagesh) is written once. Stress is not marked.",
        "Names are spelled as in the English translations.",
        "Short words joined to a name are written with a hyphen: ve-Noa (and Noa).",
    ]
    parts = ["<h1>Transliteration key</h1>",
             '<p class="en">The transliterations in this book are made by a small set of '
             "rules from the pointed spelling:</p>"]
    parts += ['<p class="rule">%s</p>' % r for r in rules]
    rows = overrides_in_print(ctx)
    if rows:
        parts.append("<h2>Words said differently from the rules</h2>")
        parts.append('<p class="en">For these words everyday speech differs from the rules, '
                     "so the book prints the everyday sound:</p>")
        for word, value, reason in rows:
            parts.append('<p class="word">%s%s<i>%s</i>%s%s</p>' % (
                he(word), DASH, esc(value), DASH, esc(reason)))
    return page("Transliteration key", "\n".join(parts))


def story_page(ctx, i):
    book, story = ctx.book, ctx.book.stories[i]
    sid = story["id"]
    parts = ['<h1 id="top">%s</h1>' % esc(story_heading(i, story)),
             he_p(story["title_he"], "he-title")]
    groups = paragraphs(story["sentences"])
    for group in groups:
        parts.append(he_p(" ".join(story["sentences"][k]["he"] for k in group), "he-story"))
    parts.append('<h2 id="glossary">Glossary</h2>')
    for entry in story["glossary"]:
        value, _ = translit_of(book, entry["form"])
        parts.append('<p class="gloss">%s%s<i>%s</i>%s%s</p>' % (
            he(entry["form"]), DASH, esc(value), DASH, mixed(entry["en"])))
    parts.append('<h2 id="questions">Questions</h2>')
    for n, q in enumerate(story["questions"], 1):
        parts.append('<p class="q" id="q%d">%d. %s <a href="answers.xhtml#a-%s-%d">See the '
                     'answer</a></p>' % (n, n, esc(q["q"]), sid, n))
    parts.append('<h2 id="translation">Translation</h2>')
    parts.append('<p class="en"><b>%s</b></p>' % esc(story["title_en"]))
    for group in groups:
        parts.append('<p class="en">%s</p>' % esc(" ".join(story["sentences"][k]["en"]
                                                            for k in group)))
    return page(story_heading(i, story), "\n".join(parts))


def answers_page(ctx):
    parts = ["<h1>Answer key</h1>"]
    for i, story in enumerate(ctx.book.stories):
        parts.append('<h2 id="%s">%s</h2>' % (story["id"], esc(story_heading(i, story))))
        for n, q in enumerate(story["questions"], 1):
            parts.append('<p class="answer" id="a-%s-%d">%d. %s <a href="%s#q%d">Back to the '
                         'question</a></p>' % (story["id"], n, n, esc(q["a"]), story_file(i), n))
            parts.append(he_p(story["sentences"][q["sentence_index"]]["he"], "he-quote"))
    return page("Answer key", "\n".join(parts))


HEADING_LETTER = {"ש": "שׁ שׂ"}     # every shin in the book carries its dot


def words_page(ctx):
    book = ctx.book
    lemmas = vocab.word_list(book)
    no_infinitive = "יָכוֹל"       # can: a verb with no infinitive
    verbs = ("(to ...; %s, can, has none)" % he(no_infinitive) if no_infinitive in lemmas
             else "(to ...)")
    parts = ["<h1>The A1 word list</h1>",
             '<p class="en">These are all the %d words used in the stories, in alef-bet order, '
             "each in its dictionary form: verbs in the infinitive %s, nouns in the "
             "singular, adjectives in the masculine singular.</p>" % (len(lemmas), verbs)]
    current = None
    for lemma in lemmas:
        first = vocab.FINAL.get(consonants(lemma)[0], consonants(lemma)[0])
        if first != current:
            current = first
            parts.append('<h2 id="w%d">%s</h2>' % (vocab.ALEFBET.index(first),
                                                   he(HEADING_LETTER.get(first, first))))
        value, _ = translit_of(book, lemma)
        parts.append('<p class="word">%s%s<i>%s</i>%s%s</p>' % (
            he(lemma), DASH, esc(value), DASH, mixed(book.lemmas[lemma].en)))
    parts.append('<h2 id="names">Names in the stories</h2>')
    bases = sorted({n.name for n in book.names.values()}, key=vocab.alefbet_key)
    for base in bases:
        parts.append('<p class="word">%s%s%s</p>' % (he(base), DASH, esc(book.names[base].en)))
    return page("The A1 word list", "\n".join(parts))


def credits_page(ctx):
    parts = ["<h1>About this book</h1>",
             '<p class="en">%s is the first book of the series %s. It has twelve original '
             "stories set in everyday Israeli life. All names, people and events are "
             "fictional.</p>" % (esc(TITLE), esc(SERIES)),
             '<p class="en">%s</p>' % esc(ai_sentence(ctx)),
             '<p class="en">A program checked that every word form in the stories is in the '
             "word list, that every glossary word appears in its story, that each word is "
             "spelled the same way throughout and carries vowel points (the program does not "
             "judge whether the points are right), and that no two stories share a run of "
             "eight words.</p>",
             "<h2>Credits</h2>",
             '<p class="en">%s</p>' % esc(font_credit(ctx)),
             '<p class="en">The cover was drawn by computer code for this book; it uses no '
             "photographs or stock images.</p>"]
    if ctx.font and ctx.ofl:
        parts.append('<h2 id="ofl">SIL Open Font License, Version 1.1</h2>')
        for block in ctx.ofl.replace("\r\n", "\n").split("\n\n"):
            block = " ".join(block.split())
            if block:
                parts.append('<p class="small">%s</p>' % esc(block))
    parts.append('<p class="en"><b>%s</b></p>' % esc(SERIES_LINE))
    return page("About this book", "\n".join(parts))


# --------------------------------------------------------------------------- structure


# Short front matter, so a free sample or Look Inside reaches story 1; the letter guide and
# the transliteration key are reference pages at the back (the how-to page links to them).
FRONT = [("title.xhtml", "title", "Title page"), ("toc.xhtml", "toc", "Contents"),
         ("copyright.xhtml", "copyright", "Copyright"),
         ("howto.xhtml", "howto", "How to use this book")]
BACK = [("answers.xhtml", "answers", "Answer key"),
        ("primer.xhtml", "primer", "The letters and the vowel points"),
        ("key.xhtml", "key", "Transliteration key"),
        ("words.xhtml", "words", "The A1 word list"),
        ("credits.xhtml", "credits", "About this book")]
BUILDERS = {"title": title_page, "toc": toc_page, "copyright": copyright_page,
            "howto": howto_page, "primer": primer_page, "key": key_page,
            "answers": answers_page, "words": words_page, "credits": credits_page}


def nav_tree(ctx):
    """[(label, href, [(label, href)])] in reading order, two levels at most."""
    tree = [(label, href, []) for href, _, label in FRONT]
    for i, story in enumerate(ctx.book.stories):
        f = story_file(i)
        tree.append((story_heading(i, story), f, [("Glossary", f + "#glossary"),
                                                  ("Questions", f + "#questions"),
                                                  ("Translation", f + "#translation")]))
    tree += [(label, href, []) for href, _, label in BACK]
    return tree


def pages(ctx):
    """[(file name, manifest id, xhtml)] in spine order."""
    out = [(href, ident, BUILDERS[ident](ctx)) for href, ident, _ in FRONT]
    out += [(story_file(i), "s%02d" % (i + 1), story_page(ctx, i))
            for i in range(len(ctx.book.stories))]
    out += [(href, ident, BUILDERS[ident](ctx)) for href, ident, _ in BACK]
    return out


# ----------------------------------------------------------------------- direction check


def direction_problems(xml_text):
    """Problems with Hebrew direction in one XHTML document: Hebrew characters outside an
    element marked lang="he" xml:lang="he" dir="rtl", or lang="he" without dir="rtl"."""
    problems = []
    root = ET.fromstring(xml_text.encode("utf-8"))
    if root.get("lang") != "en" or root.get(XML_LANG) != "en":
        problems.append("root element is not lang=en")

    def has_hebrew(text):
        return any(is_hebrew_char(ch) for ch in text or "")

    def walk(el, inside):
        marked = el.get("lang") == "he" and el.get(XML_LANG) == "he" and el.get("dir") == "rtl"
        if el.get("lang") == "he" and el.get("dir") != "rtl":
            problems.append("lang=he without dir=rtl on <%s>" % el.tag.split("}")[-1])
        here = inside or marked
        if has_hebrew(el.text) and not here:
            problems.append("Hebrew outside a he/rtl element: %r" % el.text.strip()[:30])
        for child in el:
            walk(child, here)
            if has_hebrew(child.tail) and not here:
                problems.append("Hebrew outside a he/rtl element: %r" % child.tail.strip()[:30])

    walk(root, False)
    return problems


BLOCKS = {"p", "h1", "h2", "h3", "li", "div"}
STRONG_LATIN = re.compile("[A-Za-z]")


def adjacent_hebrew_problems(xml_text):
    """Two lang="he" elements in one block with only spaces or punctuation between them
    (e.g. "בּ/ב"): a reader that treats dir="rtl" as an embedding, not an isolate, swaps
    them, so a Latin letter written next to them ends up beside the wrong Hebrew one."""
    problems = []
    root = ET.fromstring(xml_text.encode("utf-8"))

    def segments(el, out):
        for child in el:
            if child.get("lang") == "he":
                out.append(None)
            else:
                out.append(child.text or "")
                segments(child, out)
            out.append(child.tail or "")

    for block in root.iter():
        tag = block.tag.split("}")[-1]
        if tag not in BLOCKS or block.get("lang") == "he":
            continue
        parts = []
        segments(block, parts)
        between, seen = "", False
        for part in parts:
            if part is None:
                if seen and not STRONG_LATIN.search(between):
                    problems.append("Hebrew items next to each other in <%s>: %r" % (
                        tag, " ".join("".join(block.itertext()).split())[:50]))
                seen, between = True, ""
            else:
                between += part
    return problems


def hebrew_tokens_in(xml_text, classes=("he-story", "he-title", "he-quote", "he")):
    """Hebrew tokens inside elements of the given classes (for the review list check)."""
    root = ET.fromstring(xml_text.encode("utf-8"))
    out = []
    for el in root.iter():
        if el.get("class") in classes:
            out += tokens("".join(el.itertext()))
    return out
