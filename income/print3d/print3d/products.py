"""Catalogue P1-P11 (spec sections 4 and 8): titles, prices, tags, parts and render scenes.

Parts are built lazily per design group and cached by stem, so a product that reuses another's
part (P10 uses the alef cutter of P1, P9 the clips of P8) gets the same geometry.
"""
from dataclasses import dataclass, field

from . import solid, strokes
from .designs import (cutter, dividers, dreidel, giftbox, gragger, mezuzah, organizers, tiles,
                      tzedakah)

# ------------------------------------------------------------------ parts

_GROUPS = {
    "cutters": cutter.make_all,
    "tiles": lambda: tiles.make_tiles() + tiles.make_trays(),
    "gragger": lambda: [gragger.make()[0]],
    "giftbox": giftbox.make_all,
    "dreidel": dreidel.make_all,
    "mezuzah": mezuzah.make_all,
    "tzedakah": tzedakah.make_all,
    "organizers": lambda: organizers.make_all() + dividers.make_all(),
    "clips": organizers.clips,
    "alef": lambda: [cutter.make("א", "L")],
}
_CACHE = {}


def group_parts(name):
    if name not in _CACHE:
        _CACHE[name] = _GROUPS[name]()
    return _CACHE[name]


# ------------------------------------------------------------------ scenes

def row(stems, gap=8.0, cols=None):
    """Parts laid out in a grid (cols per row, right to left as Hebrew reads), filled in
    by the pipeline once the sizes are known: here only the order and the column count."""
    return dict(kind="grid", stems=list(stems), gap=gap, cols=cols or len(stems))


@dataclass
class Product:
    pid: str
    slug: str
    family: str  # render colour family
    title_en: str
    title_he: str
    price: float  # 0 for free
    eur: float
    places: list
    tags: list
    designs: list
    groups: list  # part groups whose parts make the product's files
    scene: dict  # main render scene
    notes: list  # required line keys (texts.REQUIRED)
    what_en: str  # first sentence of the description
    what_he: str
    about_en: list = field(default_factory=list)  # extra paragraphs (facts only)
    about_he: list = field(default_factory=list)
    detail: dict = None  # optional detail scene
    wide: dict = None  # optional scene for hero/cover when the main scene is tall
    grid: dict = None  # top-view grid for sets
    views: dict = field(default_factory=dict)  # per-view scene overrides (image name -> scene)
    iso: tuple = (35.0, 30.0)  # camera (azimuth, elevation) of the front iso views
    hold: bool = False
    bundle: list = None  # product ids inside a bundle

    @property
    def free(self):
        return self.price == 0

    @property
    def folder(self):
        return "%s-%s" % (self.pid, self.slug)


def _slugs(letters, kind):
    return ["%s-%s" % (kind, strokes.slug(ch)) for ch in letters]


ORDER = strokes.ORDER
USE_UP = solid.mat_rot("x", 90.0)  # (x, y, z) -> (x, -z, y): a part lying on its back stands up

PRODUCTS = [
    Product(
        "P1", "hebrew-alef-bet-cookie-cutters", "letters",
        "Hebrew Alef-Bet Cookie Cutters - 22 letters + 5 final forms, 2 sizes (STL, 3MF)",
        "חותכני עוגיות אותיות עבריות - 22 אותיות ו-5 סופיות, 2 גדלים",
        6.90, 6.50, ["Cults3D", "Gumroad", "Payhip"],
        ["hebrew", "alef bet", "aleph bet", "hebrew letters", "hebrew alphabet", "cookie cutter",
         "letter cookie cutter", "judaica", "jewish", "purim", "shavuot", "hebrew school",
         "baking", "israel"],
        ["D1"], ["cutters"],
        row(_slugs("אבשם", "cutter-L"), gap=10.0, cols=2),
        ["food"],
        "Cookie cutters for all 22 Hebrew letters and the 5 final forms, in two sizes "
        "(letters 70 mm and 50 mm tall in the x-height band), 54 cutters as STL and 3MF files",
        "חותכני עוגיות לכל 22 האותיות העבריות ול-5 האותיות הסופיות, בשני גדלים (גובה האות "
        "70 מ\"מ ו-50 מ\"מ), 54 חותכנים בקבצי STL ו-3MF",
        about_en=[
            "Large set: blade 14 mm high, letters 70 mm in the x-height band; with the lip a "
            "cutter measures 37-82 mm wide and 54-116 mm tall (95 mm for most letters). Medium "
            "set: blade 12 mm, letters 50 mm; cutters 29-62 mm wide and 42-86 mm tall (71 mm "
            "for most).",
            "Blade 1.0 mm thick over the last 2 mm, 1.6 mm above; a 2 mm lip, 4 mm wide, for "
            "the hand. Closed counters (final mem, samekh) have an inner blade held by two "
            "bridges; small counters are filled.",
            "The letter shapes come from our own letter strokes drawn in code, not from a font.",
            "Mem: its opening is narrower than two blade walls, so the blade closes it and the "
            "dough inside the bowl comes out as a separate scrap piece; the cookie keeps the "
            "letter's shape.",
        ],
        about_he=[
            "סט גדול: להב בגובה 14 מ\"מ, גוף האות 70 מ\"מ; עם השפה חותכן ברוחב 37-82 מ\"מ "
            "ובגובה 54-116 מ\"מ (95 מ\"מ לרוב האותיות). סט בינוני: להב בגובה 12 מ\"מ, גוף האות "
            "50 מ\"מ; חותכנים ברוחב 29-62 מ\"מ ובגובה 42-86 מ\"מ (71 מ\"מ לרובן).",
            "עובי הלהב 1.0 מ\"מ ב-2 המ\"מ התחתונים ו-1.6 מ\"מ מעליהם; שפה של 2 מ\"מ ברוחב "
            "4 מ\"מ לאחיזה. לאותיות עם חלל סגור (ם, ס) יש להב פנימי שמחובר בשני גשרים.",
            "צורות האותיות נבנו מקווי אותיות שציירנו בקוד, לא מגופן.",
            "מ: הפתח שלה צר משני קירות להב, ולכן הלהב סוגר אותו והבצק שבתוך האות יוצא כחתיכה "
            "נפרדת; העוגייה שומרת על צורת האות.",
        ],
        detail=row(["cutter-L-final-mem"]),
        grid=dict(kind="grid", stems=_slugs(ORDER, "cutter-L"), gap=6.0, cols=6),
        views={"04-front": row(["cutter-L-alef"])},
        iso=(10.0, 55.0),  # flat letters: diagonals stay diagonal, text reads
    ),
    Product(
        "P2", "hebrew-letter-tiles-and-puzzle-trays", "letters",
        "Hebrew Letter Tiles and Alef-Bet Puzzle Trays - magnet and plain (STL, 3MF)",
        "אריחי אותיות עבריות ולוחות פאזל אלף-בית - עם מגנט ובלי",
        4.50, 4.20, ["Cults3D", "Gumroad", "Payhip"],
        ["hebrew letters", "alef bet", "letter tiles", "fridge magnets", "puzzle",
         "hebrew school", "judaica", "jewish", "learning", "israel"],
        ["D2", "D3"], ["tiles"],
        dict(kind="tray"),
        ["magnet"],
        "40 x 40 mm tiles for the 27 Hebrew letters (22 letters and 5 final forms), plain and "
        "with a magnet pocket, plus two 172 x 172 mm alef-bet puzzle trays, as STL and 3MF files",
        "אריחים בגודל 40 x 40 מ\"מ ל-27 האותיות העבריות (22 אותיות ו-5 סופיות), רגילים ועם "
        "כיס למגנט, ושני לוחות פאזל אלף-בית בגודל 172 x 172 מ\"מ, בקבצי STL ו-3MF",
        about_en=[
            "Plain tiles are 4 mm thick, magnet tiles 5 mm with a back pocket for a 10 x 3 mm "
            "disc magnet. The letter stands 1.6 mm proud; each 3MF holds the letter as a second "
            "object, so a colour change at 4.0 mm (magnet tiles 5.0 mm) gives two-colour tiles.",
            "Tray 1 holds alef to mem (final kaf after kaf), tray 2 final mem to tav; each slot "
            "has its letter engraved 0.6 mm in the floor.",
        ],
        about_he=[
            "אריח רגיל בעובי 4 מ\"מ, אריח מגנט בעובי 5 מ\"מ עם כיס בגב למגנט דיסק 10 x 3 מ\"מ. "
            "האות בולטת 1.6 מ\"מ; בכל קובץ 3MF האות היא אובייקט נפרד, להחלפת צבע בגובה "
            "4.0 מ\"מ (אריחי מגנט 5.0 מ\"מ).",
            "לוח 1 מכיל א עד מ (ך אחרי כ), לוח 2 מ-ם עד ת; בכל משבצת חרוטה האות שלה בעומק "
            "0.6 מ\"מ.",
        ],
        detail=row(["tile-magnet-alef", "tile-plain-shin"], gap=10.0),
        grid=dict(kind="grid", stems=_slugs(ORDER, "tile-plain"), gap=4.0, cols=6),
        views={"04-front": dict(kind="grid", stems=["tile-magnet-alef", "tile-plain-bet"],
                                cols=2, gap=8.0, view=USE_UP)},
    ),
    Product(
        "P3", "purim-gragger-print-in-place", "holiday",
        "Purim Gragger - print-in-place ratchet noisemaker, no glue (STL, 3MF)",
        "רעשן פורים בהדפסה אחת - בלי הדבקה ובלי הרכבה",
        3.50, 3.30, ["HOLD"],
        ["purim", "gragger", "grogger", "noisemaker", "ratchet", "print in place", "judaica",
         "jewish", "megillah", "kids"],
        ["D4"], ["gragger"],
        row(["gragger-print-in-place"]),
        [],
        "A Purim gragger printed in one piece: handle, axle and a 12-tooth ratchet wheel inside "
        "a frame with a leaf-spring tongue, 150 mm tall, as STL and 3MF files",
        "רעשן פורים שמודפס בחלק אחד: ידית, ציר וגלגל משונן עם 12 שיניים בתוך מסגרת עם לשון "
        "קפיצית, גובה 150 מ\"מ, בקבצי STL ו-3MF",
        about_en=[
            "Two parts print together 0.40 mm apart; a double cone on the axle holds the frame "
            "both ways. Hold the handle and swing the frame round: the tongue rides up each tooth "
            "and snaps off it.",
        ],
        about_he=[
            "שני החלקים מודפסים יחד במרווח של 0.40 מ\"מ; חרוט כפול על הציר מחזיק את המסגרת "
            "לשני הכיוונים. מחזיקים את הידית ומסובבים את המסגרת: הלשון עולה על כל שן וקופצת "
            "ממנה.",
        ],
        wide=dict(kind="grid", stems=["gragger-print-in-place"], gap=0.0, cols=1, lying=True),
        hold=True,
    ),
    Product(
        "P4", "purim-mishloach-manot-gift-box", "holiday",
        "Purim Mishloach Manot Gift Box with Purim Sameach lid (STL, 3MF)",
        "קופסת משלוח מנות עם מכסה פורים שמח",
        2.50, 2.30, ["Cults3D", "Gumroad", "Payhip"],
        ["purim", "mishloach manot", "gift box", "purim sameach", "judaica", "jewish", "hebrew",
         "box with lid"],
        ["D9"], ["giftbox"],
        dict(kind="grid", stems=[("mishloach-manot-box", ("mishloach-manot-lid", (0, 0, 48.0)))],
             cols=1, gap=0.0),
        ["sweets"],
        "A 120 x 80 x 50 mm gift box with a flat lid that reads Purim Sameach in raised Hebrew "
        "letters, as STL and 3MF files",
        "קופסת מתנה בגודל 120 x 80 x 50 מ\"מ עם מכסה שטוח ועליו הכיתוב פורים שמח באותיות "
        "בולטות, בקבצי STL ו-3MF",
        about_en=[
            "Walls 2 mm. The lid is 2 mm thick, rests on an inner ledge 2 mm below the rim and "
            "has 0.30 mm clearance per side; a finger notch in the rim lifts it.",
        ],
        detail=row(["mishloach-manot-box", "mishloach-manot-lid"], gap=12.0),
        about_he=[
            "דפנות בעובי 2 מ\"מ. המכסה בעובי 2 מ\"מ, יושב על מדף פנימי 2 מ\"מ מתחת לשפה עם "
            "מרווח 0.30 מ\"מ לכל צד; שקע אצבע בשפה עוזר להרים אותו.",
        ],
    ),
    Product(
        "P5", "dreidel-israel-and-abroad", "holiday",
        "Dreidel - Israel and abroad versions, no supports (STL, 3MF)",
        "סביבון - גרסת ארץ ישראל (נ ג ה פ) וגרסת חו\"ל (נ ג ה ש)",
        0.0, 0.0, ["Cults3D", "Printables", "Gumroad", "Payhip"],
        ["dreidel", "sevivon", "hanukkah", "chanukah", "spinning top", "judaica", "jewish",
         "hebrew", "no supports"],
        ["D5", "D6"], ["dreidel"],
        row(["dreidel-israel", "dreidel-abroad"], gap=12.0),
        [],
        "Two dreidels with engraved letters, the Israel version (nun gimel he pe) and the "
        "version for abroad (nun gimel he shin), 26 mm body and 68 mm tall, as STL and 3MF files",
        "שני סביבונים עם אותיות חרוטות, גרסת ארץ ישראל (נ ג ה פ) וגרסת חו\"ל (נ ג ה ש), גוף "
        "של 26 מ\"מ וגובה 68 מ\"מ, בקבצי STL ו-3MF",
        about_en=[
            "Printed handle-down with a 5 mm brim; the 45 degree shoulders and tip need no "
            "supports. Letters are engraved 0.8 mm and read upright when the dreidel stands on "
            "its tip. The centre of mass sits on the spin axis (computed from the file).",
        ],
        about_he=[
            "מודפס כשהידית למטה עם שוליים (brim) של 5 מ\"מ; הכתפיים והחוד בשיפוע 45 מעלות ולא "
            "צריכים תמיכות. האותיות חרוטות בעומק 0.8 מ\"מ ועומדות ישר כשהסביבון עומד על "
            "החוד. מרכז המסה על ציר הסיבוב (חושב מהקובץ).",
        ],
    ),
    Product(
        "P6", "mezuzah-case-7-10-12-15-cm", "holiday",
        "Mezuzah Case for 7, 10, 12 and 15 cm Scrolls - slide-in back, screw or tape (STL, 3MF)",
        "בית מזוזה לקלף 7, 10, 12, 15 ס\"מ - גב נשלף, בורג או דבק",
        2.90, 2.70, ["Cults3D", "Gumroad", "Payhip"],
        ["mezuzah", "mezuzah case", "mezuza", "judaica", "jewish home", "shin", "door",
         "housewarming", "hebrew"],
        ["D7"], ["mezuzah"],
        dict(kind="mezuzah"),
        ["mezuzah"],
        "A mezuzah case in four lengths, for 7, 10, 12 and 15 cm scrolls, each a body with a "
        "raised shin and a back plate, as STL and 3MF files",
        "בית מזוזה בארבעה אורכים, לקלף של 7, 10, 12 ו-15 ס\"מ, כל אחד גוף עם ש בולטת ולוח "
        "גב, בקבצי STL ו-3MF",
        about_en=[
            "Fix the back plate to the door frame with two countersunk screws (holes 3.5 mm, "
            "heads up to 7 mm) or double-sided tape on its flat back, then slide the body down "
            "over it along the 45 degree dovetail (0.30 mm clearance per side) until the end cap "
            "closes the bottom and the detent clicks.",
            "Cavity diameter 15 mm for the 7 and 10 cm cases, 18 mm for 12 and 15 cm. This is a "
            "case only; it makes no claim about the scroll.",
        ],
        about_he=[
            "מחברים את לוח הגב למשקוף בשני ברגים שקועים (חורים של 3.5 מ\"מ, ראש עד 7 מ\"מ) או "
            "בדבק דו-צדדי על הגב השטוח, ואז מחליקים את הגוף מלמעלה לאורך מסילת זנב-יונה של 45 "
            "מעלות (מרווח 0.30 מ\"מ לכל צד) עד שהמכסה התחתון סוגר את הקצה והתפס נכנס.",
            "קוטר החלל 15 מ\"מ לבתים של 7 ו-10 ס\"מ, 18 מ\"מ ל-12 ו-15 ס\"מ. זה בית בלבד; "
            "אין כאן שום טענה לגבי הקלף.",
        ],
        detail=dict(kind="grid", stems=["mezuzah-case-7cm-body", "mezuzah-case-7cm-back"],
                    gap=10.0, cols=2, print_pose=True),
        views={"03-top": dict(kind="grid", print_pose=True, cols=4, gap=10.0,
                              stems=["mezuzah-case-%dcm-body" % s for s in (7, 10, 12, 15)])},
    ),
    Product(
        "P7", "tzedakah-box-hebrew-front", "holiday",
        "Tzedakah Box with Hebrew Front and Slide-Out Bottom (STL, 3MF)",
        "קופת צדקה עם כיתוב בעברית ותחתית נשלפת",
        2.90, 2.70, ["Cults3D", "Gumroad", "Payhip"],
        ["tzedakah", "tzedakah box", "charity box", "coin box", "judaica", "jewish", "hebrew",
         "kids", "savings"],
        ["D8"], ["tzedakah"],
        row(["tzedakah-box", "tzedakah-box-bottom-panel"], gap=12.0),
        [],
        "A 70 x 70 x 90 mm coin box with tzedakah in raised Hebrew letters on the front, a "
        "32 x 4.5 mm coin slot and a bottom panel that slides out, as STL and 3MF files",
        "קופת מטבעות בגודל 70 x 70 x 90 מ\"מ עם המילה צדקה באותיות בולטות בחזית, חריץ "
        "למטבעות 32 x 4.5 מ\"מ ותחתית שנשלפת בהחלקה, בקבצי STL ו-3MF",
        about_en=[
            "The bottom panel slides in 45 degree grooves with 0.30 mm clearance and a 0.4 mm "
            "ridge that clicks it shut; push it out with the finger notch to empty the box.",
        ],
        about_he=[
            "התחתית מחליקה במסילות של 45 מעלות עם מרווח 0.30 מ\"מ ובליטה של 0.4 מ\"מ שנועלת "
            "אותה; דוחפים אותה החוצה בשקע האצבע כדי לרוקן את הקופה.",
        ],
    ),
    Product(
        "P8", "desk-and-drawer-organizer-pack", "organizers",
        "Desk and Drawer Organizer Pack - cable clips, headphone hook, drawer dividers, cord "
        "wraps, cable dock (STL, 3MF)",
        "ערכת סידור לשולחן ולמגירה",
        2.90, 2.70, ["Cults3D", "Gumroad", "Payhip"],
        ["cable clip", "cable management", "headphone hook", "drawer divider", "desk organizer",
         "cord wrap", "home organization"],
        ["D10", "D11", "D12", "D13", "D14", "D15"], ["organizers"],
        row(["cable-dock-5-slots", "headphone-hook-screw", "desk-edge-cable-clip-18mm-desk",
             "cable-clip-5mm", "cord-wrap-55mm", "cable-clip-7mm"], gap=10.0, cols=2),
        ["desk"],
        "Desk and drawer organizers: adhesive cable clips for 3, 5 and 7 mm cables, desk-edge "
        "cable clips and headphone hooks for 18 and 25 mm desks, drawer dividers for three "
        "drawer sizes, cord wraps in three sizes and a five-slot cable dock, as STL and 3MF files",
        "ערכת סידור לשולחן ולמגירה: תפסני כבלים דביקים לכבלים של 3, 5 ו-7 מ\"מ, תפסני כבלים "
        "לקצה שולחן ומתלי אוזניות לשולחן בעובי 18 ו-25 מ\"מ, מחיצות מגירה לשלושה גדלים, "
        "מלפפי כבלים בשלושה גדלים ומעמד כבלים עם חמישה חריצים, בקבצי STL ו-3MF",
        about_en=[
            "Drawer dividers: presets for drawer insides of 300 x 400 x 60, 250 x 350 x 50 and "
            "200 x 300 x 80 mm. Strips 2 mm thick cross in 2.4 mm slots; strips longer than the "
            "bed are split between two crossings and joined by a slide-on sleeve.",
            "The headphone hook comes as a screw-on plate (two 4 mm teardrop holes) and as a "
            "clamp for 18 and 25 mm desks.",
        ],
        about_he=[
            "מחיצות מגירה: הגדרות מוכנות למגירות בגודל פנימי של 300 x 400 x 60, "
            "250 x 350 x 50 ו-200 x 300 x 80 מ\"מ. רצועות בעובי 2 מ\"מ משתלבות בחריצים של "
            "2.4 מ\"מ; רצועה ארוכה מהמשטח מחולקת בין שני מפגשים ומחוברת בשרוול.",
            "מתלה האוזניות מגיע כלוח להברגה (שני חורים של 4 מ\"מ בצורת טיפה) וכמהדק לשולחן "
            "בעובי 18 או 25 מ\"מ.",
        ],
        detail=dict(kind="grid", stems=["drawer-divider-200x300x80-long-a",
                                        "drawer-divider-200x300x80-cross-a",
                                        "drawer-divider-200x300x80-sleeve"],
                    gap=8.0, cols=1, print_pose=True),
    ),
    Product(
        "P9", "adhesive-cable-clips-3-5-7-mm", "organizers",
        "Adhesive Cable Clips for 3, 5 and 7 mm Cables (STL, 3MF)",
        "תפסני כבלים דביקים לכבלים של 3, 5 ו-7 מ\"מ",
        0.0, 0.0, ["Cults3D", "Printables"],
        ["cable clip", "cable management", "adhesive", "desk", "organizer"],
        ["D10"], ["clips"],
        row(["cable-clip-3mm", "cable-clip-5mm", "cable-clip-7mm"], gap=8.0, cols=2),
        [],
        "Three adhesive cable clips for cables of 3, 5 and 7 mm, an 18 x 18 mm base for "
        "double-sided tape, as STL and 3MF files",
        "שלושה תפסני כבלים דביקים לכבלים של 3, 5 ו-7 מ\"מ, בסיס 18 x 18 מ\"מ לדבק דו-צדדי, "
        "בקבצי STL ו-3MF",
        views={"04-front": row(["cable-clip-7mm"])},
        about_en=["Ring wall 1.6 mm; the opening is 0.75 of the cable diameter, so the cable "
                  "snaps in. Printed on its side."],
        about_he=["דופן הטבעת בעובי 1.6 מ\"מ; הפתח הוא 0.75 מקוטר הכבל, כך שהכבל נכנס בלחיצה. "
                  "מודפס על הצד."],
    ),
    Product(
        "P10", "alef-hebrew-letter-cookie-cutter-free", "letters",
        "Alef (א) Hebrew Letter Cookie Cutter - free sample (STL, 3MF)",
        "חותכן עוגיות אות א - דוגמה חינם",
        0.0, 0.0, ["Cults3D", "Printables"],
        ["hebrew", "alef", "aleph", "cookie cutter", "alef bet", "free", "judaica"],
        ["D1"], ["alef"],
        row(["cutter-L-alef"]),
        ["food"],
        "A cookie cutter for the Hebrew letter alef, 70 mm in the x-height band, as STL and 3MF "
        "files; the large size from the full alef-bet set",
        "חותכן עוגיות לאות א, בגובה 70 מ\"מ, בקבצי STL ו-3MF; הגודל הגדול מתוך סט האלף-בית "
        "המלא",
        about_en=["The cutter measures 71 x 95 mm with its lip. Blade 14 mm high, 1.0 mm "
                  "thick over the last 2 mm and 1.6 mm above, with a 2 mm lip for the hand. The full set has all 27 letters in two sizes."],
        about_he=["החותכן בגודל 71 על 95 מ\"מ עם השפה. להב בגובה 14 מ\"מ, בעובי 1.0 מ\"מ ב-2 המ\"מ התחתונים ו-1.6 מ\"מ מעליהם, עם "
                  "שפה של 2 מ\"מ לאחיזה. בסט המלא יש את כל 27 האותיות בשני גדלים."],
        iso=(10.0, 55.0),  # flat letters: diagonals stay diagonal, text reads
    ),
    Product(
        "P11", "alef-bet-and-jewish-holidays-bundle", "letters",
        "Alef-Bet and Jewish Holidays 3D Print Bundle",
        "ערכת אלף-בית וחגים להדפסה בתלת-ממד",
        13.90, 0.0, ["Gumroad", "Payhip"],
        ["hebrew", "alef bet", "aleph bet", "hebrew letters", "hebrew alphabet", "cookie cutter",
         "letter cookie cutter", "judaica", "jewish", "purim", "shavuot", "hebrew school",
         "baking", "israel", "mezuzah", "mezuzah case", "mezuza", "jewish home", "shin", "door",
         "housewarming"],
        ["D1", "D2", "D3", "D7", "D8", "D9"], [],
        dict(kind="bundle"),
        ["food", "magnet", "mezuzah", "sweets"],
        "Five file sets in one purchase: the Hebrew alef-bet cookie cutters, the letter tiles "
        "and puzzle trays, the Purim mishloach manot box, the mezuzah case in four sizes and "
        "the tzedakah box, as STL and 3MF files",
        "חמש ערכות קבצים ברכישה אחת: חותכני עוגיות אלף-בית, אריחי אותיות ולוחות פאזל, קופסת "
        "משלוח מנות לפורים, בית מזוזה בארבעה גדלים וקופת צדקה, בקבצי STL ו-3MF",
        about_en=["Bought apart the five cost USD 19.70. The bundle zip holds each product's own "
                  "zip, with its files, plates, print settings, README and licence."],
        about_he=["בנפרד חמש הערכות עולות 19.70 דולר. קובץ ה-zip של הערכה מכיל את קובץ ה-zip "
                  "של כל מוצר, עם הקבצים, המשטחים, הגדרות ההדפסה, קובץ ההסבר והרישיון."],
        bundle=["P1", "P2", "P4", "P6", "P7"],
    ),
]

BY_ID = {p.pid: p for p in PRODUCTS}


def parts_for(product):
    out = []
    for g in product.groups:
        out += group_parts(g)
    return out


def all_parts():
    """Every part of every product, by stem."""
    seen = {}
    for p in PRODUCTS:
        for part in parts_for(p):
            seen.setdefault(part.stem, part)
    return seen
