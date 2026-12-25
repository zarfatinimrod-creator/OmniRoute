"""The hardcover listing of a book: the paperback listing with the hardcover's trim,
price, description lines and series, plus the checks that keep the two editions
linked (KDP links them when the title and the author match exactly) and honest
(the description says the puzzles are the same as in the paperback).

The book definition carries a "hardcover" block: trim, finish, the edits to the
paperback description, the lines it ends with and the copyright-page lines.

Series: a book of an ordered series ("series" in its definition) ends its description
with "<series>, Book <n>." through metadata.build, the same line as its paperback. A
book that stands alone has no series line. A "{series}" placeholder in the closing
lines (the old unordered series) still takes the series name given to build().
"""
import copy
import re

from . import kdp, metadata

SAME_AS_PAPERBACK = "same as in the paperback edition"


def description_paragraphs(book, series, values):
    """The paperback description with the hardcover's edits applied (each edit must
    match exactly once) and its closing lines added. Placeholders other than the
    series stay for metadata.build to fill."""
    hc = book["hardcover"]
    paragraphs = list(book["description"])
    for old, new in hc.get("description_replace", []):
        hits = sum(p.count(old) for p in paragraphs)
        if hits != 1:
            raise ValueError("%s: %r occurs %d times in the description" % (book["title"], old, hits))
        paragraphs = [p.replace(old, new) for p in paragraphs]
    for line in hc["description_end"]:
        paragraphs.append(line.replace("{series}", series))
    return paragraphs


def uses_series_name(book):
    """True when the hardcover's closing lines carry the old {series} placeholder."""
    return any("{series}" in line for line in book["hardcover"]["description_end"])


def build(book, data, interior, cover, author, series=None):
    """Everything about the hardcover listing, computed from the real hardcover book.
    `series` is needed only by closing lines with {series}; for a book of an ordered
    series it may be given and must then be that series' name."""
    own = book.get("series", {}).get("name")
    if series and own and series != own:
        raise ValueError("%s belongs to the series %r, not %r" % (book["title"], own, series))
    if uses_series_name(book) and not series:
        raise ValueError("a hardcover listing needs the series name")
    tw, th = book["hardcover"]["trim_in"]
    price = kdp.list_price_for(book, kdp.HARDCOVER, "US")
    view = copy.deepcopy(book)
    view["description"] = description_paragraphs(book, series or "", {})
    view["trim_in"] = [tw, th]
    view["price_usd"] = price
    meta = metadata.build(view, data, interior, cover, author)
    pages = interior["pages"]
    meta["edition"] = "hardcover"
    if uses_series_name(book):
        # an unordered series has a name only; metadata.py keeps "series" for ordered
        # series with a number, so the hardcover uses its own key
        meta["series_name"] = series
    meta["print"].update({
        "format": "Hardcover",
        "trim_in": [tw, th],
        "cover_finish": book["hardcover"].get("cover_finish", book["cover_finish"]).capitalize(),
        "isbn": "Get a free KDP ISBN (the hardcover gets its own; it cannot share the paperback's)",
        "expanded_distribution": "Not available for hardcover books",
        "cover_size_in": [cover["width_in"], cover["height_in"]],
        "board_in": cover.get("board_in"),
        "wrap_in": cover.get("wrap_in"),
        "hinge_in": cover.get("hinge_in"),
    })
    meta["price"] = kdp.price_report(price, pages, tw, th, binding=kdp.HARDCOVER)
    meta["prices"] = kdp.price_table(book, pages, kdp.HARDCOVER)
    meta["ca_price_if_asked"] = book["hardcover"].get("ca_price_if_asked")
    return meta


def trim_phrase(trim):
    return "%g x %g" % tuple(trim)


def problems(meta, paperback_meta=None):
    """Reasons the hardcover listing is wrong; empty when it is sound."""
    faults = list(metadata.problems(meta))
    text = meta["description"]
    if trim_phrase(meta["print"]["trim_in"]) not in text:
        faults.append("the description does not state the hardcover trim")
    if "%d pages" % meta["print"]["pages"] not in text:
        faults.append("the description does not state the real page count")
    if SAME_AS_PAPERBACK not in text:
        faults.append("the description does not say the puzzles are the paperback's")
    if "series_name" in meta and ("One of the %s." % meta["series_name"]) not in text:
        faults.append("the description does not end with the series line")
    if isinstance(meta.get("series"), dict) and not text.endswith(
            metadata.series_line_text(meta["series"])):
        faults.append("the description does not end with the series name and number")
    if re.search(r"\{[a-z_]+\}", text):
        faults.append("an unfilled placeholder is left in the description")
    faults += kdp.price_problems(meta["prices"])
    if paperback_meta is not None:
        for key in ("title", "subtitle", "author"):
            if meta[key] != paperback_meta[key]:
                faults.append("%s differs from the paperback's: editions would not link" % key)
        if meta["print"]["pages"] != paperback_meta["print"]["pages"]:
            faults.append("page count differs from the paperback's")
        if meta["keywords"] != paperback_meta["keywords"]:
            faults.append("keywords differ from the paperback's")
        if meta["categories"] != paperback_meta["categories"]:
            faults.append("categories differ from the paperback's")
        if trim_phrase(paperback_meta["print"]["trim_in"]) + " inch" in text and (
                paperback_meta["print"]["trim_in"] != meta["print"]["trim_in"]):
            faults.append("the description still names the paperback trim")
    return faults


def money(row):
    cur = row["currency"]
    if cur == "JPY":
        return "%d" % row["list_price"]
    return "%.2f" % row["list_price"] if isinstance(row["list_price"], float) else str(row["list_price"])


def amount(value, currency):
    return "%d" % round(value) if currency == "JPY" else "%.2f" % value


def series_line(meta):
    series = meta.get("series")
    if isinstance(series, dict):
        return ("- Series: %s, number %d (join the series the paperback is in; if KDP links the "
                "editions it may fill this in itself)" % (series["name"], series["number"]))
    if meta.get("series_name"):
        return "- Series: leave empty; the books are added on the series page (handover step ד)"
    return "- Series: leave empty (this book stands alone, in no series)"


def to_markdown(meta):
    p, price = meta["print"], meta["price"]
    lines = [
        "# %s (hardcover)" % meta["title"],
        "",
        "Paste-ready values for the KDP hardcover form. Check the price numbers against the KDP",
        "price page on the day of upload: printing costs and royalty rates can change.",
        "",
        "## Hardcover details",
        "",
        "- Language: %s" % meta["language"],
        "- Title: %s" % meta["title"],
        "- Subtitle: %s" % meta["subtitle"],
        series_line(meta),
        "- Edition number: leave empty",
        "- Author: %s (exactly as on the paperback, so that KDP links the two editions)" % (
            meta["author"] or "(the name you choose; then rebuild with --author)"),
        "- Adult content: %s" % p["adult_content"],
        "- Low-content book: %s" % p["low_content"],
        "- Large print: %s (tick the box only if KDP shows one, as for the paperback)" % (
            p["large_print"]),
        "",
        "### Description",
        "",
        meta["description"],
        "",
        "### Keywords (one per box, the same as the paperback)",
        "",
    ]
    lines += ["%d. %s" % (n, k) for n, k in enumerate(meta["keywords"], start=1)]
    lines += ["", "### Categories (the same as the paperback)", "", meta["categories_note"], ""]
    lines += ["- %s" % c for c in meta["categories"]]
    lines += [
        "",
        "## Content",
        "",
        "- ISBN: %s" % p["isbn"],
        "- Print options: %s; trim size %g x %g in; %s; %s cover" % (
            p["ink_and_paper"], p["trim_in"][0], p["trim_in"][1], p["bleed"], p["cover_finish"]),
        "- Manuscript: interior.pdf (%d pages)" % p["pages"],
        "- Cover: cover.pdf (%.4f x %.4f in: wrap %.3f, boards %.3f x %.3f, spine %.4f in; made "
        "for exactly %d pages)" % (p["cover_size_in"][0], p["cover_size_in"][1], p["wrap_in"],
                                   p["board_in"][0], p["board_in"][1], p["spine_in"], p["pages"]),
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
        "- Expanded Distribution: %s" % p["expanded_distribution"],
        "- Amazon.ca: not a primary hardcover marketplace; the book reaches it through Amazon.com."
        " If the form asks for a CAD price anyway, enter %s and keep it only if the royalty KDP "
        "shows is above zero." % meta.get("ca_price_if_asked"),
        "",
        "| Marketplace | Currency | List price | Printing cost | Lowest price KDP accepts | Rate "
        "| Royalty per copy |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in meta["prices"]:
        cur = row["currency"]
        lines.append("| %s | %s | %s | %s | %s | %d%% | %s |" % (
            row["site"], cur, money(row), format(row["printing_cost"], "g"),
            amount(row["min_list_price"], cur), round(row["royalty_rate"] * 100),
            amount(row["royalty"], cur)))
    lines += [
        "",
        "Prices exclude VAT, GST and JCT, as KDP asks; Amazon adds the tax for the shopper.",
        "",
        "| Amazon.com | USD |",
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
        "",
        "Arithmetic: royalty rate x list price - printing cost = %s." % price["formula"],
        "",
        "## What is in the book",
        "",
    ]
    lines += ["- %s: %s" % (k.replace("_", " "), v) for k, v in meta["counts"].items()]
    lines.append("")
    return "\n".join(lines)
