"""Listing metadata: the values the owner pastes into KDP (metadata.md / metadata.json).

Shared limits and banned words come read-only from the sibling puzzle-books project
(income/puzzle-books, or $EHS_PUZZLEBOOKS), imported the way hebrew-books' pb.py does it;
nothing here edits that project. tests/test_meta.py pins the values used.
"""
import os
import sys

from . import CODE, SERIES, SUBTITLE, TITLE, VOLUME

PB_DIR = os.environ.get("EHS_PUZZLEBOOKS") or os.path.join(os.path.dirname(CODE), "puzzle-books")
if PB_DIR not in sys.path:
    sys.path.insert(0, PB_DIR)

from puzzlebooks import metadata as pbmeta  # noqa: E402

# 2.99: the floor of the 70% band. Twelve stories of about 100 words each are a short book next
# to 64-82 page A1 readers at 5.95, so volume 1 is priced at the floor.
PRICE_USD = 2.99
ROYALTY = 0.70
BAND_70 = (2.99, 12.99)
DELIVERY_PER_MB = 0.15
# No Amazon program names (e.g. "Short Reads") and no words already in the title ("hebrew").
KEYWORDS = ["learn ivrit for adults", "nikud reading practice",
            "graded reader with english translation", "vocabulary with transliteration",
            "ulpan self study", "modern israeli language", "read with vowel points"]
CATEGORIES = ["Foreign Language Study & Reference > Instruction > Hebrew",
              "Foreign Language Study & Reference > Readers (or the nearest bilingual/readers "
              "entry)"]
CHECKED_SENTENCE = ("The stories, glossaries, questions and translations were written with an "
                    "AI assistant and checked by a native Hebrew speaker.")
UNCHECKED_SENTENCE = ("The stories, glossaries, questions and translations were written with "
                      "an AI assistant.")
DESCRIPTION = """Short, simple stories for your first steps in reading modern Hebrew.

Easy Hebrew Stories for Beginners (Level A1) gives English-speaking adults and teens twelve original stories set in everyday Israeli life: a cafe, a bus ride, the market, a family dinner, a day at the beach. Each story is about 100 words long and uses short sentences, mostly in the present tense.

Every word carries full vowel points (niqqud), so you can sound it out. The whole book stays inside a closed list of {lemmas} everyday words, and a program checked every word form in the stories against that list. The complete list is printed at the back.

After each story you will find a glossary of 10 to 15 key words in pointed Hebrew with a transliteration and an English meaning, 3 to 5 comprehension questions in English, and a full English translation, placed after the story so you can try the Hebrew first.

The front of the book explains how to use it. The back has the answer key, a short guide to the Hebrew letters and vowel points, a transliteration key and the word list.

This book is for beginners who know the Hebrew letters or are learning them now. It is not a grammar course and it has no audio. The level label follows the CEFR description of A1 and is the author's own judgement. {ai_sentence}

{series_line}"""
AI_DEGREE = ("Yes. Tool: Claude (Anthropic). Choose the whole work, with minimal or no "
             "editing; choose extensive editing only if the owner's check rewrote many "
             "sentences.")
AI_ANSWERS = {
    "Text": AI_DEGREE,
    "Translations": AI_DEGREE,
    "Images": "Yes. The cover was designed by the AI assistant and drawn by program code; no "
              "image generator was used.",
}
OWNER_ORDER = [
    "review-sentences.pdf: every sentence with its English, about 50 minutes; answer the "
    "open questions at its top first",
    "the cover (cover.jpg)",
    "review-words.pdf only for rows marked override or list",
]


def delivery_cost(epub_bytes):
    """Amazon.com delivery cost in USD for a file of this size: 0.15 per MB, minimum 0.01."""
    return max(0.01, round(DELIVERY_PER_MB * epub_bytes / (1024 * 1024), 2))


def build(lemma_count, epub_bytes, author, checked=False):
    series = {"name": SERIES, "number": VOLUME}
    description = pbmeta.fill(DESCRIPTION, {
        "lemmas": lemma_count,
        "ai_sentence": CHECKED_SENTENCE if checked else UNCHECKED_SENTENCE,
        "series_line": pbmeta.series_line_text(series)})
    delivery = delivery_cost(epub_bytes)
    return {
        "language": "English",
        "title": TITLE, "subtitle": SUBTITLE, "series": series, "author": author,
        "description": description, "keywords": KEYWORDS, "categories": CATEGORIES,
        "publishing_rights": "I own the copyright and I hold the necessary publishing rights "
                             "(not a public domain work).",
        "age_range": "13 to 18+ (optional)", "pre_order": "No",
        "ai_generated": AI_ANSWERS,
        "kdp_select": "Suggested: enroll. It binds the eBook to Amazon for 90 days and renews "
                      "by itself until automatic renewal is turned off. While enrolled, do not "
                      "sell this eBook or its text in any other store (Google Play, Gumroad, "
                      "etc.); print editions are allowed.",
        "territories": "All territories (worldwide rights)",
        "price": {
            "list_price_usd": PRICE_USD, "royalty_plan": "70%", "band_70": list(BAND_70),
            "epub_bytes": epub_bytes, "delivery_cost_usd": delivery,
            "royalty_per_us_sale_usd": round(ROYALTY * (PRICE_USD - delivery), 2),
        },
        "checked_by_native_speaker": checked,
    }


def problems(meta):
    """Limit and banned-word problems in the metadata (empty list when all is well)."""
    out = []
    if len(meta["title"]) + len(meta["subtitle"]) > pbmeta.MAX_TITLE_AND_SUBTITLE:
        out.append("title + subtitle over %d characters" % pbmeta.MAX_TITLE_AND_SUBTITLE)
    desc = meta["description"]
    if len(desc) > pbmeta.MAX_DESCRIPTION:
        out.append("description over %d characters" % pbmeta.MAX_DESCRIPTION)
    for word in pbmeta.BANNED_IN_DESCRIPTION:
        if word in desc.lower():
            out.append("description contains %r" % word)
    if not desc.rstrip().endswith(pbmeta.series_line_text(meta["series"])):
        out.append("the series line does not end the description")
    if len(meta["keywords"]) != pbmeta.KEYWORDS:
        out.append("%d keywords, need %d" % (len(meta["keywords"]), pbmeta.KEYWORDS))
    for kw in meta["keywords"]:
        if len(kw) > pbmeta.MAX_KEYWORD:
            out.append("keyword over %d characters: %s" % (pbmeta.MAX_KEYWORD, kw))
        for word in pbmeta.BANNED_IN_KEYWORDS:
            if word in kw.lower():
                out.append("keyword %r contains %r" % (kw, word))
        if '"' in kw or "<" in kw:
            out.append("keyword with quotes or HTML: %s" % kw)
    lo, hi = meta["price"]["band_70"]
    if not lo <= meta["price"]["list_price_usd"] <= hi:
        out.append("price outside the 70% band")
    return out


def to_markdown(meta, questions=(), draft=False):
    """metadata.md: the owner's check first, then the KDP values to paste."""
    p = meta["price"]
    lines = ["# KDP listing values: %s" % meta["title"], ""]
    if draft:
        lines += ["**DRAFT: the author is a placeholder. Do not upload these files; rebuild "
                  "with the real pen name.**", ""]
    lines += ["## First: the owner's check, in this order", ""]
    lines += ["%d. %s" % (n, step) for n, step in enumerate(OWNER_ORDER, 1)]
    if questions:
        lines += ["", "### Open questions for the native speaker", ""]
        lines += ["- Story %s, sentence %d (%s): %s" % (q["story"][1:].lstrip("0"),
                                                      q["sentence"], q["now"], q["question"])
                  for q in questions]
    lines += [
        "", "## Values", "",
        "Create > Kindle eBook. Paste each value as it stands.", "",
        "- Language: **%s**" % meta["language"],
        "- Title: **%s**" % meta["title"],
        "- Subtitle: **%s**" % meta["subtitle"],
        "- Series: **%s**, number **%d**" % (meta["series"]["name"], meta["series"]["number"]),
        "- Author: **%s**" % meta["author"],
        "- Contributors: none", "",
        "## Description", "", meta["description"], "",
        "## Keywords (7)", "",
    ]
    lines += ["%d. %s" % (n, k) for n, k in enumerate(meta["keywords"], 1)]
    lines += ["", "## Categories (names not verified in the picker: pick the closest)", ""]
    lines += ["- %s" % c for c in meta["categories"]]
    lines += ["", "## Other fields", "",
              "- Publishing rights: %s" % meta["publishing_rights"],
              "- Age range: %s" % meta["age_range"],
              "- Pre-order: %s" % meta["pre_order"],
              "- Manuscript: easy-hebrew-stories-a1.epub (fallback: "
              "easy-hebrew-stories-a1-nofont.epub, see the previewer stop rule)",
              "- Cover: cover.jpg (do not use the cover creator)",
              "- KDP Select: %s" % meta["kdp_select"],
              "- Territories: %s" % meta["territories"],
              "- Royalty: **%s**; list price **%.2f USD** on Amazon.com; other marketplaces: "
              "KDP's automatic conversion" % (p["royalty_plan"], p["list_price_usd"]),
              "- Delivery cost: KDP computes it from its own converted file, so expect "
              "0.01-0.05 USD (this EPUB is %d bytes; at 0.15 USD/MB that is %.2f USD). Royalty "
              "per US sale about %.2f USD before tax withholding" % (
                  p["epub_bytes"], p["delivery_cost_usd"], p["royalty_per_us_sale_usd"]),
              "", "## AI-generated content", ""]
    lines += ["- %s: %s" % (k, v) for k, v in meta["ai_generated"].items()]
    lines += ["", "## Before publishing", "",
              "- Online previewer: check Kindle e-reader, tablet and phone at stories 1, 6 and 12 "
              "and on the transliteration key page. All of these must hold: vowel points sit on "
              "their letters; Hebrew paragraphs run right to left (the period at the left end, "
              "the opening quote at the right); glossary lines show Hebrew, then the "
              "transliteration, then the English; on the key page b goes with the dotted בּ "
              "(bet with a dot inside). If any fails, upload the no-font file and check again; "
              "if any fails in both files, do not publish.",
              "- The description says the text was checked by a native speaker only after that "
              "check is done (rebuild with --checked)." if not meta["checked_by_native_speaker"]
              else "- Native-speaker check: recorded (built with --checked).", ""]
    return "\n".join(lines)
