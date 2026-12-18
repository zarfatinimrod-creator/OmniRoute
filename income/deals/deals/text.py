"""The Hebrew post: only what the pool row shows, marked as an advertisement on its first line.

The seller's own listing title is never part of a post: it is unchecked sales text. The product is
named by a short Hebrew name that a person wrote and checked."""
from datetime import date

DISCLOSURE = "פרסומת | קישור שותפים של AliExpress. קנייה דרך הקישור מזכה אותנו בעמלה."
SOURCE = "התיאור לפי כותרת המוצר באתר; לא בדקנו את המוצר בעצמנו."
PRICE_CHANGES = "המחיר משתנה ולפעמים מותנה בתנאי מבצע. בדקו אותו בעמוד לפני הקנייה."
LINK_MISSING = "[אין עדיין מזהה שותפים: הקישור יתווסף לפני השליחה]"
# Words a post never uses: the pool row cannot support them.
BANNED = ("מבצע מטורף", "הכי זול", "חובה", "מומלץ", "ביקורות", "הנחה של", "free shipping")
# Left-to-right isolate and its end, as code points: the plain-text twin of the page's <bdi>.
_LRI, _PDI = "\u2066", "\u2069"


def he_date(iso: str) -> str:
    """2026-11-29 as 29.11.2026."""
    return date.fromisoformat(iso).strftime("%d.%m.%Y")


def money(value: float) -> str:
    """A dollar amount: 5 for 5.0, 0.91 for 0.91, 12.50 for 12.5."""
    text = f"{value:.2f}"
    return text[:-3] if text.endswith(".00") else text


def ltr(amount: str) -> str:
    """An amount as its own left-to-right run inside a Hebrew line, so that its currency sign
    stays on its side of the number whatever stands next to it."""
    return f"{_LRI}{amount}{_PDI}"


def usd(value: float) -> str:
    """A dollar amount as it is written in a post: 0.91$."""
    return ltr(f"{money(value)}$")


def ils(value: int) -> str:
    """A whole-shekel amount as it is written in a post."""
    return ltr(f"₪{value}")


def _whole_shekels(dollars: float, post: dict) -> int:
    """Dollars in whole shekels at the week's rate, rounded half up; never shown as 0."""
    return max(1, int(dollars * post["usd_ils"] + 0.5))


def shekels(post: dict) -> int:
    """The price alone in whole shekels."""
    return _whole_shekels(post["price_usd"], post)


def total_shekels(post: dict) -> int:
    """The price with shipping in whole shekels: what the order is likely to cost."""
    return _whole_shekels(post["price_usd"] + post["ship_usd"], post)


def rate(post: dict) -> str:
    """The week's dollar rate as the pool recorded it, at most three decimals."""
    return f"{post['usd_ils']:.3f}".rstrip("0").rstrip(".")


def over_vat_ceiling(post: dict, cfg: dict) -> bool:
    """True when the price with shipping reaches the import VAT ceiling."""
    return post["price_usd"] + post["ship_usd"] >= cfg["vat_ceiling_usd"]


def price_line(post: dict) -> str:
    return f"מחיר: {usd(post['price_usd'])} (בערך {ils(shekels(post))}, לפי שער {rate(post)}) · {price_kind(post)}"


def price_kind(post: dict) -> str:
    """Which price of the search card this is: its sale price, or its list price (the pool keeps
    the list price when the card's lower price was for new shoppers only)."""
    return "מחיר מבצע כפי שהוצג" if post["price_kind"] == "sale" else "מחיר רגיל כפי שהוצג"


def ship_line(post: dict) -> str:
    if post["ship_assumed"]:
        return f"משלוח: לא הוצג בעמוד החיפוש. הערכה גסה שלנו: כ-{usd(post['ship_usd'])}"
    return f"משלוח: {usd(post['ship_usd'])} כפי שהוצג בעמוד החיפוש"


def total_line(post: dict) -> str:
    """The price with shipping in shekels, so that a low price beside a shipping fee is not
    read as the cost of the order."""
    return f"סה\"כ משוער עם משלוח: כ-{ils(total_shekels(post))}"


def sold_line(post: dict) -> str:
    return (f"נמכרו: {post['sold_floor']:,} ומעלה · דירוג {post['rating']:.1f} "
            f"(כפי שהוצגו בעמוד החיפוש בשבוע של {he_date(post['week'])})")


def vat_line(cfg: dict) -> str:
    return (f"בהזמנה של {usd(cfg['vat_ceiling_usd'])} ומעלה חל מע\"מ {round(cfg['vat_rate'] * 100)}% בייבוא "
            f"(נכון ל-{he_date(cfg['vat_as_of'])}).")


def post_text(post: dict, cfg: dict, link: str | None) -> str:
    """The message as it goes to the channel; without a link, the line that says there is none."""
    lines = [DISCLOSURE, post["title_he"], price_line(post), ship_line(post), total_line(post), sold_line(post)]
    if over_vat_ceiling(post, cfg):
        lines.append(vat_line(cfg))
    lines += [SOURCE, PRICE_CHANGES, link or LINK_MISSING]
    return "\n".join(lines)


def problem(text: str, cfg: dict) -> str | None:
    """Why this text may not be posted, or None: an exclamation mark, a banned word, too long."""
    if "!" in text or chr(0xFF01) in text:  # also the full-width mark
        return "סימן קריאה"
    low = text.lower()
    for word in BANNED:
        if word in low:
            return f"מילה אסורה: {word}"
    if len(text) >= cfg["post_max_chars"]:
        return "ארוך מדי"
    return None


def name_problem(name: str, cfg: dict) -> str | None:
    """Why this product name may not be posted, or None. Beyond `problem`: a word that claims
    quality, durability, fit or a brand (config `name_banned_words`), which nobody checked."""
    why = problem(name, cfg)
    if why:
        return why
    low = name.lower()
    for word in cfg["name_banned_words"]:
        if word.lower() in low:
            return f"טענה שלא נבדקה: {word}"
    return None
