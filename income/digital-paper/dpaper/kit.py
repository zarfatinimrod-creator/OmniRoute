"""The store application kit and the owner's papers: logo, banner, application text, ownership
line, contact sheets and the owner's steps in Hebrew.

The store name and the owner's links are never stored in this folder: they come from the
command line (or the environment) and are written only into the output folder."""

import math

from PIL import Image, ImageDraw, ImageFilter

from . import CF_DESIGNER_DESK, HONEST_LINE

LOGO_PX = 1000  # Creative Fabrica: jpg or jpeg, at least 500 x 500 px
BANNER = (1220, 250)  # Creative Fabrica: .jpg or .png, 1220 x 250 px

CREAM = (244, 239, 230)
SLATE = (47, 72, 88)
PENCIL = (232, 184, 74)
PENCIL_SHADE = (205, 152, 52)
PENCIL_LIGHT = (243, 206, 120)
ERASER = (229, 154, 143)
FERRULE = (185, 188, 192)
WOOD = (233, 201, 160)
GRAPHITE = (58, 58, 58)


def _pencil(length, width):
    """A pencil pointing right, as an RGBA image (length x width)."""
    img = Image.new("RGBA", (length, width), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    er = int(width * 0.95)
    fe = int(width * 0.55)
    cone = int(width * 1.5)
    body0, body1 = er + fe, length - cone
    # eraser with a rounded end
    d.rounded_rectangle([0, 0, er + width // 3, width - 1], radius=width // 3, fill=ERASER)
    # ferrule with two rings
    d.rectangle([er, 0, er + fe, width - 1], fill=FERRULE)
    for k in (0.3, 0.7):
        x = er + int(fe * k)
        d.line([(x, 0), (x, width - 1)], fill=(150, 153, 158), width=max(2, width // 14))
    # body: three facets
    third = width / 3
    d.rectangle([body0, 0, body1, int(third)], fill=PENCIL_LIGHT)
    d.rectangle([body0, int(third), body1, int(2 * third)], fill=PENCIL)
    d.rectangle([body0, int(2 * third), body1, width - 1], fill=PENCIL_SHADE)
    # sharpened wood and the graphite point
    tip = length - 1
    d.polygon([(body1, 0), (tip, width / 2), (body1, width - 1)], fill=WOOD)
    g0 = body1 + cone * 0.62
    d.polygon([(g0, width / 2 - width * 0.19), (tip, width / 2), (g0, width / 2 + width * 0.19)], fill=GRAPHITE)
    # scalloped edge where the paint meets the wood
    r = width / 6
    for k in range(3):
        cy = r + k * 2 * r
        d.ellipse([body1 - r, cy - r, body1 + r, cy + r], fill=(PENCIL_LIGHT, PENCIL, PENCIL_SHADE)[k])
    return img


def logo(size=LOGO_PX):
    """A round badge: a 3 x 3 puzzle grid with a pencil laid across it. No text."""
    S = 2
    n = size * S
    img = Image.new("RGB", (n, n), CREAM)
    d = ImageDraw.Draw(img)
    c = n / 2
    R = n * 0.45
    d.ellipse([c - R, c - R, c + R, c + R], fill=SLATE)
    ring = n * 0.012
    r2 = R - n * 0.035
    d.ellipse([c - r2, c - r2, c + r2, c + r2], outline=CREAM, width=int(ring))
    # the grid
    g = n * 0.2
    lw = int(n * 0.016)
    for k in (-1, 1):
        x = c + k * g / 2
        d.line([(x, c - 1.5 * g), (x, c + 1.5 * g)], fill=CREAM, width=lw)
        y = c + k * g / 2
        d.line([(c - 1.5 * g, y), (c + 1.5 * g, y)], fill=CREAM, width=lw)
    # one cell filled, one marked with a dot, one with a ring (a puzzle in progress)
    pad = g * 0.22
    d.rounded_rectangle([c - 1.5 * g + pad, c - 1.5 * g + pad, c - 0.5 * g - pad, c - 0.5 * g - pad], radius=g * 0.08, fill=PENCIL)
    dr = g * 0.13
    d.ellipse([c + g - dr, c - dr, c + g + dr, c + dr], fill=ERASER)
    rr = g * 0.24
    d.ellipse([c - rr, c + g - rr, c + rr, c + g + rr], outline=CREAM, width=int(lw * 0.8))
    # the pencil, lying across the grid from lower left to upper right, with a soft shadow
    p = _pencil(int(n * 0.66), int(n * 0.075))
    p = p.rotate(38, resample=Image.BICUBIC, expand=True)
    shadow = Image.new("RGBA", p.size, (20, 30, 40, 0))
    shadow.putalpha(p.getchannel("A").point(lambda v: int(v * 0.35)).filter(ImageFilter.GaussianBlur(n * 0.008)))
    base = img.convert("RGBA")
    ox, oy = int(c - p.width / 2), int(c - p.height / 2 + n * 0.02)
    base.alpha_composite(shadow, (ox + int(n * 0.01), oy + int(n * 0.018)))
    base.alpha_composite(p, (ox, oy))
    return base.convert("RGB").resize((size, size), Image.LANCZOS)


def banner(papers, logo_img):
    """1220 x 250: the logo on the left, a fanned row of papers on the right. No text."""
    S = 2
    w, h = BANNER
    canvas = Image.new("RGBA", (w * S, h * S), CREAM + (255,))
    lg = logo_img.resize((int(210 * S), int(210 * S)), Image.LANCZOS).convert("RGBA")
    # the logo is a badge on cream: lay it on the cream banner directly
    canvas.alpha_composite(lg, (int(20 * S), int(20 * S)))
    side = 176
    angles = (-6, 4, -3, 5, -4, 3)
    xs = [285 + k * 146 for k in range(len(papers))]
    for k, (pap, x) in enumerate(zip(papers, xs)):
        sq = pap.resize((side * S, side * S), Image.LANCZOS).convert("RGBA")
        sq = sq.rotate(angles[k % len(angles)], resample=Image.BICUBIC, expand=True)
        a = sq.getchannel("A")
        sh = Image.new("RGBA", sq.size, (40, 32, 24, 0))
        sh.putalpha(a.point(lambda v: int(v * 0.3)).filter(ImageFilter.GaussianBlur(6 * S)))
        cx, cy = (x + side / 2) * S, (h / 2) * S
        px, py = int(cx - sq.width / 2), int(cy - sq.height / 2)
        canvas.alpha_composite(sh, (px + 2 * S, py + 6 * S))
        canvas.alpha_composite(sq, (px, py))
    return canvas.convert("RGB").resize(BANNER, Image.LANCZOS)


def ownership_line():
    return (
        "Creative Fabrica account ID ends in NN\n"
        "\n"
        "(Replace NN with the last two digits of your Creative Fabrica account ID, from your account page.\n"
        "Creative Fabrica also accepts the e-mail address of the account instead, but the two digits keep the address private.)\n"
    )


def reason_text(n_packs, n_colourways):
    return (
        "I make seamless pattern papers. Every shape is drawn by code: periodic tilings, scattered botanical "
        "motifs and flowing line fields, recoloured into coordinated palettes. The code is written with an AI "
        "coding assistant; no image-generation model is used, and every listing says so. %d sets are ready for "
        "Creative Fabrica, each one motif in %d colourways (3600 x 3600 px JPG at 300 DPI, plus seamless PNG "
        "tiles), and more sets made with the same tools will follow. I would like to offer them to crafters "
        "who make cards, scrapbook pages and planners." % (n_packs, n_colourways)
    )


def application_md(store_name, n_packs, n_colourways):
    links = [
        ("Adobe Stock", "your Adobe Stock contributor page"),
        ("TeePublic", "your TeePublic store"),
        ("Payhip", "your Payhip store"),
        ("Gumroad", "your Gumroad profile"),
        ("itch.io", "your itch.io creator page"),
    ]
    out = [
        "# Creative Fabrica: store application",
        "",
        "הטופס באנגלית. מעתיקים כל שדה מהבלוק שלו. את השם המלא מקלידים בעצמך.",
        "",
        "## Your full name",
        "",
        "מקלידים בעצמך, כמו בתעודה.",
        "",
        "## The name of your store",
        "",
        "```",
        store_name,
        "```",
        "",
        "שם החנות נהיה חלק מכתובת החנות.",
        "",
        "## Links to any existing stores / Links to your portfolio",
        "",
        "מדביקים רק עמודים שכבר פתוחים לציבור ושיש בהם עיצובים. בכל עמוד צריכה להופיע שורת הבעלות (ownership-line.txt).",
        "",
    ]
    for site, what in links:
        out.append("- %s: the address of %s" % (site, what))
    out += [
        "",
        "## Your reason for wanting to be a designer at Creative Fabrica",
        "",
        "```",
        reason_text(n_packs, n_colourways),
        "```",
        "",
        "## Files in this folder",
        "",
        "- `logo.jpg`: store logo, %d x %d px (the site asks for JPG, at least 500 x 500 px)" % (LOGO_PX, LOGO_PX),
        "- `banner.jpg`: shop banner, %d x %d px (the site asks for 1220 x 250 px)" % BANNER,
        "- `ownership-line.txt`: the line for your Payhip, Gumroad and itch.io pages",
        "",
    ]
    return "\n".join(out)


def ai_question_email():
    return (
        "Subject: AI category for digital papers\n"
        "\n"
        "Hello,\n"
        "\n"
        "I am a new designer. My products are digital papers drawn by code that I wrote with an AI coding "
        "assistant; no image-generation model was used. The upload form shows no AI category or AI option. "
        "Where should I mark these products?\n"
        "\n"
        "Thank you.\n"
    )


def owner_steps_he(store_name, schedule, files, largest_zip=None):
    """The owner's steps in Hebrew. schedule: [(day, [pack names])]; files: {name: zip file};
    largest_zip: (pack name, megabytes) of the biggest ZIP."""
    size_note = ""
    if largest_zip:
        size_note = " הקובץ הגדול ביותר הוא של %s, כ-%d MB." % (largest_zip[0], round(largest_zip[1]))
    out = [
        "# Creative Fabrica: הצעדים שלך",
        "",
        "כל הקבצים נמצאים בתיקייה הזאת. אף שלב לא עולה כסף. אם מופיעה בקשה לתשלום או לכרטיס אשראי, עוצרים ומספרים ל-Claude.",
        "זמן משוער: כשעתיים וחצי בסך הכול. ההעלאות מתפרסות על כשבוע.",
        "כתובות אתרים מקלידים בעצמך בשורת הכתובת של הדפדפן.",
        "",
        "## לפני הכול",
        "",
        "1. קוראים את תנאי המעצבים (Designers Terms, גרסה V1.5) בדפדפן שלך. Claude לא הצליח לקרוא אותם, כי האתר חוסם תוכנות. מקלידים creativefabrica.com, יורדים לתחתית העמוד ומחפשים קישור לתנאים של המעצבים. אם אין קישור, מחפשים בגוגל: Creative Fabrica Designers Terms.",
        "2. בעמוד התנאים לוחצים Ctrl+F ומחפשים את המילים AI, artificial ו-generat.",
        "3. אם כתוב שאסור למכור עבודה שנעשתה בעזרת AI, גם קוד שנכתב בעזרת AI, עוצרים כאן ומספרים ל-Claude. לא פותחים חנות.",
        "4. מחפשים באותו עמוד איך מתחלק הכסף מהמנויים (subscription). כותבים את זה במשפט אחד ושולחים ל-Claude.",
        "5. פותחים את `contact-sheet.jpg` ובודקים את 8 החבילות. אם משהו לא נראה לך, אומרים ל-Claude. שום דבר לא עולה בלי האישור שלך.",
        "",
        "## פתיחת החשבון והבקשה",
        "",
        "6. פותחים חשבון חינמי ב-creativefabrica.com עם המייל שלך. בלי כרטיס אשראי ובלי מנוי.",
        "7. נכנסים לעמוד החשבון (Account) ורושמים לעצמך את שתי הספרות האחרונות של מספר החשבון (account ID).",
        "8. מוסיפים את השורה מהקובץ `application/ownership-line.txt` לעמודים שלך ב-Payhip, ב-Gumroad וב-itch.io, ולכל עמוד אחר שמדביקים בטופס אם יש בו מקום לטקסט. במקום NN כותבים את שתי הספרות. שמים את השורה במקום שכל אחד רואה: About, Bio או תיאור החנות.",
        "9. בעמוד החשבון ב-Creative Fabrica מחפשים את החלק Sell your designs on Creative Fabrica ולוחצים Open a store.",
        "10. ממלאים את הטופס מהקובץ `application/application.md`: השם המלא שלך (מקלידים בעצמך), שם החנות (%s), הקישורים, והטקסט של Reason. מעתיקים בדיוק כמו שכתוב." % store_name,
        "11. שולחים את הבקשה. הבדיקה אוטומטית.",
        "12. אם הבקשה נדחתה כי לא הוכחה בעלות על העמודים: בודקים שהשורה מצעד 8 מופיעה בהם, ומגישים שוב מיד.",
        "13. אם הבקשה נדחתה בגלל איכות או מעט מדי עיצובים, אפשר להגיש שוב רק אחרי חודשיים. מספרים ל-Claude.",
        "",
        "## אחרי האישור",
        "",
        "14. מאמתים זהות: בלוח המעצבים (Designer Dashboard) נכנסים ל-Verify my Identity. זה שירות של חברת Sum and Substance: אימות מספר הטלפון בהודעה, פרטים אישיים ותהליך זיהוי. את כל הפרטים מקלידים בעצמך.",
        "15. מעלים לוגו וכרזה: נכנסים ל-Account, לוחצים על הפלוס מתחת ל-Logo ובוחרים `application/logo.jpg`, ואז על הפלוס מתחת ל-Shop banner ובוחרים `application/banner.jpg`.",
        "16. מחברים PayPal: בעמוד Earnings מוסיפים את כתובת ה-PayPal שלך. מגיע מייל לכתובת של חשבון Creative Fabrica. לוחצים על הקישור שבמייל כדי לאשר.",
        "17. בוחרים PayPal ולא דרך אחרת: ב-Payoneer המינימום הוא 100 דולר, והעברה בנקאית עולה 20 דולר.",
        "18. אם הלוח מבקש טופס מס (למשל W-8BEN), ממלאים כאדם פרטי, מדינה Israel. אם משהו לא ברור, עוצרים ושואלים את Claude. Claude לא מצא דף עזרה על טופס מס, ולכן זה לא מאומת.",
        "",
        "## העלאת החבילות",
        "",
        "19. מעלים חבילה אחת או שתיים ביום, לפי הטבלה למטה. האתר ממליץ לפזר את ההעלאות.",
        "20. לכל חבילה מעתיקים מהקובץ `paste-sheet.md` את שם המוצר, התגיות והתיאור, בדיוק כמו שכתוב.",
        "21. קטגוריה: Backgrounds. אם יש בטופס קטגוריית AI או סימון AI, בוחרים גם אותו. ההנחיות של האתר דורשות זאת מעיצובים שנוצרו ב-AI.",
        "22. אם אין בטופס שום אפשרות AI: משאירים את השורה על AI בסוף התיאור, ושולחים מייל ל-%s. הנוסח באנגלית מוכן בקובץ `application/ai-question-email.txt`." % CF_DESIGNER_DESK,
        "23. מעלים את 4 תמונות התצוגה לפי הסדר 1, 2, 3, 4, ואחריהן את קובץ ה-ZIP של החבילה.",
        "24. אם האתר לא מקבל קובץ ZIP בגלל הגודל, עוצרים ומספרים ל-Claude. Claude לא מצא באתר מידע על מגבלת גודל.%s" % size_note,
        "25. לא מוסיפים מחיר, הנחה, קישור או פרטי קשר לשום שדה.",
        "26. מוצר מתפרסם בדרך כלל תוך יום עבודה אחד.",
        "",
        "## כסף",
        "",
        "27. הכסף מגיע מהורדות ומקניות באתר. אי אפשר לדעת מראש כמה, ואין לצפות לסכום מסוים.",
        "28. כשיש בארנק (Wallet) לפחות 10 דולר, לוחצים Request Payout ובוחרים PayPal. מתחת ל-10 דולר יש עמלה של 0.50 דולר. הכסף מגיע תוך 7 ימים.",
        "29. רושמים כל תשלום ברשימת ההכנסות, כמו בשאר הערוצים.",
        "",
        "## סדר ההעלאה",
        "",
        "| יום | חבילה | קובץ |",
        "| --- | --- | --- |",
    ]
    for day, names in schedule:
        for name in names:
            out.append("| %d | %s | `zips/%s` |" % (day, name, files[name]))
    out += [
        "",
        "## אחר כך",
        "",
        "30. את דפי הפנים של ספרי הפאזלים לא מעלים לכאן. מנויים מקבלים רישיון מסחרי על כל מה שהם מורידים, וכך הדפים שלך עלולים להופיע בספרים של אחרים.",
        "",
    ]
    return "\n".join(out)
