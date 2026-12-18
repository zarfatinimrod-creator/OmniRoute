"""Everything around the four editions that is not a book file: the price of each
edition in every Amazon marketplace, the series page and Author Central texts, the
A+ Content projects and pictures, and the owner's step-by-step addendum in Hebrew.

Every value pasted into a KDP form is computed here from the real books (the
paperback folder and the hardcover folders) and written once; the Hebrew addendum
reads the same values, so nothing is typed twice.
"""
import json
import os
import re

from . import aplus, books, kdp

SLUGS = ("sudoku-ladder", "birdwatcher")
SERIES_FILE = os.path.join(books.BOOKS_DIR, "series.json")
READ_ON = "2026-12-06"
BIO_BANNED = (r"\bI\b", r"\bmy\b", r"\byears?\b", r"\blives\b", r"\baward", r"\bexpert")
MAX_SERIES_TEXT = 1000


def load_series():
    with open(SERIES_FILE, encoding="utf-8") as handle:
        return json.load(handle)


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False)
        handle.write("\n")


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


# ------------------------------------------------------------------ series and author page


def series_texts(series, author, titles, birds):
    """Series name, description and the Author Central biography, filled in and checked.

    books/series.json holds one ordered series: its books in order, each with its
    number, and the books that stand alone. `series` (may be empty) must match its
    name. The old unordered form, with a line to add to each paperback, still works."""
    template = load_series()
    name = template.get("name") or series
    if series and name != series:
        raise ValueError("the series is %r, not %r" % (name, series))
    for title in titles:
        if title not in template["description"]:
            raise ValueError("the series description does not name %r" % title)
    texts = {
        "name": name,
        "ordered": template["ordered"],
        "description": template["description"].replace("{birds}", str(birds)),
        "biography": template["biography"].replace("{author}", author),
    }
    if template["ordered"]:
        texts["books"] = []
        for entry in template["books"]:
            book = books.load_book(entry["slug"])
            if book.get("series") != {"name": name, "number": entry["number"]}:
                raise ValueError("%s does not say it is %s, Book %d" % (
                    entry["slug"], name, entry["number"]))
            texts["books"].append({"slug": entry["slug"], "title": book["title"],
                                   "number": entry["number"]})
        texts["standalone"] = [{"slug": slug, "title": books.load_book(slug)["title"]}
                               for slug in template.get("standalone", [])]
        texts["aplus_headline"] = template["aplus_headline"]
        texts["aplus_body"] = template["aplus_body"]
    else:
        texts["paperback_description_line"] = template["paperback_description_line"].replace(
            "{series}", name)
        texts["books"] = list(template["books"])
    return texts


def series_problems(texts):
    """Reasons the series or biography text breaks our rules; empty when clean."""
    faults = []
    for key in ("description", "biography"):
        text = texts[key]
        if len(text) > MAX_SERIES_TEXT:
            faults.append("%s is %d characters" % (key, len(text)))
        low = text.lower()
        for bit in ("http", "www", "@", ".com"):
            if bit in low:
                faults.append("%s contains %r" % (key, bit))
        if re.search(r"\{[a-z_]+\}", text):
            faults.append("%s has an unfilled placeholder" % key)
    for pattern in BIO_BANNED:
        if re.search(pattern, texts["biography"]):
            faults.append("the biography says something about a person: %s" % pattern)
    if "pen name" not in texts["biography"]:
        faults.append("the biography does not say the author is a pen name")
    if not texts["name"]:
        faults.append("no series name")
    if texts.get("ordered"):
        numbers = [b["number"] for b in texts["books"]]
        if numbers != list(range(1, len(numbers) + 1)):
            faults.append("the series numbers are not 1, 2, ...: %s" % numbers)
        inside = {b["slug"] for b in texts["books"]}
        for book in texts["standalone"]:
            if book["slug"] in inside:
                faults.append("%s is both in the series and standing alone" % book["slug"])
            if "series" in books.load_book(book["slug"]):
                faults.append("%s stands alone but names a series" % book["slug"])
        faults += aplus.text_problems(texts["aplus_body"], aplus.CAPS["text_body"],
                                      "series A+ body")
    return faults


def series_markdown(texts, author):
    if texts.get("ordered"):
        return ordered_series_markdown(texts, author)
    return "\n".join([
        "# Series page and Author Central",
        "",
        "Paste-ready texts. The series ties the paperbacks and hardcovers of both books under the",
        "pen name. The biography presents the pen name as a small puzzle imprint: it invents no",
        "person, and the author page gets no photo.",
        "",
        "## Series page",
        "",
        "- Series name (%d characters):" % len(texts["name"]),
        "",
        "```text",
        texts["name"],
        "```",
        "",
        "- Reading order: %s (the books share a style; there is no order to read them in)" % (
            "ordered" if texts["ordered"] else "unordered"),
        "- Books: both paperbacks; the hardcovers join when KDP links each to its paperback",
        "- Description (%d characters):" % len(texts["description"]),
        "",
        "```text",
        texts["description"],
        "```",
        "",
        "Add this line at the end of each paperback description (an edit of the details, not a",
        "new title; the hardcover descriptions already end with it):",
        "",
        "```text",
        texts["paperback_description_line"],
        "```",
        "",
        "## Author Central biography for %s" % author,
        "",
        "- Biography (%d characters), English:" % len(texts["biography"]),
        "",
        "```text",
        texts["biography"],
        "```",
        "",
        "- Photo: none.",
        "",
    ])


def ordered_series_markdown(texts, author):
    lines = [
        "# Series page and Author Central",
        "",
        "Paste-ready texts. One ordered series, %s, holds the sudoku books in their order;" % (
            texts["name"]),
        "the other books stand alone. The biography presents the pen name as a small puzzle",
        "imprint: it invents no person, and the author page gets no photo.",
        "",
        "## Series page",
        "",
        "- Series name (%d characters):" % len(texts["name"]),
        "",
        "```text",
        texts["name"],
        "```",
        "",
        "- Reading order: ordered",
        "- Books, by number (paperback first; each hardcover joins at the same number when KDP",
        "  links it to its paperback):",
        "",
    ]
    lines += ["  %d. %s" % (b["number"], b["title"]) for b in texts["books"]]
    lines += [
        "",
        "- Not in any series (leave Series empty): %s" % ", ".join(
            b["title"] for b in texts["standalone"]),
        "- Description (%d characters):" % len(texts["description"]),
        "",
        "```text",
        texts["description"],
        "```",
        "",
        "Each book's description already ends with its series name and number, for example",
        "\"%s, Book %d.\" No description needs editing." % (texts["name"], texts["books"][0]["number"]),
        "",
        "## Author Central biography for %s" % author,
        "",
        "- Biography (%d characters), English:" % len(texts["biography"]),
        "",
        "```text",
        texts["biography"],
        "```",
        "",
        "- Photo: none.",
        "",
    ]
    return "\n".join(lines)


# ------------------------------------------------------------------ prices


def expanded_distribution(book, pages):
    """Whether Expanded Distribution is open to the paperback and the hardcover, and what
    it would pay; the content rule decides it either way."""
    tw, th = book["trim_in"]
    eligible_trim = (float(tw), float(th)) in ((6.0, 9.0), (8.5, 11.0))
    price = book["price_usd"]
    return {
        "paperback_trim_in": [tw, th],
        "paperback_trim_eligible": eligible_trim,
        "paperback_royalty_if_on_usd": round(kdp.expanded_royalty(price, pages, tw, th), 2),
        "paperback_formula": "0.40 x %.2f - %.3f" % (price, kdp.printing_cost(pages, tw, th)),
        "hardcover_eligible": False,
        "decision": "Off",
        "why": "Hardcover books are not eligible. For the paperback the trim is eligible, but "
               "KDP lists puzzle books (sudoku, word search) among the content Expanded "
               "Distribution does not accept, and it would pay only the amount above, about "
               "90 days after the month of sale.",
        "source": "kdp.amazon.com/en_US/help/topic/GQTT4W3T5AYK7L45",
    }


def prices(editions):
    """Every edition in every marketplace, with the checks. `editions` maps
    (slug, binding) to (book, pages)."""
    out = {"read_on": READ_ON, "note": "List prices exclude VAT, GST and JCT, as KDP asks. "
           "Royalty = rate x list price - printing cost, in the marketplace's currency. "
           "Recompute before upload: costs and rates can change.", "editions": []}
    for (slug, binding), (book, pages) in editions.items():
        rows = kdp.price_table(book, pages, binding)
        entry = {"book": slug, "title": book["title"], "binding": binding, "pages": pages,
                 "trim_in": list(book["hardcover"]["trim_in"] if binding == kdp.HARDCOVER
                                 else book["trim_in"]),
                 "rows": rows, "problems": kdp.price_problems(rows)}
        if binding == kdp.HARDCOVER:
            entry["amazon_ca"] = {
                "primary_marketplace": False,
                "how": "Amazon.ca gets the hardcover through Amazon.com; KDP lists no CAD "
                       "hardcover printing cost.",
                "price_if_the_form_asks_cad": book["hardcover"].get("ca_price_if_asked"),
                "rule": "keep that price only if the royalty KDP shows for Amazon.ca is above zero",
            }
        else:
            entry["expanded_distribution"] = expanded_distribution(book, pages)
        out["editions"].append(entry)
    return out


def amount(value, currency):
    if currency == "JPY":
        return "%d" % round(value)
    return "%.2f" % value


def list_price_text(row):
    value = row["list_price"]
    return "%d" % value if row["currency"] in ("JPY", "SEK") and float(value).is_integer() else (
        "%.2f" % value)


def prices_markdown(table):
    lines = ["# List prices in every marketplace", "",
             "Read on %s. %s" % (table["read_on"], table["note"]), ""]
    for entry in table["editions"]:
        lines += ["## %s, %s (%d pages, %g x %g in)" % (
            entry["title"], entry["binding"], entry["pages"], entry["trim_in"][0], entry["trim_in"][1]),
            "",
            "| Marketplace | Currency | List price | Printing cost | Lowest price KDP accepts "
            "| 60% from | Rate | Royalty per copy |",
            "|---|---|---|---|---|---|---|---|"]
        for row in entry["rows"]:
            cur = row["currency"]
            lines.append("| %s | %s | %s | %s | %s | %s | %d%% | %s |" % (
                row["site"], cur, list_price_text(row), format(row["printing_cost"], "g"),
                amount(row["min_list_price"], cur), row["rate_60_from"],
                round(row["royalty_rate"] * 100), amount(row["royalty"], cur)))
        lines.append("")
        if "amazon_ca" in entry:
            ca = entry["amazon_ca"]
            lines += ["Amazon.ca: %s If the form asks for a CAD price anyway, enter %s and %s." % (
                ca["how"], ca["price_if_the_form_asks_cad"], ca["rule"]), ""]
        if "expanded_distribution" in entry:
            ed = entry["expanded_distribution"]
            lines += ["Expanded Distribution: **%s**. %s If it were on: %s = %.2f USD per copy." % (
                ed["decision"], ed["why"], ed["paperback_formula"], ed["paperback_royalty_if_on_usd"]),
                ""]
        if entry["problems"]:
            lines += ["Problems: %s" % "; ".join(entry["problems"]), ""]
    lines += ["Hardcovers are not sold on Amazon.co.jp or Amazon.com.au. Expanded Distribution "
              "is not available for hardcovers.", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ A+


def missing_from_chart(book, texts, chart):
    """The other books of `book`'s ordered series that its comparison chart leaves out:
    the chart is pictures of covers already built, so a later book is added to it once it
    is live (the owner sends its ASIN)."""
    if "series" not in book or not texts.get("ordered"):
        return []
    shown = {column["title"] for column in chart["columns"]}
    return [b["title"] for b in texts["books"] if b["slug"] != book["slug"] and b["title"] not in shown]


def compare_chart(book_list, compare_folder_note="../compare"):
    """The comparison chart both A+ projects share: one column per book (its paperback
    ASIN is filled in by the owner) and one row per metric."""
    template = load_series()
    columns, values = [], []
    for book, data, interior in book_list:
        filled = aplus.counts(book, data, interior)
        columns.append({"title": book["title"],
                        "image": "%s/%s-300x600.png" % (compare_folder_note, book["slug"]),
                        "image_small": "%s/%s-150x300.png" % (compare_folder_note, book["slug"]),
                        "asin": "the paperback ASIN of %s" % book["title"],
                        "alt": "Front cover of %s" % book["title"]})
        values.append({k: aplus.fill(v, filled) for k, v in book["aplus"]["compare"].items()})
    rows = [{"metric": metric, "values": [v[metric] for v in values]}
            for metric in template["compare_rows"]]
    return {"columns": columns, "rows": rows}


# ------------------------------------------------------------------ build


def build(paper_dir, out, author, series=None, font_dir=None, log=print):
    """Write prices, series texts, A+ projects and pictures, and the addendum into `out`.
    `series` may be left out: books/series.json names the series."""
    template = load_series()
    if template["ordered"]:
        if series and series != template["name"]:
            raise SystemExit("the series is %r (books/series.json), not %r" % (
                template["name"], series))
        series = template["name"]
    loaded = {}
    for slug in SLUGS:
        book = books.load_book(slug)
        folder = os.path.join(paper_dir, slug)
        info = read_json(os.path.join(folder, "build-info.json"))
        paper_meta = read_json(os.path.join(folder, "metadata.json"))
        data = read_json(os.path.join(folder, "puzzles.json"))
        hc_path = os.path.join(out, slug + "-hardcover", "metadata.json")
        if not os.path.exists(hc_path):
            raise SystemExit("build the hardcover of %s into %s first" % (slug, out))
        hc_meta = read_json(hc_path)
        author = author or paper_meta["author"]
        for meta in (paper_meta, hc_meta):
            if meta["author"] != author:
                raise SystemExit("%s: the author %r differs from %r" % (slug, meta["author"], author))
        if not template["ordered"] and hc_meta.get("series_name") != series:
            raise SystemExit("%s: the hardcover was built for the series %r, not %r" % (
                slug, hc_meta.get("series_name"), series))
        if template["ordered"]:
            for meta in (paper_meta, hc_meta):
                if meta.get("series") != book.get("series") or "series_name" in meta:
                    raise SystemExit("%s: %s was built before the series ruling (series %r); "
                                     "rebuild it" % (slug, meta["print"]["format"],
                                                     meta.get("series") or meta.get("series_name")))
        loaded[slug] = {"book": book, "info": info, "paper": paper_meta, "hard": hc_meta,
                        "data": data, "folder": folder}
    from . import handover

    # the addendum sends the owner to the paperbacks' page first: it must be there and current
    problem = handover.page_problem(paper_dir)
    if problem:
        raise SystemExit("%s: write it first with build.py --handover --out %s" % (problem, paper_dir))
    os.makedirs(out, exist_ok=True)

    editions = {}
    for slug, item in loaded.items():
        editions[(slug, kdp.PAPERBACK)] = (item["book"], item["paper"]["print"]["pages"])
        editions[(slug, kdp.HARDCOVER)] = (item["book"], item["hard"]["print"]["pages"])
    table = prices(editions)
    faults = [p for entry in table["editions"] for p in entry["problems"]]
    if faults:
        raise SystemExit("a price breaks a rule: %s" % "; ".join(faults))
    write_json(os.path.join(out, "prices.json"), table)
    write_text(os.path.join(out, "prices.md"), prices_markdown(table))
    log("prices: %d editions x their marketplaces" % len(table["editions"]))

    birds = loaded["birdwatcher"]["data"]["totals"]["different_birds"]
    titles = [loaded[s]["book"]["title"] for s in SLUGS
              if not template["ordered"] or "series" in loaded[s]["book"]]
    texts = series_texts(series, author, titles, birds)
    faults = series_problems(texts)
    if faults:
        raise SystemExit("series text breaks a rule: %s" % "; ".join(faults))
    write_json(os.path.join(out, "series.json"), texts)
    write_text(os.path.join(out, "series.md"), series_markdown(texts, author))
    log("series: %s" % series)

    book_list = [(loaded[s]["book"], loaded[s]["data"], loaded[s]["info"]["interior"]) for s in SLUGS]
    chart = compare_chart(book_list)
    compare_facts = aplus.build_compare(
        [(loaded[s]["book"], os.path.join(loaded[s]["folder"], "cover.pdf"),
          loaded[s]["paper"]["print"]["pages"]) for s in SLUGS], os.path.join(out, "aplus", "compare"))
    projects = {}
    for slug in SLUGS:
        item = loaded[slug]
        folder = os.path.join(out, "aplus", slug)
        facts = aplus.build_images(item["book"], item["data"], item["folder"], item["info"], folder,
                                   font_dir=font_dir)
        proj = aplus.project(item["book"], item["data"], item["info"]["interior"], series,
                             texts.get("aplus_body", texts["description"]), chart,
                             texts.get("aplus_headline"))
        faults = aplus.problems(proj)
        faults += [p for about in facts.values() for p in about["problems"]]
        faults += [p for about in compare_facts.values() for p in about["problems"]]
        if len(proj["modules"]) != aplus.MAX_MODULES:
            faults.append("%d modules, five planned" % len(proj["modules"]))
        if faults:
            raise SystemExit("A+ Content for %s breaks a rule: %s" % (slug, "; ".join(faults)))
        later = missing_from_chart(item["book"], texts, chart)
        if later:
            next(m for m in proj["modules"] if m["type"] == aplus.COMPARE)["add_after_live"] = later
        proj["images"] = facts
        proj["compare_images"] = compare_facts
        proj["apply_to"] = ["the paperback ASIN of %s" % item["book"]["title"],
                            "the hardcover ASIN of %s" % item["book"]["title"]]
        proj["marketplaces"] = load_series()["aplus_marketplaces"]
        write_json(os.path.join(folder, "aplus.json"), proj)
        write_text(os.path.join(folder, "aplus.md"), aplus.to_markdown(
            proj, facts, "this folder (the comparison pictures in ../compare)"))
        projects[slug] = proj
        log("A+ %s: 5 modules, %d pictures" % (slug, len(facts)))

    text = handover.addendum(out, paper_dir, loaded, table, texts, projects)
    missing = handover.check(text, loaded, table, texts, projects, out)
    if missing:
        raise SystemExit("the addendum fails its check: %s" % "; ".join(missing[:5]))
    write_text(os.path.join(out, "handover-he-addendum.md"), text)
    log("addendum: handover-he-addendum.md")
    return {"prices": table, "series": texts, "aplus": projects}
