"""Every text a buyer or the owner reads: listings, README, LICENSE, print settings, handover.

Ledger-plain: facts and numbers, no exclamation marks, no emoji, none of the banned words
(spec section 5). The required lines are fixed strings and are checked by verify.py (C13).
"""

MAKING = ("How it was made: parametric Python code written with an AI coding assistant; no "
          "text-to-3D or image-to-3D generator was used. Pictures are computer renders of these "
          "exact files, not photos.")
MAKING_HE = ("איך זה נעשה: קוד פייתון פרמטרי שנכתב בעזרת עוזר תכנות מבוסס בינה מלאכותית; לא "
             "נעשה שימוש במחולל טקסט-לתלת-ממד או תמונה-לתלת-ממד. התמונות הן הדמיות מחשב של "
             "הקבצים האלה בדיוק, לא צילומים.")
OPENER2 = "Prints without supports on a 180 x 180 mm bed at 0.2 mm layers."
OPENER2_HE = "מודפס בלי תמיכות על משטח של 180 x 180 מ\"מ בשכבות של 0.2 מ\"מ."
LICENCE_SUMMARY = ("Personal use: print for yourself and for gifts. Do not share, resell or "
                   "upload the files, changed or not, and do not sell prints.")
LICENCE_SUMMARY_HE = ("שימוש אישי: הדפיסו לעצמכם ולמתנות. אין לשתף, למכור או להעלות את "
                      "הקבצים, בשינוי או בלי, ואין למכור הדפסות.")
NOT_PRINTED = ("These files have not been printed by the seller yet. They pass automated checks "
               "for closed meshes, wall thickness, overhangs and bed size.")
NOT_PRINTED_HE = ("המוכר עדיין לא הדפיס את הקבצים האלה. הם עוברים בדיקות אוטומטיות של רשת "
                  "סגורה, עובי דופן, שיפועים וגודל משטח.")

REQUIRED = {
    "food": ("Use a food-safe filament and, if you can, a stainless-steel nozzle. Hand-wash in "
             "lukewarm water; not for the dishwasher. Layer lines can trap dough: replace a "
             "cutter when it wears.",
             "השתמשו בפילמנט שמתאים למגע במזון, ואם אפשר בפיה מפלדת אל-חלד. שטיפה ביד במים "
             "פושרים; לא למדיח. בין קווי השכבות עלול להיתפס בצק: החליפו חותכן כשהוא נשחק."),
    "magnet": ("Small magnets are dangerous if swallowed. Glue them in firmly and keep magnet "
               "tiles away from young children. Tiles are small parts, not for children under 3.",
               "מגנטים קטנים מסוכנים אם בולעים אותם. הדביקו אותם היטב והרחיקו את אריחי המגנט "
               "מילדים צעירים. האריחים הם חלקים קטנים, לא לילדים מתחת לגיל 3."),
    "mezuzah": ("Scroll not included. Buy the scroll from a seller you trust. PLA softens in sun "
                "and heat: print an outdoor case in PETG or ASA. Rolled scrolls vary; check the "
                "fit before mounting.",
                "הקלף לא כלול. קנו את הקלף ממוכר שאתם סומכים עליו. PLA מתרכך בשמש ובחום: בית "
                "מזוזה לחוץ הדפיסו ב-PETG או ASA. קלפים מגולגלים שונים זה מזה; בדקו את ההתאמה "
                "לפני ההתקנה."),
    "sweets": ("For wrapped sweets only.", "לממתקים עטופים בלבד."),
    "desk": ("Measure your desk; fit depends on it. No load rating is given.",
             "מדדו את עובי השולחן; ההתאמה תלויה בו. לא ניתן דירוג עומס."),
}

BANNED = ["best", "perfect", "guaranteed", "kosher", "certified", "tested", "hand-modelled",
          "no ai", "candle", "flame"]

HOLD_LINE = ("STATUS: HOLD. Do not publish this product until a real test print clicks and the "
             "owner records it (spec section 8, step 6). Until then the files stay unlisted.")

CULTS_LICENCE = "CULTS PU"
PRINTABLES_LICENCE = "Standard Digital File License"


def usd(x):
    return "USD %.2f" % x


def price_line(p):
    if p.free:
        return "free (price 0)"
    s = usd(p.price)
    return s


# ------------------------------------------------------------------ settings

SETTINGS = {
    "D1": dict(material="Food-safe PLA or PETG (a filament sold as suitable for food contact)",
               walls="2 (the 1.0 mm blade tip is 2 lines of 0.45 mm)", topbottom="3 / 3",
               infill="20 % (only the lip has room for it)", brim="none",
               orient="lip on the bed, blade up, as in the file"),
    "D2": dict(material="PLA, two colours if you want the letter in its own colour",
               walls="3", topbottom="4 / 3", infill="20 %", brim="none",
               orient="back on the bed, letter up, as in the file"),
    "D3": dict(material="PLA", walls="3", topbottom="4 / 3", infill="15 %", brim="none",
               orient="floor on the bed, as in the file"),
    "D4": dict(material="PLA", walls="3", topbottom="4 / 4", infill="20 %",
               brim="none, or outside the frame only (a brim inside would join the parts)",
               orient="frame and wheel on the bed, handle up, as in the file"),
    "D5": dict(material="PLA", walls="3", topbottom="4 / 4", infill="15 %", brim="5 mm",
               orient="handle on the bed, tip up, as in the file"),
    "D7": dict(material="PLA indoors; PETG or ASA for a case outdoors or in sun",
               walls="3", topbottom="4 / 4", infill="20 %", brim="none",
               orient="body on its back (rails on the bed); back plate flat; as in the files"),
    "D8": dict(material="PLA", walls="3", topbottom="4 / 4", infill="15 %", brim="none",
               orient="box top-down (coin slot on the bed); bottom panel flat; as in the files"),
    "D9": dict(material="PLA", walls="3", topbottom="4 / 4", infill="15 %", brim="none",
               orient="box opening up; lid flat, text up; as in the files"),
    "D10": dict(material="PLA or PETG", walls="3", topbottom="4 / 4", infill="30 %",
                brim="none", orient="on its side (profile on the bed), as in the file"),
    "D13": dict(material="PLA", walls="2", topbottom="3 / 3", infill="15 %", brim="none",
                orient="strips flat; sleeves on their end; as in the files"),
}
SETTINGS["D6"] = SETTINGS["D5"]
for _d in ("D11", "D12", "D14", "D15"):
    SETTINGS[_d] = SETTINGS["D10"]

SUPPORTS = {
    "D2": "none; the magnet pocket ceiling is a 10.4 mm bridge",
    "D4": "none; every overhang is 45 degrees or steeper",
    "D7": "none; the cavity ceiling of the body is a 14 mm bridge",
}
CLEARANCE = {
    "D2": ("Colour change: plain tiles at 4.0 mm, magnet tiles at 5.0 mm (the letter starts "
           "there). Magnet tiles: glue a 10 x 3 mm disc magnet into the back pocket after "
           "printing."),
    "D4": ("Rotor and frame print together with 0.40 mm clearance. A squashed first layer can "
           "join them: level the bed, then turn the handle firmly once to free the parts."),
    "D7": ("Dovetail clearance 0.30 mm per side; detent 0.4 mm. If the body slides too tight, "
           "lower the flow or the outer-wall line width a little; if loose, a strip of tape on "
           "the back plate rails takes up the play."),
    "D8": ("Bottom panel clearance 0.30 mm in 45 degree grooves; a 0.4 mm ridge clicks it "
           "shut."),
    "D9": "Lid clearance 0.30 mm per side on the inner ledge.",
    "D11": "Jaw gap is the desk thickness minus 0.5 mm, so the clip grips.",
    "D12": "Clamp jaws as D11; screw plate holes 4 mm (teardrop, for printing without support).",
    "D13": "Slots 2.4 mm for 2.0 mm strips; sleeves 2.3 mm inside.",
}


def _part_rows(rows):
    out = []
    for r in rows:
        out.append("  %-46s %3s x  %7.1f cm3  %6.1f g" % (r["file"], r["qty"], r["cm3"],
                                                          r["grams"]))
    return out


def print_settings(product, rows):
    designs = product.designs
    lines = ["PRINT SETTINGS - %s" % product.title_en, ""]
    lines += ["Nozzle: 0.4 mm (stainless steel for food items if you can)" if "D1" in designs
              else "Nozzle: 0.4 mm", "Layer height: 0.2 mm", ""]
    for d in designs:
        s = SETTINGS[d]
        lines += ["%s" % d,
                  "  Material: %s" % s["material"],
                  "  Walls (perimeters): %s" % s["walls"],
                  "  Top / bottom layers: %s" % s["topbottom"],
                  "  Infill: %s" % s["infill"],
                  "  Supports: %s" % SUPPORTS.get(d, "none"),
                  "  Brim: %s" % s["brim"],
                  "  Orientation: %s" % s["orient"]]
        if d in CLEARANCE:
            lines.append("  Notes: %s" % CLEARANCE[d])
        lines.append("")
    lines += ["Volumes and masses (computed from the files; the mass is for a solid print in PLA",
              "at 1.24 g/cm3, an upper bound: real prints with infill weigh less):",
              ""] + _part_rows(rows) + [
        "", "No print times are given: they depend on the printer and the slicer.", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ licence

def license_text(shop=None):
    who = "the seller" + (" (shop: %s)" % shop if shop else "")
    return "\n".join([
        "PERSONAL USE LICENCE, version 1.0",
        "",
        "These 3D print files are licensed, not sold, by %s to the buyer." % who,
        "",
        "1. You may print the files for your own personal, non-commercial use, in any quantity.",
        "2. You may give prints as gifts.",
        "3. You may not sell prints, or use prints in anything you sell.",
        "4. You may not share, resell, re-upload or bundle the files or any edited version of",
        "   them, in whole or in part, free or paid.",
        "5. You may not use the files to train machine-learning or other AI models.",
        "6. The files come as they are, with no warranty of any kind. You check the fit of every",
        "   part before use, and the food safety of the filament, nozzle and printer for any item",
        "   that touches food.",
        "",
        "Summary: " + LICENCE_SUMMARY,
        "",
    ])


# ------------------------------------------------------------------ descriptions

def _inside_lines(product, inv):
    if product.bundle:
        return ["- %s.zip: %s" % (b["pid"], b["title"]) for b in inv["bundle"]] + [
            "- README.txt, LICENSE.txt, print-settings.txt"]
    n, k = inv["n_files"], inv["n_plates"]
    files = "1 STL file and the same file" if n == 1 else "%d STL files and the same %d" % (n, n)
    return ["- %s as 3MF (one per part)" % files,
            "- %d ready plate%s as 3MF (parts 5 mm apart on 180 x 180 mm)" % (k, "s"[:k != 1]),
            "- print-settings.txt with volumes and masses",
            "- README.txt and LICENSE.txt"]


def _inside_lines_he(product, inv):
    if product.bundle:
        return ["- %s.zip: %s" % (b["pid"], b["title_he"]) for b in inv["bundle"]] + [
            "- README.txt, LICENSE.txt, print-settings.txt"]
    n, k = inv["n_files"], inv["n_plates"]
    files = "קובץ STL אחד ואותו קובץ" if n == 1 else "%d קבצי STL ואותם %d" % (n, n)
    plates = "משטח מוכן אחד" if k == 1 else "%d משטחים מוכנים" % k
    return ["- %s בפורמט 3MF (קובץ לכל חלק)" % files,
            "- %s בפורמט 3MF (חלקים במרווח 5 מ\"מ על 180 x 180 מ\"מ)" % plates,
            "- print-settings.txt עם נפחים ומשקלים",
            "- README.txt ו-LICENSE.txt"]


def _settings_short(product):
    if product.bundle:
        return "Print settings for each set are in its own zip."
    s = SETTINGS[product.designs[0]]
    return ("Print settings: %s; nozzle 0.4 mm, layer 0.2 mm, %s walls, %s infill, brim %s. "
            "Full settings per part in print-settings.txt." % (
                s["material"], s["walls"].split(" ")[0], s["infill"], s["brim"].split(",")[0]))


def description_en(product, inv):
    lines = [product.what_en + ".", OPENER2, ""]
    lines += product.about_en
    lines += ["", "What is in the zip:"] + _inside_lines(product, inv) + ["", _settings_short(product), ""]
    for key in product.notes:
        lines.append(REQUIRED[key][0])
    if product.notes:
        lines.append("")
    lines += [NOT_PRINTED, "", MAKING, "", LICENCE_SUMMARY, "Full licence in LICENSE.txt."]
    return "\n".join(lines)


def description_he(product, inv):
    lines = [product.what_he + ".", OPENER2_HE, ""]
    lines += product.about_he
    lines += ["", "מה יש בקובץ ה-zip:"] + _inside_lines_he(product, inv) + [
        "", "הגדרות הדפסה מלאות לכל חלק בקובץ print-settings.txt.", ""]
    for key in product.notes:
        lines.append(REQUIRED[key][1])
    if product.notes:
        lines.append("")
    lines += [NOT_PRINTED_HE, "", MAKING_HE, "", LICENCE_SUMMARY_HE,
              "הרישיון המלא בקובץ LICENSE.txt (באנגלית)."]
    return "\n".join(lines)


def _header(product, place):
    listed = place in product.places
    out = []
    if product.hold:
        out += [HOLD_LINE, ""]
    if product.hold:
        status = "no, on hold"
    elif listed:
        status = "yes"
    else:
        status = "no (this product goes to: %s)" % ", ".join(product.places)
    out += ["PLACE: %s" % place, "LIST HERE: %s" % status, "PRODUCT: %s" % product.pid, ""]
    return out


def _images(inv, kind):
    if kind == "square":
        return inv["images_square"]
    if kind == "gumroad":
        return ["images/cover-16x9.png (cover)", "images/thumb.png (thumbnail)"]
    return inv["images_order"]


def listing_cults(product, inv):
    lines = _header(product, "Cults3D")
    eur = (" (EUR %.2f if the form asks for euros)" % product.eur) if product.eur else ""
    lines += ["TITLE: %s" % product.title_en,
              "PRICE: %s%s" % (price_line(product), eur if not product.free else ""),
              "LICENCE: %s" % CULTS_LICENCE,
              "TAGS: %s" % ", ".join(product.tags),
              "FILES TO UPLOAD: every STL in files/ one by one, then %s.zip" % product.pid,
              "IMAGES, in this order (renders, never in a real-photo slot): %s" % ", ".join(
                  _images(inv, "cults")),
              "AI QUESTION: answer yes and paste the How it was made line below.",
              "", "DESCRIPTION:", description_en(product, inv), ""]
    return "\n".join(lines)


def _gumroad_like(product, inv, place, img_kind):
    lines = _header(product, place)
    lines += ["=== ENGLISH ===",
              "NAME: %s" % product.title_en,
              "PRICE: %s" % price_line(product),
              "TAGS: %s" % ", ".join(product.tags),
              "FILE: %s.zip" % product.pid,
              "IMAGES: %s" % ", ".join(_images(inv, img_kind)),
              "", "DESCRIPTION:", description_en(product, inv), "",
              "=== עברית ===",
              "שם: %s" % product.title_he,
              "מחיר: %s" % ("חינם" if product.free else "%.2f דולר" % product.price),
              "", "תיאור:", description_he(product, inv), ""]
    return "\n".join(lines)


def listing_gumroad(product, inv):
    return _gumroad_like(product, inv, "Gumroad", "gumroad")


def listing_payhip(product, inv):
    return _gumroad_like(product, inv, "Payhip", "square")


def listing_printables(product, inv, shop=None):
    lines = _header(product, "Printables")
    link = ("More designs in the Cults3D shop %s (paste the shop link here)." % shop if shop
            else "More designs in my Cults3D shop: (paste the shop link here before publishing).")
    lines += ["TITLE: %s" % product.title_en,
              "LICENCE: %s" % PRINTABLES_LICENCE,
              "TAGS: %s, AI" % ", ".join(product.tags),
              "AI TAG: add it (optional on Printables; adding it is the honest choice).",
              "FILES TO UPLOAD: every STL and 3MF in files/",
              "IMAGES: %s" % ", ".join(_images(inv, "cults")),
              "", "DESCRIPTION:", description_en(product, inv), "", link, ""]
    return "\n".join(lines)


def readme(product, inv):
    lines = [product.title_en, "=" * min(len(product.title_en), 78), "",
             product.what_en + ".", OPENER2, ""]
    lines += product.about_en + [""]
    if product.bundle:
        lines += ["Inside:"] + _inside_lines(product, inv) + [""]
    else:
        lines += ["Inside:",
                  "- files/  one STL per part and its 3MF twin (same mesh, millimetres)",
                  "- plates/ ready plates as 3MF, parts 5 mm apart on a 180 x 180 mm bed",
                  "- print-settings.txt, LICENSE.txt, preview.png (a render)", "",
                  "Parts (file, how many to print for one set):"]
        lines += ["- %s  x%d" % (r["file"], r["qty"]) for r in inv["rows"]] + [""]
    for key in product.notes:
        lines.append(REQUIRED[key][0])
    if product.notes:
        lines.append("")
    lines += [NOT_PRINTED, "", MAKING, "", LICENCE_SUMMARY, "Full licence: LICENSE.txt.", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ owner handover (Hebrew)

def handover_he(products, inv_by_pid, shop=None):
    out = ["# קבצי הדפסה בתלת-ממד - מסירה", "",
           "כל הקבצים נבנו בקוד ועברו את הבדיקות האוטומטיות (verify-report.txt בתיקייה הזו). "
           "שום דבר עוד לא הודפס. התמונות הן הדמיות מחשב, לא צילומים.", "",
           "## מה מוכן", "",
           "| מוצר | שם | מחיר | איפה | הערה |", "|---|---|---|---|---|"]
    for p in products:
        price = "חינם" if p.free else "%.2f$" % p.price
        note = "לא לפרסם עד הדפסת ניסיון שעובדת" if p.hold else ""
        out.append("| %s | %s | %s | %s | %s |" % (p.pid, p.title_he, price,
                                                  ", ".join(p.places), note))
    out += ["", "## סדר פרסום", "",
            "P5 עכשיו (חנוכה נגמרת ב-12 בדצמבר 2026), אחר כך P10, P9, P1, P4, P2, P6, P7, P8, P11. "
            "מוצרי פורים (P1, P4, P10) כדאי שיהיו באוויר עד 31 בינואר 2027. P3 (רעשן) מחכה "
            "להדפסת ניסיון אמיתית.", "",
            "## מה רק אתה עושה", "",
            "1. **Cults3D** (חשבון חינם, נרשמים לבד): אמצעי תשלום Hyperwallet אל ה-PayPal שלך "
            "(לא Payoneer: יש לו דמי שנה). לכל מוצר: מעלים כל STL מ-files/ בנפרד ואת קובץ ה-zip, "
            "4-6 תמונות (iso-front ראשונה), ומעתיקים כותרת, תיאור, תגיות ומחיר מ-listing/cults.txt. "
            "רישיון: CULTS PU. אם יש שאלה על בינה מלאכותית: עונים כן ומדביקים את שורת "
            "How it was made.",
            "2. **Gumroad**: מוצר חדש לכל אחד, קובץ ה-zip, תמונות cover-16x9.png ו-thumb.png, "
            "טקסט מ-listing/gumroad.txt (אנגלית ואז עברית). התשלום מגיע רק אחרי 100 דולר.",
            "3. **Payhip**: אותו דבר, תמונות ריבועיות, טקסט מ-listing/payhip.txt.",
            "4. **Printables** (חשבון חינם): רק P5, P9, P10, רישיון Standard Digital File License, "
            "תגית AI, וקישור לחנות ב-Cults3D בתיאור.",
            "5. לוחצים פרסם. שאלות של קונים: התשובות בקבצי README.txt (Claude יכול לנסח).",
            "6. רשות, בלי עלות: לבקש מחבר או ממייקרספייס להדפיס את P3, חותכן אחד וסביבון אחד "
            "ולצלם. רק אז משחררים את P3.", "",
            "## כמה כסף, בכנות", "",
            "לא נמצאו נתוני מכירות פומביים לקבצים כאלה. הערכה: דצמבר-ינואר 0-50 ש\"ח לחודש, "
            "עונת פורים 0-300 ש\"ח, אחר כך 0-100 ש\"ח לחודש. סביר שבשלושת החודשים הראשונים "
            "ייכנסו פחות מ-100 ש\"ח בסך הכול. צילום של הדפסה אמיתית הוא הדבר שהכי סביר "
            "שיעזור.", "",
            "## איפה הכול", "",
            "כל מוצר בתיקייה משלו: files/, plates/, images/, listing/, print-settings.txt, "
            "README.txt, LICENSE.txt וקובץ zip. build-report.md מפרט קבצים, גדלים ונפחים.", ""]
    if shop:
        out += ["שם החנות שהוזן בבנייה: %s" % shop, ""]
    return "\n".join(out)
