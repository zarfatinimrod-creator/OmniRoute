"""Store page texts, the Lulu listing, and the rule check every text goes through."""
import re

from . import config

ITCH_PRICING = {"paid": "Paid", "free": "$0 or donate"}


def fill(template, values):
    text = template
    for key, value in values.items():
        text = text.replace("{%s}" % key, str(value))
    if re.search(r"\{[a-z_]+\}", text):
        raise ValueError("unfilled placeholder in: %s" % text[:80])
    return text


def with_ai_line(description, ai):
    return description + "\n\n" + config.AI_LINES[ai]


def product_books(key):
    """The books a digital product holds: its own book, both wave-1 books for the sampler,
    all four for the bundle."""
    book = config.PRODUCTS[key]["book"]
    if book:
        return [book]
    wave = 1 if key == "sampler" else 2
    return [s for s, b in config.BOOKS.items() if b["wave"] <= wave]


def images_said(meta):
    """True when a paperback's metadata answers Yes to KDP's AI image question."""
    return meta.get("ai_disclosure", {}).get("images", "").startswith("Yes")


def ai_images_unsaid(said, keys):
    """Lulu books and digital products that would be sold without saying what their
    paperback tells KDP: AI-made images. `said` maps a book to images_said(its metadata)."""
    quiet = lambda ai: ai not in config.AI_IMAGES  # noqa: E731
    bad = [s for s, yes in said.items() if yes and quiet(config.BOOKS[s]["ai"])]
    return bad + [k for k in keys if quiet(config.PRODUCTS[k]["ai"])
                  and any(said.get(s) for s in product_books(k))]


def rule_problems(text, store=None):
    """Words a listing must not use, an exclamation mark, or another store's name."""
    faults = []
    low = text.lower()
    for word in config.BANNED:
        if re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(word), low):
            faults.append("banned word %r" % word)
    if "!" in text:
        faults.append("exclamation mark")
    if store:
        for other, words in config.STORE_WORDS.items():
            if other == store:
                continue
            for word in words:
                if re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(word), low):
                    faults.append("names another store (%s)" % word)
    return faults


def product_texts(key, values, author):
    """Name, tagline and full description (with the AI line) of a digital product."""
    product = config.PRODUCTS[key]
    vals = dict(values, author=author)
    name = fill(product["name"], vals)
    description = with_ai_line(fill(product["description"], vals), product["ai"])
    return {"name": name, "tagline": fill(product["tagline"], vals), "description": description,
            "tags": list(product["tags"]), "price_usd": product["price_usd"]}


def store_page(store, key, texts, files, images):
    """The paste values and settings for one product on one store."""
    free = texts["price_usd"] in ("0", "0.00")
    tags = ", ".join(texts["tags"])
    paste = []
    settings = []
    if store == "itch":
        paste = [
            ["Title", texts["name"]],
            ["Short description or tagline", texts["tagline"]],
            ["Pricing", ITCH_PRICING["free" if free else "paid"]],
        ]
        if not free:
            paste.append(["Price (USD)", texts["price_usd"]])
        paste += [["Description", texts["description"]], ["Tags", tags]]
        settings = [
            "Kind of project: Downloadable",
            "Classification: Books",
            "Release status: Released",
            "Revenue share for itch.io: 10% (the default; it may be lowered)",
            "AI disclosure: yes, AI-generated text"
            + (" and images" if config.PRODUCTS[key]["ai"] in config.AI_IMAGES else ""),
            "Uploads: the files listed below",
            "Cover image: cover-630x500.png; screenshots: shot-1.png to shot-4.png",
            "Visibility: Public, then Save",
        ]
    elif store == "gumroad":
        paste = [["Name", texts["name"]], ["Price (USD)", texts["price_usd"]],
                 ["Description", texts["description"]], ["Tags", tags]]
        if not free:  # a refund promise on a free product means nothing
            paste.append(["Refund policy", config.REFUND_POLICY])
        settings = [
            "New product type: Digital product",
            "Currency of this product: USD",
            "Cover: cover-1280x720.png; thumbnail: thumb-600x600.png",
            "Content: upload the files listed below",
        ]
        if free:
            settings.append("Price 0 and 'let customers pay what they want' on (a free product)")
        settings.append("Publish")
    elif store == "payhip":
        paste = [["Product title", texts["name"]], ["Price (USD)", texts["price_usd"]],
                 ["Description", texts["description"]]]
        settings = [
            "Plan: Free; store currency: USD; EU VAT: on",
            "Product image: image-1200x1200.png (set the store's image ratio to square, 1:1)",
            "Upload the files listed below",
        ]
        if free:
            settings.append("Turn on 'pay what you want' with a minimum of 0")
        settings.append("Publish")
    else:
        raise ValueError("unknown store %r" % store)
    return {"store": config.STORES[store]["label"], "store_key": store, "product": key,
            "paste": paste, "settings": settings, "files": files, "images": images}


def lulu_description(kdp_description):
    """The KDP description with the corrections of config.LULU_DESCRIPTION_CHANGES that
    apply to it. Returns (text, [(old, new), ...] applied)."""
    text, applied = kdp_description, []
    for old, new, why in config.LULU_DESCRIPTION_CHANGES:
        if old in text:
            text = text.replace(old, new)
            applied.append([old, new, why])
    return text, applied


def lulu_listing(pb, row, author):
    """Paste values for the Lulu Bookstore: the KDP paperback's own title, subtitle,
    description (corrected by lulu_description, with the AI line) and keywords; Lulu
    category, print options, price."""
    meta, spec = pb["meta"], config.BOOKS[pb["slug"]]
    kdp_text, changes = lulu_description(meta["description"])
    description = with_ai_line(kdp_text, spec["ai"])
    title_sub = meta["title"] + ": " + meta["subtitle"]
    if len(title_sub) > 200:
        raise ValueError("%s: title and subtitle are longer than 200 characters" % pb["slug"])
    if re.search(r"[^\x20-\x7e]", meta["title"] + meta["subtitle"]):
        raise ValueError("%s: title or subtitle has a character outside Latin letters" % pb["slug"])
    paste = [
        ["Title", meta["title"]],
        ["Subtitle", meta["subtitle"]],
        ["Author (contributor)", author],
        ["Description", description],
        ["Keywords", ", ".join(meta["keywords"])],
        ["Category", spec["lulu_category"]],
        ["Price (USD)", spec["lulu_list_usd"]],
    ]
    return {"store": "Lulu", "store_key": "lulu", "product": pb["slug"], "paste": paste,
            "changed_from_kdp": changes,
            "print": dict(config.LULU_PRINT, Trim="%g x %g in" % tuple(pb["book"]["trim_in"]),
                          Pages=row["pages"]),
            "price": row,
            "price_rule": ("If Lulu shows a print cost C, the price must be at least 2 x C; if 2 x C "
                           "is above the list price here, use the next .99 above 2 x C."),
            "files": ["lulu/%s/interior.pdf" % pb["slug"], "lulu/%s/cover.pdf" % pb["slug"]]}


def page_markdown(page):
    lines = ["# %s: %s" % (page["store"], page["paste"][0][1]), ""]
    if page.get("print"):
        lines += ["Print book for the Lulu Bookstore only. Files: %s." % ", ".join(page["files"]), ""]
        for old, new, why in page.get("changed_from_kdp", []):
            lines += ["The description differs from the KDP one here: \"%s\" reads \"%s\" (%s)."
                      % (old, new, why), ""]
    lines += ["## Paste values", ""]
    for field, value in page["paste"]:
        lines += ["### %s" % field, "", "```text", value, "```", ""]
    if page.get("settings"):
        lines += ["## Settings", ""] + ["- %s" % s for s in page["settings"]] + [""]
    if page.get("print"):
        lines += ["## Print options", ""] + ["- %s: %s" % (k, v) for k, v in page["print"].items()]
        row = page["price"]
        lines += ["", "## Price", "",
                  "- Estimated print cost: %.2f USD (UNVERIFIED estimate; Lulu shows the real one)"
                  % row["est_print_cost_usd"],
                  "- Twice the cost: %.2f USD; list price %.2f USD" % (row["twice_cost_usd"],
                                                                      row["list_price_usd"]),
                  "- Revenue per copy: %s USD (no distribution fee in the Lulu Bookstore)"
                  % row["revenue_formula"],
                  "- %s" % page["price_rule"], ""]
    if page.get("files") and not page.get("print"):
        lines += ["## Files to upload", ""] + ["- %s" % f for f in page["files"]] + [""]
    if page.get("images"):
        lines += ["## Images", ""] + ["- %s" % i for i in page["images"]] + [""]
    return "\n".join(lines)


def paste_values(pages):
    return [value for page in pages for _, value in page["paste"]]
