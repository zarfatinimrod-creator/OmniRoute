"""The written documents of a build: prices.md, where.md and the owner's handover in
Hebrew (values to paste stay in English, verbatim).

Country-specific store rules name the seller's country only when --seller-country
gives it; nothing here names a country of its own. Notes about the owner's own
situation (registration, permits) are never written here: they come from the file
given with --owner-notes, and without it the handover has no such gate."""
from . import config, money

SOURCES = {
    "K1": "kdp.amazon.com/en_US/help/topic/GD9PMU58BV24QFZ7 (KDP Select binds the Kindle eBook "
          "only; print and other formats may be distributed elsewhere)",
    "K2": "kdp.amazon.com/en_US/help/topic/G201834170 (a free KDP ISBN can only be used on KDP)",
    "L1": "lulu.com/sell/sell-on-lulu (no fees to make and sell; no ISBN needed for the Lulu "
          "Bookstore; 80% after printing costs)",
    "L2": "help.lulu.com, Creator Revenue Guide 64000262744 (80% of list price minus print cost; "
          "no distribution fee on the Lulu Bookstore; list price at least twice the print cost)",
    "L3": "help.lulu.com article 64000255464 (payout by PayPal monthly from 5 USD; W-8BEN; no "
          "withholding without a Lulu ISBN)",
    "L4": "assets.lulu.com/media/guides/en/lulu-global-distribution-guide.pdf (retail distribution "
          "needs an ISBN and a printed proof copy)",
    "L6": "assets.lulu.com/media/guides/en/lulu-book-creation-guide.pdf (spine = pages / 444 + "
          "0.06 in; 0.125 in bleed; 0.5 in safety margin; gutter table; spine text 0.125 in from "
          "the spine edges, none at 80 pages or fewer; barcode optional off retail)",
    "L7": "blog.lulu.com/print-on-demand-costs-for-authors/ (print cost examples)",
    "D2D": "draft2digital.com/blog/?p=206870 (D2D Print only supports text-based books; low-content "
           "and workbooks go elsewhere)",
    "ING": "ingramspark.com/faq (free ISBN only for US-based publishers)",
    "BN": "help-press.barnesandnoble.com article 46891903290651 (the countries it serves)",
    "BV": "bookvault.app/sell-books-on-amazon/ (title registered with the local ISBN authority first)",
    "G1": "gumroad.com/help/article/66-gumroads-fees (10% + 0.50 USD per sale plus processing; "
          "Discover 30%)",
    "G3": "gumroad.com/help/article/121 (Gumroad collects and remits sales tax and VAT)",
    "G4": "gumroad.com/help/article/79-gumroad-discover (Discover after 100 USD of genuine sales)",
    "P1": "help.payhip.com/article/102-what-are-the-fees (Free plan 5% per sale)",
    "P2": "help.payhip.com/article/127-digital-eu-vat (EU and UK VAT only)",
    "P3": "help.payhip.com/article/64-connecting-your-paypal-account (the countries where a business "
          "PayPal is needed)",
    "I1": "itch.io/docs/creators/payments (collected by itch.io: VAT handled, 10% default share, "
          "payout from 5 USD by PayPal or Payoneer)",
}


def prices_md(lulu_rows, digital_rows):
    lines = ["# Prices and money per sale", "",
             "All in USD, read 2026-12-06. Rules and sources: Lulu %s and %s; itch.io %s; Gumroad %s; "
             "Payhip %s." % ("L2", "L7", "I1", "G1", "P1"), "",
             "## Lulu Bookstore paperbacks", "",
             "Spine = pages / 444 + 0.06 in. Cover = 2 x trim width + spine + 0.25 in by trim height "
             "+ 0.25 in. The print cost is an UNVERIFIED estimate (6 x 9: 2.68 + 0.0143 x pages; "
             "8.5 x 11: 5.48 + 0.020 x (pages - 100)); Lulu shows the real cost before publishing.", "",
             "| Book | Trim | Pages | Spine in | Cover in (pt) | Est. cost | 2 x cost | List | "
             "Revenue = 0.80 x (list - cost) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in lulu_rows:
        lines.append("| %s | %g x %g | %d | %.4f | %.4f x %.2f (%.2f x %.0f) | %.2f | %.2f | %.2f | %s |" % (
            r["title"], r["trim_in"][0], r["trim_in"][1], r["pages"], r["spine_in"],
            r["cover_in"][0], r["cover_in"][1], r["cover_pt"][0], r["cover_pt"][1],
            r["est_print_cost_usd"], r["twice_cost_usd"], r["list_price_usd"], r["revenue_formula"]))
    lines += ["",
              "Price rule: if Lulu shows a print cost C, the price must be at least 2 x C; if 2 x C "
              "is above the list price here, use the next .99 above 2 x C. Lulu buyers also pay "
              "shipping (from about 5.69 USD). No US withholding: the books carry no Lulu ISBN (L3).",
              "", "## Home-print PDFs, net per sale before any US withholding", "",
              "| Product | Price | itch.io (10% share) | Gumroad direct | Gumroad Discover | "
              "Payhip (before PayPal fee) |", "|---|---|---|---|---|---|"]
    for r in digital_rows:
        lines.append("| %s | %.2f | %.2f | %.2f | %.2f | %.2f |" % (
            r["product"], r["price_usd"], r["itch_usd"], r["gumroad_direct_usd"],
            r["gumroad_discover_usd"], r["payhip_usd"]))
    lines += ["",
              "Arithmetic, P = price: itch.io = P - 0.10 P - (0.029 P + 0.30); Gumroad direct = P - "
              "(0.10 P + 0.50) - (0.029 P + 0.30); Gumroad Discover = 0.70 P; Payhip = 0.95 P, then "
              "PayPal's own receiving fee (unknown for his account). A free product nets 0.",
              "", "Example: %s" % worked_example()]
    return "\n".join(lines)


def worked_example():
    p = "4.99"
    return ("4.99 on itch.io = 4.99 - 0.499 - (0.14471 + 0.30) = %s; on Gumroad = 4.99 - 0.999 - "
            "0.44471 = %s." % (money.itch_net(p), money.gumroad_direct_net(p)))


def where_md(country=""):
    """`country`: the seller's country (--seller-country); the rows that depend on it say
    so, and stay general when it is empty."""
    s = SOURCES
    paypal = ("Payhip needs a business PayPal for %s" % country if country else
              "Payhip needs a business PayPal in some countries (P3 lists them)")
    ingram = ("a publisher in %s needs its own ISBN" % country if country else
              "a publisher elsewhere needs its own ISBN")
    bn = ("not available to authors in %s" % country if country else
          "open only to authors in the countries it lists; check the seller's country first")
    rows = [
        ("Paperbacks", "yes, free KDP ISBN", "yes, its own files, no ISBN", "no", "no", "no",
         "KDP Select binds only an ebook (K1); a free KDP ISBN stays on KDP (K2), so Lulu gets "
         "files without an ISBN (L1); Lulu retail distribution stays off (L4)", "K1, K2, L1, L4"),
        ("Hardcovers", "yes", "no", "no", "no", "no",
         "Lulu's minimum price is twice its print cost: about 24-27 USD and up for these "
         "hardcovers against 16.99 / 19.99 USD on KDP (L2, L7)", "L2, L7"),
        ("Printables (US Letter + A4)", "no", "no", "yes (1st)", "yes (2nd)", "optional (3rd)",
         "non-exclusive everywhere; VAT handled by itch.io and Gumroad, only EU and UK VAT by "
         "Payhip; %s (I1, G3, P2, P3)" % paypal, "I1, G3, P2, P3"),
        ("Free sampler", "no", "no", "yes", "yes", "yes",
         "leads buyers to the paid PDFs and the paperbacks; full books are never free", "I1, G1, P1"),
        ("Hebrew spreadsheets", "no", "no", "no", "yes (already built)", "no",
         "see below", "G4, P3"),
        ("Ebooks", "none made", "-", "-", "-", "-",
         "KDP Select would bind only an ebook (K1); none is made, so nothing is exclusive", "K1"),
    ]
    lines = ["# Which edition goes where, and why", "",
             "Read 2026-12-06. Short source keys are listed at the end.", "",
             "| Edition | KDP | Lulu Bookstore | itch.io | Gumroad | Payhip | Rule / reason | Source |",
             "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        lines.append("| %s |" % " | ".join(row))
    lines += ["", "## Exclusivity", "",
              "- KDP Select is an ebook programme: it binds only a Kindle eBook (K1). No ebook is "
              "made, and the paperbacks and hardcovers are not bound by it.",
              "- The free KDP ISBN may be used only on KDP (K2). The Lulu files carry no ISBN, which "
              "the Lulu Bookstore allows (L1).",
              "- Lulu retail distribution would put a second edition on Amazon beside KDP's and needs "
              "a paid proof copy (L4): off.",
              "- itch.io, Gumroad and Payhip are not exclusive; the same PDFs may sell on all three.",
              "", "## Stores rejected", "",
              "- Lulu retail distribution: needs an ISBN and a printed proof copy, which costs money, "
              "and would list a second edition on Amazon beside KDP's. Source: %s." % s["L4"],
              "- Draft2Digital Print: supports text-based books only; puzzle and activity books are "
              "not accepted, and it distributes to Amazon. Source: %s." % s["D2D"],
              "- IngramSpark: a free ISBN only for US-based publishers; %s (price not verified, "
              "assumed not free); it also distributes to Amazon. Source: %s." % (ingram, s["ING"]),
              "- Barnes & Noble Press: %s. Source: %s." % (bn, s["BN"]),
              "- BookVault: the title must first be registered with the local ISBN authority (own "
              "ISBN). Source: %s." % s["BV"],
              "", "## Hebrew spreadsheets: nowhere new", "",
              "The three paid and three free Hebrew products stay on Gumroad only. Payhip has no "
              "marketplace and one currency per store (a second currency would clash with the USD "
              "printables); "
              "itch.io and Lulu have no Hebrew-reading buyers (Lulu titles must be in Latin "
              "letters). The real gain is indirect: the English printables sell on the same Gumroad "
              "account, and Gumroad Discover opens for an account after 100 USD of genuine sales "
              "(G4), which then helps the Hebrew products too. Nothing new is built for them.",
              "", "## Source keys", ""]
    lines += ["- %s: %s" % (k, v) for k, v in s.items()]
    return "\n".join(lines)


# ------------------------------------------------------------------ Hebrew handover

STORE_HE = {
    "itch": ("itch.io", [
        "הגדרות החשבון (פעם אחת): Payments = \"Collected by itch.io\"; תשלום ל-PayPal או Payoneer; "
        "ראיון המס עם מספר הזהות שלך (עמלה חד-פעמית של 3 דולר נלקחת מהמכירות).",
        "לכל מוצר: Create new project, ואז מדביקים את הערכים למטה, אחד-אחד, בשדות בעלי אותו שם.",
    ]),
    "gumroad": ("Gumroad", [
        "אותו חשבון של המוצרים בעברית. New product ואז Digital product.",
        "המטבע של המוצרים האלה בלבד: USD (המוצרים בעברית נשארים במטבע שלהם).",
    ]),
    "payhip": ("Payhip (לא חובה)", [
        "רק אם יש PayPal עסקי ({paypal}). תוכנית Free, מטבע החנות USD, EU VAT פועל.",
    ]),
}
PAYPAL_HE = {True: "Payhip דורש חשבון עסקי למוכרים מ-%s",
             False: "בחלק מהמדינות Payhip דורש חשבון עסקי; הרשימה בקישור P3 ב-where.md"}


def net_range(products):
    """Lowest and highest net per paid PDF sale over the stores, from money.digital_row."""
    nets = []
    for product in products.values():
        if float(product["price_usd"]) > 0:
            row = money.digital_row(product["name"], product["price_usd"])
            nets += [row[k] for k in ("itch_usd", "gumroad_direct_usd", "payhip_usd")]
    return "%.2f-%.2f" % (min(nets), max(nets))


def code(value):
    return "```text\n%s\n```" % value


def page_he(page, out_note):
    lines = ["#### %s" % page["paste"][0][1], ""]
    for field, value in page["paste"]:
        lines += ["- **%s**:" % field, "", code(value), ""]
    if page.get("settings"):
        lines += ["הגדרות (באנגלית כמו במסך):", ""] + ["- %s" % s for s in page["settings"]] + [""]
    if page.get("files"):
        lines += ["קבצים להעלאה (%s):" % out_note, ""] + ["- `%s`" % f for f in page["files"]] + [""]
    if page.get("images"):
        folder = "stores/%s/%s/" % (page["store_key"], page["product"])
        lines += ["תמונות מהתיקייה `%s` (לאשר כל אחת לפני ההעלאה):" % folder, ""]
        lines += ["- `%s`" % i for i in page["images"]] + [""]
    return lines


def review_pages(edition):
    """Pages of a printable that hold text drafted with an AI assistant: from the how-to
    page to the page before the first puzzle, then the lesson pages after it."""
    first = edition["howto_page"]
    pages = list(range(first, edition["first_puzzle_page"]))
    later = [n for n in edition.get("lesson_pages", []) if n not in pages]
    text = "%d-%d" % (pages[0], pages[-1]) if len(pages) > 1 else str(pages[0])
    return text + (", %s" % ", ".join(str(n) for n in later) if later else "")


def review_gate(printables):
    lines = ["## שער 1: לקרוא ולאשר את הטקסטים (פעם אחת, לפני ההעלאה הראשונה)", "",
             "את התיאורים, ההוראות והשיעורים ניסח AI. בכל תיאור כתוב שהם \"drafted with an AI "
             "assistant and edited\", כמו ב-KDP. כדי שזה יהיה נכון, אדם צריך לקרוא ולאשר אותם:", "",
             "- כל Description בקובץ הזה, תחת כל מוצר, ואת התיאור ב-`lulu/*/listing.md`."]
    for slug, info in (printables or {}).items():
        ed = info["editions"]["letter"]
        pdf = "printables/%s/%s-letter.pdf" % (slug, slug)
        lines.append("- `%s`: עמודים %s (הוראות, הסברים ושיעורים). אותם טקסטים נמצאים גם בקובצי Lulu "
                     "של הספר." % (pdf, review_pages(ed)))
    lines += ["- משהו לא נכון או לא ברור: לעצור ולכתוב ל-Claude מה ובאיזה עמוד. Claude יתקן ויבנה "
              "מחדש.",
              "- כשהכול נקרא: לכתוב ל-Claude \"קראתי ואישרתי את הטקסטים\". בלי זה לא מעלים כלום.", ""]
    return lines


def owner_gate(notes):
    """Gate 0 of the handover: the owner's own notes (one per line of the --owner-notes
    file), or nothing at all when there are none."""
    if not notes:
        return []
    return (["## שער 0, לפני כל מכירה בתשלום", ""] + ["- %s" % n for n in notes]
            + ["- זה לא ייעוץ משפטי או ייעוץ מס.", ""])


def handover_he(store_pages, listings, products, lulu_info, sampler, author, printables=None,
                country="", owner_notes=None):
    note = "הנתיבים יחסיים לתיקייה הזאת"
    paypal = PAYPAL_HE[True] % country if country else PAYPAL_HE[False]
    lines = [
        "# העלאה לחנויות נוספות: מה רק אתה עושה", "",
        "Claude בנה את כל הקבצים, הטקסטים והתמונות. Claude לא פותח חשבונות, לא מקליד סיסמאות "
        "ולא לוחץ \"פרסם\". אתה: נכנס לחשבון שלך, מדביק, מעלה ולוחץ פרסום.", "",
    ] + owner_gate(owner_notes) + review_gate(printables) + [
        "## הסדר", "",
        "1. itch.io  2. Gumroad  3. Payhip (לא חובה)  4. Lulu (לא חובה, אחרון).",
        "לפני כל העלאה: לפתוח ולאשר כל תמונה. התמונות של הקבצים: `lulu/*/previews` ו-"
        "`printables/*/previews`. התמונות שמעלים לחנות: קובצי ה-PNG בתיקייה "
        "`stores/<חנות>/<מוצר>/`, הרשומים תחת כל מוצר למטה. כל תמונה מאושרת לפני שמעלים אותה. "
        "אם מסך כלשהו שונה ממה שכתוב כאן: לעצור ולשאול את Claude.", "",
        "המחירים והחשבון המלא: `prices.md`. איזו מהדורה הולכת לאן ולמה: `where.md`.", "",
    ]
    for store in config.STORE_ORDER:
        title, intro = STORE_HE[store]
        lines += ["## %s" % title, ""] + ["- %s" % t.replace("{paypal}", paypal) for t in intro] + [""]
        for page in [p for p in store_pages if p["store_key"] == store]:
            lines += page_he(page, note)
    lines += ["## Lulu (לא חובה, אחרון)", "",
              "- ליצור ספר מודפס ל-Lulu Bookstore בלבד. לא לבחור Retail Distribution ולא להזמין "
              "עותק הגהה (proof).",
              "- להעלות `interior.pdf` ואז `cover.pdf` מהתיקייה של הספר.",
              "- לבדוק את מחיר ההדפסה ש-Lulu מציג מול הכלל: המחיר חייב להיות לפחות פי 2 ממחיר "
              "ההדפסה; אם פי 2 גבוה מהמחיר כאן, לקחת את ה-.99 הבא מעליו.",
              "- להוסיף מקבל תשלום PayPal ב-USD ולהעלות טופס W-8BEN.",
              "- Visibility: Public, ואז Publish.", ""]
    for listing in listings:
        info = lulu_info[listing["product"]]
        lines += page_he(listing, note)
        lines += ["הגדרות הדפסה:", ""] + ["- %s: %s" % (k, v) for k, v in listing["print"].items()]
        lines += ["", "מחיר הדפסה משוער: %.2f USD (הערכה, לא מאומת). הכנסה לעותק: %s USD." % (
            info["price"]["est_print_cost_usd"], info["price"]["revenue_formula"]), ""]
    lines += ["## כסף, בלי הבטחות", "",
              "- מכירה של PDF מכניסה %s דולר; ספר ב-Lulu %s דולר." % (
                  net_range(products), "-".join("%.2f" % v for v in sorted(
                      {min(i["price"]["revenue_usd"] for i in lulu_info.values()),
                       max(i["price"]["revenue_usd"] for i in lulu_info.values())}))),
              "- itch.io משלם מ-5 דולר, אחרי 7 ימים ועוד 10-14 ימי בדיקה. Gumroad משלם רק אחרי 100 "
              "דולר. Payhip ישר ל-PayPal. Lulu פעם בחודש מ-5 דולר.",
              "- בלי קישורים שאתה מפרסם (הסרטונים, משחק הפאזלים) רוב החנויות האלה ימכרו מעט מאוד.", ""]
    return "\n".join(lines)
