"""The listing for one book: title, description, keywords, categories, print
settings, price arithmetic and the answers to give in the KDP forms. Written as
JSON (for programs) and as Markdown (to paste from).
"""
import re

from . import kdp

BANNED_IN_DESCRIPTION = ("http", "www.", "@", "bestsell", "best-sell", "free", "review")
BANNED_IN_KEYWORDS = ("bestsell", "best sell", "free", "kindle", "amazon", "new", "sale")
MAX_TITLE_AND_SUBTITLE = 199
MAX_DESCRIPTION = 4000
KEYWORDS = 7
MAX_KEYWORD = 50

# The answer for text names the AI-drafted parts of the book in hand: each book
# definition lists its own in "ai_text_parts" (a bird book has no lessons, a
# sudoku book has no word list).
AI_TEXT = "Yes. AI-generated: {ai_text_parts} were drafted with an AI assistant and then edited."
AI_DISCLOSURE = {
    "images": "No. The cover and every drawing inside were made by ordinary program code.",
    "translations": "No.",
    "why": "The puzzles come from ordinary deterministic code ({puzzle_code}), "
           "not from an AI tool. KDP asks about text, images and translations created by an "
           "AI-based tool; only the text qualifies. If the form offers degrees, choose the one "
           "closest to 'some sections, with editing'.",
}
# what makes the puzzles, by kind of book
PUZZLE_CODE = {
    "sudoku": "a search and a rule-based grader",
    "wordsearch": "a word-placement search and fairness checks",
}


def fill(text, values):
    for key, value in values.items():
        text = text.replace("{%s}" % key, str(value))
    if re.search(r"\{[a-z_]+\}", text):
        raise ValueError("unfilled placeholder in: %s" % text[:60])
    return text


def build(book, data, interior, cover, author):
    """Everything about the listing, computed from the real book."""
    pages = interior["pages"]
    tw, th = book["trim_in"]
    counts = {"puzzles": len(data["puzzles"]), "pages": pages}
    if book["kind"] == "sudoku":
        counts["lesson_pages"] = interior["lesson_pages"]
        counts["rungs"] = len(book["rungs"])
        counts["puzzles_per_rung"] = book["rungs"][0]["count"]
    else:
        counts["names_to_find"] = data["totals"]["names_to_find"]
        counts["different_birds"] = data["totals"]["different_birds"]
        counts["habitats"] = len(data["habitats"])
    values = dict(counts)
    values["names"] = "{:,}".format(counts.get("names_to_find", 0))
    values["birds"] = counts.get("different_birds", "")
    description = "\n\n".join(fill(p, values) for p in book["description"])
    large_print = bool(book.get("large_print")) and interior.get("min_reader_text_pt", 16) >= 16
    ai_text = fill(AI_TEXT, {"ai_text_parts": fill(book["ai_text_parts"], values)})
    return {
        "book": book.get("slug", ""),
        "title": book["title"],
        "subtitle": book["subtitle"],
        "author": author,
        "language": book["language"],
        "description": description,
        "keywords": list(book["keywords"]),
        "categories": list(book["categories"]),
        "categories_note": "Pick the closest entries in KDP's category picker; the exact names "
                           "there were not checked.",
        "counts": counts,
        "print": {
            "format": "Paperback",
            "trim_in": [tw, th],
            "pages": pages,
            "ink_and_paper": "Black & white interior with white paper",
            "bleed": "No bleed",
            "cover_finish": book["cover_finish"].capitalize(),
            "isbn": "Get a free KDP ISBN",
            "low_content": "No (puzzle books are not low-content)",
            "large_print": "Yes" if large_print else "No",
            "adult_content": "No",
            "expanded_distribution": "Off",
            "interior_gutter_in": interior["gutter_in"],
            "cover_size_in": [cover["width_in"], cover["height_in"]],
            "spine_in": cover["spine_in"],
        },
        "price": kdp.price_report(book["price_usd"], pages, tw, th),
        "ai_disclosure": dict(
            AI_DISCLOSURE, text=ai_text,
            why=fill(AI_DISCLOSURE["why"], {"puzzle_code": PUZZLE_CODE[book["kind"]]})),
        "files": {"interior": "interior.pdf", "cover": "cover.pdf"},
    }


def problems(meta):
    """Reasons the listing would break KDP's metadata rules; empty when clean."""
    faults = []
    both = len(meta["title"]) + len(meta["subtitle"]) + 1
    if both > MAX_TITLE_AND_SUBTITLE:
        faults.append("title + subtitle is %d characters" % both)
    text = meta["description"]
    if len(text) > MAX_DESCRIPTION:
        faults.append("description is %d characters" % len(text))
    low = text.lower()
    for word in BANNED_IN_DESCRIPTION:
        if word in low:
            faults.append("description contains %r" % word)
    keywords = meta["keywords"]
    if len(keywords) != KEYWORDS:
        faults.append("%d keywords, need %d" % (len(keywords), KEYWORDS))
    if len({k.lower() for k in keywords}) != len(keywords):
        faults.append("a keyword is repeated")
    for keyword in keywords:
        if len(keyword) > MAX_KEYWORD:
            faults.append("keyword too long: %s" % keyword)
        for word in BANNED_IN_KEYWORDS:
            if re.search(r"\b%s\b" % re.escape(word), keyword.lower()):
                faults.append("keyword %r contains %r" % (keyword, word))
    if not 2 <= len(meta["categories"]) <= 3:
        faults.append("%d categories, need 2 or 3" % len(meta["categories"]))
    price = meta["price"]
    if price["list_price_usd"] < price["min_list_price_usd"]:
        faults.append("price is below KDP's minimum")
    if price["royalty_per_copy_usd"] <= 0:
        faults.append("royalty is not positive")
    if str(meta["counts"]["puzzles"]) not in meta["subtitle"]:
        faults.append("the puzzle count in the subtitle is not the real count")
    if str(meta["counts"]["puzzles"]) not in text:
        faults.append("the description does not state the real puzzle count")
    return faults


def to_markdown(meta):
    p, price = meta["print"], meta["price"]
    lines = [
        "# %s" % meta["title"],
        "",
        "Paste-ready values for the KDP paperback form. Check the price numbers against the KDP",
        "price page on the day of upload: printing costs and royalty rates can change.",
        "",
        "## Book details",
        "",
        "- Language: %s" % meta["language"],
        "- Title: %s" % meta["title"],
        "- Subtitle: %s" % meta["subtitle"],
        "- Author: %s" % (meta["author"] or "(the name you choose; then rebuild with --author)"),
        "- Series, edition: leave empty",
        "- Adult content: %s" % p["adult_content"],
        "- Low-content book: %s" % p["low_content"],
        "- Large print: %s (tick the box only if KDP shows one)" % p["large_print"],
    ]
    if p["large_print"] == "Yes":
        # KDP's own size rule for the box was not found; ours is 16 pt for all reader text
        lines.append(
            "  - If KDP's large-print help page asks for a size larger than 16 pt, untick Large "
            "print and remove \"Large-Print\" from the subtitle and the cover: in books/%s.json set "
            "\"large_print\" to false, take the words \"large print\" out of the subtitle, the "
            "description, the keywords and the back-cover text, and rebuild (the cover and the "
            "title page print the subtitle). Our rule today: every text the reader needs is 16 pt "
            "or larger; solution grids, page numbers and the copyright page are smaller."
            % (meta.get("book") or "<book>"))
    lines += [
        "",
        "### Description",
        "",
        meta["description"],
        "",
        "### Keywords (one per box)",
        "",
    ]
    lines += ["%d. %s" % (n, k) for n, k in enumerate(meta["keywords"], start=1)]
    lines += ["", "### Categories", "", meta["categories_note"], ""]
    lines += ["- %s" % c for c in meta["categories"]]
    lines += [
        "",
        "## Content",
        "",
        "- ISBN: %s" % p["isbn"],
        "- Print options: %s; trim size %g x %g in; %s; %s cover" % (
            p["ink_and_paper"], p["trim_in"][0], p["trim_in"][1], p["bleed"], p["cover_finish"]),
        "- Manuscript: interior.pdf (%d pages)" % p["pages"],
        "- Cover: cover.pdf (%.4f x %.4f in, spine %.4f in, made for exactly %d pages)" % (
            p["cover_size_in"][0], p["cover_size_in"][1], p["spine_in"], p["pages"]),
        "",
        "### AI-generated content question",
        "",
        "- Text: %s" % meta["ai_disclosure"]["text"],
        "- Images: %s" % meta["ai_disclosure"]["images"],
        "- Translations: %s" % meta["ai_disclosure"]["translations"],
        "",
        meta["ai_disclosure"]["why"],
        "",
        "## Pricing",
        "",
        "- Territories: all (worldwide rights)",
        "- Primary marketplace: Amazon.com",
        "- List price: %.2f USD (let KDP convert the other marketplaces)" % price["list_price_usd"],
        "- Expanded Distribution: %s" % p["expanded_distribution"],
        "",
        "| | USD |",
        "|---|---|",
        "| Printing cost per copy (%d pages, %s trim) | %.3f |" % (
            p["pages"], price["trim_class"], price["printing_cost_usd"]),
        "| Royalty rate at this price | %d%% |" % round(price["royalty_rate"] * 100),
        "| Royalty per copy sold on Amazon.com | %.2f |" % price["royalty_per_copy_usd"],
        "| After 10%% US tax withholding (treaty claim made) | %.2f |" % (
            price["royalty_after_10pct_withholding_usd"]),
        "| After 30%% US tax withholding (no tax form) | %.2f |" % (
            price["royalty_after_30pct_withholding_usd"]),
        "| Lowest price KDP accepts | %.2f |" % price["min_list_price_usd"],
        "| Royalty with Expanded Distribution (40%%) | %.2f |" % (
            price["expanded_distribution_royalty_usd"]),
        "",
        "Arithmetic: royalty rate x list price - printing cost = %s." % price["formula"],
        "",
        "## What is in the book",
        "",
    ]
    lines += ["- %s: %s" % (k.replace("_", " "), v) for k, v in meta["counts"].items()]
    lines.append("")
    return "\n".join(lines)
