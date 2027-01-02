"""The logic of the KDP Cover Template & Spine Width Calculator, free of the Apify
SDK and of any network code: input checks, one row of numbers per book, and the
template files."""
import os
import re

from common import cover
from common import kdp_rules as rules
from puzzlebooks import kdp

MAX_BOOKS = 100
LABEL_MAX = 80
DPIS = (150, 300)
EVENT_TEMPLATE = "cover-template"
EVENT_QUOTE = "print-quote"
PRICES_USD = {EVENT_TEMPLATE: 0.02, EVENT_QUOTE: 0.002}  # the Store prices, for the README


class InputError(ValueError):
    """The input as a whole cannot be used; the run fails with this message."""


def options(raw):
    """Check the run-wide input. Returns a dict; raises InputError."""
    if not isinstance(raw, dict):
        raise InputError("the input must be a JSON object")
    books = raw.get("books")
    if not isinstance(books, list) or not books:
        raise InputError("books must be a non-empty list of books")
    if len(books) > MAX_BOOKS:
        raise InputError("at most %d books per run, got %d" % (MAX_BOOKS, len(books)))
    numbers_only = raw.get("numbersOnly")
    numbers_only = False if numbers_only is None else numbers_only
    if not isinstance(numbers_only, bool):
        raise InputError("numbersOnly must be true or false")
    dpi = raw.get("pngDpi")
    dpi = 300 if dpi is None else dpi
    if isinstance(dpi, str) and dpi.strip().isdigit():  # the Console's select sends "300"
        dpi = int(dpi)
    if dpi not in DPIS or isinstance(dpi, bool):
        raise InputError("pngDpi must be \"300\" or \"150\"")
    codes = raw.get("marketplaces")
    codes = ["US"] if codes is None else codes
    if not isinstance(codes, list) or not codes:
        raise InputError("marketplaces must be a non-empty list such as [\"US\", \"UK\"]")
    unknown = [c for c in codes if c not in kdp.MARKETPLACES]
    if unknown:
        raise InputError("unknown marketplace %s; use %s" % (
            ", ".join(map(str, unknown)), ", ".join(kdp.MARKETPLACES)))
    return {"books": books, "numbersOnly": numbers_only, "pngDpi": dpi,
            "marketplaces": list(dict.fromkeys(codes))}


def slug(text, limit=40):
    text = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return text[:limit].strip("-")


def file_keys(index, label, row):
    name = (slug(label) if label else "") or slug("%s-%sp-%s-%s" % (
        row["trim"], row["pagesUsed"], row["paper"], row["binding"]))
    base = "%03d-%s-template" % (index, name)
    return base + ".pdf", base + ".png"


def book_row(index, book, opts):
    """One dataset row for one book. A book that breaks a rule gives a row whose
    `error` says why; such a row is never charged."""
    row = {"index": index, "label": None, "binding": None, "trim": None, "paper": None,
           "pages": None, "error": None, "notes": [], "rulesReadOn": rules.RULES_READ_ON}
    try:
        if not isinstance(book, dict):
            raise ValueError("each book must be an object with trim, pages, paper and binding")
        label = book.get("label")
        if label is not None and (not isinstance(label, str) or len(label) > LABEL_MAX):
            raise ValueError("label must be text of at most %d characters" % LABEL_MAX)
        row["label"] = label
        binding = book.get("binding", rules.PAPERBACK)
        if binding not in rules.BINDINGS:
            raise ValueError("binding must be paperback or hardcover, got %r" % (binding,))
        paper = book.get("paper", "white")
        row.update({"binding": binding, "paper": paper, "pages": book.get("pages"),
                    "trim": book.get("trim")})
        width_in, height_in = rules.parse_trim(book.get("trim", ""), binding)
        row["trim"] = rules.trim_name(width_in, height_in)
        pages, notes = rules.pages_used(binding, width_in, height_in, paper, book.get("pages"))
        price = book.get("listPriceUsd")
        if price is not None and (isinstance(price, bool) or not isinstance(price, (int, float))
                                  or price <= 0):
            raise ValueError("listPriceUsd must be a positive number")
        numbers = cover.numbers(binding, width_in, height_in, pages, paper, opts["pngDpi"],
                                opts["marketplaces"], None if price is None else float(price))
    except ValueError as error:
        row["error"] = str(error)
        return row
    row.update(numbers)
    row["notes"] = notes + numbers["notes"]
    if opts["numbersOnly"]:
        row["templatePdfKey"] = row["templatePngKey"] = None
    else:
        row["templatePdfKey"], row["templatePngKey"] = file_keys(index, row["label"], row)
    row["error"] = None
    return row


def make_files(row, folder, dpi, font_dir=None):
    """Write the template PDF and PNG of a valid row into `folder`. Returns their paths."""
    width_in, height_in = rules.parse_trim(row["trim"], row["binding"])
    pdf = os.path.join(folder, row["templatePdfKey"])
    png = os.path.join(folder, row["templatePngKey"])
    cover.build_template(row["binding"], width_in, height_in, row["pagesUsed"], row["paper"],
                         pdf, png, dpi, font_dir)
    return pdf, png
