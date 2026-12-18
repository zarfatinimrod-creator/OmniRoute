"""The KDP listing of one book: metadata.json, metadata.md and prices.md.

The description comes from the book's template filled with the built book's own
counts. The AI-content answers disclose everything (text, pictures, Hebrew words). Until
the owner has checked the Hebrew (build.py --hebrew-approved) the listing says so in
plain words and must not be submitted.
"""
import json
import re

from . import reuse

NOT_CHECKED = "NOT YET CHECKED - do not submit"


def ai_answers(approved):
    """The AI-content answers. The Hebrew is said to be checked only after the owner, a
    native Hebrew speaker, has checked it (--hebrew-approved)."""
    checked = ("checked by a native Hebrew speaker" if approved else
               "the Hebrew is %s" % NOT_CHECKED)
    return {
        "used_ai": "Yes",
        "text": "Yes: entire work (every English sentence was drafted by an AI assistant); "
                "minimal or no editing unless the owner rewrites text",
        "images": "Yes: entire work (every picture, puzzle and the cover were designed by an AI "
                  "assistant as shapes in code and drawn by ordinary code; tool: Claude "
                  "(Anthropic), shapes written as code)",
        "translations": "Yes: some sections (the Hebrew words and their English glosses; %s)"
                        % checked,
    }
BANNED_KEYWORD_WORDS = ("best", "free", "new", "kindle", "amazon", "sale")
MONTHS = ("January February March April May June July August September October November "
          "December").split()
WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def description(book, counts):
    return book["description_template"].format(**counts)


def money(book, pages):
    kdp = reuse.kdp()
    w, h = book["trim_in"]
    price = book["price_usd"]
    cost = kdp.printing_cost(pages, w, h)
    net = kdp.royalty(price, pages, w, h)
    return {"list_price_usd": price, "printing_cost_usd": round(cost, 3),
            "royalty_usd": round(net, 2), "after_10pct_withholding_usd":
            round(kdp.after_withholding(net, 0.10), 2),
            "min_list_price_usd": kdp.min_list_price(pages, w, h)}


def build(book, counts, author, approved=False):
    kdp = reuse.kdp()
    rows = kdp.price_table(book, counts["pages"], "paperback")
    return {
        "hebrew_checked": bool(approved),
        "status": "ready to submit" if approved else NOT_CHECKED,
        "title": book["title"], "subtitle": book["subtitle"], "author": author,
        "language": "English", "reading_direction": "left to right",
        "description": description(book, counts), "keywords": list(book["keywords"]),
        "categories": list(book["categories"]), "reading_age": "4 to 8",
        "low_content": "No", "large_print": "No", "isbn": "free KDP ISBN",
        "print": {"ink": "black and white", "paper": "white", "trim_in": book["trim_in"],
                  "bleed": "no bleed", "cover_finish": "glossy"},
        "pages": counts["pages"], "counts": counts,
        "ai_content": ai_answers(approved), "money": money(book, counts["pages"]),
        "prices": rows, "price_problems": kdp.price_problems(rows),
        "expanded_distribution": "off",
    }


def listing_problems(meta, cover_text=None):
    """Faults against KDP's listing rules and our own."""
    faults = []
    if len(meta["title"]) + len(meta["subtitle"]) >= 200:
        faults.append("title + subtitle is not under 200 characters")
    kw = meta["keywords"]
    if len(kw) != 7 or len(set(k.lower() for k in kw)) != 7:
        faults.append("need 7 distinct keywords")
    for k in kw:
        if len(k) > 50:
            faults.append("keyword over 50 characters: %s" % k)
        if any(re.search(r"\b%s\b" % w, k.lower()) for w in BANNED_KEYWORD_WORDS):
            faults.append("keyword with a banned word: %s" % k)
    if len(meta["categories"]) != 3:
        faults.append("need 3 categories")
    d = meta["description"]
    if len(d) > 4000:
        faults.append("description over 4000 characters")
    patterns = {"URL": r"https?://|www\.|\.com\b", "email": r"@", "phone": r"\d{3}[-. ]\d{3,4}",
                "review": r"\breview|\bstars?\b|testimonial", "price": r"[$€£]|\bUSD\b",
                "year": r"\b\d{4}\b"}
    for what, pat in patterns.items():
        if re.search(pat, d, re.I):
            faults.append("description contains a %s" % what)
    for name in MONTHS + WEEKDAYS:
        if re.search(r"\b%s\b" % name, d):
            faults.append("description names %s" % name)
    if cover_text is not None and " ".join(meta["title"].split()) not in " ".join(cover_text.split()):
        faults.append("the cover does not show the title")
    if meta["price_problems"]:
        faults.extend(meta["price_problems"])
    return faults


def prices_md(meta):
    lines = ["# Prices: %s (paperback, %d pages)" % (meta["title"], meta["pages"]), "",
             "| Marketplace | Currency | List price | Printing cost | Minimum | Rate | Royalty |",
             "|---|---|---|---|---|---|---|"]
    for r in meta["prices"]:
        lines.append("| %s | %s | %s | %s | %s | %d%% | %s |" % (
            r["site"], r["currency"], r["list_price"], r["printing_cost"], r["min_list_price"],
            round(r["royalty_rate"] * 100), r["royalty"]))
    lines += ["", "Royalty = rate x list price - printing cost (KDP's formula; the 60% rate needs "
              "the list price at or above the threshold of each currency).", ""]
    return "\n".join(lines)


def metadata_md(meta):
    m = meta["money"]
    out = ["# %s" % meta["title"], ""]
    if not meta.get("hebrew_checked"):
        out += ["**%s.** No native Hebrew speaker has checked the Hebrew words yet. "
                "Do not submit this listing or upload interior-proof.pdf; rebuild with "
                "--hebrew-approved after the check." % NOT_CHECKED, ""]
    out += ["Fields for KDP \"Create paperback\", in order. Copy each value exactly.", "",
           "| Field | Value |", "|---|---|",
           "| Language | %s |" % meta["language"],
           "| Title | %s |" % meta["title"],
           "| Subtitle | %s |" % meta["subtitle"],
           "| Series | leave empty |",
           "| Author | %s |" % meta["author"],
           "| Publishing rights | I own the copyright |",
           "| Sexually explicit | No |",
           "| Reading age | %s |" % meta["reading_age"],
           "| Low-content book | %s |" % meta["low_content"],
           "| Large print | %s |" % meta["large_print"],
           "| ISBN | %s |" % meta["isbn"],
           "| Print options | black and white interior, white paper, 8.5 x 11 in, no bleed, "
           "glossy cover |",
           "| Expanded Distribution | %s |" % meta["expanded_distribution"], "",
           "## Description", "", meta["description"], "",
           "## Keywords", ""]
    out += ["%d. %s" % (i + 1, k) for i, k in enumerate(meta["keywords"])]
    out += ["", "## Categories (closest match in the picker)", ""]
    out += ["- %s" % k for k in meta["categories"]]
    out += ["", "## AI-generated content", "",
            "- Did you use AI-based tools to create content: %s" % meta["ai_content"]["used_ai"],
            "- Text: %s" % meta["ai_content"]["text"],
            "- Images: %s" % meta["ai_content"]["images"],
            "- Translations: %s" % meta["ai_content"]["translations"], "",
            "## Money on Amazon.com (%d pages, %.2f USD)" % (meta["pages"], m["list_price_usd"]), "",
            "- Printing cost: %.2f USD (exact %.3f)" % (m["printing_cost_usd"], m["printing_cost_usd"]),
            "- Royalty per copy: %.2f USD (0.60 x %.2f - %.3f)" % (m["royalty_usd"],
                                                                 m["list_price_usd"],
                                                                 m["printing_cost_usd"]),
            "- After 10%% US withholding: %.2f USD" % m["after_10pct_withholding_usd"],
            "- KDP minimum list price: %.2f USD" % m["min_list_price_usd"], "",
            "Other marketplaces: prices.md.", ""]
    return "\n".join(out)


def write(folder, meta):
    import os
    with open(os.path.join(folder, "metadata.json"), "w", encoding="utf-8") as h:
        json.dump(meta, h, indent=1, ensure_ascii=False)
        h.write("\n")
    with open(os.path.join(folder, "metadata.md"), "w", encoding="utf-8") as h:
        h.write(metadata_md(meta))
    with open(os.path.join(folder, "prices.md"), "w", encoding="utf-8") as h:
        h.write(prices_md(meta))
